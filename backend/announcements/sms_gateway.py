"""
SMS gateway integration supporting PhilSMS (default) and Semaphore.

Active provider is controlled by ``settings.SMS_PROVIDER``:
  - 'philsms' (default): PhilSMS API v3 (https://dashboard.philsms.com/api/v3/sms/send)
  - 'semaphore': Semaphore API v4 (https://api.semaphore.co/api/v4/messages)

Switching between providers only requires changing ``SMS_PROVIDER`` in ``.env``
(while keeping both providers' credentials in ``.env``).

DRY RUN MODE (settings.SMS_DRY_RUN, default True): no HTTP call is made at
all. Nothing gets sent, nothing gets spent. Flipping SMS_DRY_RUN=False in
.env enables live sending using the active provider's credentials.
"""
import logging
import re

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

DEFAULT_PHILSMS_BASE_URL = 'https://dashboard.philsms.com'
SEMAPHORE_MESSAGES_ENDPOINT = 'https://api.semaphore.co/api/v4/messages'
_MAX_ERROR_BODY_CHARS = 500


def _get_philsms_endpoints():
    base_url = (getattr(settings, 'PHILSMS_BASE_URL', DEFAULT_PHILSMS_BASE_URL) or DEFAULT_PHILSMS_BASE_URL).strip().rstrip('/')
    return f'{base_url}/api/v3/sms/send', f'{base_url}/api/v3/sms'


def _get_sms_provider():
    return (getattr(settings, 'SMS_PROVIDER', 'philsms') or 'philsms').strip().lower()


def _normalize_philsms_number(phone_number):
    """Normalize Philippine mobile numbers to PhilSMS format (639XXXXXXXXX)."""
    digits = re.sub(r'\D', '', str(phone_number or ''))
    if digits.startswith('09') and len(digits) == 11:
        return '63' + digits[1:]
    if digits.startswith('9') and len(digits) == 10:
        return '63' + digits
    return digits or str(phone_number or '').strip()


def _format_gateway_error(exc):
    """Include the gateway's HTTP error body in gateway_response when available."""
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


def _send_philsms(recipient_number, message):
    api_token = (getattr(settings, 'PHILSMS_API_TOKEN', '') or '').strip()
    if not api_token:
        logger.error("SMS_DRY_RUN is False but PHILSMS_API_TOKEN is not set — cannot send live SMS.")
        return {
            'status': 'Failed',
            'recipient': recipient_number,
            'message': message,
            'message_id': '',
            'gateway_response': 'PHILSMS_API_TOKEN is not configured in .env.',
        }

    send_endpoint, _ = _get_philsms_endpoints()
    normalized_recipient = _normalize_philsms_number(recipient_number)
    sender_id = (getattr(settings, 'PHILSMS_SENDER_ID', '') or '').strip()
    payload = {
        'recipient': normalized_recipient,
        'type': 'plain',
        'message': message,
    }
    if sender_id:
        payload['sender_id'] = sender_id

    try:
        response = requests.post(
            send_endpoint,
            headers={
                'Authorization': f'Bearer {api_token}',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            return {
                'status': 'Failed',
                'recipient': recipient_number,
                'message': message,
                'message_id': '',
                'gateway_response': f'Unexpected PhilSMS response: {data}',
            }

        if str(data.get('status', '')).lower() == 'error':
            return {
                'status': 'Failed',
                'recipient': recipient_number,
                'message': message,
                'message_id': '',
                'gateway_response': str(data.get('message') or data),
            }

        result = data.get('data') if isinstance(data.get('data'), dict) else data
        raw_message_id = result.get('uid') or result.get('message_id')
        raw_status = result.get('status')
        if not raw_status or str(raw_status).lower() == 'success':
            raw_status = 'Pending'
        return {
            'status': raw_status,
            'recipient': result.get('recipient', normalized_recipient),
            'message': result.get('message', message),
            'message_id': str(raw_message_id) if raw_message_id is not None else '',
            'gateway_response': str(data),
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        feedback = _format_gateway_error(exc)
        logger.exception("PhilSMS send failed for %s: %s", recipient_number, feedback)
        return {
            'status': 'Failed',
            'recipient': recipient_number,
            'message': message,
            'message_id': '',
            'gateway_response': feedback,
        }


def _fetch_philsms_status(message_id):
    api_token = (getattr(settings, 'PHILSMS_API_TOKEN', '') or '').strip()
    if not api_token:
        return None

    _, status_endpoint = _get_philsms_endpoints()
    try:
        response = requests.get(
            f'{status_endpoint}/{message_id}',
            headers={
                'Authorization': f'Bearer {api_token}',
                'Accept': 'application/json',
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or str(data.get('status', '')).lower() == 'error':
            return None
        result = data.get('data') if isinstance(data.get('data'), dict) else data
        raw_status = result.get('status')
        if not raw_status:
            return None
        return {
            'status': raw_status,
            'message_id': str(result.get('uid') or result.get('message_id') or message_id),
            'gateway_response': str(data),
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        logger.warning("PhilSMS status check failed for message %s: %s", message_id, exc)
        return None


def _send_semaphore(recipient_number, message):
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
                # 'sendername' intentionally omitted — Semaphore falls back to
                # the account's default when no Sender Name is registered.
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


def _fetch_semaphore_status(message_id):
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


def send_sms(recipient_number, message):
    """
    Sends a single SMS via the active provider (settings.SMS_PROVIDER).
    Returns a dict:
      {'status': ..., 'recipient': ..., 'message': ..., 'message_id': ..., 'gateway_response': ...}

    'status' is the gateway's status value when live, or 'Simulated' in dry-run
    mode — the caller maps this to the app's DeliveryStatus choices.
    """
    provider = _get_sms_provider()
    dry_run = getattr(settings, 'SMS_DRY_RUN', True)

    if dry_run:
        timestamp = timezone.now().isoformat()
        philsms_send_endpoint, _ = _get_philsms_endpoints()
        endpoint = philsms_send_endpoint if provider == 'philsms' else SEMAPHORE_MESSAGES_ENDPOINT
        label = 'PhilSMS' if provider == 'philsms' else 'Semaphore'
        logger.info(
            "[SMS DRY RUN] Would send via %s to %s: %r (at %s)",
            label, recipient_number, message, timestamp,
        )
        return {
            'status': 'Simulated',
            'recipient': recipient_number,
            'message': message,
            'message_id': '',
            'gateway_response': (
                f'DRY RUN — no request sent to {label}. Would have POSTed to '
                f'{endpoint} at {timestamp}.'
            ),
        }

    if provider == 'philsms':
        return _send_philsms(recipient_number, message)
    if provider == 'semaphore':
        return _send_semaphore(recipient_number, message)

    logger.error("Unsupported SMS_PROVIDER configured: %r", provider)
    return {
        'status': 'Failed',
        'recipient': recipient_number,
        'message': message,
        'message_id': '',
        'gateway_response': f"Unsupported SMS_PROVIDER '{provider}'. Use 'philsms' or 'semaphore'.",
    }


def fetch_sms_status(message_id):
    """Fetch the latest status for a gateway message ID, or None if unavailable."""
    if not message_id or getattr(settings, 'SMS_DRY_RUN', True):
        return None

    provider = _get_sms_provider()
    if provider == 'philsms':
        return _fetch_philsms_status(message_id)
    if provider == 'semaphore':
        return _fetch_semaphore_status(message_id)
    return None
