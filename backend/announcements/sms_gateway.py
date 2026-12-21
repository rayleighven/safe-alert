"""
Semaphore (semaphore.co) SMS gateway integration.

Real API reference (https://semaphore.co/docs):
  POST https://api.semaphore.co/api/v4/messages
  Body (form-encoded, not JSON): apikey, number, message, sendername (optional)
  Response: JSON array, one object per recipient, e.g.:
    [{
      "message_id": 12345, "user_id": ..., "user": "...", "account_id": ...,
      "account": "...", "recipient": "639998887777", "message": "...",
      "sender_name": "...", "network": "Globe",
      "status": "Queued" | "Pending" | "Sent" | "Failed" | "Refunded",
      "type": "single", "source": "api",
      "created_at": "...", "updated_at": "..."
    }]

DRY RUN MODE (settings.SMS_DRY_RUN, default True): no HTTP call is made at
all. Nothing gets sent, nothing gets spent. This lets Dawn test the full
broadcast -> send workflow end-to-end with zero cost and
zero credentials. Once she has a real SEMAPHORE_API_KEY, flipping
SMS_DRY_RUN=False in .env is the ONLY change needed to go live — no code
change, no redeploy of logic.
"""
import logging

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

SEMAPHORE_MESSAGES_ENDPOINT = 'https://api.semaphore.co/api/v4/messages'
_MAX_ERROR_BODY_CHARS = 500


def _format_gateway_error(exc):
    """Include Semaphore's HTTP error body in gateway_response when available."""
    summary = str(exc)
    response = getattr(exc, 'response', None)
    if response is None:
        return summary
    raw_text = getattr(response, 'text', None)
    if not raw_text:
        raw_content = getattr(response, 'content', None)
        if isinstance(raw_content, bytes):
            raw_text = raw_content.decode('utf-8', errors='replace')
    body = (raw_text or '').strip()
    if not body:
        return summary
    if len(body) > _MAX_ERROR_BODY_CHARS:
        body = body[:_MAX_ERROR_BODY_CHARS].rstrip() + '…'
    return f'{summary} — {body}'


def send_sms(recipient_number, message):
    """
    Sends a single SMS. Returns a dict:
      {'status': ..., 'recipient': ..., 'message': ..., 'message_id': ..., 'gateway_response': ...}

    'status' is one of Semaphore's own values (Queued/Pending/Sent/Failed/
    Refunded) when live, or the literal string 'Simulated' in dry-run mode —
    the caller maps this to the app's DeliveryStatus choices.
    """
    dry_run = getattr(settings, 'SMS_DRY_RUN', True)

    if dry_run:
        timestamp = timezone.now().isoformat()
        logger.info(
            "[SMS DRY RUN] Would send to %s: %r (at %s)",
            recipient_number, message, timestamp,
        )
        return {
            'status': 'Simulated',
            'recipient': recipient_number,
            'message': message,
            'message_id': '',
            'gateway_response': (
                f'DRY RUN — no request sent to Semaphore. Would have POSTed to '
                f'{SEMAPHORE_MESSAGES_ENDPOINT} at {timestamp}.'
            ),
        }

    api_key = getattr(settings, 'SEMAPHORE_API_KEY', '')
    if not api_key:
        logger.error("SMS_DRY_RUN is False but SEMAPHORE_API_KEY is not set — cannot send live SMS.")
        return {
            'status': 'Failed',
            'recipient': recipient_number,
            'message': message,
            'message_id': '',
            'gateway_response': 'SEMAPHORE_API_KEY is not configured in .env.',
        }

    try:
        response = requests.post(
            SEMAPHORE_MESSAGES_ENDPOINT,
            data={
                'apikey': api_key,
                'number': recipient_number,
                'message': message,
                # 'sendername' intentionally omitted — no Sender Name registered
                # yet per Dawn; Semaphore falls back to the account's default.
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        # Semaphore always returns a JSON array, even for a single recipient.
        if isinstance(data, list) and data and isinstance(data[0], dict):
            result = data[0]
        elif isinstance(data, dict):
            result = data
        else:
            result = {}
        raw_message_id = result.get('message_id')
        return {
            'status': result.get('status', 'Pending'),
            'recipient': result.get('recipient', recipient_number),
            'message': result.get('message', message),
            'message_id': str(raw_message_id) if raw_message_id is not None else '',
            'gateway_response': str(result),
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        feedback = _format_gateway_error(exc)
        logger.exception("Semaphore SMS send failed for %s: %s", recipient_number, feedback)
        return {
            'status': 'Failed',
            'recipient': recipient_number,
            'message': message,
            'message_id': '',
            'gateway_response': feedback,
        }


def fetch_sms_status(message_id):
    """Fetch the latest status for a Semaphore message ID, or None if unavailable."""
    if not message_id or getattr(settings, 'SMS_DRY_RUN', True):
        return None

    api_key = getattr(settings, 'SEMAPHORE_API_KEY', '')
    if not api_key:
        return None

    try:
        response = requests.get(
            f'{SEMAPHORE_MESSAGES_ENDPOINT}/{message_id}',
            params={'apikey': api_key},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        if isinstance(data, list) and data and isinstance(data[0], dict):
            result = data[0]
        elif isinstance(data, dict):
            result = data
        else:
            return None
        raw_status = result.get('status')
        if not raw_status:
            return None
        return {
            'status': raw_status,
            'message_id': str(result.get('message_id') or message_id),
            'gateway_response': str(result),
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        logger.warning("Semaphore status check failed for message %s: %s", message_id, exc)
        return None