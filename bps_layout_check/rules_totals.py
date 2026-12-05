from __future__ import annotations
from typing import List, Set, Tuple
from .models import Finding, Result
from .reader import footnote, number
from .rules_groups import GROUPS

class LargePercentage:
    """A JSON number too large to represent as a float."""
    def __init__(self, tenths: int) -> None:
        sign = '-' if tenths < 0 else ''
        self.text = f'{sign}{abs(tenths) // 10}.{abs(tenths) % 10}'


def rounded_ratio(numerator: int, denominator: int) -> int:
    quotient, remainder = divmod(abs(numerator), denominator)
    if remainder * 2 > denominator or (remainder * 2 == denominator and quotient % 2):
        quotient += 1
    return -quotient if numerator < 0 else quotient

def _county_units_excluding(r: Result, excluded: Set[Tuple[str, str]]) -> int:
    total = 0
    for row in r.rows[r.data_start:]:
        if len(row) != 30:
            continue
        state, county = number(row[1]), number(row[2])
        if state is not None and county is not None and (str(state), str(county)) in excluded:
            continue
        total += sum(number(row[i]) or 0 for i in (7, 10, 13, 16))
    return total

def _place_units_excluding(r: Result, excluded: Set[Tuple[str, str]]) -> int:
    total = 0
    for row in r.rows[r.data_start:]:
        if len(row) not in (29, 30) or footnote(row):
            continue
        state, county = number(row[1]), number(row[3])
        if state is not None and county is not None and (str(state), str(county)) in excluded:
            continue
        total += sum(number(row[i]) or 0 for i in (18, 21, 24, 27))
    return total

def check_totals(r: Result) -> None:
    if r.layout == 'county':
        est = rep = 0
        for row in r.rows[r.data_start:]:
            if len(row) == 30:
                est += sum(number(row[i]) or 0 for i in (7, 10, 13, 16))
                rep += sum(number(row[i]) or 0 for i in (19, 22, 25, 28))
        try:
            pct = (1 - rep / est) * 100 if est else None
        except OverflowError:
            pct = float('-inf')
        if pct == float('-inf'):
            tenths = rounded_ratio((est - rep) * 1000, est)
            pct = LargePercentage(tenths)
            share = pct.text + '%'
        else:
            share = f'{pct:.1f}%' if pct is not None else 'n/a'
            pct = float(f'{pct:.1f}') if pct is not None else None
        r.totals = {'estimated_units': est, 'reported_units': rep, 'imputed_share_pct': pct}
        r.add(0, 'totals', 'info', f'estimated_units={est} reported_units={rep} imputed_share={share}')
    else:
        total = 0
        for n, row in enumerate(r.rows[r.data_start:], r.data_start + 1):
            if len(row) not in (29, 30) or footnote(row):
                continue
            for i in range(17, 29):
                value = number(row[i])
                if value is None:
                    r.add(n, 'totals', 'error', f'place column {i} has invalid value {row[i]!r}')
                elif i in (18, 21, 24, 27):
                    total += value
        r.totals = {'place_units': total}
        r.add(0, 'totals', 'info', f'place_units={total}')

def compare(kind: str, first: Result, second: Result) -> Tuple[dict, List[Finding]]:
    findings: List[Finding] = []
    def add(file: str, row: int, severity: str, msg: str) -> None:
        findings.append(Finding(file, row, 'totals', severity, msg))
    details = {}
    if kind == 'month-vs-ytd':
        excluded = first.duplicate_keys | second.duplicate_keys
        a, b = set(first.metrics) - excluded, set(second.metrics) - excluded
        for key in first.metrics:
            if key not in a:
                continue
            n, label, vals = first.metrics[key]
            if key not in b:
                if any(v is not None and v > 0 for v in vals):
                    add(first.file, n, 'error', f'county {label} present in month file but missing from YTD file')
                continue
            yn, ylabel, yvals = second.metrics[key]
            for i, (m, y) in enumerate(zip(vals, yvals)):
                if m is not None and y is not None and y < m:
                    metric = f'{"est" if i < 12 else "rep"} {GROUPS[(i % 12)//3]} {("Bldgs", "Units", "Value")[i % 3]}'
                    add(second.file, yn, 'error', f'county {ylabel} {metric}: YTD ({y}) < month ({m})')
        for key in second.metrics:
            if key in b - a:
                n, label, _ = second.metrics[key]
                add(second.file, n, 'warning', f'county {label} present in YTD file but missing from month file')
    else:
        if second.duplicate_keys:
            p = _place_units_excluding(first, second.duplicate_keys)
            c = _county_units_excluding(second, second.duplicate_keys)
        else:
            p = first.totals['place_units']
            c = second.totals['estimated_units']
        diff = p - c
        details = {'place_units': p, 'county_estimated_units': c, 'diff': diff}
        add(first.file, 0, 'info', f'place_units={p} county_estimated_units={c} diff={diff}')
        if (c > 0 and abs(diff) * 1000 > c) or (c == 0 and p != 0):
            hundredths = rounded_ratio(abs(diff) * 10000, c) if c else 0
            pct = f'{hundredths // 100}.{hundredths % 100:02d}%' if c else 'n/a'
            add(first.file, 0, 'warning', f'place units ({p}) differ from county estimated units ({c}) by {diff:+d} ({pct}, exceeds 0.1%)')
    return {'kind': kind, 'files': [first.file, second.file], 'details': details}, findings
