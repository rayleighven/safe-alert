from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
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
from .services import summarize_disaster_situation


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
        ).order_by('-as_of', '-submitted_at', '-report_id')

        if user.role != UserRole.MDRRMO_OFFICER:
            queryset = queryset.filter(barangay_id=user.barangay_id)

        disaster_id = self.request.query_params.get('disaster')
        if disaster_id:
            try:
                disaster_id = UUID(str(disaster_id))
            except (TypeError, ValueError, AttributeError):
                raise ValidationError({'disaster': ['That is not a valid disaster id.']})
            queryset = queryset.filter(disaster_id=disaster_id)

        barangay_id = self.request.query_params.get('barangay')
        if barangay_id:
            try:
                barangay_id = UUID(str(barangay_id))
            except (TypeError, ValueError, AttributeError):
                raise ValidationError({'barangay': ['That is not a valid barangay id.']})
            queryset = queryset.filter(barangay_id=barangay_id)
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

        summary = summarize_disaster_situation(disaster, barangays=barangays)
        serializer_context = {'request': request}
        barangay_rows = []
        for row in summary['barangays']:
            latest_obj = row['latest_report_obj']
            barangay_rows.append({
                'barangay_id': row['barangay_id'],
                'barangay_name': row['barangay_name'],
                'latest_report': (
                    SituationReportSerializer(latest_obj, context=serializer_context).data
                    if latest_obj is not None
                    else None
                ),
                'freshness': row['freshness'],
                'age_minutes': row['age_minutes'],
                'confirmed_counts': row['confirmed_counts'],
                'flags': row['flags'],
                'evacuation_comparison': row['evacuation_comparison'],
            })

        return Response({
            'disaster': summary['disaster'],
            'freshness_limit_minutes': summary['freshness_limit_minutes'],
            'barangays': barangay_rows,
            'totals': summary['totals'],
        })
