from __future__ import annotations
from .models import Result
from .reader import number

GROUPS = ['1-unit', '2-units', '3-4 units', '5+ units']

def check_groups(r: Result) -> None:
    for n, row in enumerate(r.rows[r.data_start:], r.data_start + 1):
        if len(row) != 30:
            continue
        label = row[1].strip(' ') + '-' + row[2].strip(' ')
        values = []
        for i in range(6, 30):
            value = number(row[i])
            values.append(value)
            if value is None:
                r.add(n, 'groups', 'error', f'county {label} column {i} has invalid value {row[i]!r}')
        state, county = number(row[1]), number(row[2])
        if state is not None and county is not None:
            r.metrics.setdefault((str(state), str(county)), (n, label, values))
        for group, name in enumerate(GROUPS):
            for offset, kind in ((0, 'est'), (12, 'rep')):
                b, u, v = values[offset + group * 3:offset + group * 3 + 3]
                if b is None or u is None or v is None:
                    continue
                msg = None
                if b == 0 and (u != 0 or v != 0):
                    msg = f'buildings is 0 while units={u} value={v}'
                elif b and u < b:
                    msg = f'units ({u}) < buildings ({b})'
                elif b and group == 0 and u != b:
                    msg = f'units ({u}) != buildings ({b})'
                elif b and group == 1 and u != 2 * b:
                    msg = f'units ({u}) != 2 * buildings ({2*b}, buildings={b})'
                elif b and group == 2 and not 3*b <= u <= 4*b:
                    msg = f'units ({u}) outside 3-4 * buildings ({b})'
                elif b and group == 3 and u < 5*b:
                    msg = f'units ({u}) < 5 * buildings ({5*b}, buildings={b})'
                if msg:
                    r.add(n, 'groups', 'error', f'county {label} {kind} {name}: {msg}')
            for j, field in enumerate(('buildings', 'units', 'value')):
                est, rep = values[group*3+j], values[12+group*3+j]
                if est is not None and rep is not None and rep > est:
                    r.add(n, 'groups', 'error', f'county {label} {name}: rep {field} ({rep}) > est {field} ({est})')
