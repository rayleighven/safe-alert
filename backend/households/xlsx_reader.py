"""Read spreadsheet uploads (.xlsx, .xlsm, .csv) with the standard library only.

An Office Open XML workbook is a ZIP archive of XML parts: ``xl/workbook.xml``
lists the sheets, ``xl/sharedStrings.xml`` holds text, ``xl/styles.xml`` says
which numbers are really dates, and every worksheet stores its cells in
``sheetData``. Reading those parts directly keeps this deployment free of a
third-party dependency (the project runs offline, where ``pip install`` is not
an option) while still accepting the workbooks Excel, LibreOffice and Google
Sheets produce.

Values come back as Python objects — ``str``, ``int``, ``float``, ``bool``,
``datetime.date`` / ``datetime.datetime`` or ``None`` — so the RBI parser can
normalise them without knowing anything about XML.
"""

import csv
import io
import re
import zipfile
from datetime import datetime, time, timedelta
from xml.etree import ElementTree

MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
PKG = '{http://schemas.openxmlformats.org/package/2006/relationships}'

# Built-in number formats the OOXML spec defines as dates/times.
_BUILTIN_DATE_FORMATS = frozenset({14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47})
# A style is a date style when its format string has a day or year token; this
# keeps time-only formats such as "h:mm" from being mistaken for dates.
_DATE_TOKEN = re.compile(r'[dy]', re.IGNORECASE)
_QUOTED_OR_BRACKETED = re.compile(r'"[^"]*"|\[[^\]]*\]|\\.')
_CELL_REFERENCE = re.compile(r'^([A-Z]+)(\d+)$')

MAX_ROWS_PER_SHEET = 20000


class SpreadsheetError(ValueError):
    """The upload is not a spreadsheet this system can read."""


class Sheet:
    """One worksheet: its name, its rows, and the Excel row number of each row."""

    __slots__ = ('name', 'rows', 'row_numbers')

    def __init__(self, name, rows, row_numbers=None):
        self.name = name
        self.rows = rows
        # Excel skips empty rows in the XML, so a row's position in ``rows`` is
        # not its row number on screen. Keeping the real numbers lets error
        # messages point at the line the secretary has to fix.
        self.row_numbers = row_numbers or list(range(1, len(rows) + 1))

    def __repr__(self):
        return f'<Sheet {self.name!r} rows={len(self.rows)}>'


def read_spreadsheet(upload):
    """Return every readable sheet in an uploaded file, skipping empty ones.

    ``upload`` is a Django ``UploadedFile`` (anything with ``name`` and
    ``read``/``seek`` works). Raises :class:`SpreadsheetError` when the file
    cannot be read, so the caller can turn it into a clean 400 response.
    """
    filename = (getattr(upload, 'name', '') or '').lower()
    if filename.endswith('.csv'):
        return [_read_csv(upload)]
    if filename.endswith('.xls'):
        raise SpreadsheetError(
            'Old .xls workbooks are not supported. Open the file in Excel, '
            'save it as .xlsx, and upload that instead.'
        )
    if not filename.endswith(('.xlsx', '.xlsm')):
        raise SpreadsheetError('Upload an .xlsx workbook (or a .csv file exported from one).')
    return _read_xlsx(upload)


# ---------------------------------------------------------------- xlsx reader


def _read_xlsx(upload):
    if hasattr(upload, 'seek'):
        upload.seek(0)
    try:
        archive = zipfile.ZipFile(upload)
    except zipfile.BadZipFile:
        raise SpreadsheetError('That file is not a valid .xlsx workbook. Save it again from Excel and retry.')

    with archive:
        try:
            workbook = ElementTree.fromstring(archive.read('xl/workbook.xml'))
        except KeyError:
            raise SpreadsheetError('The workbook is missing its workbook.xml part. Save it again from Excel.')

        shared_strings = _read_shared_strings(archive)
        date_styles, uses_1904_dates = _read_styles(archive, workbook)
        targets = _read_relationships(archive)

        sheets = []
        for sheet in workbook.iter(f'{MAIN}sheet'):
            name = sheet.get('name') or f'Sheet {len(sheets) + 1}'
            target = targets.get(sheet.get(f'{REL}id'))
            if not target:
                continue
            try:
                payload = archive.read(_worksheet_path(target))
            except KeyError:
                continue
            rows, row_numbers = _read_rows(payload, shared_strings, date_styles, uses_1904_dates)
            if _has_content(rows):
                sheets.append(Sheet(name, rows, row_numbers))

    if not sheets:
        raise SpreadsheetError('The workbook contains no readable rows.')
    return sheets


def _worksheet_path(target):
    target = target.replace('\\', '/')
    if target.startswith('/'):
        return target.lstrip('/')
    if target.startswith('xl/'):
        return target
    return f'xl/{target}'


def _read_relationships(archive):
    """Map relationship ids (sheet r:id) to the worksheet part they point at."""
    try:
        root = ElementTree.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
    except KeyError:
        return {}
    return {
        relationship.get('Id'): relationship.get('Target')
        for relationship in root.iter(f'{PKG}Relationship')
        if relationship.get('Id') and relationship.get('Target')
    }


def _read_shared_strings(archive):
    try:
        root = ElementTree.fromstring(archive.read('xl/sharedStrings.xml'))
    except KeyError:
        return []
    return [_text_of(item) for item in root.iter(f'{MAIN}si')]


def _read_styles(archive, workbook):
    """Return (indexes of date-formatted cell styles, whether 1904 dates are used)."""
    uses_1904_dates = False
    properties = workbook.find(f'{MAIN}workbookPr')
    if properties is not None and properties.get('date1904') in ('1', 'true'):
        uses_1904_dates = True

    try:
        root = ElementTree.fromstring(archive.read('xl/styles.xml'))
    except KeyError:
        return set(), uses_1904_dates

    custom_formats = {
        int(number_format.get('numFmtId')): number_format.get('formatCode') or ''
        for number_format in root.iter(f'{MAIN}numFmt')
        if number_format.get('numFmtId')
    }

    date_styles = set()
    cell_formats = root.find(f'{MAIN}cellXfs')
    if cell_formats is not None:
        for index, cell_format in enumerate(cell_formats.findall(f'{MAIN}xf')):
            try:
                number_format_id = int(cell_format.get('numFmtId') or 0)
            except ValueError:
                continue
            if number_format_id in _BUILTIN_DATE_FORMATS or _is_date_format(custom_formats.get(number_format_id, '')):
                date_styles.add(index)
    return date_styles, uses_1904_dates


def _is_date_format(format_code):
    if not format_code:
        return False
    cleaned = _QUOTED_OR_BRACKETED.sub('', format_code)
    return bool(_DATE_TOKEN.search(cleaned))


def _read_rows(payload, shared_strings, date_styles, uses_1904_dates):
    root = ElementTree.fromstring(payload)
    rows = []
    row_numbers = []
    for row in root.iter(f'{MAIN}row'):
        try:
            row_number = int(row.get('r') or 0)
        except ValueError:
            row_number = 0
        if not row_number:
            row_number = (row_numbers[-1] + 1) if row_numbers else 1

        values = []
        for cell in row.findall(f'{MAIN}c'):
            reference = cell.get('r') or ''
            match = _CELL_REFERENCE.match(reference)
            column = _column_index(match.group(1)) if match else len(values)
            while len(values) < column:
                values.append(None)
            values.append(_cell_value(cell, shared_strings, date_styles, uses_1904_dates))
        if len(rows) >= MAX_ROWS_PER_SHEET:
            break
        rows.append(_trim(values))
        row_numbers.append(row_number)
    return rows, row_numbers


def _cell_value(cell, shared_strings, date_styles, uses_1904_dates):
    kind = cell.get('t')
    if kind == 'inlineStr':
        inline = cell.find(f'{MAIN}is')
        return _text_of(inline) if inline is not None else None

    raw = cell.find(f'{MAIN}v')
    if raw is None:
        return None
    text = raw.text or ''

    if kind == 's':
        try:
            return shared_strings[int(text)]
        except (ValueError, IndexError):
            return None
    if kind == 'str':
        return text
    if kind == 'b':
        return text.strip() in ('1', 'true')
    if kind == 'e':
        return None

    try:
        number = float(text)
    except ValueError:
        return text or None

    style = cell.get('s')
    if style and style.isdigit() and int(style) in date_styles:
        return _serial_to_date(number, uses_1904_dates)
    if number.is_integer():
        return int(number)
    return number


def _serial_to_date(serial, uses_1904_dates):
    if serial <= 0:
        return None
    epoch = datetime(1904, 1, 1) if uses_1904_dates else datetime(1899, 12, 30)
    moment = epoch + timedelta(days=serial)
    if moment.time() == time(0, 0):
        return moment.date()
    return moment


def _text_of(node):
    """Concatenate every text run inside a shared/inline string node."""
    return ''.join(part.text or '' for part in node.iter(f'{MAIN}t'))


def _column_index(letters):
    index = 0
    for letter in letters.upper():
        index = index * 26 + (ord(letter) - 64)
    return index - 1


def _trim(values):
    while values and values[-1] is None:
        values.pop()
    return values


def _has_content(rows):
    return any(any(value not in (None, '') for value in row) for row in rows)


# ----------------------------------------------------------------- csv reader


def _read_csv(upload):
    if hasattr(upload, 'seek'):
        upload.seek(0)
    payload = upload.read()
    if isinstance(payload, bytes):
        text = None
        for encoding in ('utf-8-sig', 'utf-16', 'latin-1'):
            try:
                text = payload.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise SpreadsheetError('That CSV file uses an unsupported text encoding.')
    else:
        text = payload

    rows = []
    for index, row in enumerate(csv.reader(io.StringIO(text))):
        if index >= MAX_ROWS_PER_SHEET:
            break
        rows.append(_trim([_csv_cell(value) for value in row]))
    if not _has_content(rows):
        raise SpreadsheetError('The CSV file contains no readable rows.')
    return Sheet('CSV', rows, [index + 1 for index in range(len(rows))])


def _csv_cell(value):
    text = (value or '').strip()
    return text or None
