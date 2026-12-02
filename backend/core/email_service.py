"""Safe, reusable SMTP email delivery for SAFE-ALERT."""
import logging
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)


def _inline_part(image):
    """Build a CID image part so the HTML can reference ``cid:<id>``."""
    content = image.get('content')
    if content is None and image.get('path'):
        try:
            content = Path(image['path']).read_bytes()
        except OSError:
            logger.warning('Inline email image is missing: %s', image.get('path'))
            return None
    if not content:
        return None
    part = MIMEImage(content, _subtype=image.get('subtype', 'png'))
    part.add_header('Content-ID', f"<{image['cid']}>")
    part.add_header('Content-Disposition', 'inline', filename=image.get('filename', f"{image['cid']}.png"))
    return part


def send_email(*, subject, message, recipients, html_message=None, inline_images=None):
    """Send one email and return a delivery result suitable for callers/logs.

    ``inline_images`` is a list of ``{'cid', 'path'|'content', 'subtype'}``
    dicts for logos referenced from the HTML as ``cid:<cid>``; attaching them to
    the message means the email renders its branding without a public URL.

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
            for image in inline_images or []:
                part = _inline_part(image)
                if part is not None:
                    email.attach(part)
        sent_count = email.send(fail_silently=False)
        return {
            'status': 'Sent' if sent_count else 'Failed',
            'recipient_count': len(recipients),
            'detail': f'SMTP accepted {sent_count} message(s).',
        }
    except Exception as exc:  # SMTP backends raise several exception types.
        logger.exception('SMTP email delivery failed for %s', recipients)
        return {'status': 'Failed', 'recipient_count': len(recipients), 'detail': str(exc)}
