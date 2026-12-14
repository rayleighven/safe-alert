from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from core.choices import UserRole, UserStatus
from core.models import Barangay
from households.models import Household

from .pdf_utils import (
    BACLAYON_LOGO,
    BARANGAY_LOGOS,
    MDRRMO_LOGO,
    build_pdf_report,
)


class ReportHeaderTests(SimpleTestCase):
    HEADERS = ['Household #', 'Head of Family']
    ROWS = [['HH-001', 'Juan Dela Cruz']]

    def _build(self, barangay=None, is_mdrrmo=False):
        return build_pdf_report(
            title='Household Report',
            subtitle='',
            headers=self.HEADERS,
            rows=self.ROWS,
            generated_by='Test User',
            barangay=barangay,
            is_mdrrmo=is_mdrrmo,
        )

    def test_required_logo_assets_are_packaged_with_the_reports_app(self):
        for path in (*BARANGAY_LOGOS.values(), MDRRMO_LOGO, BACLAYON_LOGO):
            self.assertTrue(path.exists(), path)

    def test_barangay_report_includes_both_seals_and_builds(self):
        buffer = self._build(SimpleNamespace(name='Poblacion'))
        content = buffer.read()

        self.assertTrue(content.startswith(b'%PDF'))
        self.assertGreater(len(content), 10_000)

    def test_cambanac_report_builds(self):
        buffer = self._build(SimpleNamespace(name='Cambanac'))
        self.assertTrue(buffer.read().startswith(b'%PDF'))

    def test_mdrrmo_report_uses_the_mdrrmo_header_and_builds(self):
        buffer = self._build(barangay=None, is_mdrrmo=True)
        self.assertTrue(buffer.read().startswith(b'%PDF'))

    def test_unknown_barangay_still_renders(self):
        buffer = self._build(SimpleNamespace(name='Future Barangay'))
        self.assertTrue(buffer.read().startswith(b'%PDF'))

class ReportFiltersTests(TestCase):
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
            username='report_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, status=UserStatus.ACTIVE,
        )
        self.secretary = User.objects.create_user(
            username='report_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.pob_household = Household.objects.create(
            barangay=self.poblacion, household_number='HH-POB-00001',
            head_of_family='Poblacion Head', contact_number='09170000001',
            address='Poblacion', purok='Purok 1', total_members=3,
            encoded_by=self.secretary, evacuation_priority='High',
        )
        self.cam_household = Household.objects.create(
            barangay=self.cambanac, household_number='HH-CAM-00001',
            head_of_family='Cambanac Head', contact_number='09170000002',
            address='Cambanac', purok='Purok 2', total_members=4,
            encoded_by=self.secretary, evacuation_priority='Low',
        )
        self.client = APIClient()

    def _report(self, user, params=None):
        self.client.force_authenticate(user)
        with patch('reports.views.build_pdf_report') as build:
            build.return_value = BytesIO(b'%PDF-1.4 test')
            response = self.client.get(reverse('household-report'), params or {})
        return response, build

    def test_mdrrmo_can_print_one_barangay_with_names_and_puroks(self):
        response, build = self._report(self.mdrrmo, {
            'barangay': str(self.poblacion.barangay_id),
            'layout': 'names',
        })

        self.assertEqual(response.status_code, 200)
        kwargs = build.call_args.kwargs
        self.assertEqual(kwargs['headers'], ['Head of Family', 'Purok'])
        self.assertEqual(kwargs['rows'], [['Poblacion Head', 'Purok 1']])
        self.assertEqual(kwargs['barangay'], self.poblacion)
        self.assertFalse(kwargs['is_mdrrmo'])

    def test_mdrrmo_without_a_barangay_prints_all_barangays(self):
        response, build = self._report(self.mdrrmo, {'layout': 'names'})

        self.assertEqual(response.status_code, 200)
        kwargs = build.call_args.kwargs
        self.assertEqual(kwargs['barangay'], None)
        self.assertTrue(kwargs['is_mdrrmo'])
        self.assertEqual(
            {row[0] for row in kwargs['rows']},
            {'Poblacion Head', 'Cambanac Head'},
        )

    def test_barangay_secretary_cannot_switch_to_another_barangay(self):
        response, build = self._report(self.secretary, {
            'barangay': str(self.cambanac.barangay_id),
            'layout': 'names',
        })

        self.assertEqual(response.status_code, 200)
        kwargs = build.call_args.kwargs
        self.assertEqual(kwargs['barangay'], self.poblacion)
        self.assertEqual(
            [row[0] for row in kwargs['rows']],
            ['Poblacion Head'],
        )

    def test_invalid_layout_and_barangay_are_rejected(self):
        self.client.force_authenticate(self.mdrrmo)

        layout = self.client.get(reverse('household-report'), {'layout': 'unknown'})
        barangay = self.client.get(reverse('household-report'), {'barangay': 'not-a-uuid'})

        self.assertEqual(layout.status_code, 400)
        self.assertIn('layout', layout.json())
        self.assertEqual(barangay.status_code, 400)
        self.assertIn('barangay', barangay.json())
