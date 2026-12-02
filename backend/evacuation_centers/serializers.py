from PIL import Image, UnidentifiedImageError
from django.utils import timezone
from rest_framework import serializers
from core.serializers import StrictModelSerializer

from accounts.models import User
from core.choices import DisasterStatus, EntryStatus, UserRole, UserStatus
from core.models import Disaster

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
    class Meta:
        model = Disaster
        fields = ['disaster_id', 'type', 'name', 'status', 'declared_at', 'resolved_at']
        read_only_fields = ['disaster_id', 'declared_at']


class EvacuationRecordSerializer(StrictModelSerializer):
    class Meta:
        model = EvacuationRecord
        fields = [
            'record_id', 'disaster', 'center', 'household', 'entry_status', 'entered_at',
            'has_water', 'has_electricity', 'has_medical', 'has_food', 'discharged_at',
        ]
        read_only_fields = ['record_id']

    def validate(self, attrs):
        center = attrs.get('center', getattr(self.instance, 'center', None))
        household = attrs.get('household', getattr(self.instance, 'household', None))
        disaster = attrs.get('disaster', getattr(self.instance, 'disaster', None))
        entry_status = attrs.get(
            'entry_status',
            getattr(self.instance, 'entry_status', EntryStatus.CHECKED_IN),
        )

        if center and household and center.barangay_id != household.barangay_id:
            raise serializers.ValidationError({
                'household': 'The household and evacuation center must belong to the same barangay.'
            })

        was_checked_in = self.instance and self.instance.entry_status == EntryStatus.CHECKED_IN
        is_checking_in = entry_status == EntryStatus.CHECKED_IN and not was_checked_in
        is_new_check_in = self.instance is None and entry_status == EntryStatus.CHECKED_IN
        if (is_checking_in or is_new_check_in) and disaster and disaster.status != DisasterStatus.ONGOING:
            raise serializers.ValidationError({
                'disaster': 'Households can only check in during an ongoing disaster.'
            })

        if entry_status == EntryStatus.DEPARTED:
            attrs.setdefault('discharged_at', timezone.now())
        else:
            attrs['discharged_at'] = None
        return attrs
