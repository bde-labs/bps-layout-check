from __future__ import annotations
import argparse
from dataclasses import asdict
import json
from typing import Any, Dict, List, Optional
from .models import Finding
from .reader import read_file
from .rules_totals import LargePercentage, compare

def counts(findings: List[Finding]) -> Dict[str, int]:
    return {name: sum(f.severity == name for f in findings) for name in ('error', 'warning', 'info')}

def json_encode(value: Any) -> str:
    if isinstance(value, LargePercentage):
        return value.text
    if isinstance(value, dict):
        return '{' + ', '.join(json.dumps(k) + ': ' + json_encode(v) for k, v in value.items()) + '}'
    if isinstance(value, list):
        return '[' + ', '.join(json_encode(v) for v in value) + ']'
    return json.dumps(value, allow_nan=False)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog='bps_layout_check', allow_abbrev=False)
    parser.add_argument('--json', action='store_true')
    for opt in ('month', 'ytd', 'place', 'county'):
        parser.add_argument('--' + opt)
    parser.add_argument('files', nargs='*')
    args = parser.parse_args(argv)
    if bool(args.month) != bool(args.ytd) or bool(args.place) != bool(args.county):
        parser.error('options --month/--ytd and --place/--county must be paired')
    if not args.files and not args.month and not args.place:
        parser.error('provide a file or paired options')
    files = [read_file(name) for name in args.files]
    comparisons = []
    comparison_findings = []
    for kind, names, layouts in (('month-vs-ytd', (args.month, args.ytd), ('county', 'county')), ('place-vs-county', (args.place, args.county), ('place', 'county'))):
        if names[0] is None:
            continue
        pair = [read_file(name) for name in names]
        files.extend(pair)
        for result, expected in zip(pair, layouts):
            if not result.fatal and not (result.layout == expected or (expected == 'place' and result.layout.startswith('place-'))):
                result.add(0, 'totals', 'error', f'{kind} requires {expected} layout')
                result.fatal = True
        if not any(r.fatal for r in pair):
            comp, findings = compare(kind, *pair)
            comparisons.append(comp)
            comparison_findings.append(findings)
    # Keep comparison findings after their associated files in evaluation order.
    findings = []
    index = len(args.files)
    for result in files[:index]:
        findings.extend(result.findings)
    ci = 0
    for names in ((args.month, args.ytd), (args.place, args.county)):
        if names[0] is not None:
            pair = files[index:index+2]
            index += 2
            for result in pair:
                findings.extend(result.findings)
            if not any(r.fatal for r in pair):
                findings.extend(comparison_findings[ci])
                ci += 1
    c = counts(findings)
    exit_code = 2 if any(r.fatal for r in files) else 1 if c['error'] else 0
    if args.json:
        print(json_encode({'files': [{'file': r.file, 'layout': r.layout, 'bom': r.bom, 'data_rows': max(0, len(r.rows)-r.data_start), 'totals': r.totals} for r in files], 'comparisons': comparisons, 'findings': [asdict(f) for f in findings], 'summary': {'errors': c['error'], 'warnings': c['warning'], 'infos': c['info'], 'exit_code': exit_code}}))
    else:
        for f in findings:
            print(f'{f.file}:{f.row} {f.check_id} {f.severity}: {f.message}')
        for r in files:
            c = counts(r.findings)
            print(f'summary: {r.file} layout={r.layout} errors={c["error"]} warnings={c["warning"]} infos={c["info"]}')
        for comp, fs in zip(comparisons, comparison_findings):
            c = counts(fs)
            print(f'summary: comparison {comp["kind"]} errors={c["error"]} warnings={c["warning"]} infos={c["info"]}')
    return exit_code
