import uuid

from django.http import FileResponse, Http404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from accounts.permissions import IsResident
from core.choices import AuditAction, UserRole
from core.models import Barangay
from core.utils import write_audit_log
from evacuation_centers.models import EvacuationCenter
from households.models import Household

from .permissions import CanViewEvacuationCenterReport, CanViewHouseholdReport
from .pdf_utils import build_pdf_report


HOUSEHOLD_HEADERS = [
    'Household #', 'Head of Family', 'Purok', 'Members',
    'Vulnerability Level', 'Prototype CART Leaf Share (%)',
]
HOUSEHOLD_NAME_PUROK_HEADERS = ['Head of Family', 'Purok']
CENTER_HEADERS = ['Name', 'Status', 'Capacity (Persons)', 'Occupancy (Persons)', 'Contact Person', 'Contact Number']

# A PDF is generated synchronously and held in memory. Cap the row count so a
# municipality-wide export cannot exhaust a worker; operators narrow the
# filter and download the next slice instead of pulling an unbounded table.
MAX_REPORT_ROWS = 2000

# The stored level is Low/Medium/High; "Moderate" reads better to officers.
VULNERABILITY_LEVEL_LABELS = {'Low': 'Low', 'Medium': 'Moderate', 'High': 'High'}
CONFIDENCE_NOTE = (
    'This percentage is the share of synthetic training examples in the same CART decision-tree leaf. '
    'This prototype has not been validated as a real-world risk measure or evacuation recommendation.'
)


def _household_row(household):
    return [
        household.household_number,
        household.head_of_family,
        household.purok,
        household.total_members,
        household.evacuation_priority or '—',
        household.priority_score if household.priority_score is not None else '—',
    ]


def _center_row(center):
    return [
        center.name,
        center.status,
        center.capacity,
        center.current_occupancy,
        center.contact_person or '—',
        center.contact_number or '—',
    ]


def _report_barangay(request):
    """Resolve which barangay a report covers.

    Barangay users are always scoped to their own barangay. The MDRRMO Officer
    may pass ``?barangay=<uuid>`` to print one barangay's report, or omit it to
    print the municipality-wide report.
    """
    if request.user.role != UserRole.MDRRMO_OFFICER:
        if not request.user.barangay_id:
            raise PermissionDenied('Your account has no barangay assignment.')
        return request.user.barangay, False

    raw = request.query_params.get('barangay')
    if not raw:
        return None, True

    try:
        barangay_id = uuid.UUID(str(raw))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError({'barangay': ['That is not a valid barangay id.']})

    barangay = Barangay.objects.filter(pk=barangay_id).first()
    if barangay is None:
        raise ValidationError({'barangay': ['That barangay does not exist.']})
    return barangay, True


def _household_layout(request):
    layout = request.query_params.get('layout', 'full')
    if layout not in {'full', 'names'}:
        raise ValidationError({'layout': ['Use "full" or "names".']})
    return layout


class HouseholdReportView(APIView):
    """
    GET /api/reports/households/
    GET /api/reports/households/?priority=High
    Barangay-scoped for everyone except MDRRMO (sees both barangays).
    """
    permission_classes = [IsAuthenticated, CanViewHouseholdReport]

    def get(self, request):
        barangay, is_mdrrmo = _report_barangay(request)
        layout = _household_layout(request)
        queryset = Household.objects.filter(is_archived=False)

        if barangay is not None:
            queryset = queryset.filter(barangay=barangay)

        priority = request.query_params.get('priority')
        if priority:
            queryset = queryset.filter(evacuation_priority=priority)

        queryset = queryset.order_by('household_number')
        total = queryset.count()

        if layout == 'names':
            headers = HOUSEHOLD_NAME_PUROK_HEADERS
            rows = [[h.head_of_family, h.purok] for h in queryset[:MAX_REPORT_ROWS]]
        else:
            headers = HOUSEHOLD_HEADERS
            rows = [_household_row(h) for h in queryset[:MAX_REPORT_ROWS]]

        subtitle_parts = []
        if is_mdrrmo and barangay is None:
            subtitle_parts.append('All Barangays')
        if priority:
            subtitle_parts.append(
                f'{VULNERABILITY_LEVEL_LABELS.get(priority, priority)} vulnerability'
            )
        if layout == 'names':
            subtitle_parts.append('Names & puroks')
        subtitle = ' — '.join(subtitle_parts)

        note = CONFIDENCE_NOTE if layout == 'full' else None
        if total > MAX_REPORT_ROWS:
            truncation = (
                f'Showing the first {MAX_REPORT_ROWS:,} of {total:,} households. '
                'Narrow the filter to export the remainder.'
            )
            note = f'{truncation} {note}' if note else truncation

        buffer = build_pdf_report(
            title='Household Report',
            subtitle=subtitle,
            headers=headers,
            rows=rows,
            generated_by=request.user.get_full_name() or request.user.username,
            note=note,
            barangay=barangay,
            is_mdrrmo=is_mdrrmo and barangay is None,
        )

        write_audit_log(
            user=request.user,
            action=AuditAction.CREATE,
            table_affected='households',
            record_id=None,
            request=request,
        )

        return FileResponse(buffer, as_attachment=True, filename='household_report.pdf')


class EvacuationCenterReportView(APIView):
    """
    GET /api/reports/evacuation-centers/
    Barangay-scoped for everyone except MDRRMO (sees both barangays).
    """
    permission_classes = [IsAuthenticated, CanViewEvacuationCenterReport]

    def get(self, request):
        barangay, is_mdrrmo = _report_barangay(request)
        queryset = EvacuationCenter.objects.filter(is_archived=False)

        if barangay is not None:
            queryset = queryset.filter(barangay=barangay)

        queryset = queryset.order_by('name')
        total = queryset.count()
        rows = [_center_row(c) for c in queryset[:MAX_REPORT_ROWS]]

        subtitle = 'All Barangays' if is_mdrrmo and barangay is None else ''
        note = None
        if total > MAX_REPORT_ROWS:
            note = (
                f'Showing the first {MAX_REPORT_ROWS:,} of {total:,} centers. '
                'Narrow the filter to export the remainder.'
            )

        buffer = build_pdf_report(
            title='Evacuation Center Report',
            subtitle=subtitle,
            headers=CENTER_HEADERS,
            rows=rows,
            generated_by=request.user.get_full_name() or request.user.username,
            note=note,
            barangay=barangay,
            is_mdrrmo=is_mdrrmo and barangay is None,
        )

        write_audit_log(
            user=request.user,
            action=AuditAction.CREATE,
            table_affected='evacuation_centers',
            record_id=None,
            request=request,
        )

        return FileResponse(buffer, as_attachment=True, filename='evacuation_center_report.pdf')


class MyHouseholdReportView(APIView):
    """
    GET /api/reports/my-household/
    Resident-only, PDF of their own linked household (via Household.resident_user).
    """
    permission_classes = [IsAuthenticated, IsResident]

    def get(self, request):
        household = getattr(request.user, 'resident_household', None)
        if household is None or household.is_archived:
            raise Http404('No household is linked to this account.')

        buffer = build_pdf_report(
            title='My Household Report',
            subtitle='',
            headers=HOUSEHOLD_HEADERS[:4],
            rows=[_household_row(household)[:4]],
            generated_by=request.user.get_full_name() or request.user.username,
            barangay=household.barangay,
        )

        write_audit_log(
            user=request.user,
            action=AuditAction.CREATE,
            table_affected='households',
            record_id=household.household_id,
            request=request,
        )

        return FileResponse(buffer, as_attachment=True, filename='my_household_report.pdf')
