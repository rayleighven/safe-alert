from PIL import Image, UnidentifiedImageError
from django.utils import timezone
from rest_framework import serializers
from core.serializers import StrictModelSerializer, StrictSerializer, StrictWholeNumberField

from accounts.models import User
from core.choices import DisasterStatus, EntryStatus, UserRole, UserStatus
from core.models import Disaster, DisasterImpact

from .models import EvacuationCenter, EvacuationRecord


class EvacuationCenterSerializer(StrictModelSerializer):
    # Only barangay staff accounts can be a center's contact person.
    contact_person_account = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(status=UserStatus.ACTIVE).exclude(role=UserRole.RESIDENT),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = EvacuationCenter
        fields = [
            'center_id', 'barangay', 'name', 'address', 'latitude', 'longitude',
            'capacity', 'current_occupancy',
            'status', 'contact_person', 'contact_number', 'contact_person_account',
            'managed_by', 'photo', 'photo_url',
            'created_at', 'updated_at', 'is_archived', 'archived_at',
        ]
        # barangay is set server-side from the requesting user, same pattern
        # as Household — prevents encoding a center into another barangay.
        read_only_fields = ['center_id', 'barangay', 'created_at', 'updated_at', 'is_archived', 'archived_at']
        # managed_by defaults to the requesting user (see
        # EvacuationCenterViewSet.perform_create) when omitted — it must not
        # be required, otherwise that fallback can never be reached because
        # serializer validation rejects the request first.
        extra_kwargs = {'managed_by': {'required': False}}

    def validate_photo(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('Evacuation center photo must be 5 MB or smaller.')
        try:
            image = Image.open(value)
            image.verify()
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            raise serializers.ValidationError('Upload a valid image file.')
        finally:
            # Pillow verification consumes the stream; rewind it so Django can
            # save the validated image afterward.
            value.seek(0)
        return value

    def validate_capacity(self, value):
        if value <= 0:
            raise serializers.ValidationError('Capacity must be greater than zero.')
        return value

    def validate(self, attrs):
        capacity = attrs.get('capacity', getattr(self.instance, 'capacity', None))
        occupancy = attrs.get('current_occupancy', getattr(self.instance, 'current_occupancy', None))
        if capacity is not None and occupancy is not None and occupancy > capacity:
            raise serializers.ValidationError({'current_occupancy': 'Current occupancy cannot exceed capacity.'})
        # An uploaded photo takes precedence over an image URL — don't persist
        # both at once, so there's never ambiguity over which one is shown.
        if attrs.get('photo'):
            attrs['photo_url'] = ''

        # The map pin is either complete or absent: half a coordinate cannot be
        # plotted, and the two fields are always saved together from the form.
        latitude = attrs.get('latitude', getattr(self.instance, 'latitude', None))
        longitude = attrs.get('longitude', getattr(self.instance, 'longitude', None))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({
                'latitude': 'Set both the latitude and longitude of the center, or clear the pin.',
            })
        if latitude is not None and not (-90 <= latitude <= 90):
            raise serializers.ValidationError({'latitude': 'Latitude must be between -90 and 90.'})
        if longitude is not None and not (-180 <= longitude <= 180):
            raise serializers.ValidationError({'longitude': 'Longitude must be between -180 and 180.'})

        # A linked account owns the contact details: the center always shows
        # that person's real name and the number on their account, so the two
        # text fields can never drift or be typed over.
        if 'contact_person_account' in attrs:
            account = attrs['contact_person_account']
            if account is None:
                attrs['contact_person'] = ''
                attrs['contact_number'] = ''
            else:
                request = self.context.get('request')
                center_barangay_id = getattr(self.instance, 'barangay_id', None)
                if center_barangay_id is None and request is not None:
                    center_barangay_id = getattr(request.user, 'barangay_id', None)
                if (
                    center_barangay_id is not None
                    and account.barangay_id is not None
                    and account.barangay_id != center_barangay_id
                ):
                    raise serializers.ValidationError({
                        'contact_person_account': 'Choose a contact person from this barangay.',
                    })
                attrs['contact_person'] = (
                    f'{account.first_name} {account.last_name}'.strip() or account.username
                )[:100]
                attrs['contact_number'] = (account.contact_number or '')[:20]
        return attrs


class DisasterSerializer(StrictModelSerializer):
    has_impact_log = serializers.SerializerMethodField()
    impact_finalized_by_name = serializers.SerializerMethodField()
    impact_finalized_at = serializers.SerializerMethodField()
    resolved_by_name = serializers.SerializerMethodField()
    reopened_by_name = serializers.SerializerMethodField()
    report_interval_minutes = StrictWholeNumberField(required=False, min_value=1)

    class Meta:
        model = Disaster
        fields = [
            'disaster_id', 'barangay', 'type', 'name', 'status', 'declared_at',
            'resolved_at', 'resolved_by', 'resolved_by_name',
            'reopened_at', 'reopened_by', 'reopened_by_name',
            'resolution_note', 'report_interval_minutes',
            'has_impact_log', 'impact_finalized_by_name', 'impact_finalized_at',
        ]
        read_only_fields = [
            'disaster_id', 'declared_at', 'resolved_at', 'resolved_by',
            'resolved_by_name', 'reopened_at', 'reopened_by',
            'reopened_by_name', 'resolution_note',
            'has_impact_log', 'impact_finalized_by_name', 'impact_finalized_at',
        ]
        extra_kwargs = {'barangay': {'required': False, 'allow_null': True}}

    def _get_impact(self, obj):
        try:
            return obj.impact_record
        except DisasterImpact.DoesNotExist:
            return None

    def get_has_impact_log(self, obj):
        return self._get_impact(obj) is not None

    def get_impact_finalized_by_name(self, obj):
        impact = self._get_impact(obj)
        if not impact or not impact.finalized_by:
            return None
        return self._display_name(impact.finalized_by)

    def get_impact_finalized_at(self, obj):
        impact = self._get_impact(obj)
        return impact.finalized_at if impact else None

    def _display_name(self, user):
        if not user:
            return None
        return user.get_full_name() or user.username

    def get_resolved_by_name(self, obj):
        return self._display_name(obj.resolved_by)

    def get_reopened_by_name(self, obj):
        return self._display_name(obj.reopened_by)

    def validate(self, attrs):
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None

        if user and user.is_authenticated and user.role != UserRole.MDRRMO_OFFICER:
            if not user.barangay_id:
                raise serializers.ValidationError('Your account has no barangay assignment.')
            if 'barangay' in attrs:
                requested_barangay = attrs['barangay']
                if requested_barangay is None or requested_barangay.barangay_id != user.barangay_id:
                    raise serializers.ValidationError({
                        'barangay': 'You can only declare or modify disasters for your own barangay.',
                    })
            if self.instance is None:
                attrs['barangay'] = user.barangay

        if self.instance is None:
            requested_status = attrs.get('status', DisasterStatus.ONGOING)
            if requested_status != DisasterStatus.ONGOING or attrs.get('resolved_at'):
                raise serializers.ValidationError({
                    'status': 'Newly declared disasters must start with Ongoing status.',
                })
            attrs['status'] = DisasterStatus.ONGOING
        elif 'status' in attrs and attrs['status'] != self.instance.status:
            raise serializers.ValidationError({
                'status': 'Disaster status cannot be changed via update. Use the resolve or reopen endpoint.',
            })

        return attrs


class DisasterResolveSerializer(StrictSerializer):
    resolution_note = serializers.CharField(required=False, allow_blank=True, default='')
    confirm_open_checkins = serializers.BooleanField(required=False, default=False)
    confirm_urgent_needs = serializers.BooleanField(required=False, default=False)


class DisasterReopenSerializer(StrictSerializer):
    reason = serializers.CharField(required=False, allow_blank=True, default='')


class DisasterImpactSerializer(StrictModelSerializer):
    logged_by_name = serializers.SerializerMethodField()
    finalized_by_name = serializers.SerializerMethodField()

    class Meta:
        model = DisasterImpact
        fields = [
            'impact_id', 'disaster', 'logged_by_name', 'logged_at',
            'finalized_by', 'finalized_by_name', 'finalized_at',
            'affected_households', 'people_affected', 'people_evacuated',
            'injured', 'missing', 'deceased', 'houses_damaged',
            'houses_destroyed', 'estimated_damage_cost',
            'infrastructure_damage', 'agriculture_damage', 'other_damage',
        ]
        read_only_fields = [
            'impact_id', 'disaster', 'logged_by_name', 'logged_at',
            'finalized_by', 'finalized_by_name', 'finalized_at',
        ]

    def get_logged_by_name(self, obj):
        return obj.logged_by.get_full_name() or obj.logged_by.username

    def get_finalized_by_name(self, obj):
        if not obj.finalized_by:
            return None
        return obj.finalized_by.get_full_name() or obj.finalized_by.username

    def validate_estimated_damage_cost(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError('Estimated damage cost cannot be negative.')
        return value

    def validate(self, attrs):
        count_fields = (
            'affected_households', 'people_affected', 'people_evacuated',
            'injured', 'missing', 'deceased', 'houses_damaged', 'houses_destroyed',
        )
        has_count = any(attrs.get(field) is not None for field in count_fields)
        has_cost = attrs.get('estimated_damage_cost') is not None
        has_notes = any(
            (attrs.get(field, getattr(self.instance, field, '') if self.instance else '') or '').strip()
            for field in ('infrastructure_damage', 'agriculture_damage', 'other_damage')
        )
        if not (has_count or has_cost or has_notes):
            raise serializers.ValidationError('Enter at least one confirmed count, estimated cost, or damage note.')
        return attrs


class EvacuationRecordSerializer(StrictModelSerializer):
    household_label = serializers.SerializerMethodField()
    people_count = serializers.SerializerMethodField()

    class Meta:
        model = EvacuationRecord
        fields = [
            'record_id', 'disaster', 'center', 'household', 'household_label',
            'people_count', 'entry_status', 'entered_at',
            'has_water', 'has_electricity', 'has_medical', 'has_food', 'discharged_at',
        ]
        read_only_fields = ['record_id', 'household_label', 'people_count']
        # Partial UniqueConstraint (only while Checked-in) is enforced in validate()
        # and at the DB level; DRF's auto-generated validator ignores condition=.
        validators = []

    def get_household_label(self, obj):
        return f'{obj.household.household_number} - {obj.household.head_of_family}'

    def get_people_count(self, obj):
        if obj.people_count is not None:
            return obj.people_count
        return obj.household.total_members if obj.household_id else 0

    def validate(self, attrs):
        center = attrs.get('center', getattr(self.instance, 'center', None))
        household = attrs.get('household', getattr(self.instance, 'household', None))
        disaster = attrs.get('disaster', getattr(self.instance, 'disaster', None))
        entry_status = attrs.get(
            'entry_status',
            getattr(self.instance, 'entry_status', EntryStatus.CHECKED_IN),
        )
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None

        was_checked_in = self.instance and self.instance.entry_status == EntryStatus.CHECKED_IN
        is_checking_in = entry_status == EntryStatus.CHECKED_IN and not was_checked_in
        is_new_check_in = self.instance is None and entry_status == EntryStatus.CHECKED_IN
        center_changed = self.instance is None or (center and center.pk != self.instance.center_id)
        household_changed = self.instance is None or (household and household.pk != self.instance.household_id)

        if center and center.is_archived and (is_new_check_in or is_checking_in or center_changed):
            raise serializers.ValidationError({
                'center': 'Archived evacuation centers cannot be used for evacuation records.',
            })

        if household and household.is_archived and (is_new_check_in or is_checking_in or household_changed):
            raise serializers.ValidationError({
                'household': 'Archived households cannot be used for evacuation records.',
            })

        if center and household and center.barangay_id != household.barangay_id:
            raise serializers.ValidationError({
                'household': 'The household and evacuation center must belong to the same barangay.'
            })

        if disaster and disaster.barangay_id is not None and center and disaster.barangay_id != center.barangay_id:
            raise serializers.ValidationError({
                'disaster': 'The disaster belongs to a different barangay from the evacuation center.'
            })

        if user and user.is_authenticated and user.role != UserRole.MDRRMO_OFFICER:
            if not user.barangay_id:
                raise serializers.ValidationError('Your account has no barangay assignment.')
            if center and center.barangay_id != user.barangay_id:
                raise serializers.ValidationError({
                    'center': 'You cannot create or modify evacuation records for another barangay\'s center.'
                })
            if household and household.barangay_id != user.barangay_id:
                raise serializers.ValidationError({
                    'household': 'You cannot create or modify evacuation records for another barangay\'s household.'
                })
            if disaster and disaster.barangay_id is not None and disaster.barangay_id != user.barangay_id:
                raise serializers.ValidationError({
                    'disaster': 'You cannot use a disaster scoped to another barangay.'
                })

        if (is_checking_in or is_new_check_in) and disaster and disaster.status != DisasterStatus.ONGOING:
            raise serializers.ValidationError({
                'disaster': 'Households can only check in during an ongoing disaster.'
            })

        if entry_status == EntryStatus.CHECKED_IN and household and disaster:
            duplicate = EvacuationRecord.objects.filter(
                household=household,
                disaster=disaster,
                entry_status=EntryStatus.CHECKED_IN,
            )
            if self.instance is not None:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError({
                    'household': 'This household is already checked in for this disaster.',
                })

        if entry_status == EntryStatus.DEPARTED:
            attrs.setdefault('discharged_at', timezone.now())
        else:
            attrs['discharged_at'] = None
        return attrs
