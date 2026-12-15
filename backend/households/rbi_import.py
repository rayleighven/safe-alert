"""Turn a barangay's RBI workbook into Household records.

Barangays keep their Registry of Barangay Inhabitants (RBI) as an Excel
workbook. The official DILG form prints a household header block (household
number, address, head of family) followed by one row per member; many barangays
instead flatten the registry into a single sheet with one row per resident and
the household columns repeated, and some keep one sheet per household.

This module accepts all three shapes. It looks for the header row anywhere in
the first 40 rows (RBI forms carry title rows and an identification block),
matches English and Filipino column labels, forward-fills merged household
cells, and reports every row it could not read so the secretary can fix the
sheet before anything is saved. Nothing is written to the database here —
:func:`commit_result` does that, inside one transaction.
"""

import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from django.db import transaction

from accounts.models import AuditLog
from core.choices import AuditAction
from core.utils import get_client_ip, get_device_info, get_ip_location

from .models import Household, HouseholdMember
from .numbers import HouseholdNumberSequence

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_HOUSEHOLDS = 2000
MAX_MEMBERS_PER_HOUSEHOLD = 200
MAX_PREVIEW_HOUSEHOLDS = 100
MAX_HEADER_SCAN_ROWS = 40
HOUSEHOLD_NUMBER_LENGTH = 20

MEMBER_FIELDS = {
    'full_name', 'last_name', 'first_name', 'middle_name', 'suffix',
    'relationship', 'birth_date', 'age', 'sex', 'occupation',
    'pwd', 'senior_citizen', 'pregnant', 'child', 'remarks',
}
HOUSEHOLD_FIELDS = {'household_number', 'head_of_family', 'address', 'purok', 'contact_number'}
IGNORED_FIELDS = {'civil_status', 'citizenship', 'religion', 'education'}

# Column labels, English and Filipino, as they appear on RBI forms and in the
# ad-hoc sheets barangays build from them. Keys are the internal field names.
COLUMN_ALIASES = {
    'household_number': (
        'household no', 'household number', 'hh no', 'hh number', 'household id',
        'household code', 'sambahayan no', 'numero ng sambahayan', 'no ng sambahayan',
        'line list no', 'listahan no',
    ),
    'head_of_family': (
        'name of household head', 'name of head', 'household head', 'head of household',
        'head of family', 'head of the family', 'family head', 'punong pamilya',
        'punong sambahayan', 'pangulo ng pamilya',
    ),
    'last_name': ('last name', 'apelyido', 'surname', 'family name', 'apilyedo'),
    'first_name': ('first name', 'given name', 'pangalan', 'unang pangalan'),
    'middle_name': ('middle name', 'gitnang pangalan', 'middle initial'),
    'suffix': ('suffix', 'name suffix', 'extension name', 'ext', 'ext name'),
    'full_name': (
        'full name', 'name', 'name of member', 'name of resident', 'resident name',
        'pangalan ng miyembro', 'pangalan ng residente', 'miyembro',
    ),
    'relationship': (
        'relationship to head', 'relationship to the head', 'relationship to household head',
        'relationship to the household head', 'relationship', 'relasyon sa punong pamilya',
        'relasyon sa puno ng pamilya', 'relasyon',
    ),
    'birth_date': (
        'date of birth', 'birth date', 'birthdate', 'dob', 'birthday',
        'petsa ng kapanganakan', 'kaarawan', 'araw ng kapanganakan',
    ),
    'age': ('age', 'edad'),
    'sex': ('sex', 'gender', 'kasarian'),
    'occupation': ('occupation', 'hanapbuhay', 'trabaho', 'profession', 'job', 'uri ng trabaho'),
    'address': (
        'address', 'household address', 'address of household', 'house address',
        'home address', 'complete address', 'street address', 'tirahan',
        'tirahan ng sambahayan',
    ),
    'purok': ('purok', 'sitio', 'zone', 'purok sitio', 'purok zone'),
    'contact_number': (
        'contact number', 'contact no', 'mobile number', 'mobile no', 'cellphone number',
        'cellphone', 'cp number', 'phone number', 'numero ng telepono', 'telepono',
    ),
    'civil_status': ('civil status', 'marital status', 'katayuang sibil', 'sibil na katayuan'),
    'citizenship': ('citizenship', 'nationality', 'nasyonalidad'),
    'religion': ('religion', 'relihiyon'),
    'education': (
        'highest educational attainment', 'educational attainment', 'highest education',
        'education', 'pinakamataas na antas ng edukasyon', 'antas ng edukasyon',
    ),
    'pwd': ('pwd', 'person with disability', 'may kapansanan', 'disability'),
    'senior_citizen': ('senior citizen', 'senior', 'may edad'),
    'pregnant': ('pregnant', 'buntis', 'pagdadalang tao'),
    'child': ('child', 'batang miyembro'),
    'remarks': ('remarks', 'remark', 'note', 'notes', 'comment'),
}

RELATIONSHIP_ALIASES = {
    'Head of Family': {
        'head', 'household head', 'head of household', 'head of family', 'family head',
        'punong pamilya', 'punong sambahayan', 'pangulo ng pamilya', 'puno ng pamilya',
    },
    'Spouse': {'spouse', 'husband', 'wife', 'asawa', 'maybahay', 'mister', 'misis'},
    'Child': {
        'child', 'son', 'daughter', 'anak', 'anak na lalaki', 'anak na babae',
        'step son', 'step daughter', 'stepchild', 'son in law', 'daughter in law',
    },
    'Parent': {'parent', 'father', 'mother', 'ama', 'ina', 'step father', 'step mother'},
    'Sibling': {'sibling', 'brother', 'sister', 'kapatid', 'kuya', 'ate'},
    'Grandchild': {'grandchild', 'grand son', 'grand daughter', 'apo'},
    'Grandparent': {'grandparent', 'grand father', 'grand mother', 'lolo', 'lola'},
    'Relative': {
        'relative', 'kamag anak', 'nephew', 'niece', 'pamangkin', 'uncle', 'aunt',
        'tito', 'tita', 'cousin', 'pinsan', 'in law',
    },
}

DATE_FORMATS = (
    '%Y-%m-%d', '%Y/%m/%d', '%m/%d/%Y', '%d/%m/%Y', '%m/%d/%y', '%d/%m/%y',
    '%m-%d-%Y', '%d-%m-%Y', '%B %d, %Y', '%b %d, %Y', '%d %B %Y', '%d %b %Y',
)

FOOTER_PREFIXES = (
    'prepared by', 'certified', 'validated by', 'signature', 'data privacy',
    'note', 'legend', 'page', 'total', 'summary', 'end of', 'rbi form',
)
PUROK_PATTERN = re.compile(r'\b(purok|sitio|zone)\s*[:#-]?\s*([a-z0-9]+)', re.IGNORECASE)
HEADER_NOISE = (
    'region', 'province', 'city', 'municipality', 'barangay', 'no of members',
    'number of members', 'total members', 'bilang ng miyembro', 'place of birth',
    'lugar ng kapanganakan', 'email', 'e mail', 'philsys', 'psa', 'blood type',
    'precinct', 'voter', 'school', 'grade', 'year level', 'date encoded',
)


class RbiImportError(ValueError):
    """The workbook cannot be used as an RBI registry."""


@dataclass
class Issue:
    """A row the importer could not use, or a judgement call it made."""

    level: str
    message: str
    sheet: str = ''
    row: int | None = None

    def as_dict(self):
        payload = {'level': self.level, 'message': self.message}
        if self.sheet:
            payload['sheet'] = self.sheet
        if self.row:
            payload['row'] = self.row
        return payload


@dataclass
class ParsedMember:
    full_name: str
    relationship: str
    sex: str = ''
    birth_date: date | None = None
    age: int | None = None
    occupation: str = ''
    is_senior_citizen: bool = False
    is_pwd: bool = False
    is_pregnant: bool = False
    is_child: bool = False

    def as_dict(self):
        return {
            'full_name': self.full_name,
            'relationship': self.relationship,
            'sex': self.sex,
            'birth_date': self.birth_date.isoformat() if self.birth_date else None,
            'age': self.age,
            'occupation': self.occupation,
            'is_senior_citizen': self.is_senior_citizen,
            'is_pwd': self.is_pwd,
            'is_pregnant': self.is_pregnant,
            'is_child': self.is_child,
        }


@dataclass
class ParsedHousehold:
    household_number: str = ''
    head_of_family: str = ''
    address: str = ''
    purok: str = ''
    contact_number: str = ''
    sheet: str = ''
    row: int | None = None
    members: list = field(default_factory=list)
    member_keys: set = field(default_factory=set, repr=False)
    warnings: list = field(default_factory=list)
    number_generated: bool = False

    def as_dict(self, member_limit=12):
        return {
            'household_number': self.household_number,
            'head_of_family': self.head_of_family,
            'address': self.address,
            'purok': self.purok,
            'contact_number': self.contact_number,
            'sheet': self.sheet,
            'row': self.row,
            'member_count': len(self.members),
            'number_generated': self.number_generated,
            'warnings': list(self.warnings),
            'members': [member.as_dict() for member in self.members[:member_limit]],
        }


@dataclass
class ParseResult:
    households: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    sheets: list = field(default_factory=list)
    header_rows: dict = field(default_factory=dict)
    matched_columns: dict = field(default_factory=dict)
    ignored_columns: list = field(default_factory=list)

    @property
    def member_count(self):
        return sum(len(household.members) for household in self.households)

    def error_count(self):
        return sum(1 for issue in self.issues if issue.level == 'error')

    def warning_count(self):
        return sum(1 for issue in self.issues if issue.level == 'warning')


@dataclass
class ColumnMap:
    household: dict = field(default_factory=dict)          # field -> column index
    blocks: dict = field(default_factory=dict)             # block number -> {member field: column}


# ------------------------------------------------------------------- text utils


def _normalize_label(value):
    """Lower-case a header label and drop punctuation, accents and notes."""
    text = str(value or '').lower().replace('ñ', 'n')
    text = re.sub(r'\([^)]*\)', ' ', text)
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def _clean_text(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'Yes' if value else 'No'
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return re.sub(r'\s+', ' ', str(value)).strip()


def _cut(text, limit):
    text = text or ''
    return text if len(text) <= limit else text[:limit].rstrip()


def _is_truthy_flag(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    return _normalize_label(value) in {'1', 'x', 'yes', 'y', 'true', 'oo', 'meron', 'checked'}


def _build_exact_alias_map():
    exact = {}
    for field_name, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            normalized = _normalize_label(alias)
            if normalized and normalized not in exact:
                exact[normalized] = field_name
    return exact


EXACT_ALIASES = _build_exact_alias_map()
PHRASE_ALIASES = sorted(
    (
        (normalized, field_name)
        for normalized, field_name in EXACT_ALIASES.items()
        # "name" alone would also match labels such as "Mother's Name"; the
        # specific name columns are matched first, so only it is excluded.
        if len(normalized) >= 3 and normalized != 'name'
    ),
    key=lambda pair: len(pair[0]),
    reverse=True,
)
NOISE_LABELS = {_normalize_label(label) for label in HEADER_NOISE}


def _field_for_label(normalized):
    if not normalized:
        return None
    if normalized in EXACT_ALIASES:
        return EXACT_ALIASES[normalized]
    if normalized in NOISE_LABELS:
        return None
    for alias, field_name in PHRASE_ALIASES:
        if re.search(rf'(?:^|\s){re.escape(alias)}(?:\s|$)', normalized):
            return field_name
    return None


def _exact_field(label):
    """The field a header/label cell names, matching the whole label only."""
    return EXACT_ALIASES.get(_normalize_label(label))


def _match_column(label):
    """Return (field, member block) for a header cell, or None when ignored."""
    normalized = _normalize_label(label)
    if not normalized:
        return None
    block_match = re.match(r'^(.*?)\s(\d{1,2})$', normalized)
    if block_match:
        base, block = block_match.group(1), int(block_match.group(2))
        field_name = _field_for_label(base)
        if field_name in MEMBER_FIELDS:
            return field_name, block
        if field_name:
            return field_name, 0
        return None
    field_name = _field_for_label(normalized)
    return (field_name, 0) if field_name else None


def _row_number(sheet, index):
    """The Excel row number for ``sheet.rows[index]``."""
    numbers = getattr(sheet, 'row_numbers', None) or []
    if index < len(numbers):
        return numbers[index]
    return index + 1


def _parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _clean_text(value)
    if not text:
        return None
    # Excel serial numbers only arrive as text when the cell was not formatted
    # as a date; anything else is a real date string.
    text = text.replace('\\', '/').strip('. ')
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None


def _parse_age(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        age = int(value)
        return age if 0 <= age <= 130 else None
    digits = re.search(r'\d{1,3}', _clean_text(value))
    if not digits:
        return None
    age = int(digits.group(0))
    return age if 0 <= age <= 130 else None


def _parse_sex(value):
    text = _normalize_label(value)
    if text in {'m', 'male', 'lalaki', 'lalake', 'boy', 'l'}:
        return 'Male'
    if text in {'f', 'female', 'babae', 'girl'}:
        return 'Female'
    return ''


def _purok_from_text(text):
    """Read "Purok 3" / "Sitio Lawis" out of a free-text address."""
    match = PUROK_PATTERN.search(text or '')
    if not match:
        return ''
    return f'{match.group(1).title()} {match.group(2)}'


def _normalize_relationship(value):
    text = _normalize_label(value)
    if not text:
        return ''
    for canonical, aliases in RELATIONSHIP_ALIASES.items():
        if text in aliases:
            return canonical
    return _cut(_clean_text(value).title(), 50)


# ------------------------------------------------------------------- the parser


class _SheetParser:
    def __init__(self, result):
        self.result = result

    # -- header ------------------------------------------------------------

    def detect_header(self, rows):
        best = None
        for index, row in enumerate(rows[:MAX_HEADER_SCAN_ROWS]):
            columns = self._map_columns(row)
            member_columns = {field for mapping in columns.blocks.values() for field in mapping}
            score = len(columns.household) + len(member_columns)
            if not member_columns & {'full_name', 'last_name', 'first_name'}:
                continue
            if score < 3:
                continue
            if best is None or score > best[0]:
                best = (score, index, columns)
        return best

    def _map_columns(self, row):
        columns = ColumnMap()
        for index, cell in enumerate(row):
            label = _clean_text(cell)
            if not label:
                continue
            match = _match_column(label)
            if not match:
                continue
            field_name, block = match
            if field_name in IGNORED_FIELDS:
                continue
            if field_name in HOUSEHOLD_FIELDS:
                columns.household.setdefault(field_name, index)
            elif field_name in MEMBER_FIELDS:
                columns.blocks.setdefault(block, {}).setdefault(field_name, index)
        return columns

    def _record_columns(self, row):
        """Report which header labels were used, and which were skipped."""
        for cell in row:
            label = _clean_text(cell)
            if not label:
                continue
            match = _match_column(label)
            if not match:
                if len(label) > 2 and _normalize_label(label) not in NOISE_LABELS:
                    if label not in self.result.ignored_columns:
                        self.result.ignored_columns.append(label)
                continue
            field_name = match[0]
            if field_name in IGNORED_FIELDS:
                if label not in self.result.ignored_columns:
                    self.result.ignored_columns.append(label)
                continue
            labels = self.result.matched_columns.setdefault(field_name, [])
            if label not in labels:
                labels.append(label)

    # -- rows --------------------------------------------------------------

    def parse_sheet(self, sheet):
        rows = sheet.rows
        if not rows:
            return
        found = self.detect_header(rows)
        if not found:
            self.result.issues.append(Issue(
                'warning',
                'No table header found — this sheet was skipped. It needs a row with '
                'columns such as Last Name, First Name, Age, and Sex.',
                sheet=sheet.name,
            ))
            return
        _score, header_index, columns = found
        self.result.header_rows[sheet.name] = _row_number(sheet, header_index)
        self.result.sheets.append(sheet.name)
        self._record_columns(rows[header_index])

        header_labels = {_normalize_label(_clean_text(cell)) for cell in rows[header_index]}
        header_labels.discard('')

        household = None
        last_values = {}
        self._seed_values_from_blocks_above_header(rows, header_index, last_values)

        for index in range(header_index + 1, len(rows)):
            row = rows[index]
            offset = _row_number(sheet, index)
            if self._is_blank(row) or self._is_footer(row):
                continue
            labels = {_normalize_label(_clean_text(cell)) for cell in row}
            labels.discard('')
            if labels and len(labels & header_labels) >= max(3, len(header_labels) // 2):
                continue  # a repeated header (one per printed page)

            pairs = self._label_value_pairs(row)
            if self._is_identification_row(row, pairs):
                # "Household No. | HH-0002 | Name of Household Head | Reyes, Pedro":
                # remember the values; the household is created by its member rows.
                last_values.update(pairs)
                continue

            members, member_issues = self._members(row, columns, sheet.name, offset)
            self.result.issues.extend(member_issues)
            values = self._household_values(row, columns, last_values)
            has_household_identity = any(
                values.get(field_name) for field_name in ('household_number', 'head_of_family', 'address')
            )
            if not members and not has_household_identity:
                continue

            if self._starts_new_household(household, values):
                household = ParsedHousehold(
                    household_number=values.get('household_number', ''),
                    head_of_family=values.get('head_of_family', ''),
                    address=values.get('address', ''),
                    purok=values.get('purok', ''),
                    contact_number=values.get('contact_number', ''),
                    sheet=sheet.name,
                    row=offset,
                )
                self.result.households.append(household)
                if len(self.result.households) > MAX_HOUSEHOLDS:
                    raise RbiImportError(
                        f'This workbook has more than {MAX_HOUSEHOLDS:,} households. '
                        'Split it into smaller files and import them one at a time.'
                    )
            else:
                for attribute in ('head_of_family', 'address', 'purok', 'contact_number'):
                    if not getattr(household, attribute) and values.get(attribute):
                        setattr(household, attribute, values[attribute])

            for member in members:
                if len(household.members) >= MAX_MEMBERS_PER_HOUSEHOLD:
                    self.result.issues.append(Issue(
                        'warning',
                        f'Household {household.household_number or household.head_of_family or ""} '
                        f'was capped at {MAX_MEMBERS_PER_HOUSEHOLD} residents. '
                        'Split the household in the workbook and import the rest separately.',
                        sheet=sheet.name,
                        row=offset,
                    ))
                    break
                if self._is_duplicate_member(household, member):
                    continue
                household.members.append(member)
            household.row = household.row or offset

    def _household_values(self, row, columns, last_values):
        values = {}
        for field_name, column in columns.household.items():
            raw = _clean_text(row[column] if column < len(row) else None)
            if field_name == 'contact_number':
                raw = _cut(raw, 20)
            if raw:
                values[field_name] = raw
                last_values[field_name] = raw
            elif field_name in last_values:
                # Merged cells and block layouts leave the household columns
                # blank on member rows: keep the value from the block's head row.
                values[field_name] = last_values[field_name]
        # Fields that only appear in an identification block ("Household No."
        # above the table header, or a repeated block between households) have
        # no column of their own.
        for field_name, value in last_values.items():
            values.setdefault(field_name, value)
        return values

    @staticmethod
    def _label_value_pairs(row):
        """Read an identification block row: ['Household No.', 'HH-01', 'Address', 'Purok 1'].

        Only exact label cells are treated as labels: a data value such as
        "Purok 1, Poblacion" must never be mistaken for a "Purok" header.
        """
        cells = [_clean_text(cell) for cell in row]
        pairs = {}
        index = 0
        while index < len(cells):
            field_name = _exact_field(cells[index])
            if field_name not in HOUSEHOLD_FIELDS:
                index += 1
                continue
            lookahead = index + 1
            while lookahead < len(cells) and not cells[lookahead]:
                lookahead += 1
            if lookahead >= len(cells) or _exact_field(cells[lookahead]):
                index += 1
                continue
            pairs[field_name] = cells[lookahead]
            index = lookahead + 1
        return pairs

    @staticmethod
    def _is_identification_row(row, pairs):
        """A block row carries labels, not residents, so it must not become one."""
        if not pairs:
            return False
        first_cell = next((_clean_text(cell) for cell in row if _clean_text(cell)), '')
        return _exact_field(first_cell) in HOUSEHOLD_FIELDS or len(pairs) >= 2

    def _seed_values_from_blocks_above_header(self, rows, header_index, last_values):
        """The official RBI form prints the household block above the columns."""
        for row in rows[:header_index]:
            last_values.update(self._label_value_pairs(row))

    def _starts_new_household(self, household, values):
        if household is None:
            return True
        number = values.get('household_number')
        if number:
            return number != household.household_number
        head = values.get('head_of_family')
        if head and _normalize_label(head) != _normalize_label(household.head_of_family):
            return True
        address = values.get('address')
        if address and _normalize_label(address) != _normalize_label(household.address):
            return True
        return False

    @staticmethod
    def _is_duplicate_member(household, member):
        """O(1) duplicate check per parsed household.

        The previous implementation compared every member against every
        existing member, which is O(n²) for a large roster (hundreds of
        millions of normalisations for a 20,000-row sheet).
        """
        key = (_normalize_label(member.full_name), member.birth_date)
        if key in household.member_keys:
            return True
        household.member_keys.add(key)
        return False

    @staticmethod
    def _is_blank(row):
        return all(_clean_text(cell) == '' for cell in row)

    @staticmethod
    def _is_footer(row):
        first = next((_clean_text(cell) for cell in row if _clean_text(cell)), '')
        return first.lower().startswith(FOOTER_PREFIXES)

    # -- members -----------------------------------------------------------

    def _members(self, row, columns, sheet_name, row_number):
        members = []
        issues = []
        for block in sorted(columns.blocks):
            mapping = columns.blocks[block]
            data = {
                field_name: (row[column] if column < len(row) else None)
                for field_name, column in mapping.items()
            }
            member, issue = self._build_member(data)
            if issue:
                issue.sheet = sheet_name
                issue.row = row_number
                issues.append(issue)
            if member:
                members.append(member)
        return members, issues

    def _build_member(self, data):
        full_name = self._compose_name(data)
        if not full_name:
            # A row with household columns but no person is the header block of
            # a household whose members are on the following rows.
            return None, None

        birth_date = _parse_date(data.get('birth_date'))
        age = _parse_age(data.get('age'))
        sex = _parse_sex(data.get('sex'))
        occupation = _cut(_clean_text(data.get('occupation')), 100)

        if birth_date:
            age = HouseholdMember.age_on(birth_date)
        if age is None:
            return None, Issue(
                'error',
                f'"{full_name}": the birth date or age could not be read, so this resident was skipped.',
            )
        if not sex:
            return None, Issue(
                'error',
                f'"{full_name}": sex is missing or not Male/Female, so this resident was skipped.',
            )

        flags_text = _normalize_label(f'{occupation} {_clean_text(data.get("remarks"))}')
        member = ParsedMember(
            full_name=_cut(full_name, 100),
            relationship=_normalize_relationship(data.get('relationship')),
            sex=sex,
            birth_date=birth_date,
            age=age,
            occupation=occupation,
        )
        member.is_senior_citizen = age >= 60 or _is_truthy_flag(data.get('senior_citizen'))
        member.is_child = age < 18 or _is_truthy_flag(data.get('child'))
        member.is_pwd = _is_truthy_flag(data.get('pwd')) or 'pwd' in flags_text or 'disability' in flags_text
        member.is_pregnant = (
            sex == 'Female'
            and (_is_truthy_flag(data.get('pregnant')) or 'pregnant' in flags_text or 'buntis' in flags_text)
        )
        return member, None

    @staticmethod
    def _compose_name(data):
        full_name = _clean_text(data.get('full_name'))
        first = _clean_text(data.get('first_name'))
        middle = _clean_text(data.get('middle_name'))
        last = _clean_text(data.get('last_name'))
        suffix = _clean_text(data.get('suffix'))

        if last or first:
            parts = [first, middle, last]
            name = ' '.join(part for part in parts if part)
            if suffix and suffix.lower() not in name.lower():
                name = f'{name} {suffix}'.strip()
            if name:
                return name
        if full_name and suffix and suffix.lower() not in full_name.lower():
            return f'{full_name} {suffix}'.strip()
        return full_name


def parse_sheets(sheets):
    """Parse every sheet of a workbook into households; never raises for data."""
    result = ParseResult()
    parser = _SheetParser(result)
    for sheet in sheets:
        parser.parse_sheet(sheet)
    _finalize(result)
    return result


def _finalize(result):
    """Fill in the head of family and drop households that cannot be saved."""
    kept = []
    for household in result.households:
        if not household.members:
            label = household.household_number or household.head_of_family or 'without a number'
            result.issues.append(Issue(
                'error',
                f'Household "{label}" has no readable residents, so it was skipped.',
                sheet=household.sheet,
                row=household.row,
            ))
            continue

        for index, member in enumerate(household.members):
            if not member.relationship:
                member.relationship = 'Head of Family' if index == 0 else 'Family member'
        if not household.head_of_family:
            head = next(
                (member for member in household.members if member.relationship == 'Head of Family'),
                household.members[0],
            )
            household.head_of_family = head.full_name
        household.head_of_family = _cut(household.head_of_family, 100)

        purok = _clean_text(household.purok) or _purok_from_text(household.address)
        if not purok:
            purok = 'Unassigned'
            household.warnings.append('No purok/sitio value was found — recorded as "Unassigned".')
        household.purok = _cut(purok, 50)

        if not _clean_text(household.address):
            if household.purok and household.purok != 'Unassigned':
                household.address = (
                    household.purok
                    if household.purok.lower().startswith(('purok', 'sitio', 'zone'))
                    else f'Purok {household.purok}'
                )
            else:
                household.address = 'Address not recorded'
            household.warnings.append('No address was given — filled in from the purok.')
        household.contact_number = _cut(_clean_text(household.contact_number), 20)
        kept.append(household)
    result.households = kept


# ------------------------------------------------------- household numbering


def assign_household_numbers(result, barangay):
    """Give every household a number that is free in the database.

    RBI sheets often leave the household number blank, but this system keys
    households by it — and numbers are system-generated everywhere else — so a
    missing one is filled from the same ``HH-<BARANGAY>-00001`` sequence the
    registration form uses.
    """
    taken = {household.household_number for household in result.households if household.household_number}
    sequence = HouseholdNumberSequence(barangay)
    # One query for every number already using this barangay's prefix, instead
    # of one `exists()` per generated candidate.
    taken |= set(
        Household.objects.filter(
            household_number__startswith=sequence.prefix,
        ).values_list('household_number', flat=True)
    )

    for household in result.households:
        number = _cut(_clean_text(household.household_number), HOUSEHOLD_NUMBER_LENGTH)
        if number:
            if len(_clean_text(household.household_number)) > HOUSEHOLD_NUMBER_LENGTH:
                household.warnings.append(
                    f'Household number was cut to {HOUSEHOLD_NUMBER_LENGTH} characters.'
                )
            household.household_number = number
            continue

        candidate = sequence.next()
        while candidate in taken:
            candidate = sequence.next()
        household.household_number = candidate
        household.number_generated = True
        taken.add(candidate)
    return result


# -------------------------------------------------------------------- commit


def commit_result(result, user, request=None):
    """Create the parsed households in one transaction.

    Rows are inserted with ``bulk_create`` (households, then all members, then
    the audit rows) instead of one INSERT per household/member. Existing
    numbers are fetched once for the whole sheet rather than once per row.
    """
    created_households = 0
    created_members = 0
    client_ip = get_client_ip(request) if request else None
    location = get_ip_location(client_ip)
    device_info = get_device_info(request)

    with transaction.atomic():
        existing_numbers = set(
            Household.objects.filter(
                household_number__in=[h.household_number for h in result.households],
            ).values_list('household_number', flat=True)
        )

        records = []
        for household in result.households:
            if household.household_number in existing_numbers:
                result.issues.append(Issue(
                    'warning',
                    f'Household {household.household_number} already exists and was skipped.',
                    sheet=household.sheet,
                    row=household.row,
                ))
                continue
            existing_numbers.add(household.household_number)
            records.append((
                Household(
                    household_id=uuid.uuid4(),
                    barangay=user.barangay,
                    household_number=household.household_number,
                    head_of_family=household.head_of_family,
                    contact_number=household.contact_number,
                    address=household.address,
                    purok=household.purok,
                    total_members=len(household.members),
                    encoded_by=user,
                ),
                household,
            ))

        if not records:
            return {'households': 0, 'members': 0}

        Household.objects.bulk_create(
            [record for record, _household in records],
            batch_size=500,
        )

        member_rows = []
        for record, household in records:
            for member in household.members:
                member_rows.append(HouseholdMember(
                    household=record,
                    full_name=member.full_name,
                    # The sheet's contact column describes the household; it is
                    # the head of the family's number, which is also what the
                    # household's SMS contact keeps in sync.
                    contact_number=household.contact_number if member.relationship == 'Head of Family' else None,
                    birth_date=member.birth_date,
                    age=member.age,
                    sex=member.sex,
                    relationship=member.relationship,
                    occupation=member.occupation or None,
                    is_senior_citizen=member.is_senior_citizen,
                    is_pwd=member.is_pwd,
                    is_pregnant=member.is_pregnant,
                    is_child=member.is_child,
                ))
            created_households += 1
            created_members += len(household.members)

        HouseholdMember.objects.bulk_create(member_rows, batch_size=1000)

        AuditLog.objects.bulk_create([
            AuditLog(
                user=user,
                action=AuditAction.CREATE,
                table_affected='households',
                record_id=record.household_id,
                record_label=record.household_number,
                ip_address=client_ip,
                location=location,
                device_info=device_info,
            )
            for record, _household in records
        ], batch_size=1000)

    return {'households': created_households, 'members': created_members}


def build_report(result, committed=None):
    """Serialise a parse (and optionally a commit) for the API response."""
    preview = result.households[:MAX_PREVIEW_HOUSEHOLDS]
    return {
        'summary': {
            'sheets': result.sheets,
            'header_rows': result.header_rows,
            'households': len(result.households),
            'members': result.member_count,
            'generated_numbers': sum(1 for household in result.households if household.number_generated),
            'errors': result.error_count(),
            'warnings': result.warning_count(),
            'matched_columns': result.matched_columns,
            'ignored_columns': result.ignored_columns,
            'preview_truncated': len(result.households) > len(preview),
        },
        'households': [household.as_dict() for household in preview],
        'issues': [issue.as_dict() for issue in result.issues],
        'created': committed,
    }
