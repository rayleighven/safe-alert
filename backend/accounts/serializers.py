import secrets

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from core.choices import UserRole, UserStatus
from core.serializers import StrictRequiredFieldsMixin, StrictModelSerializer, StrictSerializer
from core.models import Barangay
from .models import User, UserAddress
from .usernames import generate_resident_username, suggest_staff_username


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

    class Meta:
        model = User
        fields = [
            'user_id', 'username', 'email', 'first_name', 'last_name',
            'avatar', 'role', 'status', 'must_change_password', 'barangay',
            'barangay_name', 'addresses',
        ]
        read_only_fields = ['user_id', 'username', 'role', 'status', 'must_change_password', 'barangay']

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
            'user_id', 'username', 'email', 'first_name', 'last_name',
            'avatar', 'role', 'barangay', 'status', 'assigned_purok',
            'resident_household_id', 'credential_delivery', 'must_change_password',
        ]
        read_only_fields = ['user_id', 'avatar', 'must_change_password']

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

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get('credential_delivery'):
                raise serializers.ValidationError({'credential_delivery': 'Choose how to deliver the generated credentials.'})
            if not attrs.get('email'):
                raise serializers.ValidationError({'email': 'Email is required when creating an account.'})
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

        return attrs

    def create(self, validated_data):
        self.credential_delivery = validated_data.pop('credential_delivery')
        username = (validated_data.pop('username', '') or '').strip()
        password = self._set_generated_password()
        user = User(**validated_data)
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
        instance.save()
        return instance


class CreateResidentAccountSerializer(CredentialDeliverySerializerMixin, StrictSerializer):
    """
    Residents are never self-registered — the Barangay Secretary creates
    this account explicitly, tied to a specific household, when (or shortly
    after) encoding that household. This is the only way a Resident account
    can come into existence.
    """
    household_id = serializers.UUIDField()
    email = serializers.EmailField()
    credential_delivery = serializers.ChoiceField(choices=['email', 'screen'], write_only=True, required=False)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)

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
        return value

    def validate(self, attrs):
        if not attrs.get('credential_delivery'):
            raise serializers.ValidationError({'credential_delivery': 'Choose how to deliver the generated credentials.'})
        return attrs

    def create(self, validated_data):
        household = self._household
        self.credential_delivery = validated_data.pop('credential_delivery')
        password = self._set_generated_password()
        validated_data.pop('household_id')
        user = User(
            username=generate_resident_username(household.household_number),
            role=UserRole.RESIDENT,
            barangay=household.barangay,
            status=UserStatus.ACTIVE,
            assigned_purok=household.purok,
            must_change_password=True,
            **validated_data,
        )
        user.set_password(password)
        user.save()
        household.resident_user = user
        household.save(update_fields=['resident_user'])
        return user
    access_area = serializers.CharField(write_only=True, required=False)
