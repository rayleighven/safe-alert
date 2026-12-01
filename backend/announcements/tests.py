from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from core.choices import DeliveryStatus, RecipientType, SMSStatus, UserRole, UserStatus
from core.models import Barangay
from households.models import Household

from .models import Announcement, SMSLog, SMSNotification
from .views import _broadcast_status


class ResidentAnnouncementWindowTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='announcement_test_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.resident = User.objects.create_user(
            username='announcement_test_resident',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()

    def _announcement(self, title, **kwargs):
        return Announcement.objects.create(
            barangay=self.barangay,
            title=title,
            body='Test announcement',
            posted_by=self.secretary,
            **kwargs,
        )

    def test_resident_sees_current_public_announcements_only(self):
        now = timezone.now()
        current = self._announcement('Current', published_at=now - timedelta(minutes=1))
        immediate = self._announcement('Immediate', published_at=None)
        future = self._announcement('Future', published_at=now + timedelta(hours=1))
        expired = self._announcement('Expired', expires_at=now - timedelta(seconds=1))
        internal = self._announcement('Internal', is_public=False)

        self.client.force_authenticate(self.resident)
        response = self.client.get(reverse('announcement-list'))

        self.assertEqual(response.status_code, 200)
        titles = {item['title'] for item in response.json()}
        self.assertEqual(titles, {current.title, immediate.title})
        self.assertNotIn(future.title, titles)
        self.assertNotIn(expired.title, titles)
        self.assertNotIn(internal.title, titles)

    def test_staff_can_still_find_scheduled_and_expired_announcements(self):
        now = timezone.now()
        future = self._announcement('Future', published_at=now + timedelta(hours=1))
        expired = self._announcement('Expired', expires_at=now - timedelta(seconds=1))

        self.client.force_authenticate(self.secretary)
        response = self.client.get(reverse('announcement-list'))

        self.assertEqual(response.status_code, 200)
        titles = {item['title'] for item in response.json()}
        self.assertIn(future.title, titles)
        self.assertIn(expired.title, titles)


class BroadcastStatusTests(TestCase):
    def test_broadcast_status_reflects_pending_failed_and_sent_recipients(self):
        cases = [
            (3, 0, 0, SMSStatus.PENDING),
            (3, 3, 0, SMSStatus.SENT),
            (3, 1, 0, SMSStatus.PARTIALLY_SENT),
            (3, 1, 2, SMSStatus.PARTIALLY_SENT),
            (3, 0, 3, SMSStatus.FAILED),
            (0, 0, 0, SMSStatus.FAILED),
        ]
        for total, sent, failed, expected in cases:
            with self.subTest(total=total, sent=sent, failed=failed):
                self.assertEqual(_broadcast_status(total, sent, failed), expected)


class SMSAuthorizationIdempotencyTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='sms_test_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.chairperson = User.objects.create_user(
            username='sms_test_chairperson', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        household = Household.objects.create(
            barangay=self.barangay, household_number='HH-SMS-001',
            head_of_family='SMS Household', contact_number='09170000000',
            address='Test address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )
        self.broadcast = SMSNotification.objects.create(
            barangay=self.barangay, subject='Test alert', message_body='Test message',
            recipient_type=RecipientType.ALL,
        )
        self.household = household
        self.client = APIClient()
        self.client.force_authenticate(self.chairperson)

    @patch('announcements.views.send_sms')
    def test_pending_authorization_is_recorded_once_and_cannot_resend(self, send_sms):
        send_sms.return_value = {
            'status': 'Pending',
            'gateway_response': 'Queued by gateway',
        }
        url = reverse('sms-notification-authorize', args=[self.broadcast.sms_id])

        first_response = self.client.post(url, {}, format='json')
        self.assertEqual(first_response.status_code, 200, first_response.json())
        self.assertEqual(first_response.json()['status'], SMSStatus.PENDING)
        self.assertEqual(first_response.json()['initiated_by'], str(self.chairperson.user_id))
        self.assertEqual(SMSLog.objects.filter(sms=self.broadcast).count(), 1)
        self.assertEqual(
            SMSLog.objects.get(sms=self.broadcast).delivery_status,
            DeliveryStatus.PENDING,
        )

        second_response = self.client.post(url, {}, format='json')
        self.assertEqual(second_response.status_code, 400)
        send_sms.assert_called_once()
