import shutil
import tempfile
from datetime import timedelta
from io import BytesIO
from pathlib import Path

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.views.static import serve
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from announcements.models import Announcement, SMSLog, SMSNotification
from core.choices import DeliveryStatus, RecipientType, SMSStatus, UserRole, UserStatus
from core.models import Barangay
from evacuation_centers.models import EvacuationCenter
from households.models import Household
from maps.models import HazardMap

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


class DashboardSummaryTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.other = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='summary_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.resident = User.objects.create_user(
            username='summary_resident', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.high = Household.objects.create(
            barangay=self.barangay, household_number='HH-POB-00001',
            head_of_family='High Risk', purok='Purok 1', total_members=4,
            encoded_by=self.secretary, evacuation_priority='High', priority_score=91,
        )
        Household.objects.create(
            barangay=self.barangay, household_number='HH-POB-00002',
            head_of_family='Medium Risk', purok='Purok 1', total_members=3,
            encoded_by=self.secretary, evacuation_priority='Medium', priority_score=55,
        )
        Household.objects.create(
            barangay=self.barangay, household_number='HH-POB-00003',
            head_of_family='Unassessed', purok='Purok 2', total_members=2,
            encoded_by=self.secretary,
        )
        Household.objects.create(
            barangay=self.other, household_number='HH-CAM-00001',
            head_of_family='Other Barangay', purok='Purok 9', total_members=9,
            encoded_by=self.secretary,
        )
        self.high.resident_user = self.resident
        self.high.save(update_fields=['resident_user'])

        EvacuationCenter.objects.create(
            barangay=self.barangay, name='Poblacion Hall', address='Main St.',
            capacity=100, current_occupancy=25, status='Active',
            managed_by=self.secretary,
        )
        Announcement.objects.create(
            barangay=self.barangay, title='Advisory', body='Test',
            posted_by=self.secretary, is_public=True,
        )
        HazardMap.objects.create(
            barangay=self.barangay, map_title='Flood map', hazard_type='Flood',
            source='PHIVOLCS', uploaded_by=self.secretary,
        )
        sms = SMSNotification.objects.create(
            barangay=self.barangay, subject='Alert', message_body='Test',
            recipient_type=RecipientType.ALL, status=SMSStatus.SENT,
        )
        SMSLog.objects.create(
            sms=sms, household=self.high, contact_number='09170000000',
            delivery_status=DeliveryStatus.DELIVERED,
        )
        SMSLog.objects.create(
            sms=sms, household=self.high, contact_number='09170000000',
            delivery_status=DeliveryStatus.FAILED,
        )
        self.client = APIClient()

    def test_summary_aggregates_only_the_requesters_barangay(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.get(reverse('dashboard-summary'))

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['households']['total'], 3)
        self.assertEqual(body['households']['total_members'], 9)
        self.assertEqual(body['households']['assessed'], 2)
        self.assertEqual(body['households']['unassessed'], 1)
        self.assertEqual(body['households']['by_priority'], {'High': 1, 'Medium': 1, 'Low': 0})
        self.assertEqual(body['evacuation_centers']['active'], 1)
        self.assertEqual(body['evacuation_centers']['capacity'], 100)
        self.assertEqual(body['evacuation_centers']['occupancy'], 25)
        self.assertEqual(body['evacuation_centers']['utilization'], 25.0)
        self.assertEqual(body['announcements']['total'], 1)
        self.assertEqual(body['hazard_maps']['total'], 1)
        self.assertEqual(body['sms']['delivered'], 1)
        self.assertEqual(body['sms']['failed'], 1)
        self.assertEqual(body['sms']['delivery_rate'], 50.0)
        self.assertEqual(len(body['top_priority_households']), 2)
        self.assertEqual(body['top_priority_households'][0]['household_id'], str(self.high.household_id))
        self.assertEqual(
            {row['name']: row['total'] for row in body['households']['puroks']},
            {'Purok 1': 2},
        )

    def test_resident_summary_is_scoped_to_their_household(self):
        self.client.force_authenticate(self.resident)
        response = self.client.get(reverse('dashboard-summary'))

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['households']['total'], 1)
        self.assertEqual(body['households']['total_members'], 4)
        self.assertEqual(body['sms']['broadcasts'], 0)


class ProtectedMediaAuthorizationTests(TestCase):
    """Uploaded media cannot be downloaded anonymously or across barangays."""

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)

        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09171234567',
        )
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol', contact_number='09171234568',
        )
        self.pob_secretary = User.objects.create_user(
            username='media_pob_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.pob_kagawad = User.objects.create_user(
            username='media_pob_kag', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.poblacion, status=UserStatus.ACTIVE,
            avatar=self._png('avatar.png'),
        )
        self.pob_resident = User.objects.create_user(
            username='media_pob_res', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.cam_secretary = User.objects.create_user(
            username='media_cam_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.cambanac, status=UserStatus.ACTIVE,
        )
        self.mdrrmo = User.objects.create_user(
            username='media_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )

        self.center = EvacuationCenter.objects.create(
            barangay=self.poblacion, name='Pob Hall', address='Purok 1',
            capacity=50, current_occupancy=0, status='Active',
            managed_by=self.pob_secretary, photo=self._png('center.png'),
        )
        self.hazard_map = HazardMap.objects.create(
            barangay=self.poblacion, map_title='Flood Map', hazard_type='Flood',
            source='PHIVOLCS', uploaded_by=self.pob_secretary, map_image=self._png('map.png'),
        )
        self.public_announcement = Announcement.objects.create(
            barangay=self.poblacion, title='Public Alert', body='Body',
            posted_by=self.pob_secretary, is_public=True, image=self._png('pub.png'),
        )
        self.internal_announcement = Announcement.objects.create(
            barangay=self.poblacion, title='Staff Only', body='Internal',
            posted_by=self.pob_secretary, is_public=False, image=self._png('priv.png'),
        )
        self.future_announcement = Announcement.objects.create(
            barangay=self.poblacion, title='Scheduled', body='Future',
            posted_by=self.pob_secretary, is_public=True,
            published_at=timezone.now() + timedelta(days=1),
            image=self._png('future.png'),
        )
        self.client = APIClient()

    @staticmethod
    def _png(name):
        buf = BytesIO()
        Image.new('RGB', (4, 4), 'blue').save(buf, 'PNG')
        return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')

    def test_unauthenticated_requests_to_uploaded_media_are_rejected(self):
        for field_url in (
            self.pob_kagawad.avatar.url,
            self.center.photo.url,
            self.hazard_map.map_image.url,
            self.public_announcement.image.url,
            self.internal_announcement.image.url,
        ):
            response = self.client.get(field_url)
            self.assertEqual(response.status_code, 401, field_url)

    def test_profile_avatar_is_only_served_to_owner_or_same_barangay_secretary(self):
        url = self.pob_kagawad.avatar.url

        self.client.force_authenticate(self.pob_kagawad)
        self.assertEqual(self.client.get(url).status_code, 200)

        self.client.force_authenticate(self.pob_secretary)
        self.assertEqual(self.client.get(url).status_code, 200)

        self.client.force_authenticate(self.pob_resident)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_authenticate(self.cam_secretary)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_barangay_media_is_scoped_and_internal_announcements_are_protected(self):
        # Cross-barangay access is blocked for centers, hazard maps, and announcements.
        self.client.force_authenticate(self.cam_secretary)
        self.assertEqual(self.client.get(self.center.photo.url).status_code, 403)
        self.assertEqual(self.client.get(self.hazard_map.map_image.url).status_code, 403)
        self.assertEqual(self.client.get(self.public_announcement.image.url).status_code, 403)

        # Same-barangay resident sees public active announcement, center, and map,
        # but not internal or future announcements.
        self.client.force_authenticate(self.pob_resident)
        self.assertEqual(self.client.get(self.center.photo.url).status_code, 200)
        self.assertEqual(self.client.get(self.hazard_map.map_image.url).status_code, 200)
        self.assertEqual(self.client.get(self.public_announcement.image.url).status_code, 200)
        self.assertEqual(self.client.get(self.internal_announcement.image.url).status_code, 403)
        self.assertEqual(self.client.get(self.future_announcement.image.url).status_code, 403)

        # MDRRMO can read operational media across barangays.
        self.client.force_authenticate(self.mdrrmo)
        self.assertEqual(self.client.get(self.center.photo.url).status_code, 200)
        self.assertEqual(self.client.get(self.hazard_map.map_image.url).status_code, 200)
        self.assertEqual(self.client.get(self.internal_announcement.image.url).status_code, 200)

    def test_unmapped_or_traversal_media_paths_return_404(self):
        (Path(self.media_root) / 'secret.txt').write_text('do not serve')
        self.client.force_authenticate(self.pob_secretary)
        self.assertEqual(self.client.get('/media/secret.txt').status_code, 404)
        self.assertEqual(self.client.get('/media/../secret.txt').status_code, 404)

