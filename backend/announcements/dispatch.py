"""SMS delivery helpers shared by the request path and the queue worker."""

from django.utils import timezone

from core.choices import DeliveryStatus, SMSStatus

from .models import SMSLog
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

SENT_STATUSES = (DeliveryStatus.DELIVERED, DeliveryStatus.SIMULATED)


def broadcast_status(total, sent, failed):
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


def recalculate_broadcast(sms):
    """Recompute a broadcast's counters/status from its SMSLog rows."""
    logs = sms.logs.all()
    total = logs.count()
    sent = logs.filter(delivery_status__in=SENT_STATUSES).count()
    failed = logs.filter(delivery_status=DeliveryStatus.FAILED).count()
    sms.total_recipients = total
    sms.sent_count = sent
    sms.failed_count = failed
    sms.status = broadcast_status(total, sent, failed)
    pending = total - sent - failed
    if total and pending == 0:
        sms.sent_at = timezone.now()
    sms.save(update_fields=[
        'total_recipients', 'sent_count', 'failed_count', 'status', 'sent_at',
    ])
    return sms


def dispatch_pending_logs(limit=500):
    """Send queued SMSLog rows (used by `manage.py dispatch_sms_queue`)."""
    logs = list(
        SMSLog.objects.filter(
            delivery_status=DeliveryStatus.PENDING,
            sent_at__isnull=True,  # only rows the async queue never attempted
            sms__is_archived=False,
        )
        .select_related('sms')
        .order_by('sms__created_at', 'log_id')[:limit]
    )

    touched_sms = {}
    for log in logs:
        try:
            result = send_sms(log.contact_number, log.sms.message_body)
            mapped_status = SEMAPHORE_STATUS_MAP.get(result['status'], DeliveryStatus.PENDING)
            gateway_response = result.get('gateway_response', '')
        except Exception as error:  # network/programming failures must not stop the queue
            mapped_status = DeliveryStatus.FAILED
            gateway_response = str(error)

        log.delivery_status = mapped_status
        log.gateway_response = gateway_response
        log.sent_at = timezone.now()
        log.save(update_fields=['delivery_status', 'gateway_response', 'sent_at'])
        touched_sms[log.sms_id] = log.sms

    for sms in touched_sms.values():
        recalculate_broadcast(sms)

    return len(logs)
