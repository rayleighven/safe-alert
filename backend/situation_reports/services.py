from datetime import timedelta

from django.db.models import Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.choices import EntryStatus
from core.models import Barangay
from evacuation_centers.models import EvacuationRecord

from .constants import SITUATION_REPORT_OVERDUE_MINUTES
from .models import SituationReport


COUNT_FIELDS = (
    'affected_households',
    'people_affected',
    'people_evacuated',
    'injured',
    'missing',
    'deceased',
)


def _age_minutes(reference_time, now):
    if reference_time is None:
        return None
    return max(0, int((now - reference_time).total_seconds() // 60))


def resolve_confirmed_counts(barangay_reports, *, fields=COUNT_FIELDS, now=None):
    """Resolve the last confirmed (non-null) count per field from newest-first reports.

    Carry-forward rules:
    - Reports are inspected in newest-first order (``-as_of``, ``-submitted_at``, ``-report_id``).
    - For each field independently, the effective confirmed value is taken from the most recent
      report for the disaster and barangay where that field ``is not None``.
    - Leaving a field ``None`` ("not confirmed") in a newer report never zeroes out or drops
      an earlier confirmed value, and ``None`` is never coerced to ``0`` (``0`` means confirmed
      none; ``None`` means unconfirmed).
    - The age of each confirmed value is measured in whole minutes from that confirming report's
      ``as_of`` timestamp, not ``submitted_at``.
    """
    now = now or timezone.now()
    latest_report = barangay_reports[0] if barangay_reports else None
    resolved = {}

    for field in fields:
        confirming = next((r for r in barangay_reports if getattr(r, field) is not None), None)
        if confirming is None:
            resolved[field] = {
                'value': None,
                'as_of': None,
                'submitted_at': None,
                'age_minutes': None,
                'is_carried_forward': False,
                'report_id': None,
            }
            continue

        resolved[field] = {
            'value': getattr(confirming, field),
            'as_of': confirming.as_of,
            'submitted_at': confirming.submitted_at,
            'age_minutes': _age_minutes(confirming.as_of, now),
            'is_carried_forward': latest_report is not None and confirming.report_id != latest_report.report_id,
            'report_id': confirming.report_id,
        }

    return resolved


def get_previous_confirmed_casualties(disaster, barangay, *, now=None):
    """Return the latest confirmed (non-null) ``deceased`` and ``missing`` values for a barangay."""
    reports = list(
        SituationReport.objects.filter(disaster=disaster, barangay=barangay)
        .order_by('-as_of', '-submitted_at', '-report_id')
    )
    resolved = resolve_confirmed_counts(reports, fields=('deceased', 'missing'), now=now)
    return {
        'deceased': resolved['deceased']['value'],
        'missing': resolved['missing']['value'],
    }


def _active_evacuee_counts_by_barangay(disaster, barangays):
    """Return active Checked-in evacuee headcounts keyed by ``barangay_id``.

    Only records with ``entry_status=EntryStatus.CHECKED_IN`` and
    ``discharged_at__isnull=True`` are included (discharged and transferred
    records are excluded).
    """
    barangay_ids = [barangay.barangay_id for barangay in barangays]
    if not barangay_ids:
        return {}
    rows = (
        EvacuationRecord.objects.filter(
            disaster=disaster,
            center__barangay_id__in=barangay_ids,
            entry_status=EntryStatus.CHECKED_IN,
            discharged_at__isnull=True,
        )
        .values('center__barangay_id')
        .annotate(
            active_evacuees=Coalesce(
                Sum(Coalesce('people_count', 'household__total_members', Value(0))),
                Value(0),
            )
        )
    )
    return {row['center__barangay_id']: row['active_evacuees'] for row in rows}


def _compute_barangay_flags(latest_report, confirmed_counts, active_evacuees):
    """Compute server-side condition and consistency flags for one barangay."""
    flags = []
    if latest_report is not None:
        if latest_report.road_access == SituationReport.RoadAccess.BLOCKED:
            flags.append('ROAD_BLOCKED')
        if (latest_report.urgent_needs or '').strip():
            flags.append('URGENT_NEEDS')

    if any(
        confirmed_counts[field]['value'] is not None and confirmed_counts[field]['value'] > 0
        for field in ('deceased', 'missing', 'injured')
    ):
        flags.append('CASUALTIES')

    reported_evacuated = confirmed_counts['people_evacuated']['value']
    if reported_evacuated is not None and reported_evacuated != active_evacuees:
        flags.append('EVACUATION_MISMATCH')

    return flags


def summarize_disaster_situation(disaster, *, barangays=None, now=None):
    """Single source of truth for per-barangay situation report status and disaster totals.

    Aggregation and freshness rules:
    - Reports per barangay are ordered newest-first by ``-as_of``, ``-submitted_at``, ``-report_id``.
    - Freshness and report ``age_minutes`` are computed from ``latest_report.as_of`` (or
      ``disaster.declared_at`` when a barangay has no reports yet) against
      ``disaster.report_interval_minutes`` (default 60).
    - Each count field per barangay uses the last confirmed (non-null) value via
      :func:`resolve_confirmed_counts`, preserving its original confirming report ``as_of`` and age.
    - Flags (``ROAD_BLOCKED``, ``URGENT_NEEDS``, ``CASUALTIES``, ``EVACUATION_MISMATCH``) are
      computed strictly server-side from confirmed counts, latest report conditions, and active
      ``Checked-in`` evacuation records (excluding discharged/transferred records).
    - Disaster-wide ``totals`` sum each barangay's last confirmed non-null value per field.
      ``None`` is never treated as ``0``: a field total is ``None`` when every barangay is
      unconfirmed (``None``), and ``0`` only when at least one barangay confirmed ``0``.
    """
    now = now or timezone.now()
    interval_minutes = getattr(disaster, 'report_interval_minutes', None) or SITUATION_REPORT_OVERDUE_MINUTES
    freshness_limit = timedelta(minutes=interval_minutes)

    if barangays is None:
        if disaster.barangay_id:
            barangays = list(Barangay.objects.filter(barangay_id=disaster.barangay_id).order_by('name'))
        else:
            barangays = list(Barangay.objects.all().order_by('name'))
    else:
        barangays = list(barangays)

    reports = (
        SituationReport.objects.filter(disaster=disaster, barangay__in=barangays)
        .select_related('barangay', 'submitted_by', 'disaster')
        .order_by('-as_of', '-submitted_at', '-report_id')
    )
    reports_by_barangay = {}
    for report in reports:
        reports_by_barangay.setdefault(report.barangay_id, []).append(report)

    active_evacuees_by_barangay = _active_evacuee_counts_by_barangay(disaster, barangays)

    rows = []
    for barangay in barangays:
        barangay_reports = reports_by_barangay.get(barangay.barangay_id, [])
        latest_report = barangay_reports[0] if barangay_reports else None
        confirmed_counts = resolve_confirmed_counts(barangay_reports, now=now)
        active_evacuees = active_evacuees_by_barangay.get(barangay.barangay_id, 0)
        flags = _compute_barangay_flags(latest_report, confirmed_counts, active_evacuees)

        if latest_report is None:
            age = now - disaster.declared_at
            freshness = 'Overdue' if age >= freshness_limit else 'No report'
            age_minutes = _age_minutes(disaster.declared_at, now)
        else:
            age = now - latest_report.as_of
            freshness = 'Overdue' if age >= freshness_limit else 'Current'
            age_minutes = _age_minutes(latest_report.as_of, now)

        rows.append({
            'barangay_id': barangay.barangay_id,
            'barangay_name': barangay.name,
            'latest_report_obj': latest_report,
            'freshness': freshness,
            'age_minutes': age_minutes,
            'confirmed_counts': confirmed_counts,
            'flags': flags,
            'evacuation_comparison': {
                'reported_evacuated': confirmed_counts['people_evacuated']['value'],
                'active_checked_in': active_evacuees,
            },
        })

    totals = {}
    for field in COUNT_FIELDS:
        values = [
            row['confirmed_counts'][field]['value']
            for row in rows
            if row['confirmed_counts'][field]['value'] is not None
        ]
        totals[field] = sum(values) if values else None

    return {
        'disaster': {
            'disaster_id': disaster.disaster_id,
            'name': disaster.name,
            'type': disaster.type,
            'status': disaster.status,
            'barangay_id': disaster.barangay_id,
            'barangay_name': disaster.barangay.name if disaster.barangay else None,
            'declared_at': disaster.declared_at,
            'report_interval_minutes': interval_minutes,
        },
        'freshness_limit_minutes': interval_minutes,
        'barangays': rows,
        'totals': totals,
    }
