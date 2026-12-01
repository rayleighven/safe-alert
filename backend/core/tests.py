from django.core import mail
from django.test import SimpleTestCase, override_settings

from .email_service import send_email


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
