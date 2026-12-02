"""HTML email templates for SAFE-ALERT security emails.

Both emails follow the same transactional-security layout, modelled on the
Steam Guard message: a dark card, the SAFE-ALERT mark at the top, a large
accent-coloured greeting, the secret itself inside a highlighted panel, an
"if this wasn't you" section, and a signed-off footer with the barangay name.

Everything is table-based with inline styles because email clients strip
``<style>`` blocks and do not implement much CSS. The logo travels with the
message as an inline (CID) image, so it renders without a public URL.

Each builder returns ``subject``, ``text``, ``html`` and the ``inline_images``
list that :func:`core.email_service.send_email` attaches.
"""

from pathlib import Path

from django.conf import settings
from django.utils.html import escape

LOGO_CID = 'safe-alert-logo'
LOGO_WIDTH = 56
LOGO_HEIGHT = 63

INK = '#c7d5e0'
INK_STRONG = '#e8eef6'
INK_MUTED = '#8296ad'
ACCENT = '#60a5fa'
BACKGROUND = '#0b1220'
CARD = '#132033'
PANEL = '#0a1524'

FONT_STACK = (
    "-apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
)
MONO_STACK = "'Courier New', Courier, monospace"


def logo_image():
    """The inline logo attachment every SAFE-ALERT email carries."""
    return {
        'cid': LOGO_CID,
        'filename': 'safe-alert-logo.png',
        'subtype': 'png',
        'path': Path(settings.BASE_DIR) / 'core' / 'email_assets' / 'safe-alert-logo.png',
    }


def _greeting_name(user):
    name = (getattr(user, 'first_name', '') or '').strip()
    return name or (getattr(user, 'username', '') or '').strip() or 'there'


def _barangay_label(user):
    barangay = getattr(user, 'barangay', None)
    name = getattr(barangay, 'name', '') if barangay else ''
    return f'Barangay {name}' if name else 'SAFE-ALERT'


def _panel(*, caption, value, meta='', value_is_code=True):
    """The highlighted box that carries the secret."""
    letter_spacing = '0.22em' if value_is_code else '0.02em'
    font_size = '40px' if value_is_code else '22px'
    meta_html = (
        f'<p style="margin:12px 0 0;font-size:12px;color:{INK_MUTED};">{escape(meta)}</p>'
        if meta else ''
    )
    return f"""
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:{PANEL};border-radius:14px;border:1px solid #1e2f47;">
        <tr>
          <td align="center" style="padding:24px 18px;">
            <p style="margin:0;font-size:11px;letter-spacing:0.1em;text-transform:uppercase;color:{INK_MUTED};">{escape(caption)}</p>
            <p style="margin:10px 0 0;font-family:{MONO_STACK};font-size:{font_size};line-height:1.25;font-weight:700;letter-spacing:{letter_spacing};color:{ACCENT};word-break:break-all;">{escape(value)}</p>
            {meta_html}
          </td>
        </tr>
      </table>
    """


def _sections(*sections):
    blocks = []
    for heading, paragraphs in sections:
        body = ''.join(
            f'<p style="margin:10px 0 0;font-size:15px;line-height:1.65;color:{INK};">{paragraph}</p>'
            for paragraph in paragraphs
        )
        blocks.append(
            f'<h2 style="margin:26px 0 0;font-size:20px;line-height:1.3;font-weight:800;color:{INK_STRONG};">'
            f'{escape(heading)}</h2>{body}'
        )
    return ''.join(blocks)


def _render(*, doc_title, preheader, user, intro, panel_html, sections_html, footer_note):
    """Assemble the shared dark security-email layout."""
    greeting = escape(_greeting_name(user))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(doc_title)}</title>
</head>
<body style="margin:0;padding:0;background-color:{BACKGROUND};">
  <div style="display:none;font-size:1px;color:{BACKGROUND};line-height:1px;max-height:0;max-width:0;opacity:0;overflow:hidden;">{escape(preheader)}</div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:{BACKGROUND};padding:32px 14px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background-color:{CARD};border-radius:16px;border:1px solid #1e2f47;font-family:{FONT_STACK};">
          <tr>
            <td style="padding:30px 30px 0;">
              <table role="presentation" cellpadding="0" cellspacing="0">
                <tr>
                  <td style="background-color:#ffffff;border-radius:14px;padding:7px;">
                    <img src="cid:{LOGO_CID}" width="{LOGO_WIDTH}" height="{LOGO_HEIGHT}" alt="SAFE-ALERT" style="display:block;border:0;outline:none;text-decoration:none;" />
                  </td>
                </tr>
              </table>
              <p style="margin:22px 0 0;font-size:24px;line-height:1.25;font-weight:800;color:{ACCENT};">Hello, {greeting},</p>
              <p style="margin:10px 0 0;font-size:15px;line-height:1.65;color:{INK};">{intro}</p>
            </td>
          </tr>
          <tr>
            <td style="padding:22px 30px 0;">{panel_html}</td>
          </tr>
          <tr>
            <td style="padding:0 30px 0;">{sections_html}</td>
          </tr>
          <tr>
            <td style="padding:28px 30px 32px;">
              <table role="presentation" cellpadding="0" cellspacing="0">
                <tr>
                  <td style="border-left:3px solid #3b82f6;padding-left:14px;">
                    <p style="margin:0;font-size:14px;line-height:1.5;color:{INK};">Cheers,</p>
                    <p style="margin:2px 0 0;font-size:14px;line-height:1.5;font-weight:700;color:{INK_STRONG};">The SAFE-ALERT Team</p>
                  </td>
                </tr>
              </table>
              <p style="margin:26px 0 0;font-size:11px;line-height:1.7;color:#64748b;">
                {footer_note}
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def password_reset_email(*, user, otp, expires_minutes):
    """The one-time password email for the forgot-password flow."""
    barangay = _barangay_label(user)
    subject = f'{otp} is your SAFE-ALERT password reset code'
    intro = (
        'We received a request to reset the password of your SAFE-ALERT account. '
        'Enter the code below to choose a new password.'
    )
    panel = _panel(
        caption='Your password reset code',
        value=otp,
        meta=f'Expires in {expires_minutes} minutes',
    )
    sections = _sections(
        ("If this wasn't you", [
            'This email was sent because someone asked to reset the password of your '
            'SAFE-ALERT account using this address.',
            'If you did not request it, you can ignore this email — your password stays '
            'unchanged. Contact your Barangay Secretary if you keep receiving these messages.',
            'Do not share this code with anyone. SAFE-ALERT staff will never ask you for it.',
        ]),
    )
    text = (
        f'Hello, {_greeting_name(user)},\n\n'
        f'{intro}\n\n'
        f'Your password reset code: {otp}\n'
        f'This code expires in {expires_minutes} minutes.\n\n'
        'If this wasn\'t you\n'
        'This email was sent because someone asked to reset the password of your SAFE-ALERT account.\n'
        'If you did not request it, you can ignore this email — your password stays unchanged.\n'
        'Do not share this code with anyone.\n\n'
        'Cheers,\nThe SAFE-ALERT Team\n'
        f'{barangay} · Household records are protected under RA 10173 (Data Privacy Act of 2012).\n'
    )
    return {
        'subject': subject,
        'text': text,
        'html': _render(
            doc_title='SAFE-ALERT password reset code',
            preheader=f'Your SAFE-ALERT reset code is {otp}. It expires in {expires_minutes} minutes.',
            user=user,
            intro=escape(intro),
            panel_html=panel,
            sections_html=sections,
            footer_note=(
                f'{escape(barangay)} &middot; Household records are protected under '
                'RA 10173 (Data Privacy Act of 2012).'
            ),
        ),
        'inline_images': [logo_image()],
    }


def account_credentials_email(*, user, password):
    """The welcome email that carries a newly generated account's credentials."""
    barangay = _barangay_label(user)
    username = (getattr(user, 'username', '') or '').strip()
    subject = 'Your SAFE-ALERT account is ready'
    intro = (
        'A SAFE-ALERT account has been created for you by your Barangay Secretary. '
        'Sign in with the username and temporary password below.'
    )
    panel = f"""
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:{PANEL};border-radius:14px;border:1px solid #1e2f47;">
        <tr>
          <td align="center" style="padding:22px 18px 4px;">
            <p style="margin:0;font-size:11px;letter-spacing:0.1em;text-transform:uppercase;color:{INK_MUTED};">Username</p>
            <p style="margin:8px 0 0;font-family:{MONO_STACK};font-size:20px;line-height:1.3;font-weight:700;color:{INK_STRONG};word-break:break-all;">{escape(username)}</p>
          </td>
        </tr>
        <tr>
          <td align="center" style="padding:18px 18px 24px;">
            <p style="margin:0;font-size:11px;letter-spacing:0.1em;text-transform:uppercase;color:{INK_MUTED};">Temporary password</p>
            <p style="margin:8px 0 0;font-family:{MONO_STACK};font-size:24px;line-height:1.3;font-weight:700;letter-spacing:0.06em;color:{ACCENT};word-break:break-all;">{escape(password)}</p>
            <p style="margin:12px 0 0;font-size:12px;color:{INK_MUTED};">You will choose your own password the first time you sign in</p>
          </td>
        </tr>
      </table>
    """
    sections = _sections(
        ('Your first sign-in', [
            'Open the SAFE-ALERT sign-in page and use the username and temporary password above. '
            'You will be asked to replace the temporary password before you can continue.',
        ]),
        ("If this wasn't you", [
            'This email was sent because a SAFE-ALERT account was created for this address by your '
            'Barangay Secretary. If you were not expecting it, contact your barangay office — and do '
            'not share these credentials with anyone.',
        ]),
    )
    text = (
        f'Hello, {_greeting_name(user)},\n\n'
        f'{intro}\n\n'
        f'Username: {username}\n'
        f'Temporary password: {password}\n\n'
        'You will be asked to choose your own password the first time you sign in.\n\n'
        "If this wasn't you\n"
        'This email was sent because a SAFE-ALERT account was created for this address by your '
        'Barangay Secretary. If you were not expecting it, contact your barangay office.\n\n'
        'Cheers,\nThe SAFE-ALERT Team\n'
        f'{barangay} · Household records are protected under RA 10173 (Data Privacy Act of 2012).\n'
    )
    return {
        'subject': subject,
        'text': text,
        'html': _render(
            doc_title='Your SAFE-ALERT account',
            preheader=f'Your SAFE-ALERT username is {username}. Sign in and choose your own password.',
            user=user,
            intro=escape(intro),
            panel_html=panel,
            sections_html=sections,
            footer_note=(
                f'{escape(barangay)} &middot; Household records are protected under '
                'RA 10173 (Data Privacy Act of 2012).'
            ),
        ),
        'inline_images': [logo_image()],
    }
