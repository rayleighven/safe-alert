"""
Username generation for accounts provisioned by a Barangay Secretary.

Usernames are identifiers, not secrets: generating them means the Secretary
never has to invent one mid-batch, and Resident usernames never embed a
person's name (which would make accounts enumerable and leak PII).
"""
import re

from django.utils.text import slugify

MAX_USERNAME_LENGTH = 150
RESIDENT_FALLBACK = 'resident'
STAFF_FALLBACK = 'user'


def _normalize(value):
    """Lower-case ASCII slug with single hyphens — always valid for Django's username validator."""
    return re.sub(r'[^a-z0-9]+', '-', slugify(value or '')).strip('-')


def _fit(base, suffix=None):
    base = base[:MAX_USERNAME_LENGTH] or STAFF_FALLBACK
    if not suffix:
        return base
    tail = f'-{suffix}'
    return f'{base[:MAX_USERNAME_LENGTH - len(tail)]}{tail}'


def _unique(base):
    """Return base, or base-2/base-3/... when the username is already taken."""
    from .models import User  # local import: this module is imported by serializers

    candidate = _fit(base)
    suffix = 2
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = _fit(base, suffix)
        suffix += 1
    return candidate


def resident_username_preview(household_number):
    """Deterministic username shown before the account exists (no collision suffix)."""
    return _fit(_normalize(household_number) or RESIDENT_FALLBACK)


def generate_resident_username(household_number):
    """Resident usernames are derived from the household number the Secretary already has."""
    return _unique(resident_username_preview(household_number))


def suggest_staff_username(first_name='', last_name=''):
    """A memorable staff login: first initial + last name (e.g. rdelacruz)."""
    first = _normalize(first_name).replace('-', '')
    last = _normalize(last_name).replace('-', '')
    if first and last:
        base = f'{first[0]}{last}'
    else:
        base = last or first or STAFF_FALLBACK
    return _unique(base)
