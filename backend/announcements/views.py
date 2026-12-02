from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.choices import AuditAction, DeliveryStatus, RecipientType, SMSStatus, UserRole
from core.utils import write_audit_log
from accounts.permissions import IsBarangaySecretary
from households.models import Household

from .models import Announcement, SMSLog, SMSNotification
from .permissions import AnnouncementPermission, SMSNotificationPermission
from .serializers import AnnouncementSerializer, SMSNotificationSerializer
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
        qs = SMSNotification.objects.filter(is_archived=False).order_by('-created_at')
        if user.role == UserRole.MDRRMO_OFFICER:
            return qs
        return qs.filter(barangay=user.barangay)

    def _resolve_recipients(self, recipient_type, household_ids, barangay):
        """Households in this barangay that can actually be texted."""
        qs = Household.objects.filter(
            barangay=barangay, is_archived=False,
        ).exclude(contact_number__isnull=True)

        if recipient_type == RecipientType.CUSTOM:
            requested = [str(household_id) for household_id in (household_ids or [])]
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
        # from this screen.
        return [household for household in candidates if (household.contact_number or '').strip()]

    def _dispatch(self, sms_notification, recipients):
        """Send to every recipient, log each attempt, and store the outcome."""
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
        sms_notification.total_recipients = total
        sms_notification.sent_count = sent_count
        sms_notification.failed_count = failed_count
        sms_notification.status = _broadcast_status(total, sent_count, failed_count)
        sms_notification.sent_at = timezone.now()
        sms_notification.save()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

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

        sms_notification = SMSNotification.objects.create(
            barangay=request.user.barangay,
            subject=data['subject'],
            message_body=data['message_body'],
            recipient_type=data['recipient_type'],
            initiated_by=request.user,
        )
        self._dispatch(sms_notification, recipients)

        write_audit_log(
            user=request.user, action=AuditAction.CREATE,
            table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
        )

        return Response(
            SMSNotificationSerializer(sms_notification).data,
            status=status.HTTP_201_CREATED,
        )
