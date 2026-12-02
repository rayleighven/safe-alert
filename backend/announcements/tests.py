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


class SMSSendingTests(TestCase):
    """Any barangay official account can send an SMS broadcast in one step.

    There is no staging/authorization queue: POSTing a broadcast resolves the
    recipients, calls the gateway, logs every attempt, and returns the final
    outcome.
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.other_barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )

        def staff(username, role, barangay=None):
            return User.objects.create_user(
                username=username, password='Correct-Horse-Battery-Staple-123!',
                role=role, barangay=barangay or self.barangay,
                status=UserStatus.ACTIVE,
            )

        self.secretary = staff('sms_send_secretary', UserRole.BARANGAY_SECRETARY)
        self.chairperson = staff('sms_send_chairperson', UserRole.BDRRMC_CHAIRPERSON)
        self.kagawad = staff('sms_send_kagawad', UserRole.BARANGAY_KAGAWAD_TANOD)
        self.healthworker = staff('sms_send_healthworker', UserRole.BARANGAY_HEALTHWORKER)
        self.mdrrmo = User.objects.create_user(
            username='sms_send_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )
        self.resident = staff('sms_send_resident', UserRole.RESIDENT)

        self.household = Household.objects.create(
            barangay=self.barangay, household_number='HH-SMS-001',
            head_of_family='SMS Household', contact_number='09170000000',
            address='Test address', purok='Purok 1', total_members=2,
            encoded_by=self.secretary, evacuation_priority='High',
        )
        self.silent_household = Household.objects.create(
            barangay=self.barangay, household_number='HH-SMS-002',
            head_of_family='No Contact Household', contact_number='',
            address='Test address', purok='Purok 2', total_members=1,
            encoded_by=self.secretary, evacuation_priority='High',
        )
        self.other_household = Household.objects.create(
            barangay=self.other_barangay, household_number='HH-SMS-OTHER',
            head_of_family='Other Barangay Household', contact_number='09170000001',
            address='Other address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary, evacuation_priority='High',
        )
        self.client = APIClient()

    def _send(self, as_user, **overrides):
        self.client.force_authenticate(as_user)
        payload = {
            'subject': 'Tropical Cyclone Warning',
            'message_body': 'Evacuate to the nearest center now.',
            'recipient_type': RecipientType.ALL,
        }
        payload.update(overrides)
        return self.client.post(reverse('sms-notification-list'), payload, format='json')

    # -- who can send ------------------------------------------------------

    def test_every_barangay_official_role_can_send(self):
        officials = {
            'secretary': self.secretary,
            'chairperson': self.chairperson,
            'kagawad': self.kagawad,
            'healthworker': self.healthworker,
        }
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Sent', 'gateway_response': 'Accepted'}
            for label, official in officials.items():
                with self.subTest(role=label):
                    response = self._send(official, subject=f'Alert from {label}')

                    self.assertEqual(response.status_code, 201, response.json())
                    self.assertEqual(response.json()['status'], SMSStatus.SENT)
                    self.assertEqual(response.json()['initiated_by'], str(official.user_id))

        self.assertEqual(SMSNotification.objects.count(), 4)

    def test_resident_and_mdrrmo_cannot_send(self):
        for label, user in {'resident': self.resident, 'mdrrmo': self.mdrrmo}.items():
            with self.subTest(role=label):
                response = self._send(user)
                self.assertEqual(response.status_code, 403)

        self.assertEqual(SMSNotification.objects.count(), 0)

    # -- sending -----------------------------------------------------------

    def test_sending_resolves_recipients_and_writes_delivery_logs(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Sent', 'gateway_response': 'Accepted'}
            response = self._send(self.secretary)

        body = response.json()
        self.assertEqual(response.status_code, 201, body)
        self.assertEqual(body['status'], SMSStatus.SENT)
        self.assertEqual(body['total_recipients'], 1)
        self.assertEqual(body['sent_count'], 1)
        self.assertEqual(body['failed_count'], 0)
        self.assertEqual(body['sent_by'], 'sms_send_secretary')
        self.assertIsNotNone(body['sent_at'])

        log = SMSLog.objects.get(sms_id=body['sms_id'])
        self.assertEqual(log.household, self.household)
        self.assertEqual(log.contact_number, '09170000000')
        self.assertEqual(log.delivery_status, DeliveryStatus.DELIVERED)
        send_sms.assert_called_once_with('09170000000', 'Evacuate to the nearest center now.')

    def test_households_without_a_contact_number_are_not_counted(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Sent', 'gateway_response': 'Accepted'}
            response = self._send(self.chairperson)

        self.assertEqual(response.json()['total_recipients'], 1)
        self.assertEqual(SMSLog.objects.filter(household=self.silent_household).count(), 0)

    def test_gateway_failure_is_recorded_on_the_broadcast(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Failed', 'gateway_response': 'Insufficient credits'}
            response = self._send(self.secretary)

        body = response.json()
        self.assertEqual(response.status_code, 201, body)
        self.assertEqual(body['status'], SMSStatus.FAILED)
        self.assertEqual(body['failed_count'], 1)
        self.assertEqual(SMSLog.objects.get(sms_id=body['sms_id']).delivery_status, DeliveryStatus.FAILED)

    def test_custom_selection_is_limited_to_the_officials_barangay(self):
        response = self._send(
            self.secretary,
            recipient_type=RecipientType.CUSTOM,
            household_ids=[str(self.other_household.household_id)],
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('household_ids', response.json())
        self.assertEqual(SMSNotification.objects.count(), 0)

    def test_custom_selection_requires_households(self):
        response = self._send(self.secretary, recipient_type=RecipientType.CUSTOM)

        self.assertEqual(response.status_code, 400)
        self.assertIn('household_ids', response.json())
        self.assertEqual(SMSNotification.objects.count(), 0)

    def test_custom_selection_sends_only_to_the_chosen_households(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Simulated', 'gateway_response': 'Dry run'}
            response = self._send(
                self.kagawad,
                recipient_type=RecipientType.CUSTOM,
                household_ids=[str(self.household.household_id)],
            )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['total_recipients'], 1)
        self.assertEqual(SMSLog.objects.get(sms_id=response.json()['sms_id']).delivery_status, DeliveryStatus.SIMULATED)

    def test_a_selection_with_no_reachable_household_is_rejected(self):
        with patch('announcements.views.send_sms') as send_sms:
            response = self._send(self.secretary, recipient_type=RecipientType.LOW)

        self.assertEqual(response.status_code, 400)
        self.assertIn('recipient_type', response.json())
        self.assertEqual(SMSNotification.objects.count(), 0)
        send_sms.assert_not_called()

    def test_broadcasts_are_scoped_to_the_officials_barangay(self):
        SMSNotification.objects.create(
            barangay=self.other_barangay, subject='Other barangay alert',
            message_body='Other message', recipient_type=RecipientType.ALL,
        )
        self.client.force_authenticate(self.healthworker)

        response = self.client.get(reverse('sms-notification-list'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_the_authorize_endpoint_no_longer_exists(self):
        broadcast = SMSNotification.objects.create(
            barangay=self.barangay, subject='Old staged alert',
            message_body='Old message', recipient_type=RecipientType.ALL,
        )
        self.client.force_authenticate(self.chairperson)

        response = self.client.post(f'/api/sms-notifications/{broadcast.sms_id}/authorize/', {}, format='json')

        self.assertEqual(response.status_code, 404)


class BDRRMCAnnouncementPublishingTests(TestCase):
    """The BDRRMC Chairperson can publish and edit barangay announcements.

    Archiving stays with the Barangay Secretary, and a Kagawad cannot publish.
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='announce_chair_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.chairperson = User.objects.create_user(
            username='announce_chairperson', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.kagawad = User.objects.create_user(
            username='announce_kagawad', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.announcement = Announcement.objects.create(
            barangay=self.barangay, title='Existing advisory', body='Test announcement',
            posted_by=self.secretary,
        )
        self.client = APIClient()

    def _payload(self, **overrides):
        payload = {
            'title': 'Typhoon advisory',
            'body': 'Secure loose roofing and prepare to evacuate.',
            'is_public': True,
            'categories': [{'category': 'Emergency'}],
        }
        payload.update(overrides)
        return payload

    def test_chairperson_can_publish_and_edit_announcements(self):
        self.client.force_authenticate(self.chairperson)

        created = self.client.post(reverse('announcement-list'), self._payload(), format='json')
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual(created.json()['barangay'], str(self.barangay.barangay_id))
        self.assertEqual(created.json()['posted_by'], str(self.chairperson.user_id))

        updated = self.client.patch(
            reverse('announcement-detail', args=[created.json()['announcement_id']]),
            {'title': 'Typhoon advisory (updated)'},
            format='json',
        )
        self.assertEqual(updated.status_code, 200, updated.json())
        self.assertEqual(updated.json()['title'], 'Typhoon advisory (updated)')

    def test_chairperson_cannot_archive_announcements(self):
        self.client.force_authenticate(self.chairperson)

        response = self.client.delete(
            reverse('announcement-detail', args=[self.announcement.announcement_id]),
        )

        self.assertEqual(response.status_code, 403)
        self.announcement.refresh_from_db()
        self.assertFalse(self.announcement.is_archived)

    def test_kagawad_cannot_publish(self):
        self.client.force_authenticate(self.kagawad)

        response = self.client.post(reverse('announcement-list'), self._payload(), format='json')

        self.assertEqual(response.status_code, 403)


