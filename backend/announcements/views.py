from datetime import timedelta
import hashlib
import re

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.choices import AuditAction, DeliveryStatus, RecipientType, SMSStatus, UserRole
from core.utils import write_audit_log
from accounts.permissions import IsBarangaySecretary
from households.models import Household

from .dispatch import (
    SEMAPHORE_STATUS_MAP,
    broadcast_status,
    map_semaphore_status,
    recalculate_broadcast,
    reconcile_pending_logs,
    retry_failed_logs,
)
from .models import Announcement, AnnouncementRead, SMSLog, SMSNotification
from .permissions import AnnouncementPermission, SMSNotificationPermission
from .serializers import (
    AnnouncementSerializer,
    SMSNotificationListSerializer,
    SMSNotificationSerializer,
)
from .sms_gateway import send_sms

# RecipientType values ('High Priority'/'Medium'/'Low') map to
# Household.evacuation_priority values ('High'/'Medium'/'Low') — different
# strings by design (RecipientType reads naturally in a dropdown), so this
# translates between the two vocabularies.
RECIPIENT_TYPE_TO_PRIORITY = {
    'High Priority': 'High',
    'Medium': 'Medium',
    'Low': 'Low',
}


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = [AnnouncementPermission]

    def get_permissions(self):
        if self.action in ['archived', 'restore']:
            return [IsBarangaySecretary()]
        if self.action in ['unread_count', 'mark_all_read', 'mark_read']:
            return [IsAuthenticated()]
        return super().get_permissions()

    @action(detail=False, methods=['get'], url_path='unread-count')
    def unread_count(self, request):
        count = self.get_queryset().filter(is_read=False).count()
        return Response({'unread_count': count}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='mark-all-read')
    def mark_all_read(self, request):
        unread_ids = list(
            self.get_queryset()
            .filter(is_read=False)
            .values_list('announcement_id', flat=True)
        )
        if unread_ids:
            AnnouncementRead.objects.bulk_create(
                [
                    AnnouncementRead(announcement_id=announcement_id, user=request.user)
                    for announcement_id in unread_ids
                ],
                ignore_conflicts=True,
            )
        return Response(
            {'marked_count': len(unread_ids), 'unread_count': 0},
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'], url_path='mark-read')
    def mark_read(self, request, pk=None):
        announcement = self.get_object()
        AnnouncementRead.objects.get_or_create(
            announcement=announcement,
            user=request.user,
        )
        unread_count = self.get_queryset().filter(is_read=False).count()
        return Response(
            {
                'announcement_id': str(announcement.announcement_id),
                'is_read': True,
                'unread_count': unread_count,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=['get'])
    def archived(self, request):
        announcements = (
            Announcement.objects.filter(is_archived=True, barangay=request.user.barangay)
            .select_related('barangay', 'posted_by')
            .prefetch_related('categories')
            .order_by('-created_at')
        )
        return Response(self.get_serializer(announcements, many=True).data)

    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        announcement = get_object_or_404(Announcement, pk=pk, barangay=request.user.barangay, is_archived=True)
        announcement.is_archived = False
        announcement.archived_at = None
        announcement.save()
        write_audit_log(user=request.user, action=AuditAction.RESTORE, table_affected='announcements', record_id=announcement.announcement_id, request=request)
        return Response(self.get_serializer(announcement).data, status=status.HTTP_200_OK)

    def get_queryset(self):
        user = self.request.user
        qs = (
            Announcement.objects.filter(is_archived=False)
            .select_related('barangay', 'posted_by')
            .prefetch_related('categories')
            .annotate(
                is_read=Exists(
                    AnnouncementRead.objects.filter(
                        announcement=OuterRef('pk'),
                        user=user,
                    )
                )
            )
            .order_by('-created_at')
        )
        if user.role != UserRole.MDRRMO_OFFICER:
            qs = qs.filter(Q(barangay=user.barangay) | Q(barangay__isnull=True))
        if user.role == UserRole.RESIDENT:
            now = timezone.now()
            qs = qs.filter(is_public=True).filter(
                Q(published_at__isnull=True) | Q(published_at__lte=now),
                Q(expires_at__isnull=True) | Q(expires_at__gt=now),
            )
        return qs

    def _resolve_announcement_barangay(self, serializer):
        """
        barangay is server-set from the requester for every role except the
        MDRRMO Officer. The MDRRMO account is municipal-level (``barangay`` is
        None); they may explicitly choose one barangay or send null/omit it to
        publish to all barangays.
        """
        user = self.request.user
        if user.role == UserRole.MDRRMO_OFFICER:
            # Multipart forms cannot carry a literal null; the frontend sends
            # this flag instead when an image is attached and "All Barangays"
            # is selected.
            if str(self.request.data.get('all_barangays', '')).lower() in {'1', 'true', 'yes'}:
                return None
            if 'barangay' in serializer.validated_data:
                return serializer.validated_data['barangay']
            # A PATCH that only changes the title/body must not silently move a
            # barangay-specific announcement to "All Barangays".
            return serializer.instance.barangay if serializer.instance else None
        return user.barangay

    def perform_create(self, serializer):
        instance = serializer.save(
            barangay=self._resolve_announcement_barangay(serializer),
            posted_by=self.request.user,
        )
        # Authors have already seen their own announcement.
        AnnouncementRead.objects.get_or_create(announcement=instance, user=self.request.user)
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='announcements', record_id=instance.announcement_id, request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save(barangay=self._resolve_announcement_barangay(serializer))
        write_audit_log(
            user=self.request.user, action=AuditAction.UPDATE,
            table_affected='announcements', record_id=instance.announcement_id, request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        announcement = self.get_object()
        announcement.is_archived = True
        announcement.archived_at = timezone.now()
        announcement.save()
        write_audit_log(
            user=request.user, action=AuditAction.ARCHIVE,
            table_affected='announcements', record_id=announcement.announcement_id, request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


def _normalize_phone_key(number):
    """Canonical phone key so formatting variants (+63 vs 09, spaces/dashes) deduplicate."""
    compact = re.sub(r'[\s\-()]', '', (number or '').strip())
    if compact.startswith('+63') and len(compact) == 13:
        return '0' + compact[3:]
    if compact.startswith('63') and len(compact) == 12:
        return '0' + compact[2:]
    return compact


def _recipient_digest(recipients):
    keys = sorted(_normalize_phone_key(h.contact_number) for h in recipients)
    return hashlib.sha256(','.join(keys).encode('utf-8')).hexdigest()


class SMSNotificationViewSet(viewsets.ModelViewSet):
    """One-step SMS broadcasting.

    POST /api/sms-notifications/ both creates the record and sends it: it
    resolves the recipient households, calls the gateway for each one (live or
    dry-run per settings.SMS_DRY_RUN), writes one SMSLog row per recipient, and
    stores the final counts/status. Every barangay official role may send —
    there is no separate authorization step.

    No PATCH/PUT/DELETE: a broadcast is a delivered record, not an editable one.
    """
    serializer_class = SMSNotificationSerializer
    permission_classes = [SMSNotificationPermission]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        qs = (
            SMSNotification.objects.filter(is_archived=False)
            .select_related('barangay', 'initiated_by')
            .order_by('-created_at')
        )
        if self.action == 'retrieve':
            qs = qs.prefetch_related('logs')
        if user.role == UserRole.MDRRMO_OFFICER:
            return qs
        return qs.filter(barangay=user.barangay)

    def get_serializer_class(self):
        if self.action == 'list':
            return SMSNotificationListSerializer
        return SMSNotificationSerializer

    def _resolve_recipients(self, recipient_type, household_ids, barangay):
        """Households in this barangay that can actually be texted."""
        qs = Household.objects.filter(
            barangay=barangay, is_archived=False,
        ).exclude(contact_number__isnull=True)

        if recipient_type == RecipientType.CUSTOM:
            requested = list(dict.fromkeys(str(household_id) for household_id in (household_ids or [])))
            available = {str(household.household_id): household for household in qs}
            unknown = [household_id for household_id in requested if household_id not in available]
            if unknown:
                raise ValidationError({
                    'household_ids': [
                        'One or more selected households are not registered in your barangay.',
                    ],
                })
            candidates = [available[household_id] for household_id in requested]
        elif recipient_type == RecipientType.ALL:
            candidates = list(qs)
        else:
            priority = RECIPIENT_TYPE_TO_PRIORITY.get(recipient_type)
            candidates = list(qs.filter(evacuation_priority=priority))

        # A household with no contact number cannot receive the text; counting
        # it as a recipient would report a failure that the official cannot fix
        # from this screen. Also deduplicate shared destination numbers.
        deduped = []
        seen_numbers = set()
        for household in candidates:
            raw_number = (household.contact_number or '').strip()
            if not raw_number:
                continue
            phone_key = _normalize_phone_key(raw_number)
            if phone_key in seen_numbers:
                continue
            seen_numbers.add(phone_key)
            deduped.append(household)
        return deduped

    def _dispatch(self, sms_notification, recipients):
        """Send to every recipient, log each attempt, and store the outcome."""
        try:
            for household in recipients:
                try:
                    result = send_sms(household.contact_number, sms_notification.message_body) or {}
                    mapped_status = map_semaphore_status(result.get('status'))
                    gateway_response = result.get('gateway_response', '')
                    message_id = str(result.get('message_id') or '')[:64]
                except Exception as exc:
                    mapped_status = DeliveryStatus.FAILED
                    gateway_response = str(exc)
                    message_id = ''

                SMSLog.objects.create(
                    sms=sms_notification,
                    household=household,
                    contact_number=household.contact_number,
                    delivery_status=mapped_status,
                    gateway_message_id=message_id,
                    gateway_response=gateway_response,
                    attempt_count=1,
                    sent_at=timezone.now(),
                )
        finally:
            recalculate_broadcast(sms_notification)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        raw_key = data.get('idempotency_key') or request.headers.get('Idempotency-Key') or ''
        idempotency_key = raw_key.strip()[:64] or None
        if idempotency_key:
            existing = SMSNotification.objects.filter(
                barangay=request.user.barangay,
                idempotency_key=idempotency_key,
                is_archived=False,
            ).first()
            if existing is not None:
                return Response(
                    SMSNotificationListSerializer(existing).data,
                    status=status.HTTP_200_OK,
                )

        recipients = self._resolve_recipients(
            data['recipient_type'],
            data.get('household_ids'),
            request.user.barangay,
        )
        if not recipients:
            raise ValidationError({
                'recipient_type': [
                    'No household in your barangay matches this selection and has a contact '
                    'number to text. Update the household records, then try again.',
                ],
            })

        recipient_hash = _recipient_digest(recipients)
        window_seconds = max(int(getattr(settings, 'SMS_DUPLICATE_WINDOW_SECONDS', 300)), 0)
        if window_seconds > 0:
            cutoff = timezone.now() - timedelta(seconds=window_seconds)
            recent_duplicate = SMSNotification.objects.filter(
                barangay=request.user.barangay,
                is_archived=False,
                subject=data['subject'],
                message_body=data['message_body'],
                recipient_hash=recipient_hash,
                created_at__gte=cutoff,
            ).exclude(status=SMSStatus.FAILED).first()
            if recent_duplicate is not None:
                raise ValidationError({
                    'detail': 'An identical SMS broadcast was already sent to these recipients recently. '
                              'Wait a few minutes or change the message before sending again.',
                })

        try:
            with transaction.atomic():
                sms_notification = SMSNotification.objects.create(
                    barangay=request.user.barangay,
                    subject=data['subject'],
                    message_body=data['message_body'],
                    recipient_type=data['recipient_type'],
                    total_recipients=len(recipients),
                    initiated_by=request.user,
                    idempotency_key=idempotency_key,
                    recipient_hash=recipient_hash,
                )
        except IntegrityError:
            if idempotency_key:
                existing = SMSNotification.objects.filter(
                    barangay=request.user.barangay,
                    idempotency_key=idempotency_key,
                    is_archived=False,
                ).first()
                if existing is not None:
                    return Response(
                        SMSNotificationListSerializer(existing).data,
                        status=status.HTTP_200_OK,
                    )
            raise

        if settings.SMS_ASYNC:
            # Queue one pending log per recipient and return immediately; a
            # worker (`manage.py dispatch_sms_queue`) owns the slow gateway
            # calls. This keeps long broadcasts out of the request worker.
            SMSLog.objects.bulk_create([
                SMSLog(
                    sms=sms_notification,
                    household=household,
                    contact_number=household.contact_number,
                    delivery_status=DeliveryStatus.PENDING,
                    attempt_count=0,
                )
                for household in recipients
            ], batch_size=500)
            sms_notification.status = SMSStatus.PENDING
            sms_notification.save(update_fields=['status', 'updated_at'])
            write_audit_log(
                user=request.user, action=AuditAction.CREATE,
                table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
            )
            return Response(
                SMSNotificationListSerializer(sms_notification).data,
                status=status.HTTP_202_ACCEPTED,
            )

        try:
            self._dispatch(sms_notification, recipients)
        finally:
            write_audit_log(
                user=request.user, action=AuditAction.CREATE,
                table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
            )

        return Response(
            SMSNotificationListSerializer(sms_notification).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'])
    def retry(self, request, pk=None):
        """Retry Failed recipient logs for this broadcast up to the attempt cap."""
        sms_notification = self.get_object()
        retried = retry_failed_logs(sms_notification, sender=send_sms)
        if not retried:
            raise ValidationError({
                'detail': 'No failed recipients are eligible for retry (maximum attempts reached).',
            })
        write_audit_log(
            user=request.user, action=AuditAction.UPDATE,
            table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
        )
        sms_notification.refresh_from_db()
        return Response(
            SMSNotificationSerializer(sms_notification).data,
            status=status.HTTP_202_ACCEPTED if settings.SMS_ASYNC else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['post'])
    def reconcile(self, request, pk=None):
        """Poll Semaphore for any Pending logs on this broadcast that have a message ID."""
        sms_notification = self.get_object()
        updated = reconcile_pending_logs(sms=sms_notification)
        if updated:
            write_audit_log(
                user=request.user, action=AuditAction.UPDATE,
                table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
            )
        sms_notification.refresh_from_db()
        return Response(SMSNotificationSerializer(sms_notification).data, status=status.HTTP_200_OK)
