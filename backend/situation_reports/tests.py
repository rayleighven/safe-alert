from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuditLog, User
from core.choices import AuditAction, EntryStatus, UserRole, UserStatus
from core.models import Barangay, Disaster
from evacuation_centers.models import EvacuationCenter, EvacuationRecord
from households.models import Household

from .models import SituationReport
from .services import summarize_disaster_situation


class SituationReportRolePermissionTests(TestCase):
    def setUp(self):
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol', contact_number='09171110001',
        )
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09171110002',
        )

        def mk(username, role, barangay):
            return User.objects.create_user(
                username=username, password='Correct-Horse-Battery-Staple-123!',
                role=role, barangay=barangay, status=UserStatus.ACTIVE, assigned_purok='Purok 1',
            )

        self.secretary = mk('sr_sec', UserRole.BARANGAY_SECRETARY, self.cambanac)
        self.chair = mk('sr_chair', UserRole.BDRRMC_CHAIRPERSON, self.cambanac)
        self.kagawad = mk('sr_kag', UserRole.BARANGAY_KAGAWAD_TANOD, self.cambanac)
        self.bhw = mk('sr_bhw', UserRole.BARANGAY_HEALTHWORKER, self.cambanac)
        self.resident = mk('sr_res', UserRole.RESIDENT, self.cambanac)
        self.mdrrmo = mk('sr_mdrrmo', UserRole.MDRRMO_OFFICER, None)

        self.global_disaster = Disaster.objects.create(
            barangay=None, type='Flood', name='Municipal Flood', status='Ongoing',
        )
        self.cambanac_disaster = Disaster.objects.create(
            barangay=self.cambanac, type='Landslide', name='Cambanac Slide', status='Ongoing',
        )
        self.poblacion_disaster = Disaster.objects.create(
            barangay=self.poblacion, type='Fire', name='Poblacion Fire', status='Ongoing',
        )
        self.client = APIClient()

    def _payload(self, disaster):
        return {
            'disaster': str(disaster.disaster_id),
            'affected_households': 3,
            'situation_summary': 'Water rising near river.',
        }

    def test_barangay_response_roles_can_submit_for_own_and_global_disasters(self):
        for actor in (self.secretary, self.chair, self.kagawad):
            self.client.force_authenticate(actor)
            own_resp = self.client.post(
                reverse('situation-report-list'),
                self._payload(self.cambanac_disaster),
                format='json',
            )
            self.assertEqual(own_resp.status_code, 201, own_resp.json())
            self.assertEqual(own_resp.json()['barangay'], str(self.cambanac.barangay_id))

            global_resp = self.client.post(
                reverse('situation-report-list'),
                self._payload(self.global_disaster),
                format='json',
            )
            self.assertEqual(global_resp.status_code, 201, global_resp.json())
            self.assertEqual(global_resp.json()['barangay'], str(self.cambanac.barangay_id))

            # Cannot submit for another barangay's disaster.
            other_resp = self.client.post(
                reverse('situation-report-list'),
                self._payload(self.poblacion_disaster),
                format='json',
            )
            self.assertEqual(other_resp.status_code, 400)

        self.assertEqual(
            AuditLog.objects.filter(table_affected='situation_reports', action=AuditAction.CREATE).count(),
            6,
        )

    def test_mdrrmo_is_read_only_for_situation_reports(self):
        SituationReport.objects.create(
            disaster=self.global_disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            affected_households=2,
        )
        self.client.force_authenticate(self.mdrrmo)

        self.assertEqual(self.client.get(reverse('situation-report-list')).status_code, 200)
        self.assertEqual(
            self.client.get(
                reverse('situation-report-overview'),
                {'disaster': str(self.global_disaster.disaster_id)},
            ).status_code,
            200,
        )
        post_resp = self.client.post(
            reverse('situation-report-list'),
            self._payload(self.global_disaster),
            format='json',
        )
        self.assertEqual(post_resp.status_code, 403)

    def test_bhw_and_resident_cannot_read_or_submit_situation_reports(self):
        for actor in (self.bhw, self.resident):
            self.client.force_authenticate(actor)
            self.assertEqual(self.client.get(reverse('situation-report-list')).status_code, 403)
            self.assertEqual(
                self.client.get(
                    reverse('situation-report-overview'),
                    {'disaster': str(self.global_disaster.disaster_id)},
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    reverse('situation-report-list'),
                    self._payload(self.global_disaster),
                    format='json',
                ).status_code,
                403,
            )



class SituationReportDataIntegrityTests(TestCase):
    def setUp(self):
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol', contact_number='09171110001',
        )
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09171110002',
        )
        self.secretary = User.objects.create_user(
            username='si_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.cambanac,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.poblacion_sec = User.objects.create_user(
            username='si_pb_sec', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY, barangay=self.poblacion,
            status=UserStatus.ACTIVE, assigned_purok='Purok 1',
        )
        self.mdrrmo = User.objects.create_user(
            username='si_mdrrmo', password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER, barangay=None, status=UserStatus.ACTIVE,
        )
        self.disaster = Disaster.objects.create(
            barangay=None, type='Flood', name='Baclayon Flood', status='Ongoing',
        )
        self.client = APIClient()

    def test_count_fields_reject_negative_decimals_and_booleans(self):
        self.client.force_authenticate(self.secretary)
        url = reverse('situation-report-list')

        for bad_value in (-1, 2.5, 2.0, '3.5', '3.0', True):
            resp = self.client.post(
                url,
                {'disaster': str(self.disaster.disaster_id), 'injured': bad_value},
                format='json',
            )
            self.assertEqual(resp.status_code, 400, f'Expected 400 for {bad_value!r}, got {resp.data}')

    def test_cross_field_validation_and_null_not_treated_as_zero(self):
        self.client.force_authenticate(self.secretary)
        url = reverse('situation-report-list')

        bad_evac = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'people_affected': 10,
                'people_evacuated': 11,
            },
            format='json',
        )
        self.assertEqual(bad_evac.status_code, 400)
        self.assertIn('people_evacuated', bad_evac.json())

        bad_households = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'affected_households': 5,
                'people_affected': 4,
            },
            format='json',
        )
        self.assertEqual(bad_households.status_code, 400)
        self.assertIn('people_affected', bad_households.json())

        # When one side is null (not confirmed), comparison must not treat null as 0.
        partial_evac = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'people_evacuated': 5,
                'people_affected': None,
            },
            format='json',
        )
        self.assertEqual(partial_evac.status_code, 201, partial_evac.json())

        partial_hh = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'affected_households': 5,
                'people_affected': None,
            },
            format='json',
        )
        self.assertEqual(partial_hh.status_code, 201, partial_hh.json())

        # Zeroes satisfying equalities are valid.
        zeros = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'affected_households': 0,
                'people_affected': 0,
                'people_evacuated': 0,
            },
            format='json',
        )
        self.assertEqual(zeros.status_code, 201, zeros.json())

    def test_as_of_validation_pre_declaration_allowed_and_reports_immutable(self):
        self.client.force_authenticate(self.secretary)
        url = reverse('situation-report-list')

        future_resp = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (timezone.now() + timedelta(minutes=10)).isoformat(),
                'situation_summary': 'Future snapshot.',
            },
            format='json',
        )
        self.assertEqual(future_resp.status_code, 400)
        self.assertIn('as_of', future_resp.json())

        # Explicitly allowed to pre-date disaster.declared_at.
        pre_declared_time = self.disaster.declared_at - timedelta(hours=3)
        backdated = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': pre_declared_time.isoformat(),
                'people_affected': 12,
            },
            format='json',
        )
        self.assertEqual(backdated.status_code, 201, backdated.json())
        report_id = backdated.json()['report_id']
        self.assertGreaterEqual(backdated.json()['age_minutes'], 179)

        # Reports are immutable: PUT/PATCH/DELETE are rejected (permission blocks non-POST writes).
        detail_url = reverse('situation-report-detail', args=[report_id])
        self.assertIn(self.client.patch(detail_url, {'injured': 1}, format='json').status_code, (403, 405))
        self.assertIn(self.client.put(detail_url, {'injured': 1}, format='json').status_code, (403, 405))
        self.assertIn(self.client.delete(detail_url).status_code, (403, 405))
        report = SituationReport.objects.get(pk=report_id)
        self.assertIsNone(report.injured)

    def test_freshness_uses_as_of_and_per_disaster_report_interval_minutes(self):
        now = timezone.now()
        fast_disaster = Disaster.objects.create(
            barangay=None, type='Flood', name='Fast Interval Flood',
            status='Ongoing', report_interval_minutes=15,
        )
        slow_disaster = Disaster.objects.create(
            barangay=None, type='Flood', name='Slow Interval Flood',
            status='Ongoing', report_interval_minutes=120,
        )
        Disaster.objects.filter(pk__in=[fast_disaster.pk, slow_disaster.pk]).update(
            declared_at=now - timedelta(minutes=25),
        )

        # Submitted just now, but condition as_of is 20 minutes ago.
        SituationReport.objects.create(
            disaster=fast_disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=20),
            people_affected=10,
        )
        SituationReport.objects.create(
            disaster=slow_disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=20),
            people_affected=10,
        )

        self.client.force_authenticate(self.mdrrmo)
        fast_overview = self.client.get(
            reverse('situation-report-overview'),
            {'disaster': str(fast_disaster.disaster_id)},
        )
        self.assertEqual(fast_overview.status_code, 200)
        fast_data = fast_overview.json()
        self.assertEqual(fast_data['freshness_limit_minutes'], 15)
        self.assertEqual(fast_data['disaster']['report_interval_minutes'], 15)
        fast_rows = {row['barangay_name']: row for row in fast_data['barangays']}
        self.assertEqual(fast_rows['Cambanac']['freshness'], 'Overdue')
        self.assertGreaterEqual(fast_rows['Cambanac']['age_minutes'], 20)
        # Unreported Poblacion is also overdue because declared_at was 25 min ago >= 15 min.
        self.assertEqual(fast_rows['Poblacion']['freshness'], 'Overdue')

        slow_overview = self.client.get(
            reverse('situation-report-overview'),
            {'disaster': str(slow_disaster.disaster_id)},
        )
        self.assertEqual(slow_overview.status_code, 200)
        slow_data = slow_overview.json()
        self.assertEqual(slow_data['freshness_limit_minutes'], 120)
        slow_rows = {row['barangay_name']: row for row in slow_data['barangays']}
        self.assertEqual(slow_rows['Cambanac']['freshness'], 'Current')
        self.assertEqual(slow_rows['Poblacion']['freshness'], 'No report')

        # Reject invalid report_interval_minutes values on disaster declare/update.
        for bad_interval in (0, -10, 12.5):
            bad_decl = self.client.post(
                reverse('disaster-declare'),
                {'name': 'Bad Interval', 'type': 'Flood', 'report_interval_minutes': bad_interval},
                format='json',
            )
            self.assertEqual(bad_decl.status_code, 400)

    def test_correction_reason_required_only_when_deceased_or_missing_decreases(self):
        self.client.force_authenticate(self.secretary)
        url = reverse('situation-report-list')
        t0 = timezone.now() - timedelta(minutes=30)

        # Initial confirmation of deceased=5, missing=4, injured=6 does not need correction_reason.
        r1 = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': t0.isoformat(),
                'deceased': 5,
                'missing': 4,
                'injured': 6,
            },
            format='json',
        )
        self.assertEqual(r1.status_code, 201, r1.json())

        # Leaving deceased/missing null in a later update does NOT require correction_reason.
        r2 = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (t0 + timedelta(minutes=5)).isoformat(),
                'injured': 2,
                'deceased': None,
                'missing': None,
            },
            format='json',
        )
        self.assertEqual(r2.status_code, 201, r2.json())

        # Decreasing injured alone does NOT require correction_reason; increasing deceased does not either.
        r3 = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (t0 + timedelta(minutes=10)).isoformat(),
                'injured': 1,
                'deceased': 5,
                'missing': 4,
            },
            format='json',
        )
        self.assertEqual(r3.status_code, 201, r3.json())

        # Decreasing deceased (even after an intervening null report) without reason -> 400.
        r_null_gap = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (t0 + timedelta(minutes=12)).isoformat(),
                'situation_summary': 'Brief field update.',
            },
            format='json',
        )
        self.assertEqual(r_null_gap.status_code, 201)

        missing_reason = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (t0 + timedelta(minutes=15)).isoformat(),
                'deceased': 3,
                'correction_reason': '   ',
            },
            format='json',
        )
        self.assertEqual(missing_reason.status_code, 400)
        self.assertIn('correction_reason', missing_reason.json())

        missing_decrease = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (t0 + timedelta(minutes=15)).isoformat(),
                'missing': 2,
            },
            format='json',
        )
        self.assertEqual(missing_decrease.status_code, 400)
        self.assertIn('correction_reason', missing_decrease.json())

        # Valid decrease with correction_reason succeeds and stores reason.
        accepted = self.client.post(
            url,
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (t0 + timedelta(minutes=20)).isoformat(),
                'deceased': 3,
                'missing': 2,
                'correction_reason': 'Two missing residents found safe; duplicate hospital count removed.',
            },
            format='json',
        )
        self.assertEqual(accepted.status_code, 201, accepted.json())
        self.assertIn('duplicate hospital count removed', accepted.json()['correction_reason'])

    def test_carry_forward_and_null_vs_zero_cases_in_overview_and_helper(self):
        now = timezone.now()
        t_old = now - timedelta(minutes=45)
        t_new = now - timedelta(minutes=5)

        # Case 1: Confirmed positive value then null (people_affected=40 -> None, affected_households=10 -> None)
        # Case 2: Confirmed 0 then null (deceased=0 -> None)
        # Case 3: All null (missing stays None across all reports in all barangays)
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=t_old,
            affected_households=10,
            people_affected=40,
            people_evacuated=15,
            deceased=0,
            missing=None,
        )
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=t_new,
            affected_households=None,
            people_affected=None,
            people_evacuated=20,
            injured=3,
            deceased=None,
            missing=None,
            situation_summary='Partial update only.',
        )
        # Poblacion submits a report leaving injured/deceased/missing null and only confirming people_affected=5.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.poblacion,
            submitted_by=self.poblacion_sec,
            as_of=t_new,
            people_affected=5,
            deceased=None,
            missing=None,
        )

        self.client.force_authenticate(self.mdrrmo)
        resp = self.client.get(
            reverse('situation-report-overview'),
            {'disaster': str(self.disaster.disaster_id)},
        )
        self.assertEqual(resp.status_code, 200, resp.json())
        data = resp.json()

        helper_summary = summarize_disaster_situation(self.disaster)
        self.assertEqual(data['totals'], helper_summary['totals'])

        # Totals carry forward from older reports without dropping nulls or treating null as 0.
        self.assertEqual(data['totals']['affected_households'], 10)
        self.assertEqual(data['totals']['people_affected'], 45)
        self.assertEqual(data['totals']['people_evacuated'], 20)
        self.assertEqual(data['totals']['injured'], 3)
        self.assertEqual(data['totals']['deceased'], 0)
        self.assertIsNone(data['totals']['missing'])

        rows = {row['barangay_name']: row for row in data['barangays']}
        cb_counts = rows['Cambanac']['confirmed_counts']

        # Confirmed positive then null keeps value + original as_of/age and marks carried forward.
        self.assertEqual(cb_counts['people_affected']['value'], 40)
        self.assertTrue(cb_counts['people_affected']['is_carried_forward'])
        self.assertGreaterEqual(cb_counts['people_affected']['age_minutes'], 44)

        # Latest non-null report is NOT marked carried forward.
        self.assertEqual(cb_counts['people_evacuated']['value'], 20)
        self.assertFalse(cb_counts['people_evacuated']['is_carried_forward'])

        # Confirmed 0 then null preserves 0 (int), carries forward, never coerces to None.
        self.assertEqual(cb_counts['deceased']['value'], 0)
        self.assertTrue(cb_counts['deceased']['is_carried_forward'])

        # All null stays None (never 0).
        self.assertIsNone(cb_counts['missing']['value'])
        self.assertFalse(cb_counts['missing']['is_carried_forward'])
        self.assertIsNone(cb_counts['missing']['age_minutes'])


class SituationReportFlaggingAndHistoryTests(TestCase):
    def setUp(self):
        self.cambanac = Barangay.objects.create(
            name='Cambanac', municipality='Baclayon', province='Bohol', contact_number='09173330001',
        )
        self.poblacion = Barangay.objects.create(
            name='Poblacion', municipality='Baclayon', province='Bohol', contact_number='09173330002',
        )
        self.secretary = User.objects.create_user(
            username='sr_flag_sec',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.cambanac,
            status=UserStatus.ACTIVE,
            first_name='Ana',
            last_name='Santos',
        )
        self.poblacion_sec = User.objects.create_user(
            username='sr_flag_pob_sec',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.BARANGAY_SECRETARY,
            barangay=self.poblacion,
            status=UserStatus.ACTIVE,
            first_name='Leo',
            last_name='Cruz',
        )
        self.mdrrmo = User.objects.create_user(
            username='sr_flag_mdrrmo',
            password='Correct-Horse-Battery-Staple-123!',
            role=UserRole.MDRRMO_OFFICER,
            barangay=None,
            status=UserStatus.ACTIVE,
        )
        self.disaster = Disaster.objects.create(
            barangay=None,
            type='Flood',
            name='Phase 3 Flood',
            status='Ongoing',
        )
        self.center = EvacuationCenter.objects.create(
            barangay=self.cambanac,
            name='Cambanac Gym',
            address='Purok 1',
            capacity=100,
            current_occupancy=0,
            managed_by=self.secretary,
        )
        self.hh_active = Household.objects.create(
            barangay=self.cambanac,
            household_number='HH-101',
            head_of_family='Maria Dela Cruz',
            purok='Purok 1',
            total_members=5,
            encoded_by=self.secretary,
        )
        self.hh_discharged = Household.objects.create(
            barangay=self.cambanac,
            household_number='HH-102',
            head_of_family='Pedro Reyes',
            purok='Purok 2',
            total_members=3,
            encoded_by=self.secretary,
        )
        self.hh_transferred = Household.objects.create(
            barangay=self.cambanac,
            household_number='HH-103',
            head_of_family='Juan Lim',
            purok='Purok 3',
            total_members=4,
            encoded_by=self.secretary,
        )
        self.client = APIClient()

    def _overview_by_barangay(self):
        self.client.force_authenticate(self.mdrrmo)
        resp = self.client.get(
            reverse('situation-report-overview'),
            {'disaster': str(self.disaster.disaster_id)},
        )
        self.assertEqual(resp.status_code, 200, resp.json())
        return {row['barangay_name']: row for row in resp.json()['barangays']}

    def test_overview_flags_road_blocked_urgent_needs_and_casualties_with_null_safety(self):
        now = timezone.now()

        # Blank urgent_needs + zero casualties + non-blocked road raises no flags.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.poblacion,
            submitted_by=self.poblacion_sec,
            as_of=now - timedelta(minutes=20),
            road_access=SituationReport.RoadAccess.RESTRICTED,
            urgent_needs='   ',
            injured=0,
            missing=0,
            deceased=0,
        )
        rows = self._overview_by_barangay()
        self.assertEqual(rows['Poblacion']['flags'], [])

        # Blocked road + urgent needs with all casualties NULL -> raises ROAD_BLOCKED & URGENT_NEEDS only.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=15),
            road_access=SituationReport.RoadAccess.BLOCKED,
            urgent_needs='  Water purification tablets  ',
            injured=None,
            missing=None,
            deceased=None,
        )
        rows = self._overview_by_barangay()
        self.assertEqual(set(rows['Cambanac']['flags']), {'ROAD_BLOCKED', 'URGENT_NEEDS'})

        # Confirming deceased=2 raises CASUALTIES.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=10),
            deceased=2,
        )
        rows = self._overview_by_barangay()
        self.assertIn('CASUALTIES', rows['Cambanac']['flags'])

        # Leaving deceased=None in a newer report preserves confirmed deceased=2, so CASUALTIES stays raised.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=5),
            deceased=None,
            situation_summary='Rechecking hospital records.',
        )
        rows = self._overview_by_barangay()
        self.assertIn('CASUALTIES', rows['Cambanac']['flags'])

        # Correcting deceased down to 0 clears CASUALTIES when injured/missing remain unconfirmed.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=1),
            deceased=0,
            correction_reason='Hospital duplicates cleared.',
        )
        rows = self._overview_by_barangay()
        self.assertEqual(rows['Cambanac']['flags'], [])

        # Any positive injured or missing value also triggers CASUALTIES.
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.poblacion,
            submitted_by=self.poblacion_sec,
            as_of=now - timedelta(minutes=1),
            injured=1,
        )
        rows = self._overview_by_barangay()
        self.assertEqual(rows['Poblacion']['flags'], ['CASUALTIES'])

    def test_evacuation_mismatch_compares_active_checked_in_excluding_discharged_and_transferred(self):
        now = timezone.now()
        # 5 active Checked-in people
        EvacuationRecord.objects.create(
            disaster=self.disaster,
            center=self.center,
            household=self.hh_active,
            people_count=5,
            entry_status=EntryStatus.CHECKED_IN,
            entered_at=now - timedelta(hours=2),
            discharged_at=None,
        )
        # 3 Discharged people (excluded)
        EvacuationRecord.objects.create(
            disaster=self.disaster,
            center=self.center,
            household=self.hh_discharged,
            people_count=3,
            entry_status=EntryStatus.DEPARTED,
            entered_at=now - timedelta(hours=2),
            discharged_at=now - timedelta(hours=1),
        )
        # 4 Transferred/discharged record with discharged_at set (excluded even if entry_status isn't Departed)
        EvacuationRecord.objects.create(
            disaster=self.disaster,
            center=self.center,
            household=self.hh_transferred,
            people_count=4,
            entry_status=EntryStatus.DEPARTED,
            entered_at=now - timedelta(hours=2),
            discharged_at=None,
        )

        # Report with people_evacuated=None: skip EVACUATION_MISMATCH even though active_checked_in=5.
        self.client.force_authenticate(self.secretary)
        unconfirmed_resp = self.client.post(
            reverse('situation-report-list'),
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (now - timedelta(minutes=20)).isoformat(),
                'situation_summary': 'Initial field check.',
            },
            format='json',
        )
        self.assertEqual(unconfirmed_resp.status_code, 201, unconfirmed_resp.json())

        rows = self._overview_by_barangay()
        self.assertNotIn('EVACUATION_MISMATCH', rows['Cambanac']['flags'])
        self.assertEqual(
            rows['Cambanac']['evacuation_comparison'],
            {'reported_evacuated': None, 'active_checked_in': 5},
        )

        # Mismatched confirmed people_evacuated=8 -> still accepted (201), raises EVACUATION_MISMATCH.
        self.client.force_authenticate(self.secretary)
        mismatch_resp = self.client.post(
            reverse('situation-report-list'),
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (now - timedelta(minutes=15)).isoformat(),
                'people_affected': 20,
                'people_evacuated': 8,
            },
            format='json',
        )
        self.assertEqual(mismatch_resp.status_code, 201, mismatch_resp.json())

        rows = self._overview_by_barangay()
        self.assertIn('EVACUATION_MISMATCH', rows['Cambanac']['flags'])
        self.assertEqual(
            rows['Cambanac']['evacuation_comparison'],
            {'reported_evacuated': 8, 'active_checked_in': 5},
        )

        # Newer report leaving people_evacuated=None keeps confirmed 8 != 5 mismatch.
        self.client.force_authenticate(self.secretary)
        partial_resp = self.client.post(
            reverse('situation-report-list'),
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (now - timedelta(minutes=10)).isoformat(),
                'situation_summary': 'Waiting for shelter roster.',
            },
            format='json',
        )
        self.assertEqual(partial_resp.status_code, 201, partial_resp.json())
        rows = self._overview_by_barangay()
        self.assertIn('EVACUATION_MISMATCH', rows['Cambanac']['flags'])

        # Matching active count (5) clears EVACUATION_MISMATCH.
        self.client.force_authenticate(self.secretary)
        matched_resp = self.client.post(
            reverse('situation-report-list'),
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (now - timedelta(minutes=5)).isoformat(),
                'people_affected': 20,
                'people_evacuated': 5,
            },
            format='json',
        )
        self.assertEqual(matched_resp.status_code, 201, matched_resp.json())
        rows = self._overview_by_barangay()
        self.assertNotIn('EVACUATION_MISMATCH', rows['Cambanac']['flags'])
        self.assertEqual(
            rows['Cambanac']['evacuation_comparison'],
            {'reported_evacuated': 5, 'active_checked_in': 5},
        )

        # Confirmed 0 against active 5 also raises EVACUATION_MISMATCH (0 != None).
        self.client.force_authenticate(self.secretary)
        zero_mismatch_resp = self.client.post(
            reverse('situation-report-list'),
            {
                'disaster': str(self.disaster.disaster_id),
                'as_of': (now - timedelta(minutes=2)).isoformat(),
                'people_affected': 20,
                'people_evacuated': 0,
            },
            format='json',
        )
        self.assertEqual(zero_mismatch_resp.status_code, 201, zero_mismatch_resp.json())
        rows = self._overview_by_barangay()
        self.assertIn('EVACUATION_MISMATCH', rows['Cambanac']['flags'])
        self.assertEqual(
            rows['Cambanac']['evacuation_comparison'],
            {'reported_evacuated': 0, 'active_checked_in': 5},
        )

    def test_list_filters_by_disaster_and_barangay_newest_first(self):
        now = timezone.now()
        older = SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=30),
            deceased=2,
        )
        newer = SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.cambanac,
            submitted_by=self.secretary,
            as_of=now - timedelta(minutes=5),
            deceased=1,
            correction_reason='Correction note',
        )
        SituationReport.objects.create(
            disaster=self.disaster,
            barangay=self.poblacion,
            submitted_by=self.poblacion_sec,
            as_of=now - timedelta(minutes=1),
            people_affected=10,
        )

        self.client.force_authenticate(self.mdrrmo)
        resp = self.client.get(
            reverse('situation-report-list'),
            {
                'disaster': str(self.disaster.disaster_id),
                'barangay': str(self.cambanac.barangay_id),
            },
        )
        self.assertEqual(resp.status_code, 200, resp.json())
        payload = resp.json()
        results = payload['results'] if isinstance(payload, dict) and 'results' in payload else payload
        self.assertEqual([r['report_id'] for r in results], [str(newer.report_id), str(older.report_id)])
        self.assertEqual(results[0]['submitted_by_name'], 'Ana Santos')
        self.assertEqual(results[0]['correction_reason'], 'Correction note')
