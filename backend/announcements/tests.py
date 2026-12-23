from datetime import timedelta
from unittest.mock import Mock, patch

import requests

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuditLog, User
from core.choices import AuditAction, DeliveryStatus, RecipientType, SMSStatus, UserRole, UserStatus
from core.models import Barangay
from households.models import Household

from .dispatch import broadcast_status
from .models import Announcement, SMSLog, SMSNotification
from .sms_gateway import send_sms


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
        titles = {item['title'] for item in response.json()['results']}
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
        titles = {item['title'] for item in response.json()['results']}
        self.assertIn(future.title, titles)
        self.assertIn(expired.title, titles)


class BroadcastStatusTests(TestCase):
    def testbroadcast_status_reflects_pending_failed_and_sent_recipients(self):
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
                self.assertEqual(broadcast_status(total, sent, failed), expected)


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

    @override_settings(SMS_ASYNC=True)
    def test_async_mode_queues_and_the_worker_delivers(self):
        with patch('announcements.views.send_sms') as send_sms:
            response = self._send(self.secretary)

        self.assertEqual(response.status_code, 202, response.json())
        body = response.json()
        self.assertEqual(body['status'], SMSStatus.PENDING)
        self.assertEqual(body['sent_count'], 0)
        queued = SMSLog.objects.get(sms_id=body['sms_id'])
        self.assertEqual(queued.delivery_status, DeliveryStatus.PENDING)
        send_sms.assert_not_called()

        with patch('announcements.dispatch.send_sms') as worker_send:
            worker_send.return_value = {'status': 'Sent', 'gateway_response': 'Accepted'}
            call_command('dispatch_sms_queue')

        queued.refresh_from_db()
        self.assertEqual(queued.delivery_status, DeliveryStatus.DELIVERED)
        broadcast = SMSNotification.objects.get(sms_id=body['sms_id'])
        self.assertEqual(broadcast.status, SMSStatus.SENT)
        self.assertEqual(broadcast.sent_count, 1)
        worker_send.assert_called_once_with('09170000000', 'Evacuate to the nearest center now.')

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
        self.assertEqual(response.json()['results'], [])

    def test_the_authorize_endpoint_no_longer_exists(self):
        broadcast = SMSNotification.objects.create(
            barangay=self.barangay, subject='Old staged alert',
            message_body='Old message', recipient_type=RecipientType.ALL,
        )
        self.client.force_authenticate(self.chairperson)

        response = self.client.post(f'/api/sms-notifications/{broadcast.sms_id}/authorize/', {}, format='json')

        self.assertEqual(response.status_code, 404)

    def test_sync_queued_live_status_reconciles_via_command_and_endpoint(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {
                'status': 'Queued',
                'message_id': '987654',
                'gateway_response': 'Queued by Semaphore',
            }
            response = self._send(self.secretary)

        self.assertEqual(response.status_code, 201, response.json())
        sms_id = response.json()['sms_id']
        self.assertEqual(response.json()['status'], SMSStatus.PENDING)
        log = SMSLog.objects.get(sms_id=sms_id)
        self.assertEqual(log.gateway_message_id, '987654')
        self.assertEqual(log.attempt_count, 1)

        with patch('announcements.dispatch.fetch_sms_status') as fetch_status:
            fetch_status.return_value = {
                'status': 'Sent',
                'message_id': '987654',
                'gateway_response': 'Delivered to carrier',
            }
            call_command('reconcile_sms_statuses')

        log.refresh_from_db()
        self.assertEqual(log.delivery_status, DeliveryStatus.DELIVERED)
        broadcast = SMSNotification.objects.get(sms_id=sms_id)
        self.assertEqual(broadcast.status, SMSStatus.SENT)
        self.assertEqual(broadcast.sent_count, 1)

    def test_reconcile_endpoint_updates_pending_logs_and_audits(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {
                'status': 'Pending',
                'message_id': '555111',
                'gateway_response': 'Pending',
            }
            response = self._send(self.secretary)

        sms_id = response.json()['sms_id']
        self.client.force_authenticate(self.secretary)
        with patch('announcements.dispatch.fetch_sms_status') as fetch_status:
            fetch_status.return_value = {
                'status': 'Sent',
                'message_id': '555111',
                'gateway_response': 'Sent',
            }
            reconcile_resp = self.client.post(f'/api/sms-notifications/{sms_id}/reconcile/', {}, format='json')

        self.assertEqual(reconcile_resp.status_code, 200, reconcile_resp.json())
        self.assertEqual(reconcile_resp.json()['status'], SMSStatus.SENT)
        self.assertTrue(
            AuditLog.objects.filter(
                table_affected='sms_notifications',
                record_id=sms_id,
                action=AuditAction.UPDATE,
            ).exists()
        )

    @override_settings(SMS_MAX_RETRY_ATTEMPTS=2)
    def test_retry_failed_logs_respects_attempt_cap(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Failed', 'gateway_response': 'Timeout'}
            response = self._send(self.secretary)

        sms_id = response.json()['sms_id']
        self.client.force_authenticate(self.secretary)

        # Attempt 2 fails -> hits cap of 2
        with patch('announcements.views.send_sms') as retry_send:
            retry_send.return_value = {'status': 'Failed', 'gateway_response': 'Still failing'}
            second = self.client.post(f'/api/sms-notifications/{sms_id}/retry/', {}, format='json')
        self.assertEqual(second.status_code, 200, second.json())
        self.assertEqual(second.json()['failed_count'], 1)
        self.assertEqual(SMSLog.objects.get(sms_id=sms_id).attempt_count, 2)

        # Attempt 3 is blocked by the cap
        third = self.client.post(f'/api/sms-notifications/{sms_id}/retry/', {}, format='json')
        self.assertEqual(third.status_code, 400)

    def test_retry_failed_logs_can_succeed_and_audits(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Failed', 'gateway_response': 'Network error'}
            response = self._send(self.secretary)

        sms_id = response.json()['sms_id']
        self.client.force_authenticate(self.secretary)
        with patch('announcements.views.send_sms') as retry_send:
            retry_send.return_value = {'status': 'Sent', 'message_id': '333', 'gateway_response': 'Sent'}
            retried = self.client.post(f'/api/sms-notifications/{sms_id}/retry/', {}, format='json')

        self.assertEqual(retried.status_code, 200, retried.json())
        self.assertEqual(retried.json()['status'], SMSStatus.SENT)
        self.assertEqual(retried.json()['sent_count'], 1)
        self.assertEqual(retried.json()['failed_count'], 0)
        self.assertTrue(
            AuditLog.objects.filter(
                table_affected='sms_notifications',
                record_id=sms_id,
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_sync_dispatch_records_partial_outcomes_when_one_recipient_raises(self):
        second_hh = Household.objects.create(
            barangay=self.barangay, household_number='HH-SMS-003',
            head_of_family='Second SMS Household', contact_number='09179998888',
            address='Test address', purok='Purok 1', total_members=2,
            encoded_by=self.secretary, evacuation_priority='High',
        )
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.side_effect = [
                RuntimeError('unexpected gateway error'),
                {'status': 'Sent', 'message_id': '444', 'gateway_response': 'Accepted'},
            ]
            response = self._send(
                self.secretary,
                recipient_type=RecipientType.CUSTOM,
                household_ids=[str(self.household.household_id), str(second_hh.household_id)],
            )

        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual(body['status'], SMSStatus.PARTIALLY_SENT)
        self.assertEqual(body['total_recipients'], 2)
        self.assertEqual(body['sent_count'], 1)
        self.assertEqual(body['failed_count'], 1)
        self.assertTrue(
            AuditLog.objects.filter(
                table_affected='sms_notifications',
                record_id=body['sms_id'],
                action=AuditAction.CREATE,
            ).exists()
        )

    @override_settings(SMS_ASYNC=True)
    def test_async_retry_requeues_failed_logs_for_worker(self):
        broadcast = SMSNotification.objects.create(
            barangay=self.barangay,
            subject='Async retry test',
            message_body='Retry body',
            recipient_type=RecipientType.ALL,
            total_recipients=1,
            failed_count=1,
            status=SMSStatus.FAILED,
            initiated_by=self.secretary,
        )
        log = SMSLog.objects.create(
            sms=broadcast,
            household=self.household,
            contact_number='09170000000',
            delivery_status=DeliveryStatus.FAILED,
            gateway_response='Previous error',
            attempt_count=1,
            sent_at=timezone.now(),
        )

        self.client.force_authenticate(self.secretary)
        response = self.client.post(f'/api/sms-notifications/{broadcast.sms_id}/retry/', {}, format='json')
        self.assertEqual(response.status_code, 202, response.json())
        log.refresh_from_db()
        self.assertEqual(log.delivery_status, DeliveryStatus.PENDING)
        self.assertIsNone(log.sent_at)

        with patch('announcements.dispatch.send_sms') as worker_send:
            worker_send.return_value = {'status': 'Sent', 'message_id': '777', 'gateway_response': 'Accepted'}
            call_command('dispatch_sms_queue')

        log.refresh_from_db()
        self.assertEqual(log.delivery_status, DeliveryStatus.DELIVERED)
        self.assertEqual(log.attempt_count, 2)
        broadcast.refresh_from_db()
        self.assertEqual(broadcast.status, SMSStatus.SENT)

    def test_custom_selection_deduplicates_household_ids_and_shared_phone_numbers(self):
        duplicate_phone_hh = Household.objects.create(
            barangay=self.barangay, household_number='HH-SMS-DUP',
            head_of_family='Shared Phone Household', contact_number='+639170000000',
            address='Test address', purok='Purok 1', total_members=2,
            encoded_by=self.secretary, evacuation_priority='High',
        )
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Sent', 'message_id': '111', 'gateway_response': 'Accepted'}
            response = self._send(
                self.secretary,
                recipient_type=RecipientType.CUSTOM,
                household_ids=[
                    str(self.household.household_id),
                    str(self.household.household_id),
                    str(duplicate_phone_hh.household_id),
                ],
            )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['total_recipients'], 1)
        send_sms.assert_called_once()

    def test_idempotency_key_returns_existing_broadcast_without_resending(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Sent', 'message_id': '222', 'gateway_response': 'Accepted'}
            first = self._send(self.secretary, idempotency_key='req-abc-123')
            second = self._send(self.secretary, idempotency_key='req-abc-123')

        self.assertEqual(first.status_code, 201, first.json())
        self.assertEqual(second.status_code, 200, second.json())
        self.assertEqual(first.json()['sms_id'], second.json()['sms_id'])
        self.assertEqual(SMSNotification.objects.count(), 1)
        send_sms.assert_called_once()

    def test_recent_duplicate_broadcast_is_blocked(self):
        with patch('announcements.views.send_sms') as send_sms:
            send_sms.return_value = {'status': 'Sent', 'message_id': '333', 'gateway_response': 'Accepted'}
            first = self._send(self.secretary)
            duplicate = self._send(self.secretary)

        self.assertEqual(first.status_code, 201, first.json())
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(SMSNotification.objects.count(), 1)
        send_sms.assert_called_once()

    @override_settings(SMS_ASYNC=True)
    def test_dispatch_pending_logs_claims_rows_once(self):
        self._send(self.secretary)
        with patch('announcements.dispatch.send_sms') as worker_send:
            worker_send.return_value = {'status': 'Sent', 'message_id': '444', 'gateway_response': 'Accepted'}
            first_run = call_command('dispatch_sms_queue')
            # Second run must not re-pick already claimed/delivered rows
            call_command('dispatch_sms_queue')

        self.assertEqual(worker_send.call_count, 1)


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



class AllBarangaysAnnouncementTests(TestCase):
    def setUp(self):
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.mdrrmo = User.objects.create_user(
            username='announce_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, status=UserStatus.ACTIVE,
        )
        self.pob_secretary = User.objects.create_user(
            username='announce_pob_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion,
            status=UserStatus.ACTIVE,
        )
        self.pob_resident = User.objects.create_user(
            username='announce_pob_resident', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT, barangay=self.poblacion,
            status=UserStatus.ACTIVE,
        )
        self.cam_resident = User.objects.create_user(
            username='announce_cam_resident', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT, barangay=self.cambanac,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()

    def test_mdrrmo_can_publish_an_announcement_for_all_barangays(self):
        self.client.force_authenticate(self.mdrrmo)

        response = self.client.post(
            reverse('announcement-list'),
            {'title': 'Municipal advisory', 'body': 'For everyone', 'is_public': True, 'barangay': None},
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertIsNone(response.json()['barangay'])
        self.assertIsNone(Announcement.objects.get(pk=response.json()['announcement_id']).barangay)

    def test_all_barangays_announcement_is_visible_to_every_barangay(self):
        global_announcement = Announcement.objects.create(
            barangay=None, title='Municipal advisory', body='For everyone',
            posted_by=self.mdrrmo,
        )

        self.client.force_authenticate(self.pob_resident)
        pob_titles = {item['title'] for item in self.client.get(reverse('announcement-list')).json()['results']}
        self.client.force_authenticate(self.cam_resident)
        cam_titles = {item['title'] for item in self.client.get(reverse('announcement-list')).json()['results']}
        self.client.force_authenticate(self.pob_secretary)
        staff_titles = {item['title'] for item in self.client.get(reverse('announcement-list')).json()['results']}

        for titles in (pob_titles, cam_titles, staff_titles):
            self.assertIn(global_announcement.title, titles)

    def test_barangay_staff_cannot_edit_or_archive_a_municipal_announcement(self):
        global_announcement = Announcement.objects.create(
            barangay=None, title='Municipal advisory', body='For everyone',
            posted_by=self.mdrrmo,
        )
        self.client.force_authenticate(self.pob_secretary)
        url = reverse('announcement-detail', args=[global_announcement.announcement_id])

        self.assertEqual(self.client.patch(url, {'title': 'Changed'}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        global_announcement.refresh_from_db()
        self.assertEqual(global_announcement.title, 'Municipal advisory')
        self.assertFalse(global_announcement.is_archived)

    def test_mdrrmo_can_still_target_one_barangay(self):
        self.client.force_authenticate(self.mdrrmo)

        response = self.client.post(
            reverse('announcement-list'),
            {
                'title': 'Poblacion advisory',
                'body': 'For Poblacion only',
                'barangay': str(self.poblacion.barangay_id),
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['barangay'], str(self.poblacion.barangay_id))

    def test_mdrrmo_partial_edit_keeps_the_existing_barangay(self):
        announcement = Announcement.objects.create(
            barangay=self.poblacion, title='Poblacion advisory',
            body='For Poblacion only', posted_by=self.mdrrmo,
        )
        self.client.force_authenticate(self.mdrrmo)

        response = self.client.patch(
            reverse('announcement-detail', args=[announcement.announcement_id]),
            {'title': 'Updated Poblacion advisory'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        announcement.refresh_from_db()
        self.assertEqual(announcement.barangay_id, self.poblacion.barangay_id)


class SemaphoreGatewayErrorFeedbackTests(SimpleTestCase):
    @override_settings(SMS_PROVIDER='semaphore', SMS_DRY_RUN=False, SEMAPHORE_API_KEY='test-key')
    def test_send_sms_includes_http_response_body_on_http_error(self):
        mock_response = Mock()
        mock_response.text = '{"error": "Invalid recipient number"}'
        http_error = requests.HTTPError(
            '500 Server Error: Internal Server Error for url: https://api.semaphore.co/api/v4/messages',
            response=mock_response,
        )
        mock_response.raise_for_status.side_effect = http_error

        with patch('announcements.sms_gateway.requests.post', return_value=mock_response):
            result = send_sms('09170001435', 'Evacuate now')

        self.assertEqual(result['status'], 'Failed')
        self.assertIn('500 Server Error', result['gateway_response'])
        self.assertIn('{"error": "Invalid recipient number"}', result['gateway_response'])

    @override_settings(SMS_PROVIDER='semaphore', SMS_DRY_RUN=False, SEMAPHORE_API_KEY='test-key')
    def test_send_sms_truncates_oversized_http_error_body(self):
        mock_response = Mock()
        mock_response.text = '<html>' + ('x' * 700) + '</html>'
        http_error = requests.HTTPError(
            '500 Server Error: Internal Server Error for url: https://api.semaphore.co/api/v4/messages',
            response=mock_response,
        )
        mock_response.raise_for_status.side_effect = http_error

        with patch('announcements.sms_gateway.requests.post', return_value=mock_response):
            result = send_sms('09170001435', 'Evacuate now')

        self.assertEqual(result['status'], 'Failed')
        self.assertTrue(result['gateway_response'].endswith('…'))
        self.assertLess(len(result['gateway_response']), 650)


class PhilSMSGatewayTests(SimpleTestCase):
    @override_settings(
        SMS_PROVIDER='philsms',
        SMS_DRY_RUN=False,
        PHILSMS_API_TOKEN='phil-token',
        PHILSMS_SENDER_ID='PhilSMS',
    )
    def test_send_sms_posts_json_with_bearer_token_and_normalized_number(self):
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            'status': 'success',
            'data': {
                'uid': 'abc123uid',
                'recipient': '639171234567',
                'message': 'Evacuate now',
                'status': 'delivered',
            },
        }

        with patch('announcements.sms_gateway.requests.post', return_value=mock_response) as post_mock:
            result = send_sms('0917-123-4567', 'Evacuate now')

        post_mock.assert_called_once_with(
            'https://dashboard.philsms.com/api/v3/sms/send',
            headers={
                'Authorization': 'Bearer phil-token',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            json={
                'recipient': '639171234567',
                'type': 'plain',
                'message': 'Evacuate now',
                'sender_id': 'PhilSMS',
            },
            timeout=10,
        )
        self.assertEqual(result['status'], 'delivered')
        self.assertEqual(result['message_id'], 'abc123uid')
        self.assertEqual(result['recipient'], '639171234567')

    @override_settings(SMS_PROVIDER='philsms', SMS_DRY_RUN=False, PHILSMS_API_TOKEN='')
    def test_send_sms_fails_when_token_missing(self):
        result = send_sms('09171234567', 'Test')
        self.assertEqual(result['status'], 'Failed')
        self.assertIn('PHILSMS_API_TOKEN', result['gateway_response'])

    @override_settings(
        SMS_PROVIDER='philsms',
        SMS_DRY_RUN=False,
        PHILSMS_API_TOKEN='phil-token',
        PHILSMS_SENDER_ID='PhilSMS',
    )
    def test_send_sms_handles_philsms_json_error(self):
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            'status': 'error',
            'message': 'Insufficient balance',
        }

        with patch('announcements.sms_gateway.requests.post', return_value=mock_response):
            result = send_sms('+639171234567', 'Evacuate now')

        self.assertEqual(result['status'], 'Failed')
        self.assertIn('Insufficient balance', result['gateway_response'])

    @override_settings(
        SMS_PROVIDER='philsms',
        SMS_DRY_RUN=False,
        PHILSMS_API_TOKEN='phil-token',
    )
    def test_fetch_sms_status_uses_uid_endpoint(self):
        from .sms_gateway import fetch_sms_status

        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            'status': 'success',
            'data': {
                'uid': 'abc123uid',
                'status': 'Delivered',
            },
        }

        with patch('announcements.sms_gateway.requests.get', return_value=mock_response) as get_mock:
            result = fetch_sms_status('abc123uid')

        get_mock.assert_called_once_with(
            'https://dashboard.philsms.com/api/v3/sms/abc123uid',
            headers={
                'Authorization': 'Bearer phil-token',
                'Accept': 'application/json',
            },
            timeout=10,
        )
        self.assertEqual(result['status'], 'Delivered')
        self.assertEqual(result['message_id'], 'abc123uid')

    @override_settings(SMS_PROVIDER='philsms', SMS_DRY_RUN=True)
    def test_dry_run_mentions_philsms_and_skips_http(self):
        with patch('announcements.sms_gateway.requests.post') as post_mock:
            result = send_sms('09171234567', 'Test')

        post_mock.assert_not_called()
        self.assertEqual(result['status'], 'Simulated')
        self.assertIn('PhilSMS', result['gateway_response'])

    def test_status_mapping_supports_philsms_values(self):
        from .dispatch import map_semaphore_status

        self.assertEqual(map_semaphore_status('Delivered'), DeliveryStatus.DELIVERED)
        self.assertEqual(map_semaphore_status('delivered'), DeliveryStatus.DELIVERED)
        self.assertEqual(map_semaphore_status('pending'), DeliveryStatus.PENDING)
        self.assertEqual(map_semaphore_status('Undelivered'), DeliveryStatus.FAILED)
        self.assertEqual(map_semaphore_status('error'), DeliveryStatus.FAILED)


class AnnouncementReadStatusTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.other_barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='read_test_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.kagawad = User.objects.create_user(
            username='read_test_kagawad',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.resident = User.objects.create_user(
            username='read_test_resident',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()

        self.public_a = Announcement.objects.create(
            barangay=self.barangay, title='Public A', body='Body A',
            is_public=True, posted_by=self.secretary,
        )
        self.public_b = Announcement.objects.create(
            barangay=self.barangay, title='Public B', body='Body B',
            is_public=True, posted_by=self.secretary,
        )
        self.internal = Announcement.objects.create(
            barangay=self.barangay, title='Internal', body='Staff only',
            is_public=False, posted_by=self.secretary,
        )
        self.other_brgy_announcement = Announcement.objects.create(
            barangay=self.other_barangay, title='Other', body='Other brgy',
            is_public=True, posted_by=self.secretary,
        )

    def test_resident_unread_count_and_mark_read_and_mark_all_read(self):
        self.client.force_authenticate(self.resident)

        # Resident only sees the 2 public announcements in their barangay.
        count_res = self.client.get(reverse('announcement-unread-count'))
        self.assertEqual(count_res.status_code, 200)
        self.assertEqual(count_res.json()['unread_count'], 2)

        list_res = self.client.get(reverse('announcement-list'))
        self.assertEqual(list_res.status_code, 200)
        items = {item['announcement_id']: item for item in list_res.json()['results']}
        self.assertFalse(items[str(self.public_a.announcement_id)]['is_read'])

        # Mark a single announcement read.
        single_res = self.client.post(
            reverse('announcement-mark-read', args=[self.public_a.announcement_id]),
        )
        self.assertEqual(single_res.status_code, 200)
        self.assertTrue(single_res.json()['is_read'])
        self.assertEqual(single_res.json()['unread_count'], 1)

        # Mark all remaining visible announcements read.
        all_res = self.client.post(reverse('announcement-mark-all-read'))
        self.assertEqual(all_res.status_code, 200)
        self.assertEqual(all_res.json()['marked_count'], 1)
        self.assertEqual(all_res.json()['unread_count'], 0)

        # Staff user (kagawad) is unaffected and still sees all 3 unread (public + internal).
        self.client.force_authenticate(self.kagawad)
        staff_count = self.client.get(reverse('announcement-unread-count'))
        self.assertEqual(staff_count.status_code, 200)
        self.assertEqual(staff_count.json()['unread_count'], 3)

    def test_staff_mark_all_read_works_for_read_only_staff(self):
        self.client.force_authenticate(self.kagawad)
        response = self.client.post(reverse('announcement-mark-all-read'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['marked_count'], 3)
        self.assertEqual(response.json()['unread_count'], 0)

        after = self.client.get(reverse('announcement-list'))
        self.assertTrue(all(item['is_read'] for item in after.json()['results']))

    def test_created_announcement_is_auto_read_for_author_only(self):
        self.client.force_authenticate(self.secretary)
        created = self.client.post(
            reverse('announcement-list'),
            {'title': 'New alert', 'body': 'Stay safe', 'is_public': True},
            format='json',
        )
        self.assertEqual(created.status_code, 201, created.json())
        self.assertTrue(created.json()['is_read'])

        self.client.force_authenticate(self.resident)
        resident_count = self.client.get(reverse('announcement-unread-count'))
        self.assertEqual(resident_count.json()['unread_count'], 3)

    def test_mdrrmo_independent_unread_count_and_no_duplicates_or_auto_read(self):
        from .models import AnnouncementCategory, AnnouncementRead
        from core.choices import AnnouncementCategoryTag

        # Tag public_a with multiple categories to verify no duplicate counting.
        AnnouncementCategory.objects.create(announcement=self.public_a, category=AnnouncementCategoryTag.EMERGENCY)
        AnnouncementCategory.objects.create(announcement=self.public_a, category=AnnouncementCategoryTag.ALERT)
        AnnouncementCategory.objects.create(announcement=self.public_a, category=AnnouncementCategoryTag.ADVISORY)

        mdrrmo = User.objects.create_user(
            username='read_test_mdrrmo',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER,
            status=UserStatus.ACTIVE,
        )

        # MDRRMO sees all 4 announcements (public_a, public_b, internal, other_brgy).
        self.client.force_authenticate(mdrrmo)
        self.assertEqual(self.client.get(reverse('announcement-unread-count')).json()['unread_count'], 4)

        # Merely viewing list or detail GET endpoints must NOT change read status.
        self.assertEqual(self.client.get(reverse('announcement-list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('announcement-detail', args=[self.public_a.announcement_id])).status_code, 200)
        self.assertEqual(self.client.get(reverse('announcement-unread-count')).json()['unread_count'], 4)
        self.assertEqual(AnnouncementRead.objects.filter(user=mdrrmo).count(), 0)

        # Marking the same announcement twice must not create duplicate rows.
        url = reverse('announcement-mark-read', args=[self.public_a.announcement_id])
        self.assertEqual(self.client.post(url).json()['unread_count'], 3)
        self.assertEqual(self.client.post(url).json()['unread_count'], 3)
        self.assertEqual(AnnouncementRead.objects.filter(user=mdrrmo, announcement=self.public_a).count(), 1)

        # Resident cannot mark an internal or other-barangay announcement as read.
        self.client.force_authenticate(self.resident)
        self.assertEqual(
            self.client.post(reverse('announcement-mark-read', args=[self.internal.announcement_id])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse('announcement-mark-read', args=[self.other_brgy_announcement.announcement_id])).status_code,
            404,
        )
        self.assertEqual(self.client.get(reverse('announcement-unread-count')).json()['unread_count'], 2)

        # Read status persists across logout/login (fresh client).
        fresh_client = APIClient()
        fresh_client.force_authenticate(mdrrmo)
        self.assertEqual(fresh_client.get(reverse('announcement-unread-count')).json()['unread_count'], 3)
