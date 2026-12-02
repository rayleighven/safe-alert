"""Regenerate the RBI import fixtures in this folder.

The tests read the .xlsx/.csv files committed here; they do not build them at
run time, because the test environment has no spreadsheet dependency. Run this
script only when a fixture needs to change:

    python -m pip install openpyxl
    python households/tests_data/generate_fixtures.py

Each fixture reproduces a layout barangays actually use, so the parser is
tested against real Excel output rather than hand-written XML.
"""

import csv
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).resolve().parent


def form_a():
    """DILG-style Form A: household identification block above a member table."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Form A'

    sheet['A1'] = 'REPUBLIC OF THE PHILIPPINES'
    sheet['A2'] = 'RECORDS OF BARANGAY INHABITANTS BY HOUSEHOLD (RBI FORM A, Revised 2024)'
    sheet['A3'] = 'Barangay: Poblacion'
    sheet['D3'] = 'Municipality: Baclayon'
    sheet['G3'] = 'Province: Bohol'

    # Household 1 identification block (above the column header row).
    sheet['A4'] = 'Household No.'
    sheet['B4'] = 'HH-0001'
    sheet['D4'] = 'Name of Household Head'
    sheet['F4'] = 'Dela Cruz, Juan S.'
    sheet['A5'] = 'Address'
    sheet['B5'] = 'Purok 1, Poblacion, Baclayon'

    columns = [
        'LAST NAME', 'FIRST NAME', 'MIDDLE NAME', 'EXT', 'RELATIONSHIP TO HEAD',
        'DATE OF BIRTH', 'AGE', 'SEX', 'OCCUPATION', 'CIVIL STATUS', 'CITIZENSHIP',
    ]
    for index, label in enumerate(columns, start=1):
        sheet.cell(row=6, column=index, value=label)

    members = [
        ('Dela Cruz', 'Juan', 'Santos', None, 'Head', datetime(1985, 3, 14), None, 'M', 'Fisherman', 'Married', 'Filipino'),
        ('Dela Cruz', 'Maria', 'Reyes', None, 'Spouse', '04/22/1987', None, 'F', 'Teacher', 'Married', 'Filipino'),
        ('Dela Cruz', 'Jose', 'Santos', None, 'Son', date(2010, 7, 1), None, 'M', 'Student', 'Single', 'Filipino'),
        ('Dela Cruz', 'Ana', 'Santos', None, 'Daughter', date(2015, 1, 20), None, 'F', None, 'Single', 'Filipino'),
    ]
    for offset, member in enumerate(members):
        for index, value in enumerate(member, start=1):
            sheet.cell(row=7 + offset, column=index, value=value)

    for column, width in zip('ABCDEFGHIJK', (14, 16, 14, 8, 22, 16, 8, 8, 18, 14, 14)):
        sheet.column_dimensions[column].width = width

    sheet['A11'] = 'Prepared by: MARIA AQUINO, Barangay Secretary'
    sheet['A12'] = 'Data Privacy consent: the information above is collected for disaster response.'

    # Household 2: a second identification block inside the same sheet.
    sheet['A14'] = 'Household No.'
    sheet['B14'] = 'HH-0002'
    sheet['D14'] = 'Name of Household Head'
    sheet['F14'] = 'Reyes, Pedro M.'
    sheet['A15'] = 'Address'
    sheet['B15'] = 'Purok 2, Poblacion, Baclayon'
    for index, label in enumerate(columns, start=1):
        sheet.cell(row=16, column=index, value=label)

    second = [
        ('Reyes', 'Pedro', 'Manalo', None, 'Head', datetime(1970, 11, 2), None, 'M', 'Tricycle driver', 'Married', 'Filipino'),
        ('Reyes', 'Luz', 'Cruz', None, 'Wife', None, 48, 'F', 'Vendor', 'Married', 'Filipino'),
    ]
    for offset, member in enumerate(second):
        for index, value in enumerate(member, start=1):
            sheet.cell(row=17 + offset, column=index, value=value)

    sheet['A20'] = 'Validated by: _______________'
    workbook.save(OUT / 'rbi_form_a.xlsx')


def flattened():
    """One row per resident, Filipino headers, household columns repeated."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'RBI'
    headers = [
        'Purok', 'Household No.', 'Apelyido', 'Pangalan', 'Gitnang Pangalan',
        'Relasyon sa Punong Pamilya', 'Petsa ng Kapanganakan', 'Edad', 'Kasarian',
        'Hanapbuhay', 'Katayuang Sibil', 'Nasyonalidad', 'Remarks',
    ]
    sheet.append(headers)
    rows = [
        ('Purok 3', 'POB-1001', 'Santos', 'Ramon', 'Bautista', 'Punong Pamilya', '03/09/1979', None, 'Lalaki', 'Carpenter', 'Married', 'Filipino', None),
        ('Purok 3', 'POB-1001', 'Santos', 'Elena', 'Diaz', 'Asawa', '12/01/1981', None, 'Babae', 'Housewife', 'Married', 'Filipino', 'Buntis'),
        ('Purok 3', 'POB-1001', 'Santos', 'Mark', 'Diaz', 'Anak', '06/15/2008', None, 'Lalaki', 'Student', 'Single', 'Filipino', None),
        ('Purok 4', 'POB-1002', 'Villamor', 'Tomas', 'Cruz', 'Head', None, 67, 'M', 'Retired', 'Widowed', 'Filipino', 'PWD'),
        ('Purok 4', 'POB-1002', 'Villamor', 'Grace', 'Lim', 'Anak', '02/28/1995', None, 'F', 'Nurse', 'Single', 'Filipino', None),
    ]
    for row in rows:
        sheet.append(list(row))
    workbook.save(OUT / 'rbi_flattened.xlsx')


def side_by_side():
    """One row per household with numbered member column groups."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Households'
    headers = [
        'Household No.', 'Address', 'Purok',
        'Last Name 1', 'First Name 1', 'Age 1', 'Sex 1', 'Relationship 1',
        'Last Name 2', 'First Name 2', 'Age 2', 'Sex 2', 'Relationship 2',
    ]
    sheet.append(headers)
    sheet.append(['CAM-2001', 'Sitio Lawis, Cambanac', 'Purok 5', 'Alvarez', 'Rosa', 52, 'F', 'Head', 'Alvarez', 'Nilo', 49, 'M', 'Husband'])
    sheet.append(['CAM-2002', 'Sitio Lawis, Cambanac', 'Purok 5', 'Bautista', 'Lito', 30, 'M', 'Head', None, None, None, None, None])
    workbook.save(OUT / 'rbi_side_by_side.xlsx')


def csv_registry():
    path = OUT / 'rbi_registry.csv'
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['Household No.', 'Head of Family', 'Address', 'Purok', 'Last Name', 'First Name', 'Relationship', 'Date of Birth', 'Sex'])
        writer.writerow(['CSV-3001', 'Domingo Perez', 'Purok 6, Poblacion', 'Purok 6', 'Perez', 'Domingo', 'Head', '1968-04-05', 'Male'])
        writer.writerow(['CSV-3001', 'Domingo Perez', 'Purok 6, Poblacion', 'Purok 6', 'Perez', 'Celia', 'Spouse', '1971-09-18', 'Female'])


def no_household_numbers():
    """Ad-hoc sheet without a household number column, one row per resident."""
    path = OUT / 'rbi_no_numbers.csv'
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['Head of Family', 'Address', 'Full Name', 'Relationship', 'Date of Birth', 'Sex'])
        writer.writerow(['Ramon Santos', 'Purok 7, Poblacion', 'Ramon Santos', 'Head', '1979-03-09', 'Male'])
        writer.writerow(['Ramon Santos', 'Purok 7, Poblacion', 'Elena Santos', 'Spouse', '1981-12-01', 'Female'])
        writer.writerow(['Tomas Cruz', 'Purok 8, Poblacion', 'Tomas Cruz', 'Head', '1950-01-05', 'Male'])


def problems():
    """Rows the importer must reject with a row number instead of guessing."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Registry'
    sheet.append(['Household No.', 'Address', 'Purok', 'Full Name', 'Relationship', 'Date of Birth', 'Age', 'Sex'])
    sheet.append(['HH-9001', 'Purok 1, Poblacion', 'Purok 1', 'Ana Reyes', 'Head', datetime(1990, 5, 6), None, 'F'])
    sheet.append(['HH-9001', 'Purok 1, Poblacion', 'Purok 1', 'Ben Reyes', 'Son', datetime(2012, 2, 3), None, None])
    sheet.append(['HH-9001', 'Purok 1, Poblacion', 'Purok 1', 'Cita Reyes', 'Daughter', None, None, 'F'])
    sheet.append(['HH-9002', 'Purok 2, Poblacion', 'Purok 2', 'Dino Cruz', 'Head', datetime(1980, 1, 1), None, 'M'])
    workbook.save(OUT / 'rbi_problems.xlsx')


if __name__ == '__main__':
    form_a()
    flattened()
    side_by_side()
    csv_registry()
    no_household_numbers()
    problems()
    print('fixtures written to', OUT)
    for path in sorted(OUT.iterdir()):
        if path.name != Path(__file__).name:
            print(' -', path.name, path.stat().st_size, 'bytes')
