import shutil
import tempfile
import uuid
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from core.choices import UserRole, UserStatus
from core.models import Barangay, Disaster, DisasterImpact
from households.models import Household

from .models import EvacuationCenter, EvacuationRecord

from .serializers import EvacuationCenterSerializer


class EvacuationCenterCapacityValidationTests(TestCase):
    """
    Regression coverage for rejecting capacity <= 0 with a clean 400
    validation error, instead of allowing 0 through and crashing with an
    unhandled IntegrityError on negative values.
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='capacity_test_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, capacity):
        return {
            'name': 'Test Center',
            'address': '123 Test St.',
            'capacity': capacity,
            'current_occupancy': 0,
        }

    def test_serializer_rejects_zero_capacity(self):
        serializer = EvacuationCenterSerializer(data=self._payload(0))
        self.assertFalse(serializer.is_valid())
        self.assertIn('capacity', serializer.errors)

    def test_serializer_rejects_negative_capacity(self):
        serializer = EvacuationCenterSerializer(data=self._payload(-5))
        self.assertFalse(serializer.is_valid())
        self.assertIn('capacity', serializer.errors)

    def test_serializer_accepts_positive_capacity(self):
        serializer = EvacuationCenterSerializer(data=self._payload(10))
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_api_rejects_zero_capacity_with_clean_400(self):
        response = self.client.post(reverse('evacuation-center-list'), self._payload(0))
        self.assertEqual(response.status_code, 400)
        self.assertIn('capacity', response.json())

    def test_api_rejects_negative_capacity_with_clean_400(self):
        response = self.client.post(reverse('evacuation-center-list'), self._payload(-1))
        self.assertEqual(response.status_code, 400)
        self.assertIn('capacity', response.json())

    def test_api_accepts_positive_capacity(self):
        response = self.client.post(reverse('evacuation-center-list'), self._payload(50))
        self.assertEqual(response.status_code, 201)

    def test_resident_cannot_read_barangay_evacuation_movement_records(self):
        resident = User.objects.create_user(
            username='evacuation_record_resident',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.RESIDENT,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client.force_authenticate(resident)
        response = self.client.get(reverse('evacuation-record-list'))
        self.assertEqual(response.status_code, 403)

    def test_secretary_can_still_read_evacuation_movement_records(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.get(reverse('evacuation-record-list'))
        self.assertEqual(response.status_code, 200)


class BDRRMCEvacuationCenterTests(TestCase):
    """The BDRRMC Chairperson keeps evacuation centers current."""

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='center_chair_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.chairperson = User.objects.create_user(
            username='center_chairperson', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.center = EvacuationCenter.objects.create(
            barangay=self.barangay, name='Poblacion Covered Court',
            address='Purok 1, Poblacion', capacity=100, current_occupancy=0,
            status='Active', managed_by=self.secretary,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.chairperson)

    def _payload(self, **overrides):
        payload = {
            'name': 'Poblacion Elementary School',
            'address': 'Purok 2, Poblacion',
            'capacity': 240,
            'current_occupancy': 0,
        }
        payload.update(overrides)
        return payload

    def test_chairperson_can_create_and_edit_centers(self):
        created = self.client.post(reverse('evacuation-center-list'), self._payload(), format='json')
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual(created.json()['barangay'], str(self.barangay.barangay_id))

        updated = self.client.patch(
            reverse('evacuation-center-detail', args=[self.center.center_id]),
            {'capacity': 150, 'status': 'Under Maintenance'},
            format='json',
        )
        self.assertEqual(updated.status_code, 200, updated.json())
        self.center.refresh_from_db()
        self.assertEqual(self.center.capacity, 150)
        self.assertEqual(self.center.status, 'Under Maintenance')

    def test_chairperson_cannot_archive_centers(self):
        response = self.client.delete(
            reverse('evacuation-center-detail', args=[self.center.center_id]),
        )

        self.assertEqual(response.status_code, 403)
        self.center.refresh_from_db()
        self.assertFalse(self.center.is_archived)


class EvacuationCenterBarangayScopingTests(TestCase):
    """The MDRRMO Officer picks a barangay before the list shows any centers."""

    def setUp(self):
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234561',
        )
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234562',
        )
        self.secretary = User.objects.create_user(
            username='center_scope_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.mdrrmo = User.objects.create_user(
            username='center_scope_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )
        EvacuationCenter.objects.create(
            barangay=self.poblacion, name='Poblacion Hall', address='Purok 1',
            capacity=100, current_occupancy=0, status='Active', managed_by=self.secretary,
        )
        EvacuationCenter.objects.create(
            barangay=self.cambanac, name='Cambanac Hall', address='Purok 2',
            capacity=80, current_occupancy=0, status='Active', managed_by=self.secretary,
        )
        self.client = APIClient()

    def _names(self, user, params=None):
        self.client.force_authenticate(user)
        response = self.client.get(reverse('evacuation-center-list'), params or {})
        rows = response.json().get('results', []) if isinstance(response.json(), dict) else response.json()
        return response, [row['name'] for row in rows]

    def test_mdrrmo_can_scope_centers_to_one_barangay(self):
        response, names = self._names(self.mdrrmo, {'barangay': str(self.cambanac.barangay_id)})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(names, ['Cambanac Hall'])

    def test_mdrrmo_without_a_barangay_sees_both(self):
        _response, names = self._names(self.mdrrmo)

        self.assertEqual(sorted(names), ['Cambanac Hall', 'Poblacion Hall'])

    def test_other_roles_cannot_use_the_barangay_parameter(self):
        _response, names = self._names(self.secretary, {'barangay': str(self.cambanac.barangay_id)})

        self.assertEqual(names, ['Poblacion Hall'])

    def test_an_invalid_barangay_parameter_is_rejected(self):
        response, _names_result = self._names(self.mdrrmo, {'barangay': 'not-a-uuid'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('barangay', response.json())


class EvacuationCenterContactAccountTests(TestCase):
    """The contact person is a barangay account: real name + that account's number."""

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.other_barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='contact_secretary', password='Correct-Horse-Battery-Staple-123!',
            first_name='Ana', last_name='Reyes', contact_number='09170001111',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.chairperson = User.objects.create_user(
            username='contact_chairperson', password='Correct-Horse-Battery-Staple-123!',
            first_name='Carlos', last_name='Mendoza', contact_number='09170002222',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.resident = User.objects.create_user(
            username='contact_resident', password='Correct-Horse-Battery-Staple-123!',
            first_name='Rita', last_name='Cruz', contact_number='09170003333',
            role=UserRole.RESIDENT, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.remote_staff = User.objects.create_user(
            username='contact_remote', password='Correct-Horse-Battery-Staple-123!',
            first_name='Ramon', last_name='Diaz', contact_number='09170004444',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=self.other_barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, **overrides):
        payload = {
            'name': 'Covered Court',
            'address': 'Purok 1, Poblacion',
            'capacity': 100,
            'current_occupancy': 0,
        }
        payload.update(overrides)
        return payload

    def test_a_linked_account_supplies_the_contact_details(self):
        response = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(contact_person_account=str(self.chairperson.user_id)),
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['contact_person'], 'Carlos Mendoza')
        self.assertEqual(response.json()['contact_number'], '09170002222')
        self.assertEqual(response.json()['contact_person_account'], str(self.chairperson.user_id))

    def test_typed_in_contact_details_cannot_override_the_linked_account(self):
        response = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(
                contact_person_account=str(self.secretary.user_id),
                contact_person='Someone Else',
                contact_number='09998887777',
            ),
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['contact_person'], 'Ana Reyes')
        self.assertEqual(response.json()['contact_number'], '09170001111')

    def test_an_account_from_another_barangay_is_rejected(self):
        response = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(contact_person_account=str(self.remote_staff.user_id)),
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('contact_person_account', response.json())

    def test_a_resident_account_cannot_be_the_contact_person(self):
        response = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(contact_person_account=str(self.resident.user_id)),
            format='json',
        )

        self.assertEqual(response.status_code, 400)

    def test_contact_candidates_list_barangay_staff_only(self):
        response = self.client.get(reverse('evacuation-center-contact-candidates'))

        self.assertEqual(response.status_code, 200)
        names = {candidate['full_name'] for candidate in response.json()}
        self.assertIn('Ana Reyes', names)
        self.assertIn('Carlos Mendoza', names)
        self.assertNotIn('Rita Cruz', names)      # residents are not contact people
        self.assertNotIn('Ramon Diaz', names)     # nor is another barangay's staff


class EvacuationRecordIntegrityTests(TestCase):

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
            username='evac_integrity_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.household = Household.objects.create(
            barangay=self.barangay, household_number='HH-EVAC-001',
            head_of_family='Evac Household', contact_number='09170000000',
            address='Test address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )
        self.remote_household = Household.objects.create(
            barangay=self.other_barangay, household_number='HH-EVAC-REMOTE',
            head_of_family='Remote Household', contact_number='09170000001',
            address='Remote address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )
        self.center = EvacuationCenter.objects.create(
            barangay=self.barangay, name='Test Center', address='Center address',
            capacity=2, current_occupancy=0, status='Active', managed_by=self.secretary,
        )
        self.disaster = Disaster.objects.create(type='Flood', name='Ongoing Flood', status='Ongoing')
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, household=None, disaster=None):
        return {
            'disaster': str((disaster or self.disaster).disaster_id),
            'center': str(self.center.center_id),
            'household': str((household or self.household).household_id),
            'entered_at': timezone.now().isoformat(),
        }

    def test_check_in_and_departure_update_center_occupancy(self):
        response = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(response.status_code, 201, response.json())
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 1)
        response = self.client.patch(
            reverse('evacuation-record-detail', args=[response.json()['record_id']]),
            {'entry_status': 'Departed'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)
        self.assertIsNotNone(response.json()['discharged_at'])

    def _role_user(self, username, role):
        return User.objects.create_user(
            username=username,
            password='Correct-Horse-Battery-Staple-123!',
            role=role,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
            assigned_purok='Purok 1',
        )

    def test_kagawad_can_declare_a_disaster_for_check_in(self):
        self.client.force_authenticate(self._role_user('evac_kagawad', UserRole.BARANGAY_KAGAWAD_TANOD))

        response = self.client.post(
            reverse('disaster-list'),
            {'name': 'Typhoon Odette', 'type': 'Storm Surge', 'status': 'Ongoing'},
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        disaster = Disaster.objects.get(disaster_id=response.json()['disaster_id'])
        self.assertEqual(disaster.name, 'Typhoon Odette')
        self.assertEqual(disaster.status, 'Ongoing')

    def test_healthworker_cannot_declare_a_disaster(self):
        self.client.force_authenticate(self._role_user('evac_bhw', UserRole.BARANGAY_HEALTHWORKER))

        response = self.client.post(
            reverse('disaster-list'),
            {'name': 'Unauthorized', 'type': 'Flood', 'status': 'Ongoing'},
            format='json',
        )

        self.assertEqual(response.status_code, 403)

    def test_kagawad_cannot_resolve_an_existing_disaster(self):
        self.client.force_authenticate(self._role_user('evac_kagawad_resolve', UserRole.BARANGAY_KAGAWAD_TANOD))

        response = self.client.patch(
            reverse('disaster-detail', args=[self.disaster.disaster_id]),
            {'status': 'Resolved'},
            format='json',
        )

        self.assertEqual(response.status_code, 403)

    def test_check_in_rejects_household_from_another_barangay(self):
        response = self.client.post(
            reverse('evacuation-record-list'), self._payload(household=self.remote_household), format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)

    def test_check_in_rejects_resolved_disaster(self):
        resolved = Disaster.objects.create(type='Flood', name='Resolved Flood', status='Resolved')
        response = self.client.post(
            reverse('evacuation-record-list'), self._payload(disaster=resolved), format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)

    def test_check_in_rejects_center_at_capacity(self):
        self.center.current_occupancy = self.center.capacity
        self.center.save(update_fields=['current_occupancy'])
        response = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('center', response.json())

    def test_deleting_checked_in_record_reduces_center_occupancy(self):
        response = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(response.status_code, 201, response.json())
        record_id = response.json()['record_id']

        response = self.client.delete(reverse('evacuation-record-detail', args=[record_id]))
        self.assertEqual(response.status_code, 204)
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)

    def test_person_based_occupancy_uses_total_members_and_keeps_checkin_snapshot(self):
        self.center.capacity = 5
        self.center.save(update_fields=['capacity'])
        family = Household.objects.create(
            barangay=self.barangay, household_number='HH-EVAC-FAM',
            head_of_family='Large Family', contact_number='09170000002',
            address='Test address', purok='Purok 1', total_members=4,
            encoded_by=self.secretary,
        )

        created = self.client.post(
            reverse('evacuation-record-list'),
            self._payload(household=family),
            format='json',
        )
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual(created.json()['people_count'], 4)
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 4)

        # Changing household total_members while checked in must not corrupt departure delta.
        Household.objects.filter(pk=family.pk).update(total_members=5)
        departed = self.client.patch(
            reverse('evacuation-record-detail', args=[created.json()['record_id']]),
            {'entry_status': 'Departed'},
            format='json',
        )
        self.assertEqual(departed.status_code, 200, departed.json())
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)

    def test_check_in_rejects_when_household_members_exceed_capacity(self):
        self.center.capacity = 3
        self.center.save(update_fields=['capacity'])
        family = Household.objects.create(
            barangay=self.barangay, household_number='HH-EVAC-CAP',
            head_of_family='Oversize Family', contact_number='09170000003',
            address='Test address', purok='Purok 1', total_members=4,
            encoded_by=self.secretary,
        )

        response = self.client.post(
            reverse('evacuation-record-list'),
            self._payload(household=family),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('center', response.json())
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)

    def test_duplicate_active_check_in_is_blocked_in_api_and_database(self):
        first = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(first.status_code, 201, first.json())

        second = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(second.status_code, 400)
        self.assertIn('household', second.json())

        with self.assertRaises(IntegrityError), transaction.atomic():
            EvacuationRecord.objects.create(
                disaster=self.disaster,
                center=self.center,
                household=self.household,
                entered_at=timezone.now(),
            )

        # Once departed, the household may check in again for the same disaster.
        self.client.patch(
            reverse('evacuation-record-detail', args=[first.json()['record_id']]),
            {'entry_status': 'Departed'},
            format='json',
        )
        re_entry = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(re_entry.status_code, 201, re_entry.json())

    def test_can_depart_record_even_when_center_or_household_is_archived(self):
        created = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(created.status_code, 201, created.json())
        record_id = created.json()['record_id']

        EvacuationCenter.objects.filter(pk=self.center.pk).update(is_archived=True)
        Household.objects.filter(pk=self.household.pk).update(is_archived=True)

        # New check-ins on archived center/household are still refused.
        second_hh = Household.objects.create(
            barangay=self.barangay, household_number='HH-EVAC-NEW',
            head_of_family='New Household', contact_number='09170000009',
            address='Test address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )
        blocked_new = self.client.post(
            reverse('evacuation-record-list'),
            self._payload(household=second_hh),
            format='json',
        )
        self.assertEqual(blocked_new.status_code, 400)

        # Departing the existing open record must succeed and clear occupancy.
        departed = self.client.patch(
            reverse('evacuation-record-detail', args=[record_id]),
            {'entry_status': 'Departed'},
            format='json',
        )
        self.assertEqual(departed.status_code, 200, departed.json())
        self.center.refresh_from_db()
        self.assertEqual(self.center.current_occupancy, 0)

    def test_cannot_archive_center_with_checked_in_records_until_departed(self):
        created = self.client.post(reverse('evacuation-record-list'), self._payload(), format='json')
        self.assertEqual(created.status_code, 201, created.json())

        blocked = self.client.delete(reverse('evacuation-center-detail', args=[self.center.center_id]))
        self.assertEqual(blocked.status_code, 400)
        self.center.refresh_from_db()
        self.assertFalse(self.center.is_archived)

        self.client.patch(
            reverse('evacuation-record-detail', args=[created.json()['record_id']]),
            {'entry_status': 'Departed'},
            format='json',
        )
        allowed = self.client.delete(reverse('evacuation-center-detail', args=[self.center.center_id]))
        self.assertEqual(allowed.status_code, 204)
        self.center.refresh_from_db()
        self.assertTrue(self.center.is_archived)

    def test_cannot_resolve_disaster_with_open_checked_in_records_until_departed(self):
        local_disaster = Disaster.objects.create(
            barangay=self.barangay, type='Flood', name='Barangay Flood', status='Ongoing',
        )
        created = self.client.post(
            reverse('evacuation-record-list'),
            self._payload(disaster=local_disaster),
            format='json',
        )
        self.assertEqual(created.status_code, 201, created.json())

        blocked = self.client.patch(
            reverse('disaster-detail', args=[local_disaster.disaster_id]),
            {'status': 'Resolved'},
            format='json',
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertIn('status', blocked.json())
        local_disaster.refresh_from_db()
        self.assertEqual(local_disaster.status, 'Ongoing')

        self.client.patch(
            reverse('evacuation-record-detail', args=[created.json()['record_id']]),
            {'entry_status': 'Departed'},
            format='json',
        )
        resolved = self.client.patch(
            reverse('disaster-detail', args=[local_disaster.disaster_id]),
            {'status': 'Resolved'},
            format='json',
        )
        self.assertEqual(resolved.status_code, 200, resolved.json())
        local_disaster.refresh_from_db()
        self.assertEqual(local_disaster.status, 'Resolved')


class EvacuationCenterPhotoTests(TestCase):
    """A photo uploaded once must stay attached through later edits.

    The card and the edit form both read ``photo``, so the API has to return a
    URL the SPA can load, and a text-only edit must never drop the stored file.
    """

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)

        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='center_photo_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _photo_upload(self):
        buffer = BytesIO()
        Image.new('RGB', (8, 8), 'red').save(buffer, 'PNG')
        return SimpleUploadedFile('center.png', buffer.getvalue(), content_type='image/png')

    def _create_center(self, **extra):
        payload = {
            'name': 'Photo Center',
            'address': 'Purok 1, Poblacion',
            'capacity': 10,
            'current_occupancy': 0,
        }
        payload.update(extra)
        return self.client.post(reverse('evacuation-center-list'), payload, format='multipart')

    def test_uploaded_photo_is_returned_as_an_absolute_url(self):
        response = self._create_center(photo=self._photo_upload())

        self.assertEqual(response.status_code, 201, response.json())
        photo_url = response.json()['photo']
        self.assertTrue(photo_url.startswith('http'), photo_url)
        self.assertTrue(photo_url.endswith('.png'), photo_url)

    def test_stored_photo_keeps_the_uploaded_bytes(self):
        created = self._create_center(photo=self._photo_upload()).json()
        center = EvacuationCenter.objects.get(pk=created['center_id'])

        with center.photo.open('rb') as stored:
            self.assertEqual(stored.read()[:8], b'\x89PNG\r\n\x1a\n')

    def test_editing_text_fields_keeps_the_stored_photo(self):
        created = self._create_center(photo=self._photo_upload()).json()
        photo_before = EvacuationCenter.objects.get(pk=created['center_id']).photo.name

        response = self.client.patch(
            reverse('evacuation-center-detail', args=[created['center_id']]),
            {'capacity': 42, 'photo_url': ''},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(EvacuationCenter.objects.get(pk=created['center_id']).photo.name, photo_before)
        self.assertEqual(response.json()['photo'], created['photo'])


class EvacuationCenterMapPinTests(TestCase):
    """The map pin on the center form: both coordinates or neither, sane ranges."""

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='pin_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, **overrides):
        payload = {
            'name': 'Pinned Center',
            'address': 'Purok 1, Poblacion',
            'capacity': 50,
            'current_occupancy': 0,
        }
        payload.update(overrides)
        return payload

    def test_a_center_can_be_created_with_map_coordinates(self):
        response = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(latitude='9.622700', longitude='123.918000'),
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['latitude'], '9.622700')
        self.assertEqual(response.json()['longitude'], '123.918000')
        center = EvacuationCenter.objects.get(name='Pinned Center')
        self.assertEqual(str(center.latitude), '9.622700')

    def test_coordinates_can_be_moved_and_cleared(self):
        created = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(latitude='9.622700', longitude='123.918000'),
            format='json',
        ).json()
        url = reverse('evacuation-center-detail', args=[created['center_id']])

        moved = self.client.patch(url, {'latitude': '9.623100', 'longitude': '123.919200'}, format='json')
        self.assertEqual(moved.status_code, 200, moved.json())
        self.assertEqual(moved.json()['latitude'], '9.623100')

        cleared = self.client.patch(url, {'latitude': None, 'longitude': None}, format='json')
        self.assertEqual(cleared.status_code, 200, cleared.json())
        self.assertIsNone(cleared.json()['latitude'])
        self.assertIsNone(cleared.json()['longitude'])

    def test_a_center_without_a_pin_still_saves(self):
        response = self.client.post(reverse('evacuation-center-list'), self._payload(), format='json')

        self.assertEqual(response.status_code, 201, response.json())
        self.assertIsNone(response.json()['latitude'])

    def test_half_a_pin_is_rejected(self):
        latitude_only = self.client.post(
            reverse('evacuation-center-list'), self._payload(latitude='9.622700'), format='json',
        )
        longitude_only = self.client.post(
            reverse('evacuation-center-list'), self._payload(longitude='123.918000'), format='json',
        )

        self.assertEqual(latitude_only.status_code, 400)
        self.assertIn('latitude', latitude_only.json())
        self.assertEqual(longitude_only.status_code, 400)

    def test_out_of_range_coordinates_are_rejected(self):
        bad_latitude = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(latitude='120.000000', longitude='123.918000'),
            format='json',
        )
        bad_longitude = self.client.post(
            reverse('evacuation-center-list'),
            self._payload(latitude='9.622700', longitude='200.000000'),
            format='json',
        )

        self.assertEqual(bad_latitude.status_code, 400)
        self.assertIn('latitude', bad_latitude.json())
        self.assertEqual(bad_longitude.status_code, 400)
        self.assertIn('longitude', bad_longitude.json())


class CrossBarangayEvacuationAndDisasterAuthorizationTests(TestCase):
    """Cross-barangay evacuation records and global Disaster protection."""

    def setUp(self):
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol', contact_number='09171110001',
        )
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09171110002',
        )
        self.cambanac_secretary = User.objects.create_user(
            username='cb_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.cambanac, status=UserStatus.ACTIVE,
        )
        self.cambanac_chair = User.objects.create_user(
            username='cb_chair', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.cambanac, status=UserStatus.ACTIVE,
        )
        self.cambanac_kagawad = User.objects.create_user(
            username='cb_kag', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.cambanac, status=UserStatus.ACTIVE,
        )
        self.poblacion_secretary = User.objects.create_user(
            username='pb_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.mdrrmo = User.objects.create_user(
            username='mdrrmo_dis', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )

        self.cb_household = Household.objects.create(
            barangay=self.cambanac, household_number='HH-CB-001',
            head_of_family='Cambanac Head', contact_number='09170001111',
            address='Purok 1', purok='Purok 1', total_members=2, encoded_by=self.cambanac_secretary,
        )
        self.pb_household = Household.objects.create(
            barangay=self.poblacion, household_number='HH-PB-001',
            head_of_family='Poblacion Head', contact_number='09170002222',
            address='Purok 2', purok='Purok 2', total_members=2, encoded_by=self.poblacion_secretary,
        )
        self.cb_center = EvacuationCenter.objects.create(
            barangay=self.cambanac, name='Cambanac Hall', address='Purok 1',
            capacity=10, current_occupancy=0, status='Active', managed_by=self.cambanac_secretary,
        )
        self.pb_center = EvacuationCenter.objects.create(
            barangay=self.poblacion, name='Poblacion Hall', address='Purok 2',
            capacity=10, current_occupancy=0, status='Active', managed_by=self.poblacion_secretary,
        )
        self.global_disaster = Disaster.objects.create(
            barangay=None, type='Flood', name='Municipal Flood', status='Ongoing',
        )
        self.cb_disaster = Disaster.objects.create(
            barangay=self.cambanac, type='Landslide', name='Cambanac Slide', status='Ongoing',
        )
        self.pb_disaster = Disaster.objects.create(
            barangay=self.poblacion, type='Fire', name='Poblacion Fire', status='Ongoing',
        )
        self.client = APIClient()

    def _record_payload(self, center, household, disaster):
        return {
            'center': str(center.center_id if hasattr(center, 'center_id') else center),
            'household': str(household.household_id if hasattr(household, 'household_id') else household),
            'disaster': str(disaster.disaster_id if hasattr(disaster, 'disaster_id') else disaster),
            'entered_at': timezone.now().isoformat(),
        }

    def test_cannot_create_record_with_other_barangay_center_and_other_barangay_household(self):
        self.client.force_authenticate(self.cambanac_secretary)
        response = self.client.post(
            reverse('evacuation-record-list'),
            self._record_payload(self.pb_center, self.pb_household, self.global_disaster),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.pb_center.refresh_from_db()
        self.assertEqual(self.pb_center.current_occupancy, 0)
        self.assertEqual(EvacuationRecord.objects.count(), 0)

    def test_cannot_create_record_with_other_barangay_center_and_own_household(self):
        self.client.force_authenticate(self.cambanac_kagawad)
        response = self.client.post(
            reverse('evacuation-record-list'),
            self._record_payload(self.pb_center, self.cb_household, self.global_disaster),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.pb_center.refresh_from_db()
        self.assertEqual(self.pb_center.current_occupancy, 0)

    def test_cannot_create_record_with_other_barangay_disaster(self):
        self.client.force_authenticate(self.cambanac_secretary)
        response = self.client.post(
            reverse('evacuation-record-list'),
            self._record_payload(self.cb_center, self.cb_household, self.pb_disaster),
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('disaster', response.json())
        self.cb_center.refresh_from_db()
        self.assertEqual(self.cb_center.current_occupancy, 0)

    def test_guessed_uuids_for_evacuation_record_are_rejected(self):
        self.client.force_authenticate(self.cambanac_secretary)
        response = self.client.post(
            reverse('evacuation-record-list'),
            self._record_payload(uuid.uuid4(), uuid.uuid4(), uuid.uuid4()),
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_modify_or_move_record_to_other_barangay(self):
        pb_record = EvacuationRecord.objects.create(
            disaster=self.global_disaster, center=self.pb_center, household=self.pb_household,
            entered_at=timezone.now(),
        )
        cb_record = EvacuationRecord.objects.create(
            disaster=self.global_disaster, center=self.cb_center, household=self.cb_household,
            entered_at=timezone.now(),
        )
        self.cb_center.current_occupancy = 1
        self.cb_center.save(update_fields=['current_occupancy'])

        self.client.force_authenticate(self.cambanac_secretary)
        # Direct access to another barangay's record UUID is blocked.
        self.assertEqual(
            self.client.patch(
                reverse('evacuation-record-detail', args=[pb_record.record_id]),
                {'entry_status': 'Departed'},
                format='json',
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(reverse('evacuation-record-detail', args=[pb_record.record_id])).status_code,
            404,
        )

        # Updating own record to point into another barangay is blocked.
        move_attempt = self.client.patch(
            reverse('evacuation-record-detail', args=[cb_record.record_id]),
            {
                'center': str(self.pb_center.center_id),
                'household': str(self.pb_household.household_id),
            },
            format='json',
        )
        self.assertEqual(move_attempt.status_code, 400)
        self.cb_center.refresh_from_db()
        self.pb_center.refresh_from_db()
        self.assertEqual(self.cb_center.current_occupancy, 1)
        self.assertEqual(self.pb_center.current_occupancy, 0)

        # Moving own record onto another barangay's disaster is also blocked.
        disaster_swap = self.client.patch(
            reverse('evacuation-record-detail', args=[cb_record.record_id]),
            {'disaster': str(self.pb_disaster.disaster_id)},
            format='json',
        )
        self.assertEqual(disaster_swap.status_code, 400)

    def test_barangay_official_cannot_create_global_or_other_barangay_disaster(self):
        self.client.force_authenticate(self.cambanac_secretary)

        other = self.client.post(
            reverse('disaster-list'),
            {'name': 'Tampered', 'type': 'Flood', 'barangay': str(self.poblacion.barangay_id)},
            format='json',
        )
        self.assertEqual(other.status_code, 400)

        null_attempt = self.client.post(
            reverse('disaster-list'),
            {'name': 'Global Attempt', 'type': 'Flood', 'barangay': None},
            format='json',
        )
        self.assertEqual(null_attempt.status_code, 400)

        own = self.client.post(
            reverse('disaster-list'),
            {'name': 'Local Storm', 'type': 'Flood'},
            format='json',
        )
        self.assertEqual(own.status_code, 201, own.json())
        self.assertEqual(own.json()['barangay'], str(self.cambanac.barangay_id))

    def test_barangay_official_cannot_update_resolve_or_delete_global_or_other_disaster(self):
        for actor in (self.cambanac_secretary, self.cambanac_chair):
            self.client.force_authenticate(actor)
            # Global disaster cannot be resolved or modified by barangay staff.
            self.assertEqual(
                self.client.patch(
                    reverse('disaster-detail', args=[self.global_disaster.disaster_id]),
                    {'status': 'Resolved'},
                    format='json',
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.delete(
                    reverse('disaster-detail', args=[self.global_disaster.disaster_id]),
                ).status_code,
                403,
            )
            # Other barangay's disaster is invisible and unmodifiable.
            self.assertEqual(
                self.client.get(
                    reverse('disaster-detail', args=[self.pb_disaster.disaster_id]),
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.patch(
                    reverse('disaster-detail', args=[self.pb_disaster.disaster_id]),
                    {'status': 'Resolved'},
                    format='json',
                ).status_code,
                404,
            )

        self.global_disaster.refresh_from_db()
        self.pb_disaster.refresh_from_db()
        self.assertEqual(self.global_disaster.status, 'Ongoing')
        self.assertEqual(self.pb_disaster.status, 'Ongoing')

    def test_barangay_chair_can_resolve_own_disaster_and_mdrrmo_manages_global(self):
        self.client.force_authenticate(self.cambanac_chair)
        own_resolve = self.client.patch(
            reverse('disaster-detail', args=[self.cb_disaster.disaster_id]),
            {'status': 'Resolved'},
            format='json',
        )
        self.assertEqual(own_resolve.status_code, 200, own_resolve.json())
        self.cb_disaster.refresh_from_db()
        self.assertEqual(self.cb_disaster.status, 'Resolved')
        self.assertIsNotNone(self.cb_disaster.resolved_at)

        self.client.force_authenticate(self.mdrrmo)
        global_create = self.client.post(
            reverse('disaster-list'),
            {'name': 'Municipal Typhoon', 'type': 'Storm Surge'},
            format='json',
        )
        self.assertEqual(global_create.status_code, 201, global_create.json())
        self.assertIsNone(global_create.json()['barangay'])

        global_resolve = self.client.patch(
            reverse('disaster-detail', args=[self.global_disaster.disaster_id]),
            {'status': 'Resolved'},
            format='json',
        )
        self.assertEqual(global_resolve.status_code, 200, global_resolve.json())

        # Hard-delete stays disabled even for MDRRMO.
        self.assertEqual(
            self.client.delete(
                reverse('disaster-detail', args=[self.global_disaster.disaster_id]),
            ).status_code,
            403,
        )
        self.assertTrue(Disaster.objects.filter(pk=self.global_disaster.disaster_id).exists())


class DisasterImpactReadAccessTests(TestCase):
    """Barangay staff accounts must be able to read a resolved disaster in full,
    including the damage log submitted for it."""

    def setUp(self):
        self.poblacion = Barangay.objects.create(
            name='Poblacion Impact', municipality='Baclayon', province='Bohol', contact_number='09171110011',
        )
        self.cambanac = Barangay.objects.create(
            name='Cambanac Impact', municipality='Baclayon', province='Bohol', contact_number='09171110012',
        )
        self.secretary = User.objects.create_user(
            username='ia_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.chair = User.objects.create_user(
            username='ia_chair', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.kagawad = User.objects.create_user(
            username='ia_kag', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.healthworker = User.objects.create_user(
            username='ia_bhw', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.mdrrmo = User.objects.create_user(
            username='ia_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )
        self.remote_secretary = User.objects.create_user(
            username='ia_remote', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.cambanac, status=UserStatus.ACTIVE,
        )

        self.barangay_disaster = Disaster.objects.create(
            barangay=self.poblacion, type='Flood', name='Poblacion Flood',
            status='Resolved', resolved_at=timezone.now(),
        )
        self.municipal_disaster = Disaster.objects.create(
            barangay=None, type='Flood', name='Municipal Flood',
            status='Resolved', resolved_at=timezone.now(),
        )
        self.barangay_impact = DisasterImpact.objects.create(
            disaster=self.barangay_disaster, logged_by=self.secretary,
            people_affected=40, deceased=1, infrastructure_damage='Bridge washed out',
        )
        self.municipal_impact = DisasterImpact.objects.create(
            disaster=self.municipal_disaster, logged_by=self.mdrrmo,
            people_affected=90, houses_destroyed=3,
        )
        self.client = APIClient()

    def _url(self, disaster):
        return reverse('disaster-impact', args=[disaster.disaster_id])

    def test_every_staff_role_reads_the_full_damage_log_of_their_barangay(self):
        for user in (self.secretary, self.chair, self.kagawad, self.healthworker):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                response = self.client.get(self._url(self.barangay_disaster))
                self.assertEqual(response.status_code, 200, response.json())
                self.assertEqual(response.json()['people_affected'], 40)
                self.assertEqual(response.json()['deceased'], 1)
                self.assertEqual(response.json()['infrastructure_damage'], 'Bridge washed out')
                self.assertTrue(response.json()['logged_by_name'])

    def test_barangay_staff_read_a_municipality_wide_damage_log(self):
        for user in (self.secretary, self.kagawad, self.healthworker, self.mdrrmo):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                response = self.client.get(self._url(self.municipal_disaster))
                self.assertEqual(response.status_code, 200, response.json())
                self.assertEqual(response.json()['people_affected'], 90)

    def test_a_disaster_outside_the_requesters_barangay_stays_hidden(self):
        self.client.force_authenticate(self.remote_secretary)
        self.assertEqual(self.client.get(self._url(self.barangay_disaster)).status_code, 404)

    def test_read_only_roles_cannot_write_a_damage_log(self):
        payload = {'people_affected': 55}
        for user in (self.kagawad, self.healthworker):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                response = self.client.put(self._url(self.barangay_disaster), payload, format='json')
                self.assertEqual(response.status_code, 403)

    def test_a_secretary_cannot_write_a_municipality_wide_damage_log(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.put(self._url(self.municipal_disaster), {'people_affected': 99}, format='json')
        self.assertEqual(response.status_code, 403)
        self.municipal_impact.refresh_from_db()
        self.assertEqual(self.municipal_impact.people_affected, 90)
