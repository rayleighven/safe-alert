from django.conf import settings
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

from .dispatch import SEMAPHORE_STATUS_MAP, broadcast_status
from .models import Announcement, SMSLog, SMSNotification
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
        return super().get_permissions()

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
        sms_notification.status = broadcast_status(total, sent_count, failed_count)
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
                )
                for household in recipients
            ], batch_size=500)
            sms_notification.total_recipients = len(recipients)
            sms_notification.status = SMSStatus.PENDING
            sms_notification.save(update_fields=['total_recipients', 'status', 'updated_at'])
            write_audit_log(
                user=request.user, action=AuditAction.CREATE,
                table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
            )
            return Response(
                SMSNotificationListSerializer(sms_notification).data,
                status=status.HTTP_202_ACCEPTED,
            )

        self._dispatch(sms_notification, recipients)

        write_audit_log(
            user=request.user, action=AuditAction.CREATE,
            table_affected='sms_notifications', record_id=sms_notification.sms_id, request=request,
        )

        return Response(
            SMSNotificationListSerializer(sms_notification).data,
            status=status.HTTP_201_CREATED,
        )
