"""SMS delivery helpers shared by the request path and the queue worker."""

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.choices import DeliveryStatus, SMSStatus

from .models import SMSLog
from .sms_gateway import fetch_sms_status, send_sms

# Maps gateway status vocabulary (PhilSMS + Semaphore + our synthetic
# 'Simulated') onto the app's DeliveryStatus choices.
SEMAPHORE_STATUS_MAP = {
    'Sent': DeliveryStatus.DELIVERED,
    'Delivered': DeliveryStatus.DELIVERED,
    'Queued': DeliveryStatus.PENDING,
    'Pending': DeliveryStatus.PENDING,
    'Failed': DeliveryStatus.FAILED,
    'Refunded': DeliveryStatus.FAILED,
    'Undelivered': DeliveryStatus.FAILED,
    'Error': DeliveryStatus.FAILED,
    'Rejected': DeliveryStatus.FAILED,
    'Expired': DeliveryStatus.FAILED,
    'Simulated': DeliveryStatus.SIMULATED,
}

_NORMALIZED_SEMAPHORE_STATUS_MAP = {
    key.casefold(): value for key, value in SEMAPHORE_STATUS_MAP.items()
}

SENT_STATUSES = (DeliveryStatus.DELIVERED, DeliveryStatus.SIMULATED)
DEFAULT_MAX_SMS_ATTEMPTS = 3


def max_sms_attempts():
    return max(int(getattr(settings, 'SMS_MAX_RETRY_ATTEMPTS', DEFAULT_MAX_SMS_ATTEMPTS)), 1)


def map_semaphore_status(raw_status):
    if not raw_status:
        return DeliveryStatus.PENDING
    return _NORMALIZED_SEMAPHORE_STATUS_MAP.get(
        str(raw_status).strip().casefold(),
        DeliveryStatus.PENDING,
    )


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
    if total and (pending == 0 or logs.filter(sent_at__isnull=False).exists()):
        sms.sent_at = sms.sent_at or timezone.now()
    sms.save(update_fields=[
        'total_recipients', 'sent_count', 'failed_count', 'status', 'sent_at',
    ])
    return sms


def deliver_sms_log(log, message_body, sender=None):
    """Attempt delivery for one SMSLog and persist outcome, message ID, and attempts."""
    send_fn = sender or send_sms
    try:
        result = send_fn(log.contact_number, message_body) or {}
        mapped_status = map_semaphore_status(result.get('status'))
        gateway_response = result.get('gateway_response', '')
        message_id = str(result.get('message_id') or '')[:64]
    except Exception as error:  # network/programming failures must not abort remaining recipients
        mapped_status = DeliveryStatus.FAILED
        gateway_response = str(error)
        message_id = ''

    log.delivery_status = mapped_status
    log.gateway_response = gateway_response
    log.gateway_message_id = message_id
    log.sent_at = timezone.now()
    log.attempt_count = (log.attempt_count or 0) + 1
    log.save(update_fields=[
        'delivery_status', 'gateway_response', 'gateway_message_id', 'sent_at', 'attempt_count',
    ])
    return log


def dispatch_pending_logs(limit=500):
    """Send queued SMSLog rows (used by `manage.py dispatch_sms_queue`)."""
    with transaction.atomic():
        logs = list(
            SMSLog.objects.select_for_update(skip_locked=True, of=('self',))
            .filter(
                delivery_status=DeliveryStatus.PENDING,
                sent_at__isnull=True,  # only rows the async queue never attempted
                attempt_count__lt=max_sms_attempts(),
                sms__is_archived=False,
            )
            .select_related('sms')
            .order_by('sms__created_at', 'log_id')[:limit]
        )
        if logs:
            SMSLog.objects.filter(log_id__in=[log.log_id for log in logs]).update(
                sent_at=timezone.now(),
                gateway_response='Claimed by worker',
            )

    touched_sms = {}
    for log in logs:
        deliver_sms_log(log, log.sms.message_body, sender=send_sms)
        touched_sms[log.sms_id] = log.sms

    for sms in touched_sms.values():
        recalculate_broadcast(sms)

    return len(logs)


def reconcile_pending_logs(limit=500, sms=None, status_fetcher=None):
    """Poll Semaphore for live messages left Queued/Pending and update broadcast counts."""
    fetcher = status_fetcher or fetch_sms_status
    qs = (
        SMSLog.objects.filter(
            delivery_status=DeliveryStatus.PENDING,
            sent_at__isnull=False,
            sms__is_archived=False,
        )
        .exclude(gateway_message_id='')
        .select_related('sms')
        .order_by('sent_at', 'log_id')
    )
    if sms is not None:
        qs = qs.filter(sms=sms)

    logs = list(qs[:limit])
    touched_sms = {}
    updated = 0

    for log in logs:
        result = fetcher(log.gateway_message_id)
        if not result:
            continue
        mapped_status = map_semaphore_status(result.get('status'))
        gateway_response = result.get('gateway_response', log.gateway_response or '')
        if mapped_status != log.delivery_status or gateway_response != (log.gateway_response or ''):
            log.delivery_status = mapped_status
            log.gateway_response = gateway_response
            log.save(update_fields=['delivery_status', 'gateway_response'])
            touched_sms[log.sms_id] = log.sms
            updated += 1

    for touched in touched_sms.values():
        recalculate_broadcast(touched)

    return updated


def retry_failed_logs(sms, sender=None):
    """Retry Failed logs for one broadcast up to the configured attempt cap."""
    send_fn = sender or send_sms
    cap = max_sms_attempts()
    with transaction.atomic():
        eligible = list(
            SMSLog.objects.select_for_update(skip_locked=True)
            .filter(
                sms=sms,
                delivery_status=DeliveryStatus.FAILED,
                attempt_count__lt=cap,
            )
            .order_by('log_id')
        )
        if not eligible:
            return 0

        if getattr(settings, 'SMS_ASYNC', False):
            for log in eligible:
                log.delivery_status = DeliveryStatus.PENDING
                log.sent_at = None
                log.gateway_message_id = ''
                log.gateway_response = 'Queued for retry'
                log.save(update_fields=[
                    'delivery_status', 'sent_at', 'gateway_message_id', 'gateway_response',
                ])
            recalculate_broadcast(sms)
            return len(eligible)

        # Claim rows before releasing the DB lock so concurrent requests cannot double-send.
        for log in eligible:
            log.delivery_status = DeliveryStatus.PENDING
            log.gateway_response = 'Retrying'
            log.save(update_fields=['delivery_status', 'gateway_response'])

    try:
        for log in eligible:
            deliver_sms_log(log, sms.message_body, sender=send_fn)
    finally:
        recalculate_broadcast(sms)

    return len(eligible)
