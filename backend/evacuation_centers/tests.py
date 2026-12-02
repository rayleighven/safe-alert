import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from core.choices import UserRole, UserStatus
from core.models import Barangay, Disaster
from households.models import Household

from .models import EvacuationCenter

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
        rows = response.json()
        return response, [row['name'] for row in rows] if isinstance(rows, list) else []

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

