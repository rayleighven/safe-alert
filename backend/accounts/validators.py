"""Validation for the person-name fields on every profile and account form.

A person's first and last name cannot be blank, and cannot contain digits or
symbols — only letters, with the punctuation real names use (space, hyphen,
apostrophe, period). Punctuation-only names and repeated or excessive
separators are rejected so the fields cannot be used for troll names. Kept in
one place so the self-service profile form and the Barangay Secretary's account
forms all enforce exactly the same rule for every role.
"""

import re

from rest_framework import serializers

# Letters (including the Spanish/Filipino accents used in local names) plus the
# punctuation real names carry.
NAME_PATTERN = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿÑñ'’.\- ]+$")
MAX_NAME_LENGTH = 150

# A name must contain letters, use single separators, and cannot be punctuation
# at the edges. These rules stop troll names such as "....", "John....Paul" or
# "John  Paul" while still allowing real names like "Ma. Teresa",
# "O'Brien-Peña" and "J.R. Santos".
_NAME_LETTER = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿÑñ]")
_NAME_SEPARATOR_RUN = re.compile(r" {2,}|[.'’\-]{2,}")
_MAX_PERIODS = 2
_MAX_HYPHENS = 2
_MAX_APOSTROPHES = 2
_MAX_SPACES = 5
_MAX_PUNCTUATION = 5

_EMPTY = '{label} cannot be empty.'
_NUMBERS = '{label} cannot contain numbers.'
_FORMAT = '{label} may only contain letters, spaces, hyphens, apostrophes and periods.'
_STRUCTURE = (
    '{label} must contain letters and cannot use repeated or excessive spaces, '
    'hyphens, apostrophes or periods.'
)
_TOO_LONG = '{label} must be {limit} characters or fewer.'


def _has_invalid_name_structure(text):
    if not _NAME_LETTER.search(text):
        return True
    if _NAME_SEPARATOR_RUN.search(text):
        return True
    if text[0] in "-'’." or text[-1] in "-'’":
        return True
    if text.count('.') > _MAX_PERIODS:
        return True
    if text.count('-') > _MAX_HYPHENS:
        return True
    if text.count("'") + text.count('’') > _MAX_APOSTROPHES:
        return True
    if text.count(' ') > _MAX_SPACES:
        return True
    if sum(text.count(mark) for mark in ".'’-") > _MAX_PUNCTUATION:
        return True
    for token in text.split():
        if not _NAME_LETTER.search(token):
            return True
        if token[0] in "-'’." or token[-1] in "-'’":
            return True
    return False


def clean_person_name(value, label='Name'):
    """Reject digits and symbols, but let a blank value through.

    For optional fields (an account may be created without a name): the caller
    decides whether a blank is acceptable.
    """
    text = (value or '').strip()
    if not text:
        return ''
    if any(character.isdigit() for character in text):
        raise serializers.ValidationError(_NUMBERS.format(label=label))
    if not NAME_PATTERN.match(text):
        raise serializers.ValidationError(_FORMAT.format(label=label))
    if _has_invalid_name_structure(text):
        raise serializers.ValidationError(_STRUCTURE.format(label=label))
    if len(text) > MAX_NAME_LENGTH:
        raise serializers.ValidationError(_TOO_LONG.format(label=label, limit=MAX_NAME_LENGTH))
    return text


def validate_person_name(value, label='Name'):
    """Require a non-blank name made of letters only."""
    text = clean_person_name(value, label)
    if not text:
        raise serializers.ValidationError(_EMPTY.format(label=label))
    return text


# Philippine mobile numbers, with the separators people actually type.
PHONE_PATTERN = re.compile(r'^[0-9+\-() ]{7,20}$')


def clean_contact_number(value, label='Contact number'):
    """Reject anything that is not a plausible phone number; blank stays blank.

    Staff accounts carry the number that evacuation centers reuse as their
    contact number, so it is validated in one place for every form.
    """
    text = (value or '').strip()
    if not text:
        return ''
    if not PHONE_PATTERN.match(text):
        raise serializers.ValidationError(
            f'{label} may only contain digits, spaces, hyphens, parentheses or a leading +.'
        )
    if len(re.sub(r'\D', '', text)) < 7:
        raise serializers.ValidationError(f'{label} must contain at least 7 digits.')
    return text


def clean_philippine_mobile_number(value, label='Contact number'):
    """Return +63 plus ten digits, accepting legacy local mobile numbers.

    Self-service profiles show a fixed +63 prefix and require the ten digits
    after it. Older stored numbers such as 09171234567 are accepted and
    converted to +639171234567 so existing users can still save their profile.
    """
    text = (value or '').strip()
    if not text:
        return ''
    compact = re.sub(r'[\s\-()]', '', text)
    if compact.startswith('+63'):
        digits = compact[3:]
    elif compact.startswith('63') and len(compact) == 12:
        digits = compact[2:]
    elif compact.startswith('0') and len(compact) == 11:
        digits = compact[1:]
    else:
        digits = compact
    if not re.fullmatch(r'\d{10}', digits):
        raise serializers.ValidationError(
            f'{label} must be +63 followed by exactly 10 digits (for example +639171234567).'
        )
    return f'+63{digits}'
