from __future__ import annotations
import contextlib
import csv
import io
import json
import sys
import unittest
from unittest.mock import patch
from bps_layout_check.cli import main
from bps_layout_check.reader import number, read_bytes, read_file
from bps_layout_check.rules_totals import compare


def sample(name):
    return read_file('samples/' + name + '.txt')

def data(rows):
    out = io.StringIO(newline='')
    csv.writer(out, lineterminator='\n').writerows(rows)
    return out.getvalue().encode()

def changed(base, rows=None, name='test.txt'):
    return read_bytes(name, data(rows if rows is not None else base.rows))

def messages(r, check=None):
    return [f.message for f in r.findings if check is None or f.check_id == check]

def cli_result(result, args=None):
    with patch('bps_layout_check.cli.read_file', return_value=result):
        return cli(args or [result.file])

def cli(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = main(args)
        except SystemExit as e:
            status = e.code
    return status, out.getvalue(), err.getvalue()

class Checks(unittest.TestCase):
    def test_county_clean_totals_and_exit_0(self):
        r = sample('county_clean'); self.assertEqual(r.layout, 'county'); self.assertEqual(r.totals, {'estimated_units':29,'reported_units':20,'imputed_share_pct':31.0}); self.assertEqual(cli(['samples/county_clean.txt'])[0],0)
        row = r.rows[3]; row[6:9] = ['80', '80', '1']; row[18:21] = ['29', '29', '1']
        row[9:18] = ['0'] * 9; row[21:30] = ['0'] * 9
        c = changed(r, r.rows[:4]); self.assertEqual(c.totals['imputed_share_pct'], 63.7); self.assertIn('imputed_share=63.7%', ' '.join(messages(c)))
        row[7] = '22'; row[19] = '1' + '0' * 310
        c = changed(r, r.rows[:4])
        status, output, _ = cli_result(c, ['--json', c.file])
        self.assertEqual(status, 1)
        obj = json.loads(output, parse_float=str)
        share = next(f['message'].split('imputed_share=')[1][:-1] for f in obj['findings'] if f['check_id'] == 'totals')
        self.assertEqual(obj['files'][0]['totals']['imputed_share_pct'], share)
        self.assertNotEqual(share[-1], '0')
        row[1] = '0' * 4301 + '99'; row[7] = '0' * 4301
        c = changed(r, r.rows[:4]); self.assertNotIn('invalid', ' '.join(messages(c)))
        self.assertEqual(c.totals['estimated_units'], 0)
        self.assertEqual(cli_result(c)[0], 1)  # The reported units exceed the estimate.
        if hasattr(sys, 'set_int_max_str_digits'):
            sys.set_int_max_str_digits(4300)
            try:
                self.assertEqual(number('0' * 4301), 0)
                self.assertEqual(number('0' * 4301 + '123'), 123)
                self.assertEqual(number('1' + '0' * 4300), 10 ** 4300)
            finally:
                sys.set_int_max_str_digits(0)

    def test_county_29_vs_30_header_warning_exit_0(self):
        r=sample('county_29_30'); self.assertIn('29 fields but line 2 has 30', ' '.join(messages(r))); self.assertEqual(cli([r.file])[0],0)
    def test_county_bad_groups_1unit_2unit_5plus_zero_and_rep(self):
        r=sample('county_bad_groups'); text=' '.join(messages(r,'groups'))
        for part in ('1-unit','2-units','5+ units','value=200000','rep buildings','rep value'): self.assertIn(part,text)
        self.assertEqual(cli([r.file])[0],1)
    def test_county_bad_groups_units_lt_bldgs_and_3_4_and_rep_units(self):
        r=sample('county_clean'); row=r.rows[3]; row[6:9]=['3','2','1']; row[12:15]=['2','5','1']; row[24:27]=['1','9','1']; row[9]='²'
        text=' '.join(messages(changed(r),'groups')); self.assertIn('< buildings',text); self.assertIn('outside 3-4',text); self.assertIn('rep units',text); self.assertIn('invalid value',text)
        self.assertEqual(cli_result(changed(r))[0], 1)
        row[12:15]=['2','9','1']; self.assertIn('outside 3-4',' '.join(messages(changed(r),'groups')))
    def test_county_name_width_dominant_and_tiebreak(self):
        r=sample('county_width_drift'); self.assertTrue(any(f.row == 6 and 'width 60 differs from dominant width 30' in f.message for f in r.findings)); self.assertEqual(cli([r.file])[0], 0)
        for rows in (r.rows[:5], r.rows[:4]+[r.rows[5]]):
            c=changed(r,rows); self.assertEqual(sum('dominant width' in m for m in messages(c)), int(len(rows)==5 and len(rows[4][5])==60))
        rows = [row[:] for row in r.rows[:5]]
        for row in rows[3:]: row[5] = row[5].strip().ljust(60)
        self.assertNotIn('dominant width', ' '.join(messages(changed(r, rows))))
    def test_county_duplicate_key_and_normalized_duplicate(self):
        r=sample('county_dup_key'); self.assertTrue(r.duplicate_keys); self.assertEqual(cli([r.file])[0], 1); r.rows[4][2]='1'; c=changed(r); self.assertTrue(c.duplicate_keys); self.assertEqual(cli_result(c)[0], 1)
    def test_county_mixed_code_width_and_trailing_space(self):
        r=sample('county_clean'); r.rows[4][2]='3 '; t=' '.join(messages(changed(r))); self.assertIn('mixed code widths',t); self.assertIn('trailing space',t); self.assertEqual(cli_result(changed(r))[0], 0)
    def test_county_zero_estimated_imputed_share_na(self):
        r=sample('county_clean'); r.rows=r.rows[:3]+[r.rows[4]]; c=changed(r); self.assertIsNone(c.totals['imputed_share_pct']); self.assertIn('imputed_share=n/a',' '.join(messages(c))); status, out, _ = cli_result(c, ['--json', c.file]); self.assertEqual(status, 0); self.assertIsNone(json.loads(out)['files'][0]['totals']['imputed_share_pct'])
    def test_county_header_equal_non30_and_bad_data_row_width(self):
        r=sample('county_clean'); r.rows[0]=r.rows[0][:28]; r.rows[1]=r.rows[1][:28]; r.rows[3].pop(); c=changed(r); self.assertIn('28 fields',' '.join(messages(c))); self.assertTrue(any(f.severity=='error' for f in c.findings)); self.assertEqual(cli_result(c)[0], 1)
    def test_survey_date_vs_filename_cadence(self):
        r=sample('county_clean'); r.rows[3][0]='2026'
        for name in ('co2610c.txt','co2610y.txt'): self.assertIn('annual survey date',' '.join(messages(changed(r,name=name))))
        r.rows[3][0]='202601'; self.assertIn('monthly survey date',' '.join(messages(changed(r,name='co2025a.txt')))); self.assertNotIn('monthly survey date',' '.join(messages(changed(r,name='place_a.txt')))); r.rows[3][0]='202613'; self.assertIn('invalid survey date',' '.join(messages(changed(r))))
    def test_row3_separator_allowlist(self):
        r=sample('county_clean')
        for row in ([],[''],[' '],[' ']*30):
            r.rows[2]=row; self.assertNotIn('separator',' '.join(messages(changed(r))))
        r.rows[2]=['bad']; self.assertIn('separator',' '.join(messages(changed(r)))); self.assertIn('separator',' '.join(messages(changed(r,r.rows[:2]))))
        bad_sep = changed(r)
        self.assertEqual(cli_result(bad_sep)[0], 1)
        bad_groups = sample('county_bad_groups')
        no_sep = changed(bad_groups, bad_groups.rows[:2] + bad_groups.rows[3:])
        self.assertIn('separator', ' '.join(messages(no_sep, 'layout')))
        self.assertEqual(no_sep.totals['estimated_units'], bad_groups.totals['estimated_units'])
        self.assertTrue(any(f.row == 3 and f.check_id == 'groups' and f.severity == 'error' for f in no_sep.findings))
        status, out, _ = cli_result(no_sep, ['--json', no_sep.file])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(out)['files'][0]['data_rows'], 1)
        place = sample('place_a_bom')
        place_no_sep = changed(place, place.rows[:2] + place.rows[3:])
        self.assertEqual(place_no_sep.layout, 'place-A')
        self.assertEqual(place_no_sep.totals['place_units'], 108)
        self.assertIn('separator', ' '.join(messages(place_no_sep, 'layout')))
    def test_place_a_bom_multiline_footnote_and_empty_key_row(self):
        r=sample('place_a_bom'); self.assertTrue(r.bom); self.assertEqual(r.layout,'place-A'); self.assertEqual(len(r.rows)-3,3); self.assertEqual(r.totals['place_units'],108); self.assertIn('embedded line break',' '.join(messages(r))); self.assertIn('footnote-only',' '.join(messages(r))); self.assertEqual(r.rows[0][0], 'Survey'); self.assertTrue(any(f.check_id == 'layout' and f.severity == 'info' and 'BOM' in f.message for f in r.findings)); self.assertEqual(cli([r.file])[0], 0)
    def test_place_a_without_bom_and_mixed_width_warning(self):
        r=sample('place_a_bom'); r.rows[4][1]='12'; c=changed(r); self.assertFalse(c.bom); self.assertEqual(c.layout,'place-A'); self.assertIn('mixed code widths',' '.join(messages(c))); self.assertFalse(any('BOM' in m for m in messages(c))); self.assertEqual(cli_result(c)[0], 0)
    def test_place_b_padded_trailing_space_and_30_29_header(self):
        r=sample('place_b_padded'); self.assertEqual(r.layout,'place-B'); self.assertEqual(sum('trailing space' in x for x in messages(r)),2); self.assertIn('30 fields but line 2 has 29',' '.join(messages(r))); self.assertFalse(r.bom); self.assertTrue(all('string join on raw codes will fail' in m for m in messages(r) if 'trailing space' in m)); self.assertEqual(cli([r.file])[0], 0)
    def test_place_narrow_header_28_29_variant(self):
        r=sample('place_narrow_header'); self.assertEqual(r.layout,'place-variant'); self.assertIn('28 fields but line 2 has 29', ' '.join(messages(r))); self.assertEqual(sum('29 fields (expected 30' in x for x in messages(r)),1); self.assertEqual(cli([r.file])[0],0)
    def test_place_duplicate_key_and_invalid_numeric_cell(self):
        r=sample('place_a_bom'); r.rows[4][2]=r.rows[3][2]; r.rows[3][17]='bad'; c=changed(r); self.assertTrue(c.duplicate_keys); self.assertIn('invalid value',' '.join(messages(c))); self.assertTrue(any(f.check_id == 'keys' and f.severity == 'error' for f in c.findings)); self.assertTrue(any(f.check_id == 'totals' and f.severity == 'error' for f in c.findings)); self.assertEqual(cli_result(c)[0], 1)
    def test_zero_data_rows_clean(self):
        for name in ('county_clean','place_a_bom'):
            r=sample(name); c=changed(r,r.rows[:3]); self.assertFalse(any(f.severity=='error' for f in c.findings)); self.assertEqual(len(c.rows),3); self.assertEqual(cli_result(c)[0], 0); self.assertEqual(c.totals['estimated_units'] if c.layout == 'county' else c.totals['place_units'], 0); self.assertTrue(c.layout != 'county' or c.totals['imputed_share_pct'] is None)
    def test_ytd_below_month_and_ytd_only_warning(self):
        a,b=sample('county_month'),sample('county_ytd_bad'); _,fs=compare('month-vs-ytd',a,b); self.assertEqual(sum(f.severity=='error' for f in fs),3); self.assertEqual(sum(f.severity=='warning' for f in fs),1); self.assertTrue(any('99-001' in f.message and 'YTD' in f.message for f in fs)); self.assertTrue(any('99-005' in f.message for f in fs)); self.assertEqual(cli(['--month', a.file, '--ytd', b.file])[0], 1)
    def test_ytd_missing_positive_month_county_and_dup_exclusion(self):
        a,b=sample('county_month'),sample('county_ytd_bad'); b=changed(b,b.rows[:3]+[b.rows[3]])
        _,fs=compare('month-vs-ytd',a,b); self.assertTrue(any('99-003' in f.message and 'missing from YTD' in f.message for f in fs)); self.assertTrue(any(f.severity == 'error' for f in fs))
        with patch('bps_layout_check.cli.read_file', side_effect=[a, b]):
            self.assertEqual(cli(['--month', 'month', '--ytd', 'ytd'])[0], 1)
        duplicated_month = changed(a, a.rows + [a.rows[4][:]])
        self.assertTrue(duplicated_month.duplicate_keys)
        self.assertFalse(any('99-003' in f.message for f in compare('month-vs-ytd', duplicated_month, b)[1]))
        duplicated_ytd = changed(a, a.rows[:3] + [a.rows[4][:], a.rows[4][:]])
        self.assertTrue(duplicated_ytd.duplicate_keys)
        self.assertFalse(any('99-003' in f.message for f in compare('month-vs-ytd', b, duplicated_ytd)[1]))
    def test_place_vs_county_match_and_over_0_1_pct_warning(self):
        a,b=sample('place_a_bom'),sample('county_108'); _,fs=compare('place-vs-county',a,b); self.assertEqual(len(fs),1); self.assertIn('diff=0', fs[0].message); a=sample('place_b_padded'); self.assertEqual(len(compare('place-vs-county',a,b)[1]),2); self.assertTrue(any(f.severity == 'warning' and 'exceeds 0.1%' in f.message for f in compare('place-vs-county',a,b)[1]))
        b.totals['estimated_units']=1000
        for n,expected in ((1001,1),(1002,2)):
            a.totals['place_units']=n; self.assertEqual(len(compare('place-vs-county',a,b)[1]),expected)

    def test_place_vs_county_excludes_duplicated_county_keys(self):
        place = sample('place_a_bom')
        county = sample('county_108')
        # Match county keys (1-67 duplicated, 1-69 unique) on both sides.
        p1 = place.rows[3][:]
        p2 = place.rows[4][:]
        p3 = place.rows[3][:]
        p3[2] = '1004'; p3[3] = '69'; p3[18] = '25'
        p_res = changed(place, place.rows[:3] + [p1, p2, p3])
        c1 = county.rows[3][:]
        c1[1] = '01'; c1[2] = '067'
        c2 = c1[:]
        c3 = county.rows[3][:]
        c3[1] = '01'; c3[2] = '069'; c3[6] = '25'; c3[7] = '25'; c3[18] = '25'; c3[19] = '25'
        c_res = changed(county, county.rows[:3] + [c1, c2, c3])
        self.assertEqual(c_res.duplicate_keys, {('1', '67')})
        comp, fs = compare('place-vs-county', p_res, c_res)
        self.assertEqual(comp['details'], {'place_units': 25, 'county_estimated_units': 25, 'diff': 0})
        self.assertEqual(len(fs), 1)
        # Duplicating the only row in county_108 excludes 99-001 from county total (0, not 216).
        c_dup_only = changed(county, county.rows + [county.rows[3][:]])
        p_matching = changed(place, place.rows[:3] + [
            [row[0], '99', row[2], '001', *row[4:]] for row in place.rows[3:5]
        ])
        comp2, fs2 = compare('place-vs-county', p_matching, c_dup_only)
        self.assertEqual(comp2['details'], {'place_units': 0, 'county_estimated_units': 0, 'diff': 0})
        self.assertEqual(len(fs2), 1)
    def test_unknown_header_unreadable_nul_and_invalid_utf8_exit_2(self):
        for r in (sample('unknown_header'),read_file('samples/missing.txt'),read_bytes('x',b'\x00'),read_bytes('x',b'\xff')):
            self.assertTrue(r.fatal); self.assertEqual(r.findings[0].check_id,'layout'); self.assertEqual(r.findings[0].severity, 'error'); self.assertEqual(cli_result(r)[0], 2)
    def test_cli_missing_required_options_and_unknown_flag_exit_2(self):
        for args in ([],['--month','x'],['--ytd','x'],['--place','x'],['--county','x'],['--bogus'],['--j','samples/county_clean.txt'],['--mon','x','--ytd','x']):
            status,_,err=cli(args); self.assertEqual(status,2); self.assertTrue(err)
    def test_cli_wrong_paired_layout_exit_2(self):
        status,out,_=cli(['--month','samples/place_a_bom.txt','--ytd','samples/county_clean.txt']); self.assertEqual(status,2); self.assertIn('totals error',out)
        status, out, _ = cli(['--place','samples/county_clean.txt','--county','samples/place_a_bom.txt']); self.assertEqual(status,2); self.assertIn('totals error', out)
    def test_cli_json_output_clean_and_fatal_exit_2(self):
        for name,code in (('county_clean',0),('unknown_header',2)):
            status,out,_=cli(['--json','samples/'+name+'.txt']); obj=json.loads(out); self.assertEqual(status,code); self.assertEqual(obj['summary']['exit_code'],code); self.assertTrue(all(k in obj for k in ('files','comparisons','findings')))
    def test_cli_exit_code_precedence_2_over_1(self):
        self.assertEqual(cli(['samples/county_bad_groups.txt','samples/unknown_header.txt'])[0],2)
    def test_crlf_line_endings_and_quoted_cr_preserved(self):
        for name in ('county_clean','place_a_bom'):
            r=sample(name)
            out=io.StringIO(newline=''); csv.writer(out, lineterminator='\r\n').writerows(r.rows)
            c=read_bytes('test.txt',out.getvalue().encode()); self.assertEqual(c.rows,r.rows); self.assertEqual(c.totals,r.totals)
        r=sample('place_a_bom'); r.rows[3][29]='First line\rSecond line'
        out=io.StringIO(newline=''); csv.writer(out, lineterminator='\r\n').writerows(r.rows)
        c=read_bytes('test.txt',out.getvalue().encode()); self.assertEqual(c.rows,r.rows)
        self.assertEqual(c.rows[3][29], 'First line\rSecond line'); self.assertIn('embedded line break',' '.join(messages(c,'keys')))
