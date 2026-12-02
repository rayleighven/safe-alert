import uuid

from django.shortcuts import get_object_or_404
from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.choices import AuditAction, EntryStatus, UserRole, UserStatus
from core.models import Disaster
from core.utils import write_audit_log
from accounts.models import User
from accounts.permissions import IsBarangaySecretary

from .models import EvacuationCenter, EvacuationRecord
from .permissions import (
    CENTER_KAGAWAD_ALLOWED_FIELDS,
    DisasterPermission,
    EvacuationCenterPermission,
    EvacuationRecordPermission,
)
from .serializers import DisasterSerializer, EvacuationCenterSerializer, EvacuationRecordSerializer


class EvacuationCenterViewSet(viewsets.ModelViewSet):
    serializer_class = EvacuationCenterSerializer
    permission_classes = [EvacuationCenterPermission]

    def get_permissions(self):
        if self.action in ['archived', 'restore']:
            return [IsBarangaySecretary()]
        return super().get_permissions()

    @action(detail=False, methods=['get'])
    def archived(self, request):
        centers = EvacuationCenter.objects.filter(is_archived=True, barangay=request.user.barangay).order_by('name')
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
        qs = EvacuationCenter.objects.filter(is_archived=False).order_by('name')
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
        center = self.get_object()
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
    Not part of the original phase list by name, but EvacuationRecord is
    meaningless without it, and the model already exists from Phase 1 —
    included here as a minimal supporting module. Flagged for Dawn's review.
    """
    serializer_class = DisasterSerializer
    permission_classes = [DisasterPermission]
    queryset = Disaster.objects.all().order_by('-declared_at')

    def perform_create(self, serializer):
        instance = serializer.save()
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='disasters', record_id=instance.disaster_id, request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        write_audit_log(
            user=self.request.user, action=AuditAction.UPDATE,
            table_affected='disasters', record_id=instance.disaster_id, request=self.request,
        )


class EvacuationRecordViewSet(viewsets.ModelViewSet):
    """Households checking in/out of a center during an active disaster."""
    serializer_class = EvacuationRecordSerializer
    permission_classes = [EvacuationRecordPermission]

    def get_queryset(self):
        user = self.request.user
        qs = EvacuationRecord.objects.all().order_by('-entered_at')
        if user.role == UserRole.MDRRMO_OFFICER:
            return qs
        return qs.filter(center__barangay=user.barangay)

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
        with transaction.atomic():
            center = serializer.validated_data['center']
            entry_status = serializer.validated_data.get('entry_status', EntryStatus.CHECKED_IN)
            deltas = {center.center_id: 1} if entry_status == EntryStatus.CHECKED_IN else {}
            self._apply_occupancy_changes(deltas)
            instance = serializer.save()
            write_audit_log(
                user=self.request.user, action=AuditAction.CREATE,
                table_affected='evacuation_records', record_id=instance.record_id, request=self.request,
            )

    def perform_update(self, serializer):
        with transaction.atomic():
            current = EvacuationRecord.objects.select_for_update().select_related(
                'center', 'household', 'disaster',
            ).get(pk=serializer.instance.pk)
            serializer.instance = current
            new_center = serializer.validated_data.get('center', current.center)
            new_status = serializer.validated_data.get('entry_status', current.entry_status)
            deltas = {}
            if current.entry_status == EntryStatus.CHECKED_IN:
                deltas[current.center_id] = deltas.get(current.center_id, 0) - 1
            if new_status == EntryStatus.CHECKED_IN:
                deltas[new_center.center_id] = deltas.get(new_center.center_id, 0) + 1
            self._apply_occupancy_changes(deltas)
            instance = serializer.save()
            write_audit_log(
                user=self.request.user, action=AuditAction.UPDATE,
                table_affected='evacuation_records', record_id=instance.record_id, request=self.request,
            )

    def destroy(self, request, *args, **kwargs):
        with transaction.atomic():
            instance = EvacuationRecord.objects.select_for_update().get(pk=self.get_object().pk)
            if instance.entry_status == EntryStatus.CHECKED_IN:
                self._apply_occupancy_changes({instance.center_id: -1})
            return super().destroy(request, *args, **kwargs)
