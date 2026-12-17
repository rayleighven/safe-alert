from datetime import timedelta
from uuid import UUID

from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.choices import AuditAction, UserRole
from core.models import Barangay, Disaster
from core.utils import write_audit_log

from .models import SituationReport
from .permissions import SituationReportPermission
from .serializers import SituationReportSerializer
from .constants import SITUATION_REPORT_OVERDUE_MINUTES


FRESHNESS_LIMIT = timedelta(minutes=SITUATION_REPORT_OVERDUE_MINUTES)


class SituationReportViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = SituationReportSerializer
    permission_classes = [SituationReportPermission]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        queryset = SituationReport.objects.select_related(
            'disaster', 'barangay', 'submitted_by',
        ).order_by('-submitted_at')

        if user.role != UserRole.MDRRMO_OFFICER:
            queryset = queryset.filter(barangay_id=user.barangay_id)

        disaster_id = self.request.query_params.get('disaster')
        if disaster_id:
            try:
                disaster_id = UUID(str(disaster_id))
            except (TypeError, ValueError, AttributeError):
                raise ValidationError({'disaster': ['That is not a valid disaster id.']})
            queryset = queryset.filter(disaster_id=disaster_id)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        report = serializer.save(barangay=user.barangay, submitted_by=user)
        write_audit_log(
            user=user,
            action=AuditAction.CREATE,
            table_affected='situation_reports',
            record_id=report.report_id,
            request=request,
        )
        output = self.get_serializer(report)
        headers = self.get_success_headers(output.data)
        return Response(output.data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=False, methods=['get'])
    def overview(self, request):
        disaster_id = request.query_params.get('disaster')
        if not disaster_id:
            raise ValidationError({'disaster': ['Select a disaster to view its situation reports.']})

        user = request.user
        try:
            disaster_id = UUID(str(disaster_id))
        except (TypeError, ValueError, AttributeError):
            raise ValidationError({'disaster': ['That is not a valid disaster id.']})

        disaster_queryset = Disaster.objects.select_related('barangay')
        if user.role != UserRole.MDRRMO_OFFICER:
            if not user.barangay_id:
                return Response({'detail': 'Your account has no barangay assignment.'}, status=403)
            disaster_queryset = disaster_queryset.filter(
                Q(barangay=user.barangay) | Q(barangay__isnull=True),
            )
        disaster = get_object_or_404(disaster_queryset, disaster_id=disaster_id)

        barangays = Barangay.objects.all().order_by('name')
        if disaster.barangay_id:
            barangays = barangays.filter(barangay_id=disaster.barangay_id)
        if user.role != UserRole.MDRRMO_OFFICER:
            barangays = barangays.filter(barangay_id=user.barangay_id)

        latest_reports = SituationReport.objects.filter(disaster=disaster).select_related(
            'barangay', 'submitted_by',
        ).order_by('barangay_id', '-submitted_at').distinct('barangay_id')
        latest_by_barangay = {report.barangay_id: report for report in latest_reports}
        now = timezone.now()

        rows = []
        for barangay in barangays:
            report = latest_by_barangay.get(barangay.barangay_id)
            if report is None:
                age = now - disaster.declared_at
                age_minutes = max(0, int(age.total_seconds() // 60))
                rows.append({
                    'barangay_id': barangay.barangay_id,
                    'barangay_name': barangay.name,
                    'latest_report': None,
                    'freshness': 'Overdue' if age >= FRESHNESS_LIMIT else 'No report',
                    'age_minutes': age_minutes,
                })
                continue

            age = now - report.submitted_at
            rows.append({
                'barangay_id': barangay.barangay_id,
                'barangay_name': barangay.name,
                'latest_report': SituationReportSerializer(report, context={'request': request}).data,
                'freshness': 'Overdue' if age >= FRESHNESS_LIMIT else 'Current',
                'age_minutes': max(0, int(age.total_seconds() // 60)),
            })

        report_values = [row['latest_report'] for row in rows if row['latest_report']]
        count_fields = (
            'affected_households', 'people_affected', 'people_evacuated',
            'injured', 'missing', 'deceased',
        )
        totals = {
            field: (sum(item[field] for item in report_values if item[field] is not None)
                    if any(item[field] is not None for item in report_values) else None)
            for field in count_fields
        }

        return Response({
            'disaster': {
                'disaster_id': disaster.disaster_id,
                'name': disaster.name,
                'type': disaster.type,
                'status': disaster.status,
                'barangay_id': disaster.barangay_id,
                'barangay_name': disaster.barangay.name if disaster.barangay else None,
                'declared_at': disaster.declared_at,
            },
            'freshness_limit_minutes': int(FRESHNESS_LIMIT.total_seconds() // 60),
            'barangays': rows,
            'totals': totals,
        })

\n