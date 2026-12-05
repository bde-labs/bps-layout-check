from __future__ import annotations
from collections import Counter
from .models import Result
from .reader import footnote, number

COUNTY = ['Survey', 'State FIPS', 'County FIPS', 'Region Code', 'Division Code']
PLACE = ['Survey', 'State', '6-Digit ID', 'County', 'Census Place', 'FIPS Place', 'FIPS MCD']

def check_keys(r: Result) -> None:
    county = r.layout == 'county'
    names = COUNTY if county else PLACE
    widths = {i: set() for i in range(1, 3 if county else 7)}
    first_width_change = {}
    seen = {}
    name_widths = []
    for n, row in enumerate(r.rows[r.data_start:], r.data_start + 1):
        for col, cell in enumerate(row):
            if '\n' in cell or '\r' in cell:
                r.add(n, 'keys', 'info', f'row {n} column {col} contains an embedded line break inside a quoted field')
                break
        if (county and len(row) != 30) or (not county and len(row) not in (29, 30)):
            continue
        if not county and footnote(row):
            r.add(n, 'keys', 'warning', 'place row has empty key cells (footnote-only row)')
            continue
        if county:
            name_widths.append((n, len(row[5])))
        for i in range(1, len(names)):
            raw = row[i]
            if raw.strip(' ') and raw.endswith(' '):
                r.add(n, 'keys', 'warning', f'{names[i]} {raw!r} has a trailing space; a string join on raw codes will fail against the other layout')
            if i in widths and raw.strip(' '):
                lengths = widths[i]
                length = len(raw.strip(' '))
                if lengths and length not in lengths and i not in first_width_change:
                    first_width_change[i] = n
                lengths.add(length)
        values = [number(row[i]) for i in (1, 2)]
        if any(v is None for v in values):
            r.add(n, 'keys', 'error', f'invalid required key: {row[1]!r}, {row[2]!r}')
            continue
        key = tuple(str(v) for v in values)
        if key in seen:
            r.duplicate_keys.add(key)
            r.add(n, 'keys', 'error', f'duplicate {"state-county" if county else "state-id"} key {row[1].strip(" ")}-{row[2].strip(" ")} (first seen row {seen[key]})')
        else:
            seen[key] = n
    for i, n in first_width_change.items():
        r.add(n, 'keys', 'warning', f'{names[i]} has mixed code widths: {sorted(widths[i])}')
    if name_widths:
        counts = Counter(width for _, width in name_widths)
        dominant = max(counts, key=counts.get)
        for n, width in name_widths:
            if width != dominant:
                r.add(n, 'keys', 'warning', f'county name width {width} differs from dominant width {dominant}')
