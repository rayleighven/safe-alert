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
import posixpath
import re
import zipfile
import zlib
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
_CELL_REFERENCE = re.compile(r'^([A-Z]{1,4})(\d{1,7})$')

MAX_COMPRESSED_BYTES = 10 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 200
MAX_ENTRY_UNCOMPRESSED_BYTES = 20 * 1024 * 1024
MAX_TOTAL_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100
RATIO_CHECK_THRESHOLD_BYTES = 64 * 1024
MAX_SHEETS = 50
MAX_SHARED_STRINGS = 200_000
MAX_ROWS_PER_SHEET = 20_000
MAX_COLUMNS = 512
MAX_CELLS_PER_SHEET = 300_000
MAX_TOTAL_CELLS = 500_000
_READ_CHUNK_BYTES = 64 * 1024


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
    _validate_upload_size(upload)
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


def _validate_upload_size(upload):
    declared_size = getattr(upload, 'size', None)
    if isinstance(declared_size, int) and declared_size > MAX_COMPRESSED_BYTES:
        raise SpreadsheetError(
            f'The workbook is larger than {MAX_COMPRESSED_BYTES // (1024 * 1024)} MB.'
        )
    if hasattr(upload, 'seek') and hasattr(upload, 'tell'):
        upload.seek(0, io.SEEK_END)
        actual_size = upload.tell()
        upload.seek(0)
        if actual_size > MAX_COMPRESSED_BYTES:
            raise SpreadsheetError(
                f'The workbook is larger than {MAX_COMPRESSED_BYTES // (1024 * 1024)} MB.'
            )


# ---------------------------------------------------------------- xlsx reader


def _read_xlsx(upload):
    if hasattr(upload, 'seek'):
        upload.seek(0)
    try:
        archive = zipfile.ZipFile(upload)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError):
        raise SpreadsheetError('That file is not a valid .xlsx workbook. Save it again from Excel and retry.')

    with archive:
        _validate_archive_headers(archive)
        state = {'total_uncompressed': 0, 'total_cells': 0}

        try:
            workbook_bytes = _read_zip_member(archive, 'xl/workbook.xml', state)
        except KeyError:
            raise SpreadsheetError('The workbook is missing its workbook.xml part. Save it again from Excel.')

        workbook = _parse_xml_tree(workbook_bytes)
        shared_strings = _read_shared_strings(archive, state)
        date_styles, uses_1904_dates = _read_styles(archive, workbook, state)
        targets = _read_relationships(archive, state)

        sheets = []
        sheet_elements = list(workbook.iter(f'{MAIN}sheet'))
        if len(sheet_elements) > MAX_SHEETS:
            raise SpreadsheetError(f'The workbook exceeds the maximum of {MAX_SHEETS} worksheets.')

        for sheet in sheet_elements:
            name = sheet.get('name') or f'Sheet {len(sheets) + 1}'
            target = targets.get(sheet.get(f'{REL}id'))
            if not target:
                continue
            member_path = _worksheet_path(target)
            if not member_path:
                continue
            try:
                payload = _read_zip_member(archive, member_path, state)
            except KeyError:
                continue
            rows, row_numbers = _read_rows(
                payload, shared_strings, date_styles, uses_1904_dates, state,
            )
            if _has_content(rows):
                sheets.append(Sheet(name, rows, row_numbers))

    if not sheets:
        raise SpreadsheetError('The workbook contains no readable rows.')
    return sheets


def _validate_archive_headers(archive):
    infos = archive.infolist()
    if len(infos) > MAX_ARCHIVE_ENTRIES:
        raise SpreadsheetError(
            f'The workbook archive contains more than {MAX_ARCHIVE_ENTRIES} entries.'
        )

    declared_total = 0
    for info in infos:
        if info.flag_bits & 0x1:
            raise SpreadsheetError('Password-protected or encrypted workbooks are not supported.')
        if info.file_size < 0 or info.compress_size < 0:
            raise SpreadsheetError('The workbook archive contains invalid entry sizes.')
        if info.file_size > MAX_ENTRY_UNCOMPRESSED_BYTES:
            raise SpreadsheetError(
                'An internal workbook file exceeds the allowed uncompressed size limit.'
            )
        if info.file_size > 0 and info.compress_size == 0:
            raise SpreadsheetError('The workbook archive has an invalid compression ratio.')
        if info.file_size > RATIO_CHECK_THRESHOLD_BYTES and info.compress_size > 0:
            if (info.file_size / info.compress_size) > MAX_COMPRESSION_RATIO:
                raise SpreadsheetError(
                    'The workbook archive exceeds the safe compression ratio limit.'
                )
        declared_total += info.file_size
        if declared_total > MAX_TOTAL_UNCOMPRESSED_BYTES:
            raise SpreadsheetError(
                'The workbook expands beyond the maximum allowed uncompressed size.'
            )


def _read_zip_member(archive, name, state):
    info = archive.getinfo(name)
    chunks = []
    entry_bytes = 0
    try:
        with archive.open(info, 'r') as member:
            while True:
                chunk = member.read(_READ_CHUNK_BYTES)
                if not chunk:
                    break
                entry_bytes += len(chunk)
                state['total_uncompressed'] += len(chunk)
                if entry_bytes > MAX_ENTRY_UNCOMPRESSED_BYTES:
                    raise SpreadsheetError(
                        'An internal workbook file exceeds the allowed uncompressed size limit.'
                    )
                if state['total_uncompressed'] > MAX_TOTAL_UNCOMPRESSED_BYTES:
                    raise SpreadsheetError(
                        'The workbook expands beyond the maximum allowed uncompressed size.'
                    )
                if entry_bytes > RATIO_CHECK_THRESHOLD_BYTES:
                    if info.compress_size <= 0 or (entry_bytes / info.compress_size) > MAX_COMPRESSION_RATIO:
                        raise SpreadsheetError(
                            'The workbook archive exceeds the safe compression ratio limit.'
                        )
                chunks.append(chunk)
    except SpreadsheetError:
        raise
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, zlib.error, EOFError, OSError):
        raise SpreadsheetError('The workbook archive is corrupted or unreadable.')

    payload = b''.join(chunks)
    if b'<!DOCTYPE' in payload[:4096] or b'<!ENTITY' in payload[:4096]:
        raise SpreadsheetError('The workbook contains unsupported XML declarations.')
    return payload


def _parse_xml_tree(payload):
    try:
        return ElementTree.fromstring(payload)
    except ElementTree.ParseError:
        raise SpreadsheetError('The workbook contains malformed XML and could not be read.')


def _worksheet_path(target):
    target = (target or '').replace('\\', '/')
    if target.startswith('/'):
        normalized = posixpath.normpath(target.lstrip('/'))
    elif target.startswith('xl/'):
        normalized = posixpath.normpath(target)
    else:
        normalized = posixpath.normpath(f'xl/{target}')
    if normalized.startswith('..') or normalized == '.':
        return None
    return normalized


def _read_relationships(archive, state):
    """Map relationship ids (sheet r:id) to the worksheet part they point at."""
    try:
        payload = _read_zip_member(archive, 'xl/_rels/workbook.xml.rels', state)
    except KeyError:
        return {}
    root = _parse_xml_tree(payload)
    return {
        relationship.get('Id'): relationship.get('Target')
        for relationship in root.iter(f'{PKG}Relationship')
        if relationship.get('Id') and relationship.get('Target')
    }


def _read_shared_strings(archive, state):
    try:
        payload = _read_zip_member(archive, 'xl/sharedStrings.xml', state)
    except KeyError:
        return []
    strings = []
    si_tag = f'{MAIN}si'
    try:
        for _event, elem in ElementTree.iterparse(io.BytesIO(payload), events=('end',)):
            if elem.tag == si_tag:
                if len(strings) >= MAX_SHARED_STRINGS:
                    raise SpreadsheetError(
                        f'The workbook exceeds the maximum of {MAX_SHARED_STRINGS:,} shared text entries.'
                    )
                strings.append(_text_of(elem))
                elem.clear()
    except ElementTree.ParseError:
        raise SpreadsheetError('The workbook contains malformed XML and could not be read.')
    return strings


def _read_styles(archive, workbook, state):
    """Return (indexes of date-formatted cell styles, whether 1904 dates are used)."""
    uses_1904_dates = False
    properties = workbook.find(f'{MAIN}workbookPr')
    if properties is not None and properties.get('date1904') in ('1', 'true'):
        uses_1904_dates = True

    try:
        payload = _read_zip_member(archive, 'xl/styles.xml', state)
    except KeyError:
        return set(), uses_1904_dates

    root = _parse_xml_tree(payload)
    custom_formats = {}
    for number_format in root.iter(f'{MAIN}numFmt'):
        fmt_id = number_format.get('numFmtId')
        if fmt_id:
            try:
                custom_formats[int(fmt_id)] = number_format.get('formatCode') or ''
            except ValueError:
                continue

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


def _read_rows(payload, shared_strings, date_styles, uses_1904_dates, state):
    rows = []
    row_numbers = []
    sheet_cells = 0
    row_tag = f'{MAIN}row'
    cell_tag = f'{MAIN}c'

    try:
        for _event, elem in ElementTree.iterparse(io.BytesIO(payload), events=('end',)):
            if elem.tag != row_tag:
                continue

            if len(rows) >= MAX_ROWS_PER_SHEET:
                raise SpreadsheetError(
                    f'A worksheet exceeds the maximum of {MAX_ROWS_PER_SHEET:,} rows. '
                    'Split the workbook into smaller files and retry.'
                )

            try:
                row_number = int(elem.get('r') or 0)
            except ValueError:
                row_number = 0
            if not row_number:
                row_number = (row_numbers[-1] + 1) if row_numbers else 1

            values = []
            for cell in elem.findall(cell_tag):
                sheet_cells += 1
                state['total_cells'] += 1
                if sheet_cells > MAX_CELLS_PER_SHEET:
                    raise SpreadsheetError(
                        f'A worksheet exceeds the maximum of {MAX_CELLS_PER_SHEET:,} cells.'
                    )
                if state['total_cells'] > MAX_TOTAL_CELLS:
                    raise SpreadsheetError(
                        f'The workbook exceeds the maximum of {MAX_TOTAL_CELLS:,} total cells.'
                    )

                reference = cell.get('r') or ''
                if reference:
                    match = _CELL_REFERENCE.match(reference)
                    if not match:
                        raise SpreadsheetError(f'The worksheet contains an invalid cell reference ({reference[:20]}).')
                    column = _column_index(match.group(1))
                else:
                    column = len(values)

                if column >= MAX_COLUMNS:
                    raise SpreadsheetError(
                        f'The worksheet exceeds the maximum of {MAX_COLUMNS} columns (cell {reference or column + 1}).'
                    )

                while len(values) < column:
                    values.append(None)
                values.append(_cell_value(cell, shared_strings, date_styles, uses_1904_dates))

            rows.append(_trim(values))
            row_numbers.append(row_number)
            elem.clear()
    except ElementTree.ParseError:
        raise SpreadsheetError('The workbook contains malformed XML and could not be read.')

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
    payload = upload.read(MAX_COMPRESSED_BYTES + 1)
    if len(payload) > MAX_COMPRESSED_BYTES:
        raise SpreadsheetError(
            f'The CSV file is larger than {MAX_COMPRESSED_BYTES // (1024 * 1024)} MB.'
        )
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
    total_cells = 0
    try:
        for index, row in enumerate(csv.reader(io.StringIO(text))):
            if index >= MAX_ROWS_PER_SHEET:
                raise SpreadsheetError(
                    f'The CSV file exceeds the maximum of {MAX_ROWS_PER_SHEET:,} rows.'
                )
            if len(row) > MAX_COLUMNS:
                raise SpreadsheetError(
                    f'The CSV file exceeds the maximum of {MAX_COLUMNS} columns.'
                )
            total_cells += len(row)
            if total_cells > MAX_CELLS_PER_SHEET:
                raise SpreadsheetError(
                    f'The CSV file exceeds the maximum of {MAX_CELLS_PER_SHEET:,} cells.'
                )
            rows.append(_trim([_csv_cell(value) for value in row]))
    except csv.Error:
        raise SpreadsheetError('The CSV file is malformed and could not be read.')

    if not _has_content(rows):
        raise SpreadsheetError('The CSV file contains no readable rows.')
    return Sheet('CSV', rows, [index + 1 for index in range(len(rows))])


def _csv_cell(value):
    text = (value or '').strip()
    return text or None
