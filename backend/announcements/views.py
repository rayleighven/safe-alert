from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.choices import AuditAction, DeliveryStatus, SMSStatus, UserRole
from core.utils import write_audit_log
from accounts.permissions import IsBarangaySecretary
from households.models import Household

from .models import Announcement, SMSLog, SMSNotification
from .permissions import AnnouncementPermission, SMSNotificationPermission
from .serializers import AnnouncementSerializer, AuthorizeSMSSerializer, SMSNotificationSerializer
from .sms_gateway import send_sms

# Maps Semaphore's own status vocabulary (+ our synthetic 'Simulated') onto
# the app's DeliveryStatus choices.
SEMAPHORE_STATUS_MAP = {
    'Sent': DeliveryStatus.DELIVERED,
    'Queued': DeliveryStatus.PENDING,
    'Pending': DeliveryStatus.PENDING,
    'Failed': DeliveryStatus.FAILED,
    'Refunded': DeliveryStatus.FAILED,
    'Simulated': DeliveryStatus.SIMULATED,
}

# RecipientType values ('High Priority'/'Medium'/'Low') map to
# Household.evacuation_priority values ('High'/'Medium'/'Low') — different
# strings by design (RecipientType reads naturally in a dropdown), so this
# translates between the two vocabularies.
RECIPIENT_TYPE_TO_PRIORITY = {
    'High Priority': 'High',
    'Medium': 'Medium',
    'Low': 'Low',
}


def _broadcast_status(total, sent, failed):
    """Keep a broadcast pending while the gateway still has unresolved recipients."""
    if total == 0:
        return SMSStatus.FAILED

    pending = max(total - sent - failed, 0)
    if pending == total:
        return SMSStatus.PENDING
    if sent == total:
        return SMSStatus.SENT
    if sent > 0:
        return SMSStatus.PARTIALLY_SENT
    if failed == total:
        return SMSStatus.FAILED
    return SMSStatus.PARTIALLY_SENT


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = [AnnouncementPermission]

    def get_permissions(self):
        if self.action in ['archived', 'restore']:
            return [IsBarangaySecretary()]
        return super().get_permissions()

    @action(detail=False, methods=['get'])
    def archived(self, request):
        announcements = Announcement.objects.filter(is_archived=True, barangay=request.user.barangay).order_by('-created_at')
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
        qs = Announcement.objects.filter(is_archived=False).order_by('-created_at')
        if user.role != UserRole.MDRRMO_OFFICER:
            qs = qs.filter(barangay=user.barangay)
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
        MDRRMO Officer, whose own `.barangay` is intentionally None (they're
        municipal-level, spanning both barangays — same as every other
        MDRRMO read-access in this app) — they must explicitly pick which
        barangay the announcement belongs to. The submitted value is already
        constrained to a real Barangay row by the serializer field's own
        queryset (Barangay.objects.all()) — the same unrestricted "both
        barangays" scope MDRRMO already has everywhere else; there's no
        narrower per-user barangay-assignment table in this schema to check
        against.
        """
        user = self.request.user
        if user.role == UserRole.MDRRMO_OFFICER:
            barangay = serializer.validated_data.get('barangay')
            if barangay is None:
                raise ValidationError({'barangay': 'Select the barangay this announcement belongs to.'})
            return barangay
        return user.barangay

    def perform_create(self, serializer):
        instance = serializer.save(
            barangay=self._resolve_announcement_barangay(serializer),
            posted_by=self.request.user,
        )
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


class SMSNotificationViewSet(viewsets.ModelViewSet):
    """
    Dual-authorization SMS broadcast workflow:
      1. Secretary: POST /api/sms-notifications/ — STAGES a broadcast
         (status=Pending, nothing sent yet).
      2. BDRRMC Chairperson: POST /api/sms-notifications/{id}/authorize/ —
         the ONLY action that actually triggers sending. Resolves the
         recipient list, sends each SMS (live or dry-run per
         settings.SMS_DRY_RUN), writes one SMS_Log row per recipient, and
         updates the notification's counts/status.

    No PATCH/PUT/DELETE on staged records — a staged broadcast is either
    authorized or left pending; it's not edited in place.
    """
    serializer_class = SMSNotificationSerializer
    permission_classes = [SMSNotificationPermission]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        qs = SMSNotification.objects.filter(is_archived=False).order_by('-created_at')
        if user.role == UserRole.MDRRMO_OFFICER:
            return qs
        return qs.filter(barangay=user.barangay)

    def perform_create(self, serializer):
        instance = serializer.save(
            barangay=self.request.user.barangay,
            status=SMSStatus.PENDING,
        )
        write_audit_log(
            user=self.request.user, action=AuditAction.CREATE,
            table_affected='sms_notifications', record_id=instance.sms_id, request=self.request,
        )

    def _resolve_recipients(self, sms_notification, household_ids=None):
        qs = Household.objects.filter(barangay=sms_notification.barangay, is_archived=False)
        recipient_type = sms_notification.recipient_type

        if recipient_type == 'All':
            return qs
        if recipient_type == 'Custom':
            return qs.filter(household_id__in=household_ids) if household_ids else qs.none()

        priority = RECIPIENT_TYPE_TO_PRIORITY.get(recipient_type)
        return qs.filter(evacuation_priority=priority)

    @action(detail=True, methods=['post'])
    def authorize(self, request, pk=None):
        sms_notification = self.get_object()

        if sms_notification.status != SMSStatus.PENDING or sms_notification.initiated_by_id:
            raise ValidationError('This broadcast has already been authorized.')

        serializer = AuthorizeSMSSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        household_ids = serializer.validated_data.get('household_ids')

        # Persist the one-time authorization marker before calling the external
        # gateway, so a partial failure cannot cause duplicate sends on retry.
        sms_notification.initiated_by = request.user
        sms_notification.save(update_fields=['initiated_by', 'updated_at'])

        recipients = list(self._resolve_recipients(sms_notification, household_ids))

        sent_count = 0
        failed_count = 0

        for household in recipients:
            result = send_sms(household.contact_number, sms_notification.message_body)
            mapped_status = SEMAPHORE_STATUS_MAP.get(result['status'], DeliveryStatus.PENDING)

            SMSLog.objects.create(
                sms=sms_notification,
                household=household,
                contact_number=household.contact_number,
                delivery_status=mapped_status,
                gateway_response=result.get('gateway_response', ''),
                sent_at=timezone.now(),
            )

            if mapped_status in [DeliveryStatus.DELIVERED, DeliveryStatus.SIMULATED]:
                sent_count += 1
            elif mapped_status == DeliveryStatus.FAILED:
                failed_count += 1

        total = len(recipients)
        final_status = _broadcast_status(total, sent_count, failed_count)

        sms_notification.total_recipients = total
        sms_notification.sent_count = sent_count
        sms_notification.failed_count = failed_count
        sms_notification.status = final_status
        sms_notification.sent_at = timezone.now()
        sms_notification.save()

        write_audit_log(
            user=request.user, action=AuditAction.UPDATE,
            table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
        )

        return Response(SMSNotificationSerializer(sms_notification).data, status=status.HTTP_200_OK)
