from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

# Endpoints someone with a temporary password must still be able to call:
# read their profile, choose a new password, and sign out.
EXEMPT_URL_NAMES = {'profile', 'change-password', 'logout', 'login-refresh'}


class PendingPasswordChangeJWTAuthentication(JWTAuthentication):
    """
    Block every authenticated API call until a generated temporary password
    has been replaced. Enforced during authentication (not through a
    permission class) so it covers every view, including views that declare
    their own permission_classes and therefore bypass DEFAULT_PERMISSION_CLASSES.
    """

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, _ = result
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
