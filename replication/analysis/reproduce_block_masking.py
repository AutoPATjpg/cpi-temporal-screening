#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reproduce Table 10 of the CPI paper: block masking at a three- and five-year gap.

PROVENANCE
This is the design and the code of the run of 13 December 2026 that produced Table 10,
recovered from that run's own record. Input: the Alexandria indicator database, sheet
'Master', 149,137 rows. Nothing in the design has been changed; the printed values are
hard-coded only so the recomputation can be read beside them. The workbook is not shipped; data/alexandria_block_masking_series.csv holds the nine
series as the run read them, --dump-series writes that file from the workbook, and
--master takes the workbook itself.

THE DESIGN (as run)
  SPEC maps nine Alexandria series to a computation family. A series is the set of
  documented years with a value, duplicates collapsed by median, units scaled only for
  counts of persons ("million"/"thousand" in a unit that says "person").
  Block masking at gap g: for every documented year T of every series, take only the
  observations at or before T-g (the block of g years ending at T is hidden). Keep the
  point only if at least three such observations exist. Estimate T by carrying the
  nearest observation at or before T-g. The distance from T to that observation is the
  point's gap.
  General rule: accept every point (carry always gives a value) -> coverage 100%.
  Family rule: accept the point only if its gap is within the declared cap of its
  family (event rate 3 years, share of a whole 5, density 5, per-capita 5); otherwise
  refuse it and leave the cell empty.
  Error is the absolute relative error of the estimate against the hidden value, in
  per cent of that value. Coverage is the share of masked points the rule accepts.
  Every figure in Table 10 is a median of those errors.

USAGE
  python3 reproduce_block_masking.py --master /path/Master_sheet_v662h-9aa85ccd.xlsx
  python3 reproduce_block_masking.py --folds  /path/Masking_test_Alexandria_v2.xlsx
  python3 reproduce_block_masking.py
  python3 reproduce_block_masking.py --quiet

The --series CSV needs columns: indicator,family,year,value,source. The shipped file
marks every row 'workbook:Master'; a source of 'placeholder' marks a value that is not
the workbook's, and the script says which medians such values affect.
"""
import argparse
import collections
import csv
import os
import statistics as st
import sys

# ---------------------------------------------------------------- the nine series
# Code, acquisition layer and computation family exactly as in mask_test2.py.
SPEC = {
    'Under-five mortality rate': ('QOL1.2', 'vital statistics', 'event rate'),
    'Infant mortality rate': ('QOL1.2b', 'vital statistics', 'event rate'),
    'Neonatal mortality rate': ('QOL1.2c', 'vital statistics', 'event rate'),
    'Traffic Fatalities': ('ID4.4', 'administrative records', 'event rate'),
    'Unemployment Rate': ('P3.1', 'household survey', 'share of a whole'),
    'Women in the Workforce': ('ESI3.3', 'household survey', 'share of a whole'),
    'Physicians Density': ('ID2.1', 'administrative records', 'density'),
    'P2.1 Economic Density (City Product / city area)': ('P2.1', 'national accounts', 'density'),
    'Gross governorate product per capita, current prices': ('P1.1', 'national accounts', 'per-capita'),
}

# Declared maximum lag, years, per computation family (the framework's own caps).
CAP = {'event rate': 3, 'share of a whole': 5, 'density': 5, 'per-capita': 5}
FAMILIES = ['event rate', 'share of a whole', 'density', 'per-capita']

# What the paper prints (Table 10, p. 14 of CPI_v10_full, 29 pages).
PRINTED = {
    3: dict(points=63, gen_cov=100.0, gen_err=14.2, fam_cov=95.2, fam_err=14.0,
            refused_n=3, refused_err=19.2),
    5: dict(points=48, gen_cov=100.0, gen_err=16.7, fam_cov=37.5, fam_err=27.0,
            refused_n=30, refused_err=12.8),
}


# ---------------------------------------------------------------- series loading
def parse_year(y):
    import re
    y = str(y).strip()
    m = re.match(r'^(\d{4})\s*/\s*(\d{2,4})$', y)
    if m:
        return int(m.group(2)) if len(m.group(2)) == 4 else 2000 + int(m.group(2))
    m = re.match(r'^(\d{4})', y)
    return int(m.group(1)) if m else None


def norm_unit(v, unit):
    """Scale only when the unit is a magnitude of a count of persons, never for rates.
    (This is the fixed version of 11:01:10; the earlier one scaled every 'thousand'.)"""
    u = str(unit or '').lower()
    if 'person' in u and 'million' in u:
        return v * 1e6
    if 'person' in u and 'thousand' in u:
        return v * 1e3
    return v


def load_master(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb['Master']
    series = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in ws.iter_rows(min_row=2, values_only=True):
        lvl, place, ind, yr, val, unit = r[0], r[1], r[3], r[4], r[5], r[6]
        if ind not in SPEC or not yr:
            continue
        if lvl not in ('city', 'governorate', 'modelled city'):
            continue
        p = str(place or '')
        if 'اسكندري' not in p and 'Alexandria' not in p:
            continue
        y = parse_year(yr)
        if y is None or not isinstance(val, (int, float)):
            continue
        series[ind][y].append(norm_unit(float(val), unit))
    out, conflicts = {}, {}
    for ind, d in series.items():
        s = {}
        conf = 0
        for y, vs in d.items():
            if len(set(round(v, 6) for v in vs)) > 1:
                conf += 1
            s[y] = st.median(vs)
        out[ind] = s
        conflicts[ind] = conf
    return out, conflicts, set()


def load_folds(path):
    """The 'folds' sheet of Masking_test_Alexandria_v2.xlsx: one row per single-year
    fold, carrying the hidden year and its true value. The series is the set of
    (year, true value) pairs, which is the same base the block design masks."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb['folds']
    it = ws.iter_rows(values_only=True)
    hdr = [str(h or '').strip().lower() for h in next(it)]
    i_ind = hdr.index('indicator')
    i_fam = hdr.index('family')
    i_year = hdr.index('year')
    i_true = hdr.index('true value') if 'true value' in hdr else hdr.index('true')
    series = collections.defaultdict(dict)
    fam = {}
    for r in it:
        ind, family, year, true = r[i_ind], r[i_fam], r[i_year], r[i_true]
        if ind is None or year is None or true is None:
            continue
        series[ind][int(float(year))] = float(true)
        fam[ind] = str(family).strip()
    return dict(series), fam, {}, set()


def load_csv(path):
    series = collections.defaultdict(dict)
    fam, placeholder = {}, set()
    with open(path, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            ind = r['indicator'].strip()
            series[ind][int(float(r['year']))] = float(r['value'])
            fam[ind] = r['family'].strip()
            if r.get('source', 'recovered').strip() == 'placeholder':
                placeholder.add(ind)
    return dict(series), fam, {}, placeholder


# ---------------------------------------------------------------- estimation
def fit(points, T, method):
    """mask_test2.fit, unchanged. points is a list of (year, value)."""
    pts = sorted(points)
    if not pts:
        return None
    left = [p for p in pts if p[0] < T]
    right = [p for p in pts if p[0] > T]
    near = min(pts, key=lambda p: (abs(p[0] - T), -p[0]))
    gap = abs(near[0] - T)
    if method == 'carry':
        return near[1], gap
    if method == 'interp':
        if left and right:
            (y0, v0), (y1, v1) = left[-1], right[0]
            return (v0 + (v1 - v0) * (T - y0) / (y1 - y0) if y1 != y0 else v0), gap
        side = left if left else right
        if len(side) >= 2:
            (y0, v0), (y1, v1) = ((side[-2], side[-1]) if left else (side[0], side[1]))
            if y1 != y0:
                slope = (v1 - v0) / (y1 - y0)
                est = (v1 + slope * (T - y1)) if left else (v0 + slope * (T - y0))
                if est > 0:
                    return est, gap
        return near[1], gap
    if method == 'growth':
        ys = sorted(p for p, v in pts if v > 0)
        if len(ys) >= 3:
            dd = dict(pts)
            v0, v1 = dd[ys[0]], dd[ys[-1]]
            n = ys[-1] - ys[0]
            if v0 > 0 and v1 > 0 and n > 0:
                g = (v1 / v0) ** (1.0 / n) - 1
                return near[1] * (1 + g) ** (T - near[0]), gap
        return near[1], gap
    raise ValueError(method)


def relerr(e, t):
    return abs(e - t) / abs(t) * 100 if t else None


def block_design(series, fam, g):
    """final_numbers.py, block section, unchanged."""
    pts = []
    for ind, s in series.items():
        comp = fam[ind]
        for T in sorted(s):
            before = [(y, v) for y, v in s.items() if y <= T - g]
            if len(before) < 3:
                continue
            e = fit(before, T, 'carry')
            if not e:
                continue
            est, gap = e
            pts.append(dict(ind=ind, comp=comp, T=T, true=s[T], G=est, gap=gap,
                            F=(est if gap <= CAP[comp] else None)))
    filled = [p for p in pts if p['F'] is not None]
    refused = [p for p in pts if p['F'] is None]
    out = dict(
        points=len(pts),
        gen_cov=100.0,
        gen_err=st.median([relerr(p['G'], p['true']) for p in pts]) if pts else None,
        fam_cov=100 * len(filled) / len(pts) if pts else None,
        fam_err=st.median([relerr(p['F'], p['true']) for p in filled]) if filled else None,
        refused_n=len(refused),
        refused_err=st.median([relerr(p['G'], p['true']) for p in refused]) if refused else None,
        filled=filled, refused=refused,
    )
    for comp in FAMILIES:
        v = [relerr(p['G'], p['true']) for p in pts if p['comp'] == comp]
        out.setdefault('by_family', {})[comp] = (st.median(v), len(v)) if v else None
    return out


# ---------------------------------------------------------------- report
def fmt(x, nd=1):
    return 'n/a' if x is None else ('%.*f' % (nd, x))


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group()
    src.add_argument('--master', help="Alexandria master workbook (sheet 'Master')")
    src.add_argument('--folds', help='Masking_test_Alexandria_v2.xlsx (sheet folds)')
    src.add_argument('--series', help='CSV: indicator,family,year,value,source '
                       '(default: data/alexandria_block_masking_series.csv)')
    ap.add_argument('--quiet', action='store_true', help='table only, no point lists')
    ap.add_argument('--dump-series', metavar='PATH',
                    help='write the nine series as they are read (indicator,family,year,value,source)')
    a = ap.parse_args()
    if not (a.master or a.folds or a.series):
        a.series = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                os.pardir, 'data', 'alexandria_block_masking_series.csv')

    if a.master:
        series, conflicts, placeholder = load_master(a.master)
        fam = {ind: SPEC[ind][2] for ind in series}
        base = a.master
    elif a.folds:
        series, fam, conflicts, placeholder = load_folds(a.folds)
        base = a.folds
    else:
        series, fam, conflicts, placeholder = load_csv(a.series)
        base = a.series

    if a.dump_series:
        with open(a.dump_series, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['indicator', 'family', 'year', 'value', 'source'])
            for ind in sorted(series):
                for y in sorted(series[ind]):
                    w.writerow([ind, fam.get(ind, ''), y, '%.10g' % series[ind][y],
                                'workbook:Master' if a.master else 'derived'])
        print('series written: %s' % a.dump_series)
        print()

    print('base: %s' % base)
    print('series in the design: %d' % len(series))
    for ind in sorted(series):
        s = series[ind]
        tag = '  [PLACEHOLDER VALUES]' if ind in placeholder else ''
        print('  %-52s %-18s n=%2d  %d..%d%s'
              % (ind[:52], fam.get(ind, '?'), len(s), min(s), max(s), tag))
    print()

    bad = 0
    for g in (3, 5):
        r = block_design(series, fam, g)
        p = PRINTED[g]
        print('Block masking, gap = %d years' % g)
        rows = [
            ('points masked', r['points'], p['points'], '%d'),
            ('general rule coverage (%)', r['gen_cov'], p['gen_cov'], '%.1f'),
            ('general rule median error (%)', r['gen_err'], p['gen_err'], '%.1f'),
            ('family rule coverage (%)', r['fam_cov'], p['fam_cov'], '%.1f'),
            ('family rule median error (%)', r['fam_err'], p['fam_err'], '%.1f'),
            ('points refused', r['refused_n'], p['refused_n'], '%d'),
            ('error on refused points (%)', r['refused_err'], p['refused_err'], '%.1f'),
        ]
        for label, got, want, f in rows:
            same = got is not None and abs(got - want) < 0.05
            bad += 0 if same else 1
            print('  %-32s recomputed %-8s printed %-8s %s'
                  % (label, fmt(got) if f != '%d' else ('n/a' if got is None else str(got)),
                     f % want, 'MATCH' if same else 'DIFF'))
        print('  by family, general rule (median error %, n):')
        for comp in FAMILIES:
            v = r['by_family'][comp]
            print('    %-18s %s' % (comp, 'n/a' if not v else '%.1f (n=%d)' % v))
        if not a.quiet:
            if r['refused']:
                print('  refused points (%d):' % len(r['refused']))
                for x in r['refused']:
                    print('    %-38s T=%d true=%.2f carry=%.2f err=%.1f%%'
                          % (x['ind'][:38], x['T'], x['true'], x['G'], relerr(x['G'], x['true'])))
            print('  accepted points (%d):' % len(r['filled']))
            for x in r['filled']:
                print('    %-38s T=%d gap=%d true=%.4f carry=%.4f err=%.1f%%'
                      % (x['ind'][:38], x['T'], x['gap'], x['true'], x['G'],
                         relerr(x['G'], x['true'])))
        print()

    if placeholder:
        print('NOTE: these series carry placeholder values here: %s.'
              % ', '.join(sorted(placeholder)))
        print('      Coverage, point counts, the refused set and the error on refused points')
        print('      do not depend on them. The medians that run over accepted points')
        print('      (family rule error, general rule error) do.')
    print('%s' % ('ALL SEVEN FIGURES OF BOTH ROWS MATCH' if bad == 0
                  else '%d figures differ from the printed table' % bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
