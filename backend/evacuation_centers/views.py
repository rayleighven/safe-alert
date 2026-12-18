import uuid

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.choices import AuditAction, DisasterStatus, EntryStatus, UserRole, UserStatus
from core.models import Disaster, DisasterImpact
from core.utils import write_audit_log
from accounts.models import User
from accounts.permissions import IsBarangaySecretary
from situation_reports.services import COUNT_FIELDS, summarize_disaster_situation

from .models import EvacuationCenter, EvacuationRecord
from .permissions import (
    CENTER_KAGAWAD_ALLOWED_FIELDS,
    DisasterPermission,
    EvacuationCenterPermission,
    EvacuationRecordPermission,
)
from .serializers import (
    DisasterImpactSerializer,
    DisasterReopenSerializer,
    DisasterResolveSerializer,
    DisasterSerializer,
    EvacuationCenterSerializer,
    EvacuationRecordSerializer,
)

IMPACT_EDITABLE_FIELDS = (
    'affected_households',
    'people_affected',
    'people_evacuated',
    'injured',
    'missing',
    'deceased',
    'houses_damaged',
    'houses_destroyed',
    'estimated_damage_cost',
    'infrastructure_damage',
    'agriculture_damage',
    'other_damage',
)


class EvacuationCenterViewSet(viewsets.ModelViewSet):
    serializer_class = EvacuationCenterSerializer
    permission_classes = [EvacuationCenterPermission]

    def get_permissions(self):
        if self.action in ['archived', 'restore']:
            return [IsBarangaySecretary()]
        return super().get_permissions()

    @action(detail=False, methods=['get'])
    def archived(self, request):
        centers = (
            EvacuationCenter.objects.filter(is_archived=True, barangay=request.user.barangay)
            .select_related('barangay', 'contact_person_account', 'managed_by')
            .order_by('name')
        )
        return Response(self.get_serializer(centers, many=True).data)

    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        center = get_object_or_404(EvacuationCenter, pk=pk, barangay=request.user.barangay, is_archived=True)
        center.is_archived = False
        center.archived_at = None
        center.save()
        write_audit_log(user=request.user, action=AuditAction.RESTORE, table_affected='evacuation_centers', record_id=center.center_id, request=request)
        return Response(self.get_serializer(center).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'], url_path='contact-candidates')
    def contact_candidates(self, request):
        """Barangay staff accounts, for the center form's contact-person dropdown."""
        qs = (
            User.objects
            .filter(status=UserStatus.ACTIVE)
            .exclude(role=UserRole.RESIDENT)
            .order_by('role', 'first_name', 'last_name')
        )
        if request.user.role == UserRole.MDRRMO_OFFICER:
            qs = self._scope_to_requested_barangay(qs)
        else:
            qs = qs.filter(barangay=request.user.barangay)
        return Response([
            {
                'user_id': str(user.user_id),
                'full_name': f'{user.first_name} {user.last_name}'.strip() or user.username,
                'role': user.role,
                'contact_number': user.contact_number or '',
            }
            for user in qs
        ])

    def get_queryset(self):
        user = self.request.user
        qs = (
            EvacuationCenter.objects.filter(is_archived=False)
            .select_related('barangay', 'contact_person_account', 'managed_by')
            .order_by('name')
        )
        if user.role == UserRole.MDRRMO_OFFICER:
            # The MDRRMO Officer covers both barangays; the list asks which one
            # to open before showing any centers.
            return self._scope_to_requested_barangay(qs)
        # Everyone else — including Resident, per the standing barangay-scoping
        # rule — sees only their own account's barangay, no picker involved.
        return qs.filter(barangay=user.barangay)

    def _scope_to_requested_barangay(self, qs):
        """Narrow the list to one barangay. Only the MDRRMO Officer gets this choice."""
        requested = self.request.query_params.get('barangay')
        if not requested:
            return qs
        try:
            barangay_id = uuid.UUID(str(requested))
        except (ValueError, AttributeError, TypeError):
            raise ValidationError({'barangay': ['That is not a valid barangay id.']})
        return qs.filter(barangay_id=barangay_id)

    def _enforce_kagawad_field_restriction(self, request):
        if request.user.role == UserRole.BARANGAY_KAGAWAD_TANOD:
            submitted_fields = set(request.data.keys())
            disallowed = submitted_fields - CENTER_KAGAWAD_ALLOWED_FIELDS
            if disallowed:
                raise ValidationError({
                    field: 'Barangay Kagawad/Tanod may only update capacity, current_occupancy, and status.'
                    for field in disallowed
                })

    def perform_create(self, serializer):
        extra = {'barangay': self.request.user.barangay}
        if 'managed_by' not in serializer.validated_data:
            extra['managed_by'] = self.request.user
        instance = serializer.save(**extra)
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='evacuation_centers', record_id=instance.center_id, request=self.request,
        )

    def perform_update(self, serializer):
        self._enforce_kagawad_field_restriction(self.request)
        instance = serializer.save()
        write_audit_log(
            user=self.request.user, action=AuditAction.UPDATE,
            table_affected='evacuation_centers', record_id=instance.center_id, request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        """Soft delete — archive instead, consistent with every other module."""
        with transaction.atomic():
            center = EvacuationCenter.objects.select_for_update().get(pk=self.get_object().pk)
            if EvacuationRecord.objects.filter(
                center=center,
                entry_status=EntryStatus.CHECKED_IN,
            ).exists():
                raise ValidationError({
                    'detail': 'This evacuation center still has checked-in households. Mark them as departed before archiving.',
                })
            center.is_archived = True
            center.archived_at = timezone.now()
            center.save()
            write_audit_log(
                user=request.user, action=AuditAction.ARCHIVE,
                table_affected='evacuation_centers', record_id=center.center_id, request=request,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DisasterViewSet(viewsets.ModelViewSet):
    """
    Disaster declarations for evacuation check-ins.

    Municipality-wide disasters (``barangay=None``) are managed exclusively by
    the MDRRMO Officer; barangay officials may declare and resolve disasters
    only within their own barangay so one barangay cannot disrupt another's
    ongoing operations. Deletion via API is disabled.
    """
    serializer_class = DisasterSerializer
    permission_classes = [DisasterPermission]
    http_method_names = ['get', 'post', 'put', 'patch', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        qs = Disaster.objects.select_related(
            'barangay', 'impact_record', 'impact_record__finalized_by', 'resolved_by', 'reopened_by',
        ).order_by('-declared_at')
        if user.role == UserRole.MDRRMO_OFFICER:
            return qs
        if not user.barangay_id:
            return qs.filter(barangay__isnull=True)
        return qs.filter(Q(barangay=user.barangay) | Q(barangay__isnull=True))

    @action(detail=True, methods=['get'], url_path='impact-prefill')
    def impact_prefill(self, request, pk=None):
        """Return prefilled count totals from situation reports without saving or finalizing."""
        disaster = self.get_object()
        summary = summarize_disaster_situation(disaster)
        payload = {field: summary['totals'][field] for field in COUNT_FIELDS}
        payload['finalized_by'] = None
        payload['finalized_at'] = None
        return Response(payload, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get', 'put'])
    def impact(self, request, pk=None):
        disaster = self.get_object()
        if request.method == 'GET':
            try:
                impact = disaster.impact_record
            except DisasterImpact.DoesNotExist:
                return Response({'detail': 'No damage log has been recorded.'}, status=status.HTTP_404_NOT_FOUND)
            return Response(DisasterImpactSerializer(impact, context=self.get_serializer_context()).data)

        if disaster.status != DisasterStatus.RESOLVED:
            return Response(
                {'detail': 'A damage log can be recorded after the disaster is resolved.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            impact = disaster.impact_record
        except DisasterImpact.DoesNotExist:
            impact = None

        is_update = impact is not None
        before = {field: getattr(impact, field) for field in IMPACT_EDITABLE_FIELDS} if is_update else {}

        serializer = DisasterImpactSerializer(
            impact,
            data=request.data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        finalized_by = (impact.finalized_by if impact and impact.finalized_by else None) or request.user
        finalized_at = (impact.finalized_at if impact and impact.finalized_at else None) or timezone.now()
        impact = serializer.save(
            disaster=disaster,
            logged_by=request.user,
            finalized_by=finalized_by,
            finalized_at=finalized_at,
        )
        if is_update:
            changed = [field for field in IMPACT_EDITABLE_FIELDS if before[field] != getattr(impact, field)]
            changed_text = ', '.join(changed) if changed else 'none'
            label = f'{disaster.name} · Impact updated by {request.user.role} (changed: {changed_text})'
        else:
            label = f'{disaster.name} · Impact finalized by {request.user.role}'

        write_audit_log(
            user=request.user,
            action=AuditAction.UPDATE if is_update else AuditAction.CREATE,
            table_affected='disaster_impacts',
            record_id=impact.impact_id,
            request=request,
            record_label=label[:255],
        )
        return Response(
            DisasterImpactSerializer(impact, context=self.get_serializer_context()).data,
            status=status.HTTP_200_OK,
        )

    def _perform_declare(self, serializer):
        if self.request.user.role == UserRole.MDRRMO_OFFICER:
            instance = serializer.save()
        else:
            instance = serializer.save(barangay=self.request.user.barangay)
        write_audit_log(
            user=self.request.user,
            action=AuditAction.CREATE,
            table_affected='disasters',
            record_id=instance.disaster_id,
            request=self.request,
            record_label=f'{instance.name} · Declared by {self.request.user.role}'[:255],
        )
        return instance

    def perform_create(self, serializer):
        self._perform_declare(serializer)

    @action(detail=False, methods=['post'])
    def declare(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = self._perform_declare(serializer)
        output = self.get_serializer(instance)
        return Response(output.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        self.get_object()
        if 'status' in request.data or 'resolved_at' in request.data:
            raise ValidationError({
                'status': 'Disaster status cannot be changed via update. Use the resolve or reopen endpoint.',
            })
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        with transaction.atomic():
            current = Disaster.objects.select_for_update().get(pk=serializer.instance.pk)
            serializer.instance = current
            instance = serializer.save()
            write_audit_log(
                user=self.request.user,
                action=AuditAction.UPDATE,
                table_affected='disasters',
                record_id=instance.disaster_id,
                request=self.request,
            )

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        disaster = self.get_object()
        input_serializer = DisasterResolveSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        resolution_note = (input_serializer.validated_data.get('resolution_note') or '').strip()
        confirm_open_checkins = bool(input_serializer.validated_data.get('confirm_open_checkins'))
        confirm_urgent_needs = bool(input_serializer.validated_data.get('confirm_urgent_needs'))

        with transaction.atomic():
            locked = Disaster.objects.select_for_update().get(pk=disaster.pk)
            if locked.status == DisasterStatus.RESOLVED:
                raise ValidationError({'status': 'This disaster is already resolved.'})

            open_count = EvacuationRecord.objects.filter(
                disaster=locked,
                entry_status=EntryStatus.CHECKED_IN,
            ).count()
            summary = summarize_disaster_situation(locked)
            urgent_barangays = [
                row['barangay_name']
                for row in summary['barangays']
                if 'URGENT_NEEDS' in row['flags']
            ]

            needs_open_confirm = open_count > 0 and (not confirm_open_checkins or not resolution_note)
            needs_urgent_confirm = bool(urgent_barangays) and not confirm_urgent_needs

            if needs_open_confirm or needs_urgent_confirm:
                warning_payload = {'requires_confirmation': True}
                messages = []
                if open_count > 0:
                    warning_payload['open_checkins_count'] = open_count
                    messages.append(
                        f'{open_count} household(s) are still checked in for this disaster. '
                        'Confirm open check-ins and provide a resolution note to resolve anyway.'
                    )
                if urgent_barangays:
                    warning_payload['barangays_with_urgent_needs'] = urgent_barangays
                    messages.append(
                        f"Urgent needs remain reported for: {', '.join(urgent_barangays)}. Confirm to resolve anyway."
                    )
                warning_payload['detail'] = ' '.join(messages)
                return Response(warning_payload, status=status.HTTP_400_BAD_REQUEST)

            locked.status = DisasterStatus.RESOLVED
            locked.resolved_at = timezone.now()
            locked.resolved_by = request.user
            locked.resolution_note = resolution_note
            locked.save(update_fields=['status', 'resolved_at', 'resolved_by', 'resolution_note'])

            actor_name = request.user.get_full_name() or request.user.username
            override_parts = []
            if open_count > 0:
                override_parts.append(f'override: {open_count} open check-ins')
            if urgent_barangays:
                override_parts.append(f"urgent needs: {', '.join(urgent_barangays)}")
            override_suffix = f" ({'; '.join(override_parts)})" if override_parts else ''
            label = f'{locked.name} · Resolved by {actor_name} ({request.user.role}){override_suffix}'
            write_audit_log(
                user=request.user,
                action=AuditAction.UPDATE,
                table_affected='disasters',
                record_id=locked.disaster_id,
                request=request,
                record_label=label[:255],
            )

        response_data = self.get_serializer(locked).data
        if open_count > 0:
            response_data['open_checkins_count'] = open_count
        if urgent_barangays:
            response_data['barangays_with_urgent_needs'] = urgent_barangays
        return Response(response_data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def reopen(self, request, pk=None):
        disaster = self.get_object()
        input_serializer = DisasterReopenSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        reason = (input_serializer.validated_data.get('reason') or '').strip()

        with transaction.atomic():
            locked = Disaster.objects.select_for_update().get(pk=disaster.pk)
            if locked.status == DisasterStatus.ONGOING:
                raise ValidationError({'status': 'This disaster is already ongoing.'})

            locked.status = DisasterStatus.ONGOING
            locked.resolved_at = None
            locked.resolved_by = None
            locked.reopened_at = timezone.now()
            locked.reopened_by = request.user
            locked.save(update_fields=['status', 'resolved_at', 'resolved_by', 'reopened_at', 'reopened_by'])

            reason_suffix = f' (reason: {reason})' if reason else ''
            write_audit_log(
                user=request.user,
                action=AuditAction.UPDATE,
                table_affected='disasters',
                record_id=locked.disaster_id,
                request=request,
                record_label=f'{locked.name} · Reopened by {request.user.role}{reason_suffix}'[:255],
            )

        return Response(self.get_serializer(locked).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': 'Disasters cannot be deleted; mark them Resolved instead.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class EvacuationRecordViewSet(viewsets.ModelViewSet):
    """Households checking in/out of a center during an active disaster."""
    serializer_class = EvacuationRecordSerializer
    permission_classes = [EvacuationRecordPermission]

    def get_queryset(self):
        user = self.request.user
        qs = (
            EvacuationRecord.objects.all()
            .select_related(
                'center', 'center__barangay',
                'household', 'household__barangay',
                'disaster',
            )
            .order_by('-entered_at')
        )
        if user.role == UserRole.MDRRMO_OFFICER:
            qs = qs
        elif not user.barangay_id:
            return qs.none()
        else:
            qs = qs.filter(center__barangay=user.barangay, household__barangay=user.barangay)

        # The center detail page only needs the roster for one center; without
        # this filter it used to download every record in the barangay.
        center_id = self.request.query_params.get('center')
        if center_id:
            try:
                qs = qs.filter(center_id=uuid.UUID(str(center_id)))
            except (TypeError, ValueError, AttributeError):
                raise ValidationError({'center': ['That is not a valid center id.']})
        disaster_id = self.request.query_params.get('disaster')
        if disaster_id:
            try:
                qs = qs.filter(disaster_id=uuid.UUID(str(disaster_id)))
            except (TypeError, ValueError, AttributeError):
                raise ValidationError({'disaster': ['That is not a valid disaster id.']})
        return qs

    def _apply_occupancy_changes(self, deltas):
        """Lock affected centers and apply check-in/departure deltas atomically."""
        center_ids = [center_id for center_id, delta in deltas.items() if delta]
        centers = {
            center.center_id: center
            for center in EvacuationCenter.objects.select_for_update()
            .filter(center_id__in=center_ids)
            .order_by('center_id')
        }

        for center_id in center_ids:
            center = centers[center_id]
            delta = deltas[center_id]
            new_occupancy = center.current_occupancy + delta
            if delta > 0:
                if center.status != 'Active':
                    raise ValidationError({'center': 'Households can only check in to an active evacuation center.'})
                if new_occupancy > center.capacity:
                    raise ValidationError({'center': 'The evacuation center has reached capacity.'})
            center.current_occupancy = max(new_occupancy, 0)
            center.save(update_fields=['current_occupancy', 'updated_at'])

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                center = serializer.validated_data['center']
                household = serializer.validated_data['household']
                entry_status = serializer.validated_data.get('entry_status', EntryStatus.CHECKED_IN)
                people_count = household.total_members
                deltas = {center.center_id: people_count} if entry_status == EntryStatus.CHECKED_IN else {}
                self._apply_occupancy_changes(deltas)
                instance = serializer.save(people_count=people_count)
                write_audit_log(
                    user=self.request.user, action=AuditAction.CREATE,
                    table_affected='evacuation_records', record_id=instance.record_id, request=self.request,
                )
        except IntegrityError:
            raise ValidationError({'household': 'This household is already checked in for this disaster.'})

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                current = EvacuationRecord.objects.select_for_update(of=('self',)).select_related(
                    'center', 'household', 'disaster',
                ).get(pk=serializer.instance.pk)
                serializer.instance = current
                new_center = serializer.validated_data.get('center', current.center)
                new_status = serializer.validated_data.get('entry_status', current.entry_status)
                new_household = serializer.validated_data.get('household', current.household)
                old_count = current.people_count if current.people_count is not None else current.household.total_members
                if (
                    current.entry_status == EntryStatus.CHECKED_IN
                    and new_status == EntryStatus.CHECKED_IN
                    and new_household.pk == current.household_id
                ):
                    new_count = old_count
                else:
                    new_count = new_household.total_members

                deltas = {}
                if current.entry_status == EntryStatus.CHECKED_IN:
                    deltas[current.center_id] = deltas.get(current.center_id, 0) - old_count
                if new_status == EntryStatus.CHECKED_IN:
                    deltas[new_center.center_id] = deltas.get(new_center.center_id, 0) + new_count
                self._apply_occupancy_changes(deltas)
                instance = serializer.save(people_count=new_count)
                write_audit_log(
                    user=self.request.user, action=AuditAction.UPDATE,
                    table_affected='evacuation_records', record_id=instance.record_id, request=self.request,
                )
        except IntegrityError:
            raise ValidationError({'household': 'This household is already checked in for this disaster.'})

    def destroy(self, request, *args, **kwargs):
        with transaction.atomic():
            instance = (
                EvacuationRecord.objects.select_for_update(of=('self',))
                .select_related('household')
                .get(pk=self.get_object().pk)
            )
            if instance.entry_status == EntryStatus.CHECKED_IN:
                count = instance.people_count if instance.people_count is not None else instance.household.total_members
                self._apply_occupancy_changes({instance.center_id: -count})
            return super().destroy(request, *args, **kwargs)
