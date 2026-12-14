"""Account lifecycle signals.

Deactivating an account must end its sessions immediately, regardless of
whether the change came from the account API, Django admin, or a management
command. The account API also calls the shared revocation helper directly;
this receiver is the safety net for every other write path.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User
from core.choices import UserStatus


@receiver(post_save, sender=User)
def revoke_sessions_when_account_is_not_active(sender, instance, **kwargs):
    if instance.status == UserStatus.ACTIVE and instance.is_active:
        return

    # Imported lazily: the blacklist app is an optional SimpleJWT dependency,
    # and importing it at module load would couple app startup to migrations.
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    for token in OutstandingToken.objects.filter(user=instance):
        BlacklistedToken.objects.get_or_create(token=token)
