from django.utils import timezone
from rest_framework import serializers

from core.choices import DisasterStatus, UserRole
from core.models import Disaster

from .models import SituationReport
from .constants import SITUATION_REPORT_OVERDUE_MINUTES


class SituationReportSerializer(serializers.ModelSerializer):
    barangay_name = serializers.CharField(source='barangay.name', read_only=True)
    submitted_by_name = serializers.SerializerMethodField()
    freshness = serializers.SerializerMethodField()
    age_minutes = serializers.SerializerMethodField()
    urgent_needs = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    situation_summary = serializers.CharField(required=False, allow_blank=True, max_length=3000)

    class Meta:
        model = SituationReport
        fields = [
            'report_id', 'disaster', 'barangay', 'barangay_name',
            'submitted_by_name', 'submitted_at', 'freshness', 'age_minutes',
            'affected_households', 'people_affected', 'people_evacuated',
            'injured', 'missing', 'deceased', 'road_access', 'water_status',
            'power_status', 'communications_status', 'urgent_needs',
            'situation_summary',
        ]
        read_only_fields = [
            'report_id', 'barangay', 'barangay_name', 'submitted_by_name',
            'submitted_at', 'freshness', 'age_minutes',
        ]

    def get_submitted_by_name(self, obj):
        return obj.submitted_by.get_full_name() or obj.submitted_by.username

    def get_freshness(self, obj):
        age = timezone.now() - obj.submitted_at
        return 'Overdue' if age.total_seconds() >= SITUATION_REPORT_OVERDUE_MINUTES * 60 else 'Current'

    def get_age_minutes(self, obj):
        return max(0, int((timezone.now() - obj.submitted_at).total_seconds() // 60))

    def validate_disaster(self, disaster):
        if disaster.status != DisasterStatus.ONGOING:
            raise serializers.ValidationError('Situation reports can only be submitted for an ongoing disaster.')

        user = self.context['request'].user
        if user.role != UserRole.MDRRMO_OFFICER:
            if not user.barangay_id:
                raise serializers.ValidationError('Your account has no barangay assignment.')
            if disaster.barangay_id not in (None, user.barangay_id):
                raise serializers.ValidationError('You can only report for a disaster in your barangay or a municipality-wide disaster.')
        return disaster

    def validate(self, attrs):
        counts = (
            'affected_households', 'people_affected', 'people_evacuated',
            'injured', 'missing', 'deceased',
        )
        has_count = any(attrs.get(field) is not None for field in counts)
        has_status = any(
            attrs.get(field, 'Unknown') != 'Unknown'
            for field in ('road_access', 'water_status', 'power_status', 'communications_status')
        )
        has_text = bool((attrs.get('urgent_needs') or '').strip() or (attrs.get('situation_summary') or '').strip())
        if not (has_count or has_status or has_text):
            raise serializers.ValidationError('Add at least one confirmed count, condition, urgent need, or situation summary.')
        return attrs

\n