from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

from core.choices import UserStatus

# Endpoints someone with a temporary password must still be able to call:
# read their profile, choose a new password, and sign out.
EXEMPT_URL_NAMES = {'profile', 'change-password', 'logout', 'login-refresh'}


def is_active_account(user):
    """Single source of truth for "may this account still authenticate?".

    `is_active` alone is not enough: account administration changes `status`,
    and a deactivated account must lose access immediately even if a stale
    `is_active=True` row or an already-issued token still exists. This callable
    is also wired into SIMPLE_JWT['USER_AUTHENTICATION_RULE'] so refresh-token
    rotation refuses a deactivated account.
    """
    return bool(user and user.is_active and user.status == UserStatus.ACTIVE)


class PendingPasswordChangeJWTAuthentication(JWTAuthentication):
    """
    Block every authenticated API call until a generated temporary password
    has been replaced. Enforced during authentication (not through a
    permission class) so it covers every view, including views that declare
    their own permission_classes and therefore bypass DEFAULT_PERMISSION_CLASSES.

    Deactivated accounts are rejected here too, on every request, so a
    short-lived access token cannot outlive the account's deactivation.
    """

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, _ = result
        if not is_active_account(user):
            raise AuthenticationFailed('This account is not active.')
        if user.must_change_password and not self._is_exempt(request):
            raise PermissionDenied('Choose a new password before using SAFE-ALERT.')
        return result

    @staticmethod
    def _is_exempt(request):
        match = getattr(request, 'resolver_match', None)
        if match and match.url_name:
            return match.url_name in EXEMPT_URL_NAMES
        path = request.path.rstrip('/') + '/'
        return path.endswith(('/auth/profile/', '/auth/profile/change-password/'))
