"""JWT refresh handling that keeps the absolute session lifetime intact.

SimpleJWT's default rotation issues a brand-new refresh token with a fresh
``REFRESH_TOKEN_LIFETIME`` window on every refresh. That is convenient, but it
silently turns a 7-day session into an indefinitely sliding one for anyone who
keeps using the app. SAFE-ALERT's security policy defines a maximum session
lifetime, so a rotated token is capped at the expiry of the token it replaces.

Rotation itself (new jti, blacklist the old token) is preserved — only the
expiry window is clamped. This is what lets the frontend persist the rotated
token without turning a fixed session into a sliding one.
"""

from datetime import timedelta

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch
from rest_framework_simplejwt.views import TokenRefreshView


class AbsoluteLifetimeRefreshSerializer(TokenRefreshSerializer):
    """Rotate the refresh token without extending the session's hard expiry."""

    def validate(self, attrs):
        # Read the presented token's expiry before it is rotated/blacklisted.
        original = RefreshToken(attrs['refresh'])
        original_expires_at = original['exp']

        data = super().validate(attrs)

        rotated_value = data.get('refresh')
        if rotated_value:
            rotated = RefreshToken(rotated_value)
            remaining = original_expires_at - rotated.current_time.timestamp()
            if remaining <= 0:
                raise TokenError('Refresh token has expired.')
            rotated.set_exp(lifetime=timedelta(seconds=remaining))
            data['refresh'] = str(rotated)
            # `outstand()` ran inside super().validate() with the default
            # lifetime; keep the bookkeeping row aligned with the clamped exp.
            OutstandingToken.objects.filter(jti=rotated['jti']).update(
                token=str(rotated),
                expires_at=datetime_from_epoch(rotated['exp']),
            )

        return data


class SessionTokenRefreshView(TokenRefreshView):
    serializer_class = AbsoluteLifetimeRefreshSerializer
