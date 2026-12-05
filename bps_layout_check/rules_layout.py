from __future__ import annotations
import os
import re
from .models import Result
from .reader import footnote

MONTH = re.compile(r'[0-9]{2}(?:0[1-9]|1[0-2])[cy]$', re.ASCII | re.IGNORECASE)
ANNUAL = re.compile(r'(?:19|20)[0-9]{2}a$', re.ASCII | re.IGNORECASE)
YEAR = re.compile(r'^[0-9]{4}$', re.ASCII)
DATE = re.compile(r'^[0-9]{4}(?:0[1-9]|1[0-2])$', re.ASCII)

def check_layout(r: Result) -> None:
    if r.bom:
        r.add(1, 'layout', 'info', 'file starts with UTF-8 BOM')
    r.add(1, 'layout', 'info', 'detected layout: ' + r.layout)
    a, b = len(r.rows[0]), len(r.rows[1])
    if a != b:
        r.add(1, 'layout', 'warning', f'header line 1 has {a} fields but line 2 has {b} fields')
    elif b != 30:
        r.add(1, 'layout', 'warning', f'header lines have {b} fields (expected 30)')
    if r.layout == 'place-variant' and a == b == 30:
        r.add(1, 'layout', 'warning', '30/30 header has padded codes or non-30 data rows')
    if len(r.rows) < 3 or not (r.rows[2] in ([], [''], [' ']) or (len(r.rows[2]) >= 2 and all(c in ('', ' ') for c in r.rows[2]))):
        r.add(3, 'layout', 'warning', 'missing or invalid separator row')
    narrow = False
    seen = set()
    stem = os.path.splitext(os.path.basename(r.file))[0]
    for rownum, row in enumerate(r.rows[3:], 4):
        if r.layout == 'county' and len(row) != 30:
            r.add(rownum, 'layout', 'error', f'county data row has {len(row)} fields (expected 30)')
            continue
        if r.layout != 'county':
            if len(row) == 29 and not narrow:
                r.add(rownum, 'layout', 'warning', 'place data row has 29 fields (expected 30; trailing text footnote column absent)')
                narrow = True
            elif len(row) not in (29, 30):
                r.add(rownum, 'layout', 'error', f'place data row has {len(row)} fields (expected 29 or 30)')
                continue
            if footnote(row):
                continue
        date = row[0].strip(' ')
        if date not in seen:
            seen.add(date)
            if not (YEAR.fullmatch(date) or DATE.fullmatch(date)):
                r.add(rownum, 'layout', 'warning', f'invalid survey date {date!r}')
            elif YEAR.fullmatch(date) and MONTH.search(stem):
                r.add(rownum, 'layout', 'warning', f'annual survey date {date!r} in monthly file')
            elif DATE.fullmatch(date) and ANNUAL.search(stem):
                r.add(rownum, 'layout', 'warning', f'monthly survey date {date!r} in annual file')
