import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from axes.models import AccessAttempt
from core.choices import AuditAction, UserRole, UserStatus
from core.email_service import send_email
from core import email_templates
from core.utils import get_client_ip, write_audit_log

from .models import PasswordResetCode, User
from .permissions import IsBarangaySecretary
from .serializers import (
    ChangePasswordSerializer,
    CreateResidentAccountSerializer,
    CustomTokenObtainPairSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    UserAdminSerializer,
    UserProfileSerializer,
)


def _is_locked_out(username, ip_address):
    """
    Checks axes' own AccessAttempt table directly instead of going through
    AxesProxyHandler/AxesBackend, whose exact API has shifted across axes
    versions. Reading the table's own fields (username, ip_address,
    failures_since_start, attempt_time) is stable regardless of version,
    and lets LoginView return a clear 403 + message instead of relying on
    axes' default silent fallthrough, which produces an identical generic
    401 for both "wrong password" and "locked out" and can't be
    distinguished by the frontend.
    """
    if not username:
        return False

    # Keep this explicit response in sync with django-axes. AXES_COOLOFF_TIME
    # is the setting django-axes 8.x actually reads.
    cooldown = getattr(settings, 'AXES_COOLOFF_TIME', timedelta(hours=1))
    if not isinstance(cooldown, timedelta):
        # AXES_COOLOFF_TIME can be configured as hours (int/float) in some
        # setups — normalize to a timedelta either way so this check works
        # regardless of how it's expressed in settings.
        cooldown = timedelta(hours=cooldown)

    failure_limit = getattr(settings, 'AXES_FAILURE_LIMIT', 3)
    cutoff = timezone.now() - cooldown

    failures = (
        AccessAttempt.objects.filter(
            username=username,
            ip_address=ip_address,
            attempt_time__gte=cutoff,
        ).aggregate(total=Sum('failures_since_start'))['total']
        or 0
    )
    return failures >= failure_limit


class LoginView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request, *args, **kwargs):
        username = request.data.get('username')
        ip_address = get_client_ip(request)

        if _is_locked_out(username, ip_address):
            return Response(
                {'detail': 'Maximum attempts tried. Try again in 1 minute.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            try:
                user = User.objects.get(username=username)
                write_audit_log(
                    user=user,
                    action=AuditAction.LOGIN,
                    table_affected='users',
                    record_id=user.user_id,
                    request=request,
                )
            except User.DoesNotExist:
                pass

        return response


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response({'detail': 'Refresh token is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            return Response({'detail': 'Invalid or expired refresh token.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': 'Logged out successfully.'}, status=status.HTTP_200_OK)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

    def perform_update(self, serializer):
        instance = serializer.save()
        write_audit_log(
            user=self.request.user,
            action=AuditAction.UPDATE,
            table_affected='users',
            record_id=instance.user_id,
            request=self.request,
        )


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        # A password change must end every existing refresh-token session,
        # including sessions on other devices. Existing access tokens are
        # short-lived (15 minutes) and cannot be revoked statelessly.
        for token in OutstandingToken.objects.filter(user=request.user):
            BlacklistedToken.objects.get_or_create(token=token)
        write_audit_log(
            user=request.user,
            action=AuditAction.UPDATE,
            table_affected='users',
            record_id=request.user.user_id,
            request=request,
        )
        return Response(
            {
                'detail': 'Password changed successfully. Please sign in again.',
                'reauthentication_required': True,
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetRequestView(APIView):
    """Send a short-lived, single-use reset code to a registered account.

    The submitted address must belong to an account: an unknown or inactive
    account is rejected with a clear message instead of silently pretending the
    code was sent, so a typo is obvious to the person filling in the form.
    """
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'password_reset_request'

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']

        user = User.objects.filter(email__iexact=email).order_by('date_joined').first()
        if not user:
            raise ValidationError({
                'email': ['No SAFE-ALERT account is registered with this email address.'],
            })
        if not user.is_active or user.status != UserStatus.ACTIVE:
            raise ValidationError({
                'email': ['This account is not active. Ask your Barangay Secretary to reactivate it.'],
            })

        if settings.EMAIL_DRY_RUN or not settings.EMAIL_HOST:
            return Response(
                {'detail': 'Email delivery is not configured on this server, so no reset code was sent.'},
                status=status.HTTP_200_OK,
            )

        otp = f'{secrets.randbelow(1_000_000):06d}'
        expires_in = settings.PASSWORD_RESET_OTP_TTL_MINUTES
        expires_at = timezone.now() + timedelta(minutes=expires_in)
        with transaction.atomic():
            PasswordResetCode.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())
            reset_code = PasswordResetCode.objects.create(
                user=user,
                code_hash=make_password(otp),
                expires_at=expires_at,
            )
            content = email_templates.password_reset_email(user=user, otp=otp, expires_minutes=expires_in)
            result = send_email(
                subject=content['subject'],
                message=content['text'],
                html_message=content['html'],
                inline_images=content['inline_images'],
                recipients=[user.email],
            )
            if result['status'] != 'Sent':
                # Do not leave a usable OTP behind when email delivery fails.
                reset_code.delete()
                raise ValidationError({
                    'email': ['The reset code could not be emailed right now. Please try again shortly.'],
                })
        return Response(
            {'detail': f'A six-digit reset code has been sent to {user.email}.'},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'password_reset_confirm'

    INVALID_CODE_RESPONSE = {'otp': 'This reset code is invalid, expired, or has already been used.'}

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        now = timezone.now()
        with transaction.atomic():
            user = User.objects.select_for_update().filter(
                email__iexact=serializer.validated_data['email'],
                is_active=True,
                status='Active',
            ).first()
            if not user:
                raise ValidationError(self.INVALID_CODE_RESPONSE)
            reset_code = PasswordResetCode.objects.select_for_update().filter(
                user=user,
                used_at__isnull=True,
            ).order_by('-created_at').first()
            if (
                not reset_code
                or reset_code.expires_at <= now
                or reset_code.attempts >= settings.PASSWORD_RESET_OTP_MAX_ATTEMPTS
                or not check_password(serializer.validated_data['otp'], reset_code.code_hash)
            ):
                if reset_code and reset_code.used_at is None:
                    reset_code.attempts += 1
                    if reset_code.attempts >= settings.PASSWORD_RESET_OTP_MAX_ATTEMPTS:
                        reset_code.used_at = now
                    reset_code.save(update_fields=['attempts', 'used_at'])
                raise ValidationError(self.INVALID_CODE_RESPONSE)

            user.set_password(serializer.validated_data['new_password'])
            user.must_change_password = False
            user.save(update_fields=['password', 'must_change_password'])
            reset_code.used_at = now
            reset_code.save(update_fields=['used_at'])
            for token in OutstandingToken.objects.filter(user=user):
                BlacklistedToken.objects.get_or_create(token=token)

        return Response({'detail': 'Password reset successfully. You can now sign in.'}, status=status.HTTP_200_OK)


class UserAdminViewSet(viewsets.ModelViewSet):
    """
    Full account management for the Barangay Secretary: create, list,
    retrieve, update, archive, and restore any user account.
    """
    queryset = User.objects.all().order_by('username')
    serializer_class = UserAdminSerializer
    permission_classes = [IsAuthenticated, IsBarangaySecretary]

    def get_queryset(self):
        """Never expose accounts outside the requesting secretary's barangay."""
        if not self.request.user.barangay_id:
            return User.objects.none()
        return User.objects.filter(barangay_id=self.request.user.barangay_id).select_related(
            'resident_household'
        ).order_by('username')

    def perform_create(self, serializer):
        # Creation needs a custom response when credentials are shown once or
        # mailed, so `create()` below owns this workflow.
        raise NotImplementedError

    @staticmethod
    def _send_account_credentials(user, password):
        # Same dark security-email design as the password reset code, with the
        # generated username and temporary password in the highlighted panel.
        content = email_templates.account_credentials_email(user=user, password=password)
        return send_email(
            subject=content['subject'],
            message=content['text'],
            html_message=content['html'],
            inline_images=content['inline_images'],
            recipients=[user.email],
        )

    @staticmethod
    def _email_delivery_is_ready():
        return not settings.EMAIL_DRY_RUN and bool(settings.EMAIL_HOST)

    def _create_with_credentials(self, serializer, request):
        delivery_method = serializer.validated_data['credential_delivery']
        if delivery_method == 'email' and not self._email_delivery_is_ready():
            raise ValidationError({
                'credential_delivery': 'Email delivery is not configured. Set up live SMTP or choose Show once on screen.'
            })

        with transaction.atomic():
            instance = serializer.save()
            if delivery_method == 'email':
                email_result = self._send_account_credentials(instance, serializer.generated_password)
                if email_result['status'] != 'Sent':
                    raise ValidationError({'credential_delivery': 'Credentials could not be emailed. The account was not created.'})

        write_audit_log(
            user=self.request.user,
            action=AuditAction.CREATE,
            table_affected='users',
            record_id=instance.user_id,
            request=request,
        )
        response_data = UserAdminSerializer(instance).data
        if delivery_method == 'screen':
            # This value exists only in this creation response. It is never
            # stored in the database, audit logs, or later account responses.
            response_data['temporary_password'] = serializer.generated_password
        return response_data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = self._create_with_credentials(serializer, request)
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        instance = serializer.save()
        write_audit_log(
            user=self.request.user,
            action=AuditAction.UPDATE,
            table_affected='users',
            record_id=instance.user_id,
            request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        """
        Hard delete is disabled — accounts are archived instead, so audit
        history and FK-protected records (households encoded, centers
        managed, etc.) are never orphaned.
        """
        return Response(
            {'detail': 'Accounts cannot be deleted. Use the archive action instead.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    @action(detail=True, methods=['post'])
    def archive(self, request, pk=None):
        user = self.get_object()
        # The Secretary account is what manages the barangay; deactivating it
        # would leave the barangay with nobody able to administer accounts.
        if user.role == UserRole.BARANGAY_SECRETARY:
            raise ValidationError({
                'detail': 'The Barangay Secretary account cannot be archived or deactivated.',
            })
        user.status = 'Archived'
        user.is_active = False
        user.save()
        write_audit_log(
            user=request.user,
            action=AuditAction.ARCHIVE,
            table_affected='users',
            record_id=user.user_id,
            request=request,
        )
        return Response(UserAdminSerializer(user).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        user = self.get_object()
        user.status = 'Active'
        user.is_active = True
        user.save()
        write_audit_log(
            user=request.user,
            action=AuditAction.RESTORE,
            table_affected='users',
            record_id=user.user_id,
            request=request,
        )
        return Response(UserAdminSerializer(user).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='create-resident')
    def create_resident(self, request):
        """
        The only way a Resident account can be created — no public signup
        flow exists. Links the new account to a specific household in the
        same transaction, so it's never possible to end up with an orphaned
        Resident account with no household.
        """
        serializer = CreateResidentAccountSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = self._create_with_credentials(serializer, request)
        return Response(data, status=status.HTTP_201_CREATED)
