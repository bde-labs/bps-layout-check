from __future__ import annotations
import csv
import io
import re
from typing import List, Optional
from .models import Result

DIGITS = re.compile(r'^[0-9]+$', re.ASCII)

def number(value: str) -> Optional[int]:
    value = value.strip(' ')
    if not DIGITS.fullmatch(value):
        return None
    result = 0
    for start in range(0, len(value), 9):
        chunk = value[start:start + 9]
        result = result * (10 ** len(chunk)) + int(chunk)
    return result

def footnote(row: List[str]) -> bool:
    return len(row) >= 5 and all(not row[i].strip(' ') for i in range(1, 5))

def is_separator(row: List[str]) -> bool:
    return row in ([], [''], [' ']) or (len(row) >= 2 and all(c in ('', ' ') for c in row))

def read_bytes(name: str, data: bytes) -> Result:
    result = Result(name)
    try:
        if b'\x00' in data:
            raise ValueError('file contains a NUL byte')
        result.bom = data.startswith(b'\xef\xbb\xbf')
        if result.bom:
            data = data[3:]
        text = data.decode('utf-8', errors='strict')
        result.rows = list(csv.reader(io.StringIO(text, newline=''), strict=True))
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        result.fatal = True
        result.add(0, 'layout', 'error', str(exc))
        return result
    rows = result.rows
    if len(rows) >= 2:
        result.data_start = 3 if (len(rows) >= 3 and is_separator(rows[2])) else 2
        data_rows = rows[result.data_start:]
        prefix = [v.strip(' ') for v in rows[0]]
        if prefix[:6] == ['Survey', 'FIPS', 'FIPS', 'Region', 'Division', 'County']:
            result.layout = 'county'
        elif prefix[:5] == ['Survey', 'State', '6-Digit', 'County', 'Census Place']:
            widths30 = all(len(row) == 30 for row in data_rows)
            padded = any(not footnote(row) and len(row) >= 7 and (
                any(row[i].strip(' ') and row[i].endswith(' ') for i in (5, 6)) or
                any(len(row[i].strip(' ')) == width and row[i].strip(' ').startswith('0') for i, width in ((1, 2), (2, 6), (3, 3)))) for row in data_rows)
            if (len(rows[0]), len(rows[1])) == (30, 30) and widths30 and not padded:
                result.layout = 'place-A'
            elif (len(rows[0]), len(rows[1])) == (30, 29) and widths30:
                result.layout = 'place-B'
            else:
                result.layout = 'place-variant'
    if result.layout == 'unknown':
        result.fatal = True
        result.add(1, 'layout', 'error', 'unrecognized layout')
        return result
    from .rules_layout import check_layout
    from .rules_keys import check_keys
    from .rules_groups import check_groups
    from .rules_totals import check_totals
    check_layout(result)
    check_keys(result)
    if result.layout == 'county':
        check_groups(result)
    check_totals(result)
    return result

def read_file(name: str) -> Result:
    try:
        with open(name, 'rb') as f:
            return read_bytes(name, f.read())
    except OSError as exc:
        result = Result(name, fatal=True)
        result.add(0, 'layout', 'error', str(exc))
        return result
