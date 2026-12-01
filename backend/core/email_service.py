"""Safe, reusable SMTP email delivery for SAFE-ALERT."""
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)


def send_email(*, subject, message, recipients, html_message=None):
    """Send one email and return a delivery result suitable for callers/logs.

    The function deliberately does not raise on gateway failures. A failed
    notification must not undo the system action that caused it.
    """
    recipients = list(dict.fromkeys(email.strip() for email in recipients if email and email.strip()))
    if not recipients:
        return {'status': 'Skipped', 'recipient_count': 0, 'detail': 'No recipient email addresses were supplied.'}

    if getattr(settings, 'EMAIL_DRY_RUN', True):
        logger.info('[EMAIL DRY RUN] Would send %r to %s', subject, recipients)
        return {
            'status': 'Simulated',
            'recipient_count': len(recipients),
            'detail': 'EMAIL_DRY_RUN is enabled; no SMTP request was made.',
        }

    if not getattr(settings, 'EMAIL_HOST', ''):
        logger.error('EMAIL_DRY_RUN is False but EMAIL_HOST is not configured.')
        return {
            'status': 'Failed',
            'recipient_count': len(recipients),
            'detail': 'EMAIL_HOST is not configured.',
        }

    try:
        email = EmailMultiAlternatives(
            subject=subject,
            body=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=recipients,
        )
        if html_message:
            email.attach_alternative(html_message, 'text/html')
        sent_count = email.send(fail_silently=False)
        return {
            'status': 'Sent' if sent_count else 'Failed',
            'recipient_count': len(recipients),
            'detail': f'SMTP accepted {sent_count} message(s).',
        }
    except Exception as exc:  # SMTP backends raise several exception types.
        logger.exception('SMTP email delivery failed for %s', recipients)
        return {'status': 'Failed', 'recipient_count': len(recipients), 'detail': str(exc)}
