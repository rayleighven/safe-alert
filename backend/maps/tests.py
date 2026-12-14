from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from core.choices import UserRole, UserStatus
from core.models import Barangay

from .models import HazardMap


class HazardMapManagementPermissionTests(TestCase):
    """The BDRRMC Chairperson keeps the barangay's hazard maps current.

    Archiving stays with the Barangay Secretary; every other role is read-only.
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='map_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.chairperson = User.objects.create_user(
            username='map_chairperson', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BDRRMC_CHAIRPERSON, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.kagawad = User.objects.create_user(
            username='map_kagawad', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.hazard_map = HazardMap.objects.create(
            barangay=self.barangay, map_title='Flood map', hazard_type='Flood',
            source='PHIVOLCS', map_url='https://example.com/flood', uploaded_by=self.secretary,
        )
        self.client = APIClient()

    def _payload(self, **overrides):
        data = {
            'map_title': 'Landslide map',
            'hazard_type': 'Landslide',
            'source': 'PHIVOLCS',
            'map_url': 'https://example.com/landslide',
        }
        data.update(overrides)
        return data

    def test_chairperson_can_create_and_edit_maps(self):
        self.client.force_authenticate(self.chairperson)

        created = self.client.post(reverse('hazard-map-list'), self._payload(), format='json')
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual(created.json()['barangay'], str(self.barangay.barangay_id))
        self.assertEqual(created.json()['uploaded_by'], str(self.chairperson.user_id))

        updated = self.client.patch(
            reverse('hazard-map-detail', args=[created.json()['map_id']]),
            {'map_title': 'Landslide map (updated)'},
            format='json',
        )
        self.assertEqual(updated.status_code, 200, updated.json())
        self.assertEqual(updated.json()['map_title'], 'Landslide map (updated)')

    def test_chairperson_cannot_archive_maps(self):
        self.client.force_authenticate(self.chairperson)

        response = self.client.delete(reverse('hazard-map-detail', args=[self.hazard_map.map_id]))

        self.assertEqual(response.status_code, 403)
        self.hazard_map.refresh_from_db()
        self.assertFalse(self.hazard_map.is_archived)

    def test_the_other_hazard_type_is_accepted(self):
        self.client.force_authenticate(self.secretary)

        response = self.client.post(
            reverse('hazard-map-list'),
            self._payload(hazard_type='Other', map_title='Tsunami escape route'),
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['hazard_type'], 'Other')

    def test_kagawad_is_still_read_only(self):
        self.client.force_authenticate(self.kagawad)

        created = self.client.post(reverse('hazard-map-list'), self._payload(), format='json')
        updated = self.client.patch(
            reverse('hazard-map-detail', args=[self.hazard_map.map_id]),
            {'map_title': 'Changed'},
            format='json',
        )

        self.assertEqual(created.status_code, 403)
        self.assertEqual(updated.status_code, 403)


class HazardMapBarangayScopingTests(TestCase):
    """The MDRRMO Officer picks a barangay before the list shows any maps."""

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
            username='map_scope_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.mdrrmo = User.objects.create_user(
            username='map_scope_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )
        HazardMap.objects.create(
            barangay=self.poblacion, map_title='Poblacion flood map', hazard_type='Flood',
            source='PHIVOLCS', map_url='https://example.com/pob', uploaded_by=self.secretary,
        )
        HazardMap.objects.create(
            barangay=self.cambanac, map_title='Cambanac flood map', hazard_type='Flood',
            source='PHIVOLCS', map_url='https://example.com/cam', uploaded_by=self.secretary,
        )
        self.client = APIClient()

    def _titles(self, user, params=None):
        self.client.force_authenticate(user)
        response = self.client.get(reverse('hazard-map-list'), params or {})
        rows = response.json()
        if isinstance(rows, dict):
            rows = rows.get('results', [])
        return response, [row['map_title'] for row in rows]

    def test_mdrrmo_can_scope_maps_to_one_barangay(self):
        response, titles = self._titles(self.mdrrmo, {'barangay': str(self.cambanac.barangay_id)})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(titles, ['Cambanac flood map'])

    def test_mdrrmo_without_a_barangay_sees_both(self):
        _response, titles = self._titles(self.mdrrmo)

        self.assertEqual(sorted(titles), ['Cambanac flood map', 'Poblacion flood map'])

    def test_other_roles_cannot_use_the_barangay_parameter(self):
        _response, titles = self._titles(self.secretary, {'barangay': str(self.cambanac.barangay_id)})

        self.assertEqual(titles, ['Poblacion flood map'])

    def test_an_invalid_barangay_parameter_is_rejected(self):
        response, _titles_result = self._titles(self.mdrrmo, {'barangay': 'not-a-uuid'})

        self.assertEqual(response.status_code, 400)
        self.assertIn('barangay', response.json())
