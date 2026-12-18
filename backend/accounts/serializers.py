import ipaddress
import secrets
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.choices import UserRole, UserStatus
from core.serializers import StrictRequiredFieldsMixin, StrictModelSerializer, StrictSerializer
from core.models import Barangay
from .models import AuditLog, User, UserAddress
from .usernames import generate_resident_username, suggest_staff_username
from .validators import (
    clean_contact_number,
    clean_person_name,
    clean_philippine_mobile_number,
    validate_person_name,
)

# An account may rename itself once every 30 days.
USERNAME_CHANGE_COOLDOWN = timedelta(days=30)


class CredentialDeliverySerializerMixin:
    """Generates an initial password and records how it may be delivered."""
    def _set_generated_password(self):
        # URL-safe characters make the password easy to copy from an email or
        # a one-time dialog while still being cryptographically random.
        password = secrets.token_urlsafe(18)
        validate_password(password)
        self.generated_password = password
        return password


class CustomTokenObtainPairSerializer(StrictRequiredFieldsMixin, TokenObtainPairSerializer):
    """
    Extends the default JWT login serializer to:
    - reject login for users whose status is not Active
    - embed role, status, barangay_id, and user_id as extra claims in the token
    - return a compact user object alongside the tokens for the frontend to store
    """
    access_area = serializers.CharField(write_only=True, required=False)

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['user_id'] = str(user.user_id)
        token['username'] = user.username
        token['role'] = user.role
        token['status'] = user.status
        token['barangay_id'] = str(user.barangay_id) if user.barangay_id else None
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        avatar_url = self.user.avatar.url if self.user.avatar else None
        request = self.context.get('request')
        if avatar_url and request:
            avatar_url = request.build_absolute_uri(avatar_url)

        if self.user.status != UserStatus.ACTIVE:
            raise serializers.ValidationError(
                'This account is not active. Contact your Barangay Secretary for assistance.'
            )

        access_area = attrs.get('access_area')
        if access_area == 'MDRRMO':
            if self.user.role != UserRole.MDRRMO_OFFICER:
                raise serializers.ValidationError({'access_area': 'This account is not an MDRRMO account.'})
        elif access_area in {'Cambanac', 'Poblacion'}:
            if not self.user.barangay or self.user.barangay.name.casefold() != access_area.casefold():
                raise serializers.ValidationError({'access_area': 'This account is not registered under the selected barangay.'})

        data['user'] = {
            'user_id': str(self.user.user_id),
            'username': self.user.username,
            'email': self.user.email,
            'first_name': self.user.first_name,
            'last_name': self.user.last_name,
            'avatar': avatar_url,
            'role': self.user.role,
            'status': self.user.status,
            'must_change_password': self.user.must_change_password,
            'assigned_purok': self.user.assigned_purok,
            'barangay_id': str(self.user.barangay_id) if self.user.barangay_id else None,
            'barangay_name': self.user.barangay.name if self.user.barangay else None,
        }
        return data


class UserAddressSerializer(StrictModelSerializer):
    class Meta:
        model = UserAddress
        fields = [
            'address_id', 'street', 'sitio', 'barangay',
            'municipality', 'province', 'address_type',
        ]
        read_only_fields = ['address_id']


class UserProfileSerializer(StrictModelSerializer):
    """
    Self-service profile serializer. Role, status, and barangay are
    read-only here — only a Barangay Secretary (via UserAdminSerializer)
    can change those.
    """
    addresses = UserAddressSerializer(many=True, read_only=True)
    barangay_name = serializers.CharField(source='barangay.name', read_only=True)
    # When the username may next be changed (username_changed_at + 30 days).
    username_change_available_at = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'user_id', 'username', 'email', 'first_name', 'last_name', 'contact_number',
            'avatar', 'role', 'status', 'must_change_password', 'barangay',
            'barangay_name', 'assigned_purok', 'addresses', 'username_changed_at', 'username_change_available_at',
        ]
        read_only_fields = [
            'user_id', 'role', 'status', 'must_change_password', 'barangay', 'assigned_purok',
            'username_changed_at', 'username_change_available_at',
        ]
        extra_kwargs = {'username': {'required': False}}

    def get_username_change_available_at(self, obj):
        if not obj.username_changed_at:
            return None
        return obj.username_changed_at + USERNAME_CHANGE_COOLDOWN

    def validate_username(self, value):
        """Usernames are editable, but only once every 30 days."""
        username = (value or '').strip()
        if not username:
            raise serializers.ValidationError('Username cannot be empty.')
        if self.instance and username.lower() == self.instance.username.lower():
            return self.instance.username  # unchanged — not a "change"
        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError('That username is already taken.')
        if self.instance and self.instance.username_changed_at:
            next_allowed = self.instance.username_changed_at + USERNAME_CHANGE_COOLDOWN
            if timezone.now() < next_allowed:
                raise serializers.ValidationError(
                    'You can change your username once every 30 days. '
                    f'You can change it again on {next_allowed:%B} {next_allowed.day}, {next_allowed.year}.'
                )
        return username

    def update(self, instance, validated_data):
        new_username = validated_data.get('username')
        if new_username and new_username.lower() != instance.username.lower():
            validated_data['username_changed_at'] = timezone.now()
        return super().update(instance, validated_data)

    def validate_contact_number(self, value):
        # Evacuation centers reuse this number, so it must be a real number.
        return clean_philippine_mobile_number(value)

    def validate_avatar(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('Profile picture must be 5 MB or smaller.')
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

    def validate_first_name(self, value):
        # A profile always carries a name: blank is rejected, and digits are
        # never valid in a first name.
        return validate_person_name(value, 'First name')

    def validate_last_name(self, value):
        return validate_person_name(value, 'Last name')

    def validate(self, attrs):
        if self.instance and self.instance.role == UserRole.RESIDENT:
            for field, label in (('first_name', 'First name'), ('last_name', 'Last name')):
                if field in attrs and attrs[field] != getattr(self.instance, field):
                    raise serializers.ValidationError({
                        field: f'{label} can only be changed by the Barangay Secretary.',
                    })

        # A profile always carries a contact number: it is what an evacuation
        # center shows when this account is chosen as its contact person.
        contact_number = attrs.get('contact_number', getattr(self.instance, 'contact_number', None))
        if not (contact_number or '').strip():
            raise serializers.ValidationError({'contact_number': 'Contact number is required.'})
        return attrs


class ChangePasswordSerializer(StrictSerializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value

    def validate_current_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value

    def validate(self, attrs):
        if attrs.get('new_password') != attrs.get('confirm_password'):
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return attrs

    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        # Choosing a new password satisfies the first-login requirement.
        user.must_change_password = False
        user.save(update_fields=['password', 'must_change_password'])
        return user


class PasswordResetRequestSerializer(StrictSerializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(StrictSerializer):
    email = serializers.EmailField()
    otp = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Enter the six-digit code from your email.'})
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        return attrs


class UserAdminSerializer(CredentialDeliverySerializerMixin, StrictModelSerializer):
    """
    Full account management serializer for the Barangay Secretary:
    create/edit any user's role, barangay assignment, and status.
    """
    barangay = serializers.SlugRelatedField(
        slug_field='name',
        queryset=Barangay.objects.all(),
        required=False,
        allow_null=True,
    )
    resident_household_id = serializers.SerializerMethodField()
    credential_delivery = serializers.ChoiceField(
        choices=['email', 'screen'], write_only=True, required=False,
        help_text='Send credentials by email or return the password once to the creator.',
    )
    # Optional: when omitted or blank the server suggests one from the name,
    # so the Secretary can never be blocked by an "already taken" username.
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    class Meta:
        model = User
        fields = [
            'user_id', 'username', 'email', 'first_name', 'last_name', 'contact_number',
            'avatar', 'role', 'barangay', 'status', 'assigned_purok',
            'resident_household_id', 'credential_delivery', 'must_change_password',
        ]
        read_only_fields = ['user_id', 'avatar', 'must_change_password']

    def validate_contact_number(self, value):
        return clean_contact_number(value)

    def get_resident_household_id(self, obj):
        if obj.role != UserRole.RESIDENT:
            return None
        try:
            return str(obj.resident_household.household_id)
        except ObjectDoesNotExist:
            return None

    def validate_email(self, value):
        if not value:
            return value
        existing = User.objects.filter(email__iexact=value)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError('This email is already in use.')
        return value

    def validate_first_name(self, value):
        # Optional on this form, but a name that is entered must be letters only.
        return clean_person_name(value, 'First name')

    def validate_last_name(self, value):
        return clean_person_name(value, 'Last name')

    def validate_username(self, value):
        # Blank is allowed on create (the server suggests a username) and on
        # update (leave the current username unchanged).
        if not value:
            return value
        existing = User.objects.filter(username__iexact=value)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError('This username is already taken.')
        return value

    def validate_role(self, value):
        # There is exactly one Barangay Secretary per barangay — the account
        # that administers the others — so it cannot be handed out from the
        # account forms. An existing secretary keeps its own role untouched.
        if value == UserRole.BARANGAY_SECRETARY and (
            self.instance is None or self.instance.role != UserRole.BARANGAY_SECRETARY
        ):
            raise serializers.ValidationError(
                'A barangay has only one Barangay Secretary. Choose a different role for this account.'
            )
        return value

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get('credential_delivery'):
                raise serializers.ValidationError({'credential_delivery': 'Choose how to deliver the generated credentials.'})
            if not attrs.get('email'):
                raise serializers.ValidationError({'email': 'Email is required when creating an account.'})
        # Every account carries a mobile number: evacuation centers reuse it
        # when the account is chosen as a center's contact person.
        if self.instance is None or 'contact_number' in attrs:
            if not (attrs.get('contact_number') or '').strip():
                raise serializers.ValidationError({'contact_number': 'Contact number is required.'})
        role = attrs.get('role', getattr(self.instance, 'role', None))
        request = self.context.get('request')

        # Barangay Secretaries manage accounts only inside their own barangay.
        # Force the assignment server-side so a crafted request cannot create
        # or transfer an account to another barangay.
        if request and request.user.role == UserRole.BARANGAY_SECRETARY:
            if not request.user.barangay_id:
                raise serializers.ValidationError('Your secretary account has no barangay assignment.')
            if role == UserRole.MDRRMO_OFFICER:
                raise serializers.ValidationError({
                    'role': 'Barangay Secretaries cannot create or manage municipal-level MDRRMO accounts.'
                })
            requested_barangay = attrs.get('barangay')
            if requested_barangay and requested_barangay != request.user.barangay:
                raise serializers.ValidationError({
                    'barangay': 'You can only manage accounts assigned to your own barangay.'
                })
            attrs['barangay'] = request.user.barangay

        if 'barangay' in attrs:
            barangay = attrs['barangay']
        elif self.instance:
            barangay = self.instance.barangay
        else:
            barangay = None

        if role == UserRole.MDRRMO_OFFICER:
            if barangay:
                raise serializers.ValidationError({
                    'barangay': 'MDRRMO Officer accounts are municipal-level and must not be tied to a specific barangay.'
                })
        else:
            if not barangay:
                raise serializers.ValidationError({
                    'barangay': 'This role must be tied to a specific barangay — every account except MDRRMO Officer requires one.'
                })

        # Every barangay official account is assigned to a purok: it scopes the
        # Healthworker's assessments and the household work of the others. Only a
        # Resident account inherits its purok from the household.
        if self.instance is None and role != UserRole.RESIDENT:
            if not (attrs.get('assigned_purok') or '').strip():
                raise serializers.ValidationError({
                    'assigned_purok': 'Choose the purok this account is assigned to.',
                })

        # The Secretary is the account that manages the barangay's accounts, so
        # it must stay active — otherwise the barangay could lock itself out.
        new_status = attrs.get('status')
        if role == UserRole.BARANGAY_SECRETARY and new_status and new_status != UserStatus.ACTIVE:
            raise serializers.ValidationError({
                'status': 'The Barangay Secretary account cannot be set to another status — it must stay active.',
            })

        # A barangay has exactly one active Secretary. Demoting the last one
        # (including self-demotion) would leave nobody able to administer
        # accounts, so require another active Secretary to exist first.
        if (
            self.instance
            and self.instance.role == UserRole.BARANGAY_SECRETARY
            and self.instance.status == UserStatus.ACTIVE
            and role != UserRole.BARANGAY_SECRETARY
        ):
            other_active_secretaries = User.objects.filter(
                barangay_id=self.instance.barangay_id,
                role=UserRole.BARANGAY_SECRETARY,
                status=UserStatus.ACTIVE,
                is_active=True,
            ).exclude(pk=self.instance.pk)
            if not other_active_secretaries.exists():
                raise serializers.ValidationError({
                    'role': 'The last active Barangay Secretary cannot be demoted. '
                            'Create another active Secretary first.',
                })

        return attrs

    def create(self, validated_data):
        self.credential_delivery = validated_data.pop('credential_delivery')
        username = (validated_data.pop('username', '') or '').strip()
        password = self._set_generated_password()
        user = User(**validated_data)
        # A freshly created account is always active; the Secretary can set it
        # to inactive later from the account list.
        user.status = UserStatus.ACTIVE
        user.is_active = True
        user.username = username or suggest_staff_username(
            validated_data.get('first_name', ''),
            validated_data.get('last_name', ''),
        )
        user.must_change_password = True
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        # Credential delivery is a creation-only workflow; it must never be
        # used to reset an existing account's password.
        validated_data.pop('credential_delivery', None)
        if not (validated_data.get('username') or '').strip():
            validated_data.pop('username', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        # `status` is the account-administration source of truth. Keep the
        # Django login flag in sync so a deactivated account cannot keep using
        # an already-issued token (the JWT authentication class also checks
        # `status`, as defence in depth).
        if 'status' in validated_data:
            instance.is_active = instance.status == UserStatus.ACTIVE
        instance.save()
        return instance


class CreateResidentAccountSerializer(CredentialDeliverySerializerMixin, StrictSerializer):
    """
    Residents are never self-registered — the Barangay Secretary creates
    this account explicitly, tied to a specific household, when (or shortly
    after) encoding that household. This is the only way a Resident account
    can come into existence.

    The account belongs to the household's head of family: the name and the
    email are read from that member, so they are never typed into this form
    (and a client-sent name is ignored).
    """
    household_id = serializers.UUIDField()
    credential_delivery = serializers.ChoiceField(choices=['email', 'screen'], write_only=True, required=False)

    HEAD_RELATIONSHIPS = ('Head of Family', 'Head', 'Household head', 'Head of household')

    def validate_household_id(self, value):
        # Imported here (not at module level) to avoid accounts/households
        # ever forming a circular import — same pattern as core/utils.py.
        from households.models import Household
        try:
            household = Household.objects.get(pk=value, is_archived=False)
        except Household.DoesNotExist:
            raise serializers.ValidationError('Household not found.')
        request = self.context.get('request')
        if request and request.user.role == UserRole.BARANGAY_SECRETARY:
            if household.barangay_id != request.user.barangay_id:
                raise serializers.ValidationError('You can only create Resident accounts for households in your own barangay.')
        if household.resident_user_id:
            raise serializers.ValidationError('This household already has a linked Resident account.')
        self._household = household
        self._head = self._head_of_family(household)
        return value

    @classmethod
    def _head_of_family(cls, household):
        members = household.members.filter(is_archived=False).order_by('created_at')
        head = members.filter(relationship__in=cls.HEAD_RELATIONSHIPS).first()
        return head or members.first()

    def validate(self, attrs):
        if not attrs.get('credential_delivery'):
            raise serializers.ValidationError({'credential_delivery': 'Choose how to deliver the generated credentials.'})

        head = self._head
        head_email = (getattr(head, 'email', '') or '').strip()
        if not head_email:
            raise serializers.ValidationError({
                'household_id': 'The head of the family has no email address on this household, so '
                                'there is nowhere to send the credentials. Add the email on the household '
                                'page, then create the resident account.',
            })
        # Sign-in uses the username, but password resets and credential mail go
        # to this address, so it must not already belong to a live account.
        clash = User.objects.filter(email__iexact=head_email).exclude(status=UserStatus.ARCHIVED)
        if clash.exists():
            raise serializers.ValidationError({
                'household_id': 'The head of the family\'s email address already belongs to another account.',
            })
        return attrs

    def create(self, validated_data):
        household = self._household
        head = self._head
        self.credential_delivery = validated_data.pop('credential_delivery')
        password = self._set_generated_password()
        validated_data.pop('household_id')

        # The resident IS the head of the family: name and email come from that
        # household member, never from the request body.
        parts = (head.full_name or household.head_of_family or '').split()
        validated_data['first_name'] = parts[0] if parts else ''
        validated_data['last_name'] = ' '.join(parts[1:]) if len(parts) > 1 else ''

        user = User(
            username=generate_resident_username(household.household_number),
            email=(head.email or '').strip(),
            role=UserRole.RESIDENT,
            barangay=household.barangay,
            status=UserStatus.ACTIVE,
            is_active=True,
            assigned_purok=household.purok,
            must_change_password=True,
            **validated_data,
        )
        user.set_password(password)
        user.save()
        household.resident_user = user
        household.save(update_fields=['resident_user'])
        return user

class AuditLogSerializer(serializers.ModelSerializer):
    """Read-only audit-trail entry, shown to the Barangay Secretary."""

    user_username = serializers.CharField(source='user.username', read_only=True)
    user_role = serializers.CharField(source='user.role', read_only=True)
    user_name = serializers.SerializerMethodField()
    ip_address = serializers.SerializerMethodField()
    record_label = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            'audit_id', 'performed_at', 'action', 'table_affected', 'record_id',
            'record_label', 'ip_address', 'location', 'device_info',
            'user_username', 'user_name', 'user_role',
        ]

    def get_user_name(self, obj):
        if not obj.user:
            return 'Unknown user'
        return obj.user.get_full_name() or obj.user.username

    def get_ip_address(self, obj):
        if not obj.ip_address:
            return ''
        try:
            address = ipaddress.ip_address(obj.ip_address)
        except ValueError:
            return 'Unavailable'
        if address.version == 4:
            return f'{address.compressed.rsplit(".", 1)[0]}.xx'
        return f'{address.compressed.rsplit(":", 1)[0]}:xx'

    def get_record_label(self, obj):
        if obj.record_label.strip():
            return obj.record_label
        if not obj.record_id:
            return ''

        # Older audit entries predate persisted labels. Resolve those lazily
        # from the affected record so the history remains readable.
        from core.utils import get_audit_record_label
        return get_audit_record_label(obj.table_affected, obj.record_id)
