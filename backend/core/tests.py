import shutil
import tempfile
from pathlib import Path

from django.core import mail
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.views.static import serve

from accounts.models import User

from . import email_templates
from .email_service import send_email
from .security import SecurityHeadersMiddleware


class EmailServiceTests(SimpleTestCase):
    @override_settings(EMAIL_DRY_RUN=True)
    def test_dry_run_never_places_a_message_on_the_backend(self):
        result = send_email(
            subject='Test advisory',
            message='Take shelter.',
            recipients=['resident@example.com'],
        )

        self.assertEqual(result['status'], 'Simulated')
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(
        EMAIL_DRY_RUN=False,
        EMAIL_HOST='mail.example.test',
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        DEFAULT_FROM_EMAIL='SAFE-ALERT <no-reply@example.test>',
    )
    def test_sends_email_through_the_configured_django_backend(self):
        result = send_email(
            subject='Test advisory',
            message='Take shelter.',
            recipients=['resident@example.com', 'resident@example.com'],
            html_message='<p>Take shelter.</p>',
        )

        self.assertEqual(result['status'], 'Sent')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['resident@example.com'])
        self.assertEqual(mail.outbox[0].alternatives[0][1], 'text/html')


class MediaResponseHeaderTests(SimpleTestCase):
    """Uploaded photos are embedded by the SPA from a different origin.

    The SPA is served by Vite on its own port in development (and from a CDN or
    object store in production) while media comes from the API origin, so a
    ``same-origin`` resource policy makes browsers discard every uploaded image
    and the interface silently renders its placeholder instead.
    """

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)

        photos = Path(self.media_root) / 'evacuation_center_photos'
        photos.mkdir(parents=True)
        (photos / 'center.png').write_bytes(b'\x89PNG\r\n\x1a\n' + b'photo')

    def test_uploaded_photo_can_be_embedded_cross_origin(self):
        # The media URLconf captures MEDIA_ROOT when it is imported, so the
        # middleware is exercised around the same serving view directly.
        middleware = SecurityHeadersMiddleware(
            lambda request: serve(request, 'evacuation_center_photos/center.png', document_root=self.media_root)
        )
        response = middleware(RequestFactory().get('/media/evacuation_center_photos/center.png'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(response['Cross-Origin-Resource-Policy'], 'cross-origin')

    def test_photos_outside_the_media_prefix_are_not_relaxed(self):
        middleware = SecurityHeadersMiddleware(
            lambda request: serve(request, 'evacuation_center_photos/center.png', document_root=self.media_root)
        )
        response = middleware(RequestFactory().get('/somewhere-else/center.png'))

        self.assertEqual(response['Cross-Origin-Resource-Policy'], 'same-origin')

    def test_other_responses_keep_the_same_origin_policy(self):
        response = self.client.get('/no-such-page/')

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response['Cross-Origin-Resource-Policy'], 'same-origin')


class EmailTemplateTests(SimpleTestCase):
    """The security emails share one branded layout and escape user input."""

    def _user(self, **overrides):
        values = {
            'username': 'juan.dela.cruz',
            'first_name': 'Juan',
            'last_name': 'Dela Cruz',
        }
        values.update(overrides)
        return User(**values)

    def test_password_reset_email_has_the_code_the_logo_and_a_text_fallback(self):
        content = email_templates.password_reset_email(
            user=self._user(), otp='135790', expires_minutes=10,
        )

        self.assertIn('135790', content['html'])
        self.assertIn('cid:safe-alert-logo', content['html'])
        self.assertIn('135790', content['text'])
        self.assertIn('10 minutes', content['text'])
        self.assertIn("If this wasn", content['html'])
        self.assertIn('135790', content['subject'])
        self.assertEqual(content['inline_images'][0]['cid'], 'safe-alert-logo')
        self.assertTrue(Path(content['inline_images'][0]['path']).exists())
        self.assertEqual(Path(content['inline_images'][0]['path']).suffix, '.png')

    def test_credentials_email_carries_the_username_and_temp_password(self):
        content = email_templates.account_credentials_email(
            user=self._user(), password='Temp-Password-123!',
        )

        self.assertIn('juan.dela.cruz', content['html'])
        self.assertIn('Temp-Password-123!', content['html'])
        self.assertIn('juan.dela.cruz', content['text'])
        self.assertIn('Temp-Password-123!', content['text'])
        self.assertIn('cid:safe-alert-logo', content['html'])

    def test_user_supplied_text_is_html_escaped(self):
        content = email_templates.account_credentials_email(
            user=self._user(first_name='<script>alert(1)</script>'), password='Temp-Password-123!',
        )

        self.assertNotIn('<script>', content['html'])
        self.assertIn('&lt;script&gt;', content['html'])

    @override_settings(
        EMAIL_DRY_RUN=False,
        EMAIL_HOST='mail.example.test',
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        DEFAULT_FROM_EMAIL='SAFE-ALERT <no-reply@example.test>',
    )
    def test_inline_images_travel_with_the_message(self):
        content = email_templates.password_reset_email(
            user=self._user(), otp='135790', expires_minutes=10,
        )

        result = send_email(
            subject=content['subject'],
            message=content['text'],
            html_message=content['html'],
            inline_images=content['inline_images'],
            recipients=['juan@example.com'],
        )

        self.assertEqual(result['status'], 'Sent')
        message = mail.outbox[0]
        self.assertEqual(message.alternatives[0][1], 'text/html')
        self.assertTrue(any(part.get('Content-ID') == '<safe-alert-logo>' for part in message.attachments))

