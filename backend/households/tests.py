from datetime import date
import io
from pathlib import Path
from unittest.mock import patch
import zipfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuditLog, User
from core.choices import UserRole, UserStatus
from core.models import Barangay

from .models import Household, HouseholdMember

FIXTURES = Path(__file__).resolve().parent / 'tests_data'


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
        household_numbers = {item['household_number'] for item in response.json()['results']}
        self.assertIn('HH-CHAIR-001', household_numbers)

    def test_chairperson_can_view_household_detail(self):
        self.client.force_authenticate(self.chairperson)
        response = self.client.get(reverse('household-detail', args=[self.household.household_id]))
        self.assertEqual(response.status_code, 200)

    def test_chairperson_can_view_the_household_member_list(self):
        HouseholdMember.objects.create(
            household=self.household, full_name='Ana Dela Cruz', age=12,
            sex='Female', relationship='Child',
        )
        self.client.force_authenticate(self.chairperson)

        response = self.client.get(reverse('household-members-list', args=[self.household.household_id]))

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual([member['full_name'] for member in response.json()['results']], ['Ana Dela Cruz'])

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
        self.assertEqual(len(response.json()['results']), 1)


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


class RbiExcelImportTests(TestCase):
    """A Barangay Secretary turns an RBI workbook into household records.

    The fixtures in ``tests_data`` were produced with a real spreadsheet
    library and follow the DILG form layouts: the official Form A (household
    block above a member table), a flattened one-row-per-resident sheet with
    Filipino headers, numbered member column groups, and a plain CSV export.
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion',
            municipality='Baclayon',
            province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='rbi_import_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.kagawad = User.objects.create_user(
            username='rbi_import_kagawad',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_KAGAWAD_TANOD,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    # -- helpers -----------------------------------------------------------

    def _import(self, fixture, commit=False, upload=None):
        path = FIXTURES / fixture
        payload = {'file': upload or SimpleUploadedFile(fixture, path.read_bytes())}
        if commit:
            payload['commit'] = 'true'
        return self.client.post(reverse('household-import-rbi'), payload, format='multipart')

    def _members_by_name(self, household_payload):
        return {member['full_name']: member for member in household_payload['members']}

    # -- dry run -----------------------------------------------------------

    def test_dry_run_reads_the_official_form_a_without_saving(self):
        response = self._import('rbi_form_a.xlsx')

        self.assertEqual(response.status_code, 200, response.json())
        body = response.json()
        self.assertEqual(body['summary']['households'], 2)
        self.assertEqual(body['summary']['members'], 6)
        self.assertEqual(body['summary']['errors'], 0)
        self.assertEqual(Household.objects.count(), 0)
        self.assertEqual(HouseholdMember.objects.count(), 0)
        self.assertFalse(AuditLog.objects.exists())

        first, second = body['households']
        self.assertEqual(first['household_number'], 'HH-0001')
        self.assertEqual(first['head_of_family'], 'Dela Cruz, Juan S.')
        self.assertEqual(first['address'], 'Purok 1, Poblacion, Baclayon')
        self.assertEqual(first['purok'], 'Purok 1')  # read out of the address
        self.assertEqual(first['member_count'], 4)

        head = self._members_by_name(first)['Juan Santos Dela Cruz']
        self.assertEqual(head['relationship'], 'Head of Family')
        self.assertEqual(head['sex'], 'Male')
        self.assertEqual(head['birth_date'], '1985-03-14')
        self.assertEqual(head['age'], HouseholdMember.age_on(date(1985, 3, 14)))
        self.assertEqual(head['occupation'], 'Fisherman')
        self.assertFalse(head['is_senior_citizen'])

        # A birth date written as text is understood too, and children are flagged.
        spouse = self._members_by_name(first)['Maria Reyes Dela Cruz']
        self.assertEqual(spouse['birth_date'], '1987-04-22')
        self.assertEqual(spouse['relationship'], 'Spouse')
        child = self._members_by_name(first)['Jose Santos Dela Cruz']
        self.assertEqual(child['is_child'], HouseholdMember.age_on(date(2010, 7, 1)) < 18)

        # The second household block sits inside the same sheet; its address
        # must not leak from the first household.
        self.assertEqual(second['household_number'], 'HH-0002')
        self.assertEqual(second['address'], 'Purok 2, Poblacion, Baclayon')
        self.assertEqual(second['purok'], 'Purok 2')
        wife = self._members_by_name(second)['Luz Cruz Reyes']
        self.assertEqual(wife['relationship'], 'Spouse')
        self.assertIsNone(wife['birth_date'])
        self.assertEqual(wife['age'], 48)

    def test_commit_creates_households_members_and_audit_entries(self):
        response = self._import('rbi_form_a.xlsx', commit=True)

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['created'], {'households': 2, 'members': 6})

        household = Household.objects.get(household_number='HH-0001')
        self.assertEqual(household.barangay, self.barangay)
        self.assertEqual(household.encoded_by, self.secretary)
        self.assertEqual(household.total_members, 4)
        self.assertEqual(household.purok, 'Purok 1')
        self.assertEqual(household.members.count(), 4)

        head = household.members.get(full_name='Juan Santos Dela Cruz')
        self.assertEqual(head.birth_date, date(1985, 3, 14))
        self.assertEqual(head.age, HouseholdMember.age_on(date(1985, 3, 14)))
        self.assertEqual(head.sex, 'Male')
        self.assertEqual(head.relationship, 'Head of Family')
        self.assertEqual(head.occupation, 'Fisherman')

        self.assertEqual(
            AuditLog.objects.filter(user=self.secretary, table_affected='households').count(),
            2,
        )

    def test_filipino_headers_and_sector_flags(self):
        response = self._import('rbi_flattened.xlsx')

        self.assertEqual(response.status_code, 200, response.json())
        body = response.json()
        self.assertEqual(body['summary']['households'], 2)
        self.assertEqual(body['summary']['members'], 5)
        self.assertIn('Katayuang Sibil', body['summary']['ignored_columns'])

        first = body['households'][0]
        self.assertEqual(first['household_number'], 'POB-1001')
        self.assertEqual(first['head_of_family'], 'Ramon Bautista Santos')
        self.assertEqual(first['purok'], 'Purok 3')
        members = self._members_by_name(first)
        self.assertEqual(members['Ramon Bautista Santos']['sex'], 'Male')
        self.assertEqual(members['Elena Diaz Santos']['sex'], 'Female')
        self.assertEqual(members['Elena Diaz Santos']['relationship'], 'Spouse')
        self.assertTrue(members['Elena Diaz Santos']['is_pregnant'])
        self.assertEqual(members['Mark Diaz Santos']['relationship'], 'Child')

        second = self._members_by_name(body['households'][1])
        self.assertEqual(second['Tomas Cruz Villamor']['age'], 67)
        self.assertTrue(second['Tomas Cruz Villamor']['is_senior_citizen'])
        self.assertTrue(second['Tomas Cruz Villamor']['is_pwd'])

    def test_side_by_side_member_columns(self):
        response = self._import('rbi_side_by_side.xlsx')

        self.assertEqual(response.status_code, 200, response.json())
        first, second = response.json()['households']
        self.assertEqual(first['household_number'], 'CAM-2001')
        self.assertEqual(first['member_count'], 2)
        self.assertEqual(
            [member['relationship'] for member in first['members']],
            ['Head of Family', 'Spouse'],
        )
        self.assertEqual(second['member_count'], 1)

    def test_csv_export_is_accepted(self):
        response = self._import('rbi_registry.csv')

        self.assertEqual(response.status_code, 200, response.json())
        household = response.json()['households'][0]
        self.assertEqual(household['household_number'], 'CSV-3001')
        self.assertEqual(household['member_count'], 2)
        self.assertIn('Celia Perez', self._members_by_name(household))

    def test_unreadable_rows_are_reported_with_their_row_numbers(self):
        response = self._import('rbi_problems.xlsx')

        self.assertEqual(response.status_code, 200, response.json())
        body = response.json()
        self.assertEqual(body['summary']['errors'], 2)
        self.assertEqual(body['summary']['members'], 2)
        rows = sorted(issue['row'] for issue in body['issues'] if issue['level'] == 'error')
        self.assertEqual(rows, [3, 4])
        messages = ' '.join(issue['message'] for issue in body['issues'])
        self.assertIn('Ben Reyes', messages)
        self.assertIn('Cita Reyes', messages)

    # -- commit edge cases -------------------------------------------------

    def test_existing_household_number_is_skipped_not_overwritten(self):
        Household.objects.create(
            barangay=self.barangay,
            household_number='HH-0001',
            head_of_family='Existing Household',
            contact_number='09170000000',
            address='Existing address',
            purok='Purok 9',
            total_members=1,
            encoded_by=self.secretary,
        )

        response = self._import('rbi_form_a.xlsx', commit=True)

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['created'], {'households': 1, 'members': 2})
        self.assertEqual(Household.objects.get(household_number='HH-0001').head_of_family, 'Existing Household')
        warnings = ' '.join(issue['message'] for issue in response.json()['issues'] if issue['level'] == 'warning')
        self.assertIn('HH-0001', warnings)

    def test_missing_household_numbers_are_generated(self):
        response = self._import('rbi_no_numbers.csv', commit=True)

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()['summary']['generated_numbers'], 2)
        numbers = set(Household.objects.values_list('household_number', flat=True))
        self.assertEqual(numbers, {'HH-POB-00001', 'HH-POB-00002'})

    # -- refusals ----------------------------------------------------------

    def test_only_the_barangay_secretary_can_import(self):
        self.client.force_authenticate(self.kagawad)

        response = self._import('rbi_form_a.xlsx')

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Household.objects.count(), 0)

    def test_a_file_that_is_not_a_workbook_is_rejected(self):
        upload = SimpleUploadedFile('registry.xlsx', b'this is not a workbook', content_type='application/vnd.ms-excel')

        response = self._import('registry.xlsx', upload=upload)

        self.assertEqual(response.status_code, 400)
        self.assertIn('file', response.json())

    def test_old_xls_files_get_a_clear_message(self):
        upload = SimpleUploadedFile('registry.xls', b'\xd0\xcf\x11\xe0fake', content_type='application/vnd.ms-excel')

        response = self._import('registry.xls', upload=upload)

        self.assertEqual(response.status_code, 400)
        self.assertIn('save it as .xlsx', response.json()['file'][0])


class SpreadsheetUploadSafetyTests(TestCase):
    """Bound XLSX archive expansion, XML parsing, row/cell counts, and columns."""

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='xlsx_safety_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    @staticmethod
    def _build_xlsx(sheet_xml, workbook_xml=None, rels_xml=None, extra_files=None):
        buf = io.BytesIO()
        wb = workbook_xml or (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            b'<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>'
            b'</workbook>'
        )
        rels = rels_xml or (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            b'<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
            b'</Relationships>'
        )
        with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('xl/workbook.xml', wb)
            zf.writestr('xl/_rels/workbook.xml.rels', rels)
            zf.writestr('xl/worksheets/sheet1.xml', sheet_xml)
            for name, payload in (extra_files or {}).items():
                zf.writestr(name, payload)
        return buf.getvalue()

    def _upload(self, content, name='upload.xlsx'):
        upload = SimpleUploadedFile(name, content, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        return self.client.post(reverse('household-import-rbi'), {'file': upload}, format='multipart')

    def test_excessive_column_reference_is_rejected_without_allocation(self):
        sheet_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<sheetData><row r="1">'
            b'<c r="XFD1" t="inlineStr"><is><t>Boom</t></is></c>'
            b'</row></sheetData></worksheet>'
        )
        response = self._upload(self._build_xlsx(sheet_xml))
        self.assertEqual(response.status_code, 400)
        self.assertIn('columns', response.json()['file'][0].lower())

    def test_huge_column_letters_are_rejected_before_index_math(self):
        sheet_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<sheetData><row r="1">'
            b'<c r="ZZZZZZ1" t="inlineStr"><is><t>Boom</t></is></c>'
            b'</row></sheetData></worksheet>'
        )
        response = self._upload(self._build_xlsx(sheet_xml))
        self.assertEqual(response.status_code, 400)
        self.assertIn('file', response.json())

    def test_highly_compressed_archive_entry_is_rejected(self):
        # 300 KB of repeated spaces inside a comment compresses to < 1 KB (ratio > 300:1).
        padding = b' ' * (300 * 1024)
        sheet_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<!--' + padding + b'-->'
            b'<sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Ok</t></is></c></row></sheetData>'
            b'</worksheet>'
        )
        response = self._upload(self._build_xlsx(sheet_xml))
        self.assertEqual(response.status_code, 400)
        self.assertIn('compression ratio', response.json()['file'][0].lower())

    def test_oversized_uncompressed_entry_is_rejected(self):
        from households import xlsx_reader

        sheet_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Ok</t></is></c></row></sheetData>'
            b'</worksheet>'
        )
        with patch.object(xlsx_reader, 'MAX_ENTRY_UNCOMPRESSED_BYTES', 100):
            response = self._upload(self._build_xlsx(sheet_xml))
        self.assertEqual(response.status_code, 400)
        self.assertIn('uncompressed size', response.json()['file'][0].lower())

    def test_malformed_xml_and_doctype_are_rejected_with_clean_400(self):
        bad_xml = b'<?xml version="1.0"?><worksheet><sheetData><row></worksheet>'
        response = self._upload(self._build_xlsx(bad_xml))
        self.assertEqual(response.status_code, 400)
        self.assertIn('malformed xml', response.json()['file'][0].lower())

        doctype_xml = (
            b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "bar">]>'
            b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<sheetData/></worksheet>'
        )
        response_doctype = self._upload(self._build_xlsx(doctype_xml))
        self.assertEqual(response_doctype.status_code, 400)
        self.assertIn('xml declarations', response_doctype.json()['file'][0].lower())

    def test_excessive_row_and_cell_counts_are_rejected(self):
        from households import xlsx_reader

        sheet_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            b'<sheetData>'
            b'<row r="1"><c r="A1" t="inlineStr"><is><t>Name</t></is></c><c r="B1" t="inlineStr"><is><t>Age</t></is></c></row>'
            b'<row r="2"><c r="A2" t="inlineStr"><is><t>Juan</t></is></c><c r="B2"><v>30</v></c></row>'
            b'<row r="3"><c r="A3" t="inlineStr"><is><t>Maria</t></is></c><c r="B3"><v>28</v></c></row>'
            b'</sheetData></worksheet>'
        )
        payload = self._build_xlsx(sheet_xml)
        with patch.object(xlsx_reader, 'MAX_ROWS_PER_SHEET', 2):
            row_resp = self._upload(payload)
        self.assertEqual(row_resp.status_code, 400)
        self.assertIn('rows', row_resp.json()['file'][0].lower())

        with patch.object(xlsx_reader, 'MAX_CELLS_PER_SHEET', 3):
            cell_resp = self._upload(payload)
        self.assertEqual(cell_resp.status_code, 400)
        self.assertIn('cells', cell_resp.json()['file'][0].lower())


class HouseholdRegistrationRulesTests(TestCase):
    """Registration rules: generated numbers, purok options, head email, flags.

    - The household number is always allocated by the system.
    - Households are located by purok; an address is no longer asked for.
    - The head of the family must have an email address, and their contact
      number becomes the household's SMS contact.
    - Health flags belong to the Barangay Healthworker's assessment; the
      Secretary's registration form cannot set them.
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='registration_secretary',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE,
        )
        self.healthworker = User.objects.create_user(
            username='registration_bhw',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_HEALTHWORKER, barangay=self.barangay,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _payload(self, **overrides):
        payload = {
            'purok': 'Purok 1',
            'head_of_family': 'Juan Dela Cruz',
            'members': [
                {
                    'full_name': 'Juan Dela Cruz',
                    'email': 'juan@example.com',
                    'contact_number': '09170000000',
                    'birth_date': '1985-03-14',
                    'sex': 'Male',
                    'relationship': 'Head of Family',
                    'occupation': 'Fisherman',
                },
            ],
        }
        payload.update(overrides)
        return payload


    def _register(self, **overrides):
        return self.client.post(reverse('household-list'), self._payload(**overrides), format='json')

    # -- household number --------------------------------------------------

    def test_household_number_is_generated_and_ignores_client_input(self):
        first = self._register(household_number='MANUAL-0001')
        second = self._register()

        self.assertEqual(first.status_code, 201, first.json())
        self.assertEqual(second.status_code, 201, second.json())
        first_number = first.json()['household_number']
        second_number = second.json()['household_number']
        self.assertRegex(first_number, r'^HH-POB-\d{5}$')
        self.assertNotEqual(first_number, 'MANUAL-0001')
        self.assertNotEqual(first_number, second_number)
        self.assertEqual(Household.objects.filter(household_number='MANUAL-0001').count(), 0)

    def test_generated_numbers_continue_from_the_highest_existing(self):
        Household.objects.create(
            barangay=self.barangay, household_number='HH-POB-00007',
            head_of_family='Existing Household', contact_number='09170000009',
            address='Existing address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )

        response = self._register()

        self.assertEqual(response.json()['household_number'], 'HH-POB-00008')

    # -- household details -------------------------------------------------

    def test_registration_no_longer_requires_an_address(self):
        response = self._register()

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(Household.objects.get().address, '')

    def test_household_contact_comes_from_the_head_of_the_family(self):
        payload = self._payload()
        payload['members'].append({
            'full_name': 'Maria Dela Cruz', 'contact_number': '09178888888',
            'birth_date': '1987-04-22', 'sex': 'Female', 'relationship': 'Spouse',
        })

        response = self.client.post(reverse('household-list'), payload, format='json')

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(Household.objects.get().contact_number, '09170000000')
        self.assertEqual(response.json()['contact_number'], '09170000000')

    def test_updating_the_heads_contact_updates_the_household(self):
        household_id = self._register().json()['household_id']
        member = Household.objects.get(pk=household_id).members.get(full_name='Juan Dela Cruz')

        response = self.client.patch(
            reverse('household-members-detail', args=[household_id, member.member_id]),
            {'contact_number': '09179999999'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(Household.objects.get(pk=household_id).contact_number, '09179999999')

    def test_next_number_preview_matches_the_number_that_is_generated(self):
        preview = self.client.get(reverse('household-next-number'))

        self.assertEqual(preview.status_code, 200)
        self.assertRegex(preview.json()['household_number'], r'^HH-POB-\d{5}$')

        created = self._register()
        self.assertEqual(created.json()['household_number'], preview.json()['household_number'])

    # -- puroks ------------------------------------------------------------

    def test_puroks_endpoint_lists_existing_puroks_in_order(self):
        for index, purok in enumerate(['Purok 10', 'Purok 2', 'Purok 1']):
            Household.objects.create(
                barangay=self.barangay, household_number=f'HH-POB-1000{index}',
                head_of_family=f'Household {index}', contact_number='09170000000',
                address=f'{purok}, Poblacion', purok=purok, total_members=1,
                encoded_by=self.secretary,
            )

        response = self.client.get(reverse('household-puroks'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), ['Purok 1', 'Purok 2', 'Purok 10'])

    def test_a_new_purok_can_be_used_right_away(self):
        response = self._register(purok='Purok 12')

        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(Household.objects.get().purok, 'Purok 12')
        self.assertIn('Purok 12', self.client.get(reverse('household-puroks')).json())

    # -- resident account candidates ---------------------------------------

    def test_resident_candidates_exclude_households_that_already_have_an_account(self):
        linked = self._register().json()
        available = self._register(purok='Purok 2').json()

        linked_household = Household.objects.get(pk=linked['household_id'])
        linked_household.resident_user = self.secretary
        linked_household.save(update_fields=['resident_user'])

        response = self.client.get(reverse('household-resident-candidates'))

        self.assertEqual(response.status_code, 200, response.json())
        numbers = {candidate['household_number'] for candidate in response.json()}
        self.assertIn(available['household_number'], numbers)
        self.assertNotIn(linked['household_number'], numbers)

    def test_resident_candidates_carry_the_heads_email(self):
        payload = self._payload()
        payload['members'][0]['email'] = 'head@example.com'
        self.client.post(reverse('household-list'), payload, format='json')

        response = self.client.get(reverse('household-resident-candidates'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]['head_email'], 'head@example.com')

    # -- head of family ----------------------------------------------------

    def test_head_of_family_needs_an_email(self):
        payload = self._payload()
        payload['members'][0]['email'] = ''

        response = self.client.post(reverse('household-list'), payload, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('members', response.json())
        self.assertEqual(Household.objects.count(), 0)

    def test_head_email_is_saved_and_the_head_relationship_is_forced(self):
        payload = self._payload()
        payload['members'][0]['relationship'] = 'Father'
        payload['members'].append({
            'full_name': 'Maria Dela Cruz', 'birth_date': '1987-04-22',
            'sex': 'Female', 'relationship': 'Spouse',
        })

        response = self.client.post(reverse('household-list'), payload, format='json')

        self.assertEqual(response.status_code, 201, response.json())
        household = Household.objects.get(pk=response.json()['household_id'])
        head = household.members.get(full_name='Juan Dela Cruz')
        spouse = household.members.get(full_name='Maria Dela Cruz')
        self.assertEqual(head.email, 'juan@example.com')
        self.assertEqual(head.relationship, 'Head of Family')
        self.assertIsNone(spouse.email)

    # -- health flags ------------------------------------------------------

    def test_registration_derives_flags_and_ignores_submitted_ones(self):
        payload = self._payload()
        payload['members'][0].update({
            'is_senior_citizen': True, 'is_pwd': True, 'is_pregnant': True, 'other_flag': 'OFW',
        })
        payload['members'].append({
            'full_name': 'Ana Dela Cruz', 'birth_date': '2015-01-20',
            'sex': 'Female', 'relationship': 'Daughter',
        })

        response = self.client.post(reverse('household-list'), payload, format='json')

        self.assertEqual(response.status_code, 201, response.json())
        household = Household.objects.get(pk=response.json()['household_id'])
        head = household.members.get(full_name='Juan Dela Cruz')
        self.assertFalse(head.is_senior_citizen)
        self.assertFalse(head.is_pwd)
        self.assertFalse(head.is_pregnant)
        self.assertIsNone(head.other_flag)
        self.assertTrue(household.members.get(full_name='Ana Dela Cruz').is_child)

    def test_only_the_healthworker_can_record_health_flags(self):
        household_id = self._register().json()['household_id']
        household = Household.objects.get(pk=household_id)
        member = household.members.get(full_name='Juan Dela Cruz')
        url = reverse('household-members-detail', args=[household_id, member.member_id])

        secretary_attempt = self.client.patch(url, {'is_pwd': True}, format='json')
        self.assertEqual(secretary_attempt.status_code, 400)
        member.refresh_from_db()
        self.assertFalse(member.is_pwd)

        self.client.force_authenticate(self.healthworker)
        healthworker_attempt = self.client.patch(
            url,
            {'is_pwd': True, 'is_pregnant': False, 'other_flag': 'Solo parent'},
            format='json',
        )
        self.assertEqual(healthworker_attempt.status_code, 200, healthworker_attempt.json())
        member.refresh_from_db()
        self.assertTrue(member.is_pwd)
        self.assertEqual(member.other_flag, 'Solo parent')

        # The BHW records health flags only — not names or other details.
        blocked = self.client.patch(url, {'full_name': 'Renamed Person'}, format='json')
        self.assertEqual(blocked.status_code, 400)
        member.refresh_from_db()
        self.assertEqual(member.full_name, 'Juan Dela Cruz')

    def test_healthworker_cannot_edit_a_household_outside_their_purok(self):
        household_id = self._register(purok='Purok 2').json()['household_id']
        household = Household.objects.get(pk=household_id)
        member = household.members.get(full_name='Juan Dela Cruz')
        url = reverse('household-members-detail', args=[household_id, member.member_id])

        self.client.force_authenticate(self.healthworker)

        # Reading the record is still allowed; changing health flags is not.
        self.assertEqual(
            self.client.get(reverse('household-members-list', args=[household_id])).status_code,
            200,
        )
        response = self.client.patch(url, {'is_pwd': True}, format='json')
        self.assertEqual(response.status_code, 403)
        member.refresh_from_db()
        self.assertFalse(member.is_pwd)

    def test_healthworker_cannot_add_members(self):
        household_id = self._register().json()['household_id']
        self.client.force_authenticate(self.healthworker)

        response = self.client.post(
            reverse('household-members-list', args=[household_id]),
            {'full_name': 'New Member', 'birth_date': '2000-01-01', 'sex': 'Male', 'relationship': 'Child'},
            format='json',
        )

        self.assertEqual(response.status_code, 403)


class HouseholdPaginationAndFilterTests(TestCase):
    """Server-side pagination: 50 rows per page, filters applied before paging.

    Requests without a `page` parameter keep receiving the plain list, because
    the dashboards still build their summaries from the full list.
    """

    POBLACION_HOUSEHOLDS = 60
    CAMBANAC_HOUSEHOLDS = 5

    def setUp(self):
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234568',
        )
        self.secretary = User.objects.create_user(
            username='pagination_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion, status=UserStatus.ACTIVE,
        )
        self.mdrrmo = User.objects.create_user(
            username='pagination_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )

        households = []
        for index in range(1, self.POBLACION_HOUSEHOLDS + 1):
            priority = 'High' if index <= 10 else 'Medium' if index <= 20 else 'Low'
            households.append(Household(
                barangay=self.poblacion,
                household_number=f'HH-POB-{index:05d}',
                head_of_family=f'Head {index:03d}',
                contact_number='09170000000',
                address='Purok 1',
                purok='Purok 1',
                total_members=1,
                encoded_by=self.secretary,
                evacuation_priority=priority,
            ))
        for index in range(1, self.CAMBANAC_HOUSEHOLDS + 1):
            households.append(Household(
                barangay=self.cambanac,
                household_number=f'HH-CAM-{index:05d}',
                head_of_family=f'Cambanac Head {index:03d}',
                contact_number='09170000001',
                address='Purok 2',
                purok='Purok 2',
                total_members=1,
                encoded_by=self.secretary,
                evacuation_priority='High',
            ))
        Household.objects.bulk_create(households)

        self.client = APIClient()

    def _get(self, params=None, user=None):
        self.client.force_authenticate(user or self.secretary)
        return self.client.get(reverse('household-list'), params or {})

    def test_without_a_page_parameter_still_paginates(self):
        response = self._get()

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['count'], self.POBLACION_HOUSEHOLDS)
        self.assertEqual(len(body['results']), 50)

    def test_a_page_returns_fifty_rows_and_the_total_count(self):
        first = self._get({'page': 1, 'page_size': 50})
        body = first.json()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(body['count'], self.POBLACION_HOUSEHOLDS)
        self.assertEqual(len(body['results']), 50)
        self.assertIsNone(body['previous'])
        self.assertIsNotNone(body['next'])

        second = self._get({'page': 2, 'page_size': 50}).json()
        self.assertEqual(len(second['results']), 10)
        self.assertIsNotNone(second['previous'])
        self.assertIsNone(second['next'])
        self.assertNotEqual(body['results'][0]['household_id'], second['results'][0]['household_id'])

    def test_search_is_applied_before_paging(self):
        by_number = self._get({'page': 1, 'search': 'HH-POB-00042'}).json()
        self.assertEqual(by_number['count'], 1)
        self.assertEqual(by_number['results'][0]['household_number'], 'HH-POB-00042')

        by_head = self._get({'page': 1, 'search': 'Head 042'}).json()
        self.assertEqual(by_head['count'], 1)

    def test_priority_filter_is_applied_before_paging(self):
        response = self._get({'page': 1, 'priority': 'High'}).json()

        self.assertEqual(response['count'], 10)
        self.assertEqual(len(response['results']), 10)

    def test_purok_filter_is_applied_before_paging(self):
        Household.objects.filter(
            household_number__in=['HH-POB-00001', 'HH-POB-00002', 'HH-POB-00003'],
        ).update(purok='Purok 7')

        response = self._get({'page': 1, 'purok': 'Purok 7'}).json()

        self.assertEqual(response['count'], 3)
        self.assertEqual({row['purok'] for row in response['results']}, {'Purok 7'})

    def test_mdrrmo_purok_options_follow_the_chosen_barangay(self):
        self.client.force_authenticate(self.mdrrmo)

        poblacion = self.client.get(
            reverse('household-puroks'), {'barangay': str(self.poblacion.barangay_id)},
        ).json()
        cambanac = self.client.get(
            reverse('household-puroks'), {'barangay': str(self.cambanac.barangay_id)},
        ).json()

        self.assertEqual(poblacion, ['Purok 1'])
        self.assertEqual(cambanac, ['Purok 2'])

    def test_mdrrmo_can_scope_the_list_to_one_barangay(self):
        scoped = self._get({'page': 1, 'barangay': str(self.cambanac.barangay_id)}, user=self.mdrrmo).json()

        self.assertEqual(scoped['count'], self.CAMBANAC_HOUSEHOLDS)
        self.assertEqual({row['barangay'] for row in scoped['results']}, {str(self.cambanac.barangay_id)})

    def test_mdrrmo_without_a_barangay_sees_both(self):
        response = self._get({'page': 1}, user=self.mdrrmo).json()

        self.assertEqual(
            response['count'],
            self.POBLACION_HOUSEHOLDS + self.CAMBANAC_HOUSEHOLDS,
        )

    def test_a_secretary_cannot_widen_scope_with_the_barangay_parameter(self):
        # The parameter is only honoured for the MDRRMO Officer; everyone else
        # stays locked to their own barangay.
        response = self._get({'page': 1, 'barangay': str(self.cambanac.barangay_id)}).json()

        self.assertEqual(response['count'], self.POBLACION_HOUSEHOLDS)
        self.assertEqual(
            {row['barangay'] for row in response['results']},
            {str(self.poblacion.barangay_id)},
        )

    def test_an_invalid_barangay_parameter_is_rejected(self):
        response = self._get({'page': 1, 'barangay': 'not-a-uuid'}, user=self.mdrrmo)

        self.assertEqual(response.status_code, 400)
        self.assertIn('barangay', response.json())


class HouseholdHeadOfFamilyTests(TestCase):
    """The head is chosen from the household's own members.

    The member carrying that name becomes the single "Head of Family", the
    household contact follows their number, and any previous head label is
    cleared (a relationship is relative to the head, so it is re-entered).
    """

    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='head_sync_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay, status=UserStatus.ACTIVE,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def _member(self, name, relationship, contact, email):
        return {
            'full_name': name,
            'relationship': relationship,
            'contact_number': contact,
            'email': email,
            'birth_date': '1990-01-01',
            'sex': 'Female',
        }

    def _create(self, head_name, members):
        return self.client.post(reverse('household-list'), {
            'purok': 'Purok 1',
            'head_of_family': head_name,
            'members': members,
        }, format='json')

    def test_the_chosen_head_is_kept_and_others_keep_their_relationship(self):
        # The form submits the chosen head as the first member entry, which is
        # the contract this serializer has always used.
        response = self._create('Maria Santos', [
            self._member('Maria Santos', 'Head of Family', '09170000002', 'maria@example.com'),
            self._member('Ana Cruz', 'Spouse', '09170000001', 'ana@example.com'),
        ])

        self.assertEqual(response.status_code, 201, response.json())
        household = Household.objects.get(household_id=response.json()['household_id'])
        relationships = {
            member.full_name: member.relationship
            for member in household.members.filter(is_archived=False)
        }
        self.assertEqual(relationships['Maria Santos'], 'Head of Family')
        self.assertEqual(relationships['Ana Cruz'], 'Spouse')
        self.assertEqual(household.head_of_family, 'Maria Santos')
        self.assertEqual(household.contact_number, '09170000002')

    def test_only_one_member_is_labelled_head_of_family(self):
        response = self._create('Maria Santos', [
            self._member('Maria Santos', 'Head of Family', '09170000002', 'maria@example.com'),
            self._member('Ana Cruz', 'Head of Family', '09170000001', 'ana@example.com'),
        ])

        self.assertEqual(response.status_code, 201, response.json())
        household = Household.objects.get(household_id=response.json()['household_id'])
        relationships = {
            member.full_name: member.relationship
            for member in household.members.filter(is_archived=False)
        }
        self.assertEqual(relationships['Maria Santos'], 'Head of Family')
        self.assertEqual(relationships['Ana Cruz'], '')

    def test_changing_the_head_moves_the_label_and_the_contact(self):
        created = self._create('Ana Cruz', [
            self._member('Ana Cruz', 'Head of Family', '09170000001', 'ana@example.com'),
            self._member('Maria Santos', 'Sister', '09170000002', 'maria@example.com'),
        ]).json()
        household = Household.objects.get(household_id=created['household_id'])

        response = self.client.patch(
            reverse('household-detail', args=[household.household_id]),
            {'head_of_family': 'Maria Santos'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        household.refresh_from_db()
        relationships = {
            member.full_name: member.relationship
            for member in household.members.filter(is_archived=False)
        }
        self.assertEqual(relationships['Maria Santos'], 'Head of Family')
        self.assertEqual(relationships['Ana Cruz'], '')
        self.assertEqual(household.contact_number, '09170000002')

    def test_a_relationship_can_be_cleared_after_the_head_changes(self):
        created = self._create('Ana Cruz', [
            self._member('Ana Cruz', 'Head of Family', '09170000001', 'ana@example.com'),
            self._member('Maria Santos', 'Sister', '09170000002', 'maria@example.com'),
        ]).json()
        household = Household.objects.get(household_id=created['household_id'])
        member = household.members.get(full_name='Maria Santos')

        response = self.client.patch(
            reverse('household-members-detail', args=[household.household_id, member.member_id]),
            {'relationship': ''},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.json())
        member.refresh_from_db()
        self.assertEqual(member.relationship, '')




class FakeHouseholdBackfillTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='backfill_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.real = Household.objects.create(
            barangay=self.barangay, household_number='HH-REAL-0001',
            head_of_family='Real Household', contact_number='09170001111',
            address='Real address', purok='Purok 1', total_members=1,
            encoded_by=self.secretary,
        )
        HouseholdMember.objects.create(
            household=self.real, full_name='Real Household', email='real@example.com',
            contact_number='09170001111', age=40, sex='Male', relationship='Head',
        )
        self.fake = Household.objects.create(
            barangay=self.barangay, household_number='FAKE-POB-00001',
            head_of_family='Fake Household', contact_number='0000000000',
            address='Fake address', purok='Purok 2', total_members=1,
            encoded_by=self.secretary,
        )
        HouseholdMember.objects.create(
            household=self.fake, full_name='Fake Household', age=35, sex='Female',
            relationship='Head',
        )

    def test_backfill_updates_fake_households_and_leaves_real_records_alone(self):
        call_command('backfill_fake_household_contacts', verbosity=0)

        self.fake.refresh_from_db()
        fake_head = self.fake.members.get(relationship='Head')
        self.real.refresh_from_db()
        real_head = self.real.members.get(relationship='Head')

        self.assertEqual(self.fake.contact_number, '09170000001')
        self.assertEqual(fake_head.contact_number, '09170000001')
        self.assertEqual(fake_head.email, 'fake-pob-00001@example.invalid')

        self.assertEqual(self.real.contact_number, '09170001111')
        self.assertEqual(real_head.email, 'real@example.com')
        self.assertEqual(real_head.contact_number, '09170001111')


class HouseholdArchiveEvacuationGuardTests(TestCase):
    def setUp(self):
        self.barangay = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol',
            contact_number='09171234567',
        )
        self.secretary = User.objects.create_user(
            username='hh_archive_secretary', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.barangay,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.household = Household.objects.create(
            barangay=self.barangay, household_number='HH-ARC-0001',
            head_of_family='Checked In Head', contact_number='09170001111',
            address='Purok 1', purok='Purok 1', total_members=2,
            encoded_by=self.secretary,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.secretary)

    def test_cannot_archive_household_while_checked_in_until_departed(self):
        from core.models import Disaster
        from evacuation_centers.models import EvacuationCenter, EvacuationRecord

        disaster = Disaster.objects.create(barangay=self.barangay, type='Flood', name='Flood', status='Ongoing')
        center = EvacuationCenter.objects.create(
            barangay=self.barangay, name='Hall', address='Purok 1',
            capacity=20, current_occupancy=2, status='Active', managed_by=self.secretary,
        )
        record = EvacuationRecord.objects.create(
            disaster=disaster, center=center, household=self.household,
            people_count=2, entered_at=timezone.now(),
        )

        blocked = self.client.delete(reverse('household-detail', args=[self.household.household_id]))
        self.assertEqual(blocked.status_code, 400)
        self.household.refresh_from_db()
        self.assertFalse(self.household.is_archived)

        record.entry_status = 'Departed'
        record.discharged_at = timezone.now()
        record.save(update_fields=['entry_status', 'discharged_at'])

        allowed = self.client.delete(reverse('household-detail', args=[self.household.household_id]))
        self.assertEqual(allowed.status_code, 204)
        self.household.refresh_from_db()
        self.assertTrue(self.household.is_archived)
