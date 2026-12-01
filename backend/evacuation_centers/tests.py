from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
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
