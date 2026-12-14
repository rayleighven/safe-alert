import uuid
import logging

from django.db import connection
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from announcements.models import Announcement, SMSLog, SMSNotification
from core.choices import UserRole
from evacuation_centers.models import EvacuationCenter
from households.models import Household
from maps.models import HazardMap

from .models import Barangay
from .serializers import BarangaySerializer

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """Minimal readiness check; never returns internal connection details."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            connection.ensure_connection()
        except Exception:
            logger.exception('Readiness check failed while connecting to the database')
            return Response({'status': 'unavailable'}, status=503)
        return Response({'status': 'ok'})


class BarangayViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only barangay lookup, for populating pickers where a user must
    choose among barangays rather than being scoped to their own — e.g. the
    MDRRMO Officer's barangay selector when authoring an announcement, since
    that role isn't tied to a single barangay.

    This is a bounded lookup (two rows today) consumed by dropdowns that expect
    a plain array, so it deliberately opts out of list pagination.
    """
    serializer_class = BarangaySerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None
    queryset = Barangay.objects.all().order_by('name')


PRIORITIES = ('High', 'Medium', 'Low')


class DashboardSummaryView(APIView):
    """One aggregate query set for the dashboard.

    The dashboard previously downloaded every household, center, announcement
    and SMS broadcast just to count them in the browser. This endpoint computes
    the same figures in SQL, scoped exactly like the list endpoints, and returns
    only the small structures the dashboard actually renders (plus the top 10
    high-priority households and the per-purok breakdown).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        role = user.role
        is_mdrrmo = role == UserRole.MDRRMO_OFFICER
        is_resident = role == UserRole.RESIDENT

        barangay_id = self._requested_barangay(request) if is_mdrrmo else user.barangay_id

        households = Household.objects.filter(is_archived=False)
        centers = EvacuationCenter.objects.filter(is_archived=False)
        announcements = Announcement.objects.filter(is_archived=False)
        maps = HazardMap.objects.filter(is_archived=False)

        if is_resident:
            households = households.filter(resident_user=user)
            centers = centers.filter(barangay_id=user.barangay_id)
            maps = maps.filter(barangay_id=user.barangay_id)
            announcements = announcements.filter(
                Q(barangay_id=user.barangay_id) | Q(barangay__isnull=True)
            )
        elif is_mdrrmo:
            if barangay_id:
                households = households.filter(barangay_id=barangay_id)
                centers = centers.filter(barangay_id=barangay_id)
                announcements = announcements.filter(
                    Q(barangay_id=barangay_id) | Q(barangay__isnull=True)
                )
                maps = maps.filter(barangay_id=barangay_id)
        else:
            households = households.filter(barangay_id=barangay_id)
            centers = centers.filter(barangay_id=barangay_id)
            announcements = announcements.filter(
                Q(barangay_id=barangay_id) | Q(barangay__isnull=True)
            )
            maps = maps.filter(barangay_id=barangay_id)

        if is_resident:
            now = timezone.now()
            announcements = announcements.filter(is_public=True).filter(
                Q(published_at__isnull=True) | Q(published_at__lte=now),
                Q(expires_at__isnull=True) | Q(expires_at__gt=now),
            )

        return Response({
            'scope': {
                'barangay_id': str(barangay_id) if barangay_id else None,
                'all_barangays': is_mdrrmo and barangay_id is None,
            },
            'households': self._household_summary(households),
            'top_priority_households': self._top_priority_households(households),
            'evacuation_centers': self._center_summary(centers),
            'announcements': self._announcement_summary(announcements),
            'hazard_maps': self._map_summary(maps),
            'sms': self._sms_summary(request, is_resident),
        })

    @staticmethod
    def _requested_barangay(request):
        raw = request.query_params.get('barangay')
        if not raw:
            return None
        try:
            return uuid.UUID(str(raw))
        except (TypeError, ValueError, AttributeError):
            from rest_framework.exceptions import ValidationError
            raise ValidationError({'barangay': ['That is not a valid barangay id.']})

    @staticmethod
    def _household_summary(queryset):
        totals = queryset.aggregate(
            total=Count('household_id'),
            total_members=Sum('total_members'),
            high=Count('household_id', filter=Q(evacuation_priority='High')),
            medium=Count('household_id', filter=Q(evacuation_priority='Medium')),
            low=Count('household_id', filter=Q(evacuation_priority='Low')),
        )
        total = totals['total'] or 0
        by_priority = {
            'High': totals['high'] or 0,
            'Medium': totals['medium'] or 0,
            'Low': totals['low'] or 0,
        }
        assessed = sum(by_priority.values())

        puroks = (
            queryset.values('purok')
            .annotate(
                total=Count('household_id', filter=Q(evacuation_priority__in=PRIORITIES)),
                high=Count('household_id', filter=Q(evacuation_priority='High')),
                medium=Count('household_id', filter=Q(evacuation_priority='Medium')),
                low=Count('household_id', filter=Q(evacuation_priority='Low')),
            )
            .filter(total__gt=0)
            .order_by('purok')
        )

        return {
            'total': total,
            'assessed': assessed,
            'unassessed': max(total - assessed, 0),
            'total_members': totals['total_members'] or 0,
            'by_priority': by_priority,
            'puroks': [
                {
                    'name': row['purok'] or 'Unassigned',
                    'total': row['total'],
                    'high': row['high'],
                    'medium': row['medium'],
                    'low': row['low'],
                }
                for row in puroks
            ],
        }

    @staticmethod
    def _top_priority_households(queryset):
        rows = (
            queryset.filter(evacuation_priority__in=PRIORITIES)
            .order_by('-priority_score', 'household_number')
            .values(
                'household_id', 'household_number', 'head_of_family', 'purok',
                'evacuation_priority', 'priority_score', 'total_members',
            )[:10]
        )
        return [
            {**row, 'household_id': str(row['household_id'])}
            for row in rows
        ]

    @staticmethod
    def _center_summary(queryset):
        totals = queryset.aggregate(
            total=Count('center_id'),
            active=Count('center_id', filter=Q(status='Active')),
            capacity=Sum('capacity', filter=Q(status='Active')),
            occupancy=Sum('current_occupancy', filter=Q(status='Active')),
        )
        capacity = totals['capacity'] or 0
        occupancy = totals['occupancy'] or 0
        return {
            'total': totals['total'] or 0,
            'active': totals['active'] or 0,
            'capacity': capacity,
            'occupancy': occupancy,
            'utilization': round((occupancy / capacity) * 100, 1) if capacity else None,
        }

    @staticmethod
    def _announcement_summary(queryset):
        now = timezone.now()
        totals = queryset.aggregate(
            total=Count('announcement_id'),
            public=Count('announcement_id', filter=Q(is_public=True)),
            active=Count(
                'announcement_id',
                filter=(
                    Q(published_at__isnull=True) | Q(published_at__lte=now)
                ) & (
                    Q(expires_at__isnull=True) | Q(expires_at__gt=now)
                ),
            ),
        )
        return {
            'total': totals['total'] or 0,
            'public': totals['public'] or 0,
            'active': totals['active'] or 0,
        }

    @staticmethod
    def _map_summary(queryset):
        totals = queryset.aggregate(total=Count('map_id'))
        by_type = {
            row['hazard_type']: row['total']
            for row in queryset.values('hazard_type').annotate(total=Count('map_id'))
        }
        return {'total': totals['total'] or 0, 'by_type': by_type}

    @staticmethod
    def _sms_summary(request, is_resident):
        if is_resident or request.user.role == UserRole.BARANGAY_HEALTHWORKER:
            return {
                'broadcasts': 0, 'delivered': 0, 'failed': 0,
                'simulated': 0, 'pending': 0, 'delivery_rate': None,
            }

        broadcasts = SMSNotification.objects.filter(is_archived=False)
        if request.user.role != UserRole.MDRRMO_OFFICER:
            broadcasts = broadcasts.filter(barangay_id=request.user.barangay_id)

        logs = SMSLog.objects.filter(sms__in=broadcasts)
        totals = logs.aggregate(
            delivered=Count('log_id', filter=Q(delivery_status='Delivered')),
            failed=Count('log_id', filter=Q(delivery_status='Failed')),
            simulated=Count('log_id', filter=Q(delivery_status='Simulated')),
            pending=Count('log_id', filter=Q(delivery_status='Pending')),
        )
        delivered = totals['delivered'] or 0
        failed = totals['failed'] or 0
        decided = delivered + failed
        return {
            'broadcasts': broadcasts.count(),
            'delivered': delivered,
            'failed': failed,
            'simulated': totals['simulated'] or 0,
            'pending': totals['pending'] or 0,
            'delivery_rate': round((delivered / decided) * 100, 1) if decided else None,
        }
