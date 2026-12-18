from django.utils import timezone
from rest_framework import serializers

from core.choices import DisasterStatus, UserRole
from core.serializers import StrictWholeNumberField

from .constants import SITUATION_REPORT_OVERDUE_MINUTES
from .models import SituationReport
from .services import COUNT_FIELDS, get_previous_confirmed_casualties


class SituationReportSerializer(serializers.ModelSerializer):
    barangay_name = serializers.CharField(source='barangay.name', read_only=True)
    submitted_by_name = serializers.SerializerMethodField()
    freshness = serializers.SerializerMethodField()
    age_minutes = serializers.SerializerMethodField()
    as_of = serializers.DateTimeField(required=False, allow_null=False)
    correction_reason = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, max_length=1000,
    )
    affected_households = StrictWholeNumberField(required=False, allow_null=True, min_value=0)
    people_affected = StrictWholeNumberField(required=False, allow_null=True, min_value=0)
    people_evacuated = StrictWholeNumberField(required=False, allow_null=True, min_value=0)
    injured = StrictWholeNumberField(required=False, allow_null=True, min_value=0)
    missing = StrictWholeNumberField(required=False, allow_null=True, min_value=0)
    deceased = StrictWholeNumberField(required=False, allow_null=True, min_value=0)
    urgent_needs = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    situation_summary = serializers.CharField(required=False, allow_blank=True, max_length=3000)

    class Meta:
        model = SituationReport
        fields = [
            'report_id', 'disaster', 'barangay', 'barangay_name',
            'submitted_by_name', 'as_of', 'submitted_at', 'freshness', 'age_minutes',
            'affected_households', 'people_affected', 'people_evacuated',
            'injured', 'missing', 'deceased', 'road_access', 'water_status',
            'power_status', 'communications_status', 'urgent_needs',
            'situation_summary', 'correction_reason',
        ]
        read_only_fields = [
            'report_id', 'barangay', 'barangay_name', 'submitted_by_name',
            'submitted_at', 'freshness', 'age_minutes',
        ]

    def get_submitted_by_name(self, obj):
        return obj.submitted_by.get_full_name() or obj.submitted_by.username

    def get_freshness(self, obj):
        age = timezone.now() - obj.as_of
        limit_minutes = (
            obj.disaster.report_interval_minutes
            if obj.disaster_id and getattr(obj.disaster, 'report_interval_minutes', None)
            else SITUATION_REPORT_OVERDUE_MINUTES
        )
        return 'Overdue' if age.total_seconds() >= limit_minutes * 60 else 'Current'

    def get_age_minutes(self, obj):
        return max(0, int((timezone.now() - obj.as_of).total_seconds() // 60))

    def validate_as_of(self, value):
        if value > timezone.now():
            raise serializers.ValidationError('Report time (as_of) cannot be in the future.')
        return value

    def validate_disaster(self, disaster):
        if disaster.status != DisasterStatus.ONGOING:
            raise serializers.ValidationError('Situation reports can only be submitted for an ongoing disaster.')

        user = self.context['request'].user
        if user.role == UserRole.MDRRMO_OFFICER:
            raise serializers.ValidationError('MDRRMO Officers have read-only access to situation reports.')
        if not user.barangay_id:
            raise serializers.ValidationError('Your account has no barangay assignment.')
        if disaster.barangay_id not in (None, user.barangay_id):
            raise serializers.ValidationError('You can only report for a disaster in your barangay or a municipality-wide disaster.')
        return disaster

    def validate(self, attrs):
        if 'as_of' not in attrs:
            attrs['as_of'] = timezone.now()

        reason = (attrs.get('correction_reason') or '').strip()
        attrs['correction_reason'] = reason or None

        has_count = any(attrs.get(field) is not None for field in COUNT_FIELDS)
        has_status = any(
            attrs.get(field, 'Unknown') != 'Unknown'
            for field in ('road_access', 'water_status', 'power_status', 'communications_status')
        )
        has_text = bool((attrs.get('urgent_needs') or '').strip() or (attrs.get('situation_summary') or '').strip())
        if not (has_count or has_status or has_text):
            raise serializers.ValidationError('Add at least one confirmed count, condition, urgent need, or situation summary.')

        errors = {}
        affected_households = attrs.get('affected_households')
        people_affected = attrs.get('people_affected')
        people_evacuated = attrs.get('people_evacuated')

        # Cross-field comparisons only run when both values are confirmed (non-null).
        if people_evacuated is not None and people_affected is not None and people_evacuated > people_affected:
            errors['people_evacuated'] = 'People evacuated cannot exceed people affected.'
        if people_affected is not None and affected_households is not None and people_affected < affected_households:
            errors['people_affected'] = 'People affected must be at least the number of affected households.'

        disaster = attrs.get('disaster')
        user = self.context['request'].user
        if disaster and user and user.barangay_id:
            previous = get_previous_confirmed_casualties(disaster, user.barangay)
            new_deceased = attrs.get('deceased')
            new_missing = attrs.get('missing')
            deceased_decreased = (
                new_deceased is not None
                and previous['deceased'] is not None
                and new_deceased < previous['deceased']
            )
            missing_decreased = (
                new_missing is not None
                and previous['missing'] is not None
                and new_missing < previous['missing']
            )
            if (deceased_decreased or missing_decreased) and not reason:
                errors['correction_reason'] = (
                    'Provide a correction reason when decreasing a previously confirmed deceased or missing count.'
                )

        if errors:
            raise serializers.ValidationError(errors)

        return attrs
