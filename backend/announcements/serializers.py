# backend/announcements/serializers.py
import json

from django.http import QueryDict
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers
from core.choices import RecipientType
from core.serializers import StrictModelSerializer

from .models import Announcement, AnnouncementCategory, AnnouncementRead, SMSLog, SMSNotification


class AnnouncementCategorySerializer(StrictModelSerializer):
    class Meta:
        model = AnnouncementCategory
        fields = ['announcement_category_id', 'category']
        read_only_fields = ['announcement_category_id']


class AnnouncementSerializer(StrictModelSerializer):
    categories = AnnouncementCategorySerializer(many=True, required=False)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            'announcement_id', 'barangay', 'title', 'body', 'is_public', 'posted_by',
            'image', 'image_url', 'published_at', 'expires_at', 'created_at', 'updated_at',
            'is_archived', 'archived_at', 'categories', 'is_read',
        ]
        # posted_by is always server-set from the requesting user. barangay
        # is too, EXCEPT for the MDRRMO Officer — they may choose one barangay
        # or send null/omit it for a municipality-wide announcement. The value
        # is enforced/validated in
        # AnnouncementViewSet._resolve_announcement_barangay, not here. It
        # stays out of read_only_fields so that field can carry client input;
        # every other role's submitted barangay is still fully discarded and
        # overridden server-side.
        read_only_fields = [
            'announcement_id', 'posted_by',
            'created_at', 'updated_at', 'is_archived', 'archived_at', 'is_read',
        ]
        extra_kwargs = {'barangay': {'required': False, 'allow_null': True}}

    def get_is_read(self, obj):
        annotated = getattr(obj, 'is_read', None)
        if annotated is not None:
            return bool(annotated)
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False
        return AnnouncementRead.objects.filter(announcement=obj, user=user).exists()

    def to_internal_value(self, data):
        # Multipart form submissions (used when an image file is attached)
        # can't carry a nested list natively — the frontend sends `categories`
        # as a JSON-encoded string in that case, so unpack it back into a list
        # before the nested serializer sees it.
        if isinstance(data, QueryDict) and isinstance(data.get('categories'), str):
            data = data.dict()
            try:
                data['categories'] = json.loads(data['categories']) if data['categories'] else []
            except ValueError:
                raise serializers.ValidationError({'categories': 'Invalid categories format.'})
        return super().to_internal_value(data)

    def validate_image(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('Announcement image must be 5 MB or smaller.')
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

    def validate(self, attrs):
        # An uploaded image takes precedence over an image URL — don't persist
        # both at once, same pattern as EvacuationCenter.
        if attrs.get('image'):
            attrs['image_url'] = ''
        return attrs

    def create(self, validated_data):
        categories_data = validated_data.pop('categories', [])
        announcement = Announcement.objects.create(**validated_data)
        for cat in categories_data:
            AnnouncementCategory.objects.create(announcement=announcement, **cat)
        return announcement

    def update(self, instance, validated_data):
        categories_data = validated_data.pop('categories', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if categories_data is not None:
            instance.categories.all().delete()
            for cat in categories_data:
                AnnouncementCategory.objects.create(announcement=instance, **cat)
        return instance


class SMSLogSerializer(StrictModelSerializer):
    class Meta:
        model = SMSLog
        fields = [
            'log_id', 'sms', 'household', 'contact_number', 'delivery_status',
            'gateway_message_id', 'gateway_response', 'attempt_count', 'sent_at',
            'is_archived', 'archived_at',
        ]
        read_only_fields = fields  # entirely system-generated when the broadcast is sent


class SMSNotificationListSerializer(StrictModelSerializer):
    """Broadcast summary for list screens — recipient logs are omitted.

    Embedding every ``SMSLog`` (one per household) in a 50-row page made a
    single list request tens of thousands of rows. The detail endpoint still
    returns the logs for the expandable audit table.
    """
    household_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, write_only=True,
    )
    idempotency_key = serializers.CharField(
        max_length=64, required=False, allow_blank=True, allow_null=True, write_only=True,
    )
    sent_by = serializers.SerializerMethodField()

    class Meta:
        model = SMSNotification
        fields = [
            'sms_id', 'barangay', 'subject', 'message_body', 'recipient_type',
            'total_recipients', 'sent_count', 'failed_count', 'status',
            'initiated_by', 'sent_by', 'sent_at', 'created_at', 'is_archived',
            'archived_at', 'household_ids', 'idempotency_key',
        ]
        read_only_fields = [
            'sms_id', 'barangay', 'total_recipients', 'sent_count', 'failed_count',
            'status', 'initiated_by', 'sent_at', 'created_at', 'is_archived', 'archived_at',
        ]

    def validate(self, attrs):
        if attrs.get('recipient_type') == RecipientType.CUSTOM and not attrs.get('household_ids'):
            raise serializers.ValidationError({
                'household_ids': 'Select at least one household for a custom broadcast.',
            })
        return attrs

    def get_sent_by(self, obj):
        if not obj.initiated_by_id:
            return ''
        user = obj.initiated_by
        full_name = f'{user.first_name or ""} {user.last_name or ""}'.strip()
        return full_name or user.username


class SMSNotificationSerializer(SMSNotificationListSerializer):
    logs = SMSLogSerializer(many=True, read_only=True)

    class Meta(SMSNotificationListSerializer.Meta):
        fields = SMSNotificationListSerializer.Meta.fields + ['logs']
