from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from core.choices import UserRole, UserStatus
from core.models import Barangay

from .models import Household, HouseholdMember


class BDRRMCChairpersonHouseholdAccessTests(TestCase):
    """
    Regression coverage for the fix allowing BDRRMC Chairperson read-only
    access to Households (previously missing from HouseholdPermission's
    SAFE_METHODS allow-list, causing a 403 on all household reads).
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='chairperson_test_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.chairperson = User.objects.create_user(
            username='chairperson_test_user',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.household = Household.objects.create(
            barangay=self.barangay,
            household_number='HH-CHAIR-001',
            head_of_family='Juan Dela Cruz',
            contact_number='09170000000',
            address='123 Test St.',
            purok='Purok 1',
            total_members=4,
            encoded_by=self.secretary,
        )
        self.client = APIClient()

    def test_chairperson_can_list_households(self):
        self.client.force_authenticate(self.chairperson)
        response = self.client.get(reverse('household-list'))
        self.assertEqual(response.status_code, 200)
        household_numbers = {item['household_number'] for item in response.json()}
        self.assertIn('HH-CHAIR-001', household_numbers)

    def test_chairperson_can_view_household_detail(self):
        self.client.force_authenticate(self.chairperson)
        response = self.client.get(reverse('household-detail', args=[self.household.household_id]))
        self.assertEqual(response.status_code, 200)

    def test_chairperson_cannot_create_household(self):
        self.client.force_authenticate(self.chairperson)
        response = self.client.post(reverse('household-list'), {
            'household_number': 'HH-CHAIR-002',
            'head_of_family': 'Maria Santos',
            'contact_number': '09171111111',
            'address': '456 Test St.',
            'purok': 'Purok 2',
            'total_members': 2,
        })
        self.assertEqual(response.status_code, 403)

    def test_chairperson_cannot_update_household(self):
        self.client.force_authenticate(self.chairperson)
        response = self.client.patch(
            reverse('household-detail', args=[self.household.household_id]),
            {'head_of_family': 'Changed Name'},
            format='json',
        )
        self.assertEqual(response.status_code, 403)


class NestedHouseholdBarangayScopeTests(TestCase):
    def setUp(self):
        self.local = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.remote = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='nested_scope_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.local,
            status=UserStatus.ACTIVE,
        )
        self.remote_secretary = User.objects.create_user(
            username='nested_scope_remote_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.remote,
            status=UserStatus.ACTIVE,
        )
        self.remote_household = Household.objects.create(
            barangay=self.remote, household_number='HH-REMOTE-001',
            head_of_family='Remote Household', contact_number='09170000000',
            address='Remote address', purok='Purok 1', total_members=1,
            encoded_by=self.remote_secretary,
        )
        self.remote_member = HouseholdMember.objects.create(
            household=self.remote_household, full_name='Remote Member', age=30,
            sex='Male', relationship='Head',
        )
        self.client = APIClient()

    def test_secretary_cannot_list_members_through_another_barangays_household(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.get(reverse(
            'household-members-list', args=[self.remote_household.household_id],
        ))
        self.assertEqual(response.status_code, 403)

    def test_secretary_cannot_list_assessments_through_another_barangays_household(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.get(reverse(
            'household-vulnerability-list', args=[self.remote_household.household_id],
        ))
        self.assertEqual(response.status_code, 403)

    def test_secretary_cannot_add_member_to_another_barangays_household(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.post(
            reverse('household-members-list', args=[self.remote_household.household_id]),
            {
                'full_name': 'Unauthorized Member',
                'birth_date': '2010-01-01',
                'age': 20,
                'sex': 'Female',
                'relationship': 'Child',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.remote_household.members.filter(full_name='Unauthorized Member').exists())

    def test_secretary_cannot_update_member_through_another_barangays_household(self):
        self.client.force_authenticate(self.secretary)
        response = self.client.patch(
            reverse('household-members-detail', args=[self.remote_household.household_id, self.remote_member.member_id]),
            {'full_name': 'Changed by unauthorized secretary'},
            format='json',
        )
        self.assertEqual(response.status_code, 403)
        self.remote_member.refresh_from_db()
        self.assertEqual(self.remote_member.full_name, 'Remote Member')

    def test_mdrrmo_can_still_read_households_across_barangays(self):
        mdrrmo = User.objects.create_user(
            username='nested_scope_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )
        self.client.force_authenticate(mdrrmo)
        response = self.client.get(reverse(
            'household-members-list', args=[self.remote_household.household_id],
        ))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)


class HouseholdMemberCountTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='member_count_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.household = Household.objects.create(
            barangay=self.barangay, household_number='HH-COUNT-001',
            head_of_family='Count Household', contact_number='09170000000',
            address='Test address', purok='Purok 1', total_members=0,
            encoded_by=self.secretary,
        )

    def test_member_create_and_archive_keep_total_members_in_sync(self):
        member = HouseholdMember.objects.create(
            household=self.household, full_name='Member One', age=30,
            sex='Male', relationship='Head',
        )
        self.household.refresh_from_db()
        self.assertEqual(self.household.total_members, 1)

        member.is_archived = True
        member.save(update_fields=['is_archived'])
        self.household.refresh_from_db()
        self.assertEqual(self.household.total_members, 0)

    def test_member_hard_delete_keeps_total_members_in_sync(self):
        member = HouseholdMember.objects.create(
            household=self.household, full_name='Member One', age=30,
            sex='Male', relationship='Head',
        )
        member.delete()
        self.household.refresh_from_db()
        self.assertEqual(self.household.total_members, 0)
