#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The band a cell carries, from the spread between its two bracketing values.

On the 8,406 interior cells of the UN-Habitat basic-services panel (286 cities, 33 coverage
shares), the absolute error of the interpolated value rises monotonically with the spread
between the two documented values that bracket the hidden year. This script measures that
relation, states the band width that covers the truth at 80 and at 95 per cent within each
spread band, and checks those widths on cities the fit did not see.

  python3 analysis/spread_band.py            (run from the package root)

Reads only data/recovery_test_real_data.xlsx through analysis/recovery_methods.py.
Exits non-zero if the held-out coverage falls outside 2.5 points of its nominal level.
"""
import random
import statistics as st
import sys

import recovery_methods as R

BANDS = [(0, 1), (1, 2), (2, 5), (5, 10), (10, 20), (20, 40), (40, float('inf'))]
LABEL = ['0 to 1', '1 to 2', '2 to 5', '5 to 10', '10 to 20', '20 to 40', '40 and above']
NOMINAL = (0.80, 0.95)


def quantile(v, p):
    v = sorted(v)
    k = (len(v) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def band_of(spread):
    for i, (a, b) in enumerate(BANDS):
        if a <= spread < b:
            return i
    return len(BANDS) - 1


def cells():
    rows, panel = R.load_panel()
    cs = R.cells_of(rows, panel)
    for c in cs:
        c['est'] = R.m_interp(c)
        c['ae'] = abs(c['est'] - c['vt'])
        c['spread'] = abs(c['vn'] - c['vp'])
        c['city'] = (c['country'], c['city'])
    return cs


def main():
    cs = cells()
    print('Spread between the two bracketing values against the error of the interpolated value')
    print('%d interior cells, 286 cities, 33 coverage shares' % len(cs))
    print()
    print('%-14s %7s %9s %9s %9s' % ('spread', 'cells', 'median', 'band 80', 'band 95'))
    widths = {}
    for i in range(len(BANDS)):
        v = [c['ae'] for c in cs if band_of(c['spread']) == i]
        if not v:
            continue
        widths[i] = {p: quantile(v, p) for p in NOMINAL}
        print('%-14s %7d %9.2f %9.2f %9.2f'
              % (LABEL[i], len(v), st.median(v), widths[i][0.80], widths[i][0.95]))
    print()

    cities = sorted({c['city'] for c in cs})
    random.Random(7).shuffle(cities)
    fold = {ci: i % 5 for i, ci in enumerate(cities)}
    ok = True
    for p in NOMINAL:
        cov = []
        for f in range(5):
            train = [c for c in cs if fold[c['city']] != f]
            test = [c for c in cs if fold[c['city']] == f]
            band = {}
            for i in range(len(BANDS)):
                v = [c['ae'] for c in train if band_of(c['spread']) == i]
                band[i] = quantile(v, p) if len(v) >= 20 else quantile([c['ae'] for c in train], p)
            hit = sum(1 for c in test if c['ae'] <= band[band_of(c['spread'])])
            cov.append(hit / len(test))
        got = 100 * st.mean(cov)
        same = abs(got - 100 * p) <= 2.5
        ok = ok and same
        print('band at %d per cent: held-out coverage %.1f per cent  %s'
              % (p * 100, got, 'MATCH' if same else 'DIFF'))
    print()
    print('SPREAD BAND REPRODUCED' if ok else 'held-out coverage outside its nominal level')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
