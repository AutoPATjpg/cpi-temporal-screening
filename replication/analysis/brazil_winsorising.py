#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The winsorising figures of section 3: the standardised maximum and what clipping does.

The paper says that equal-weight aggregation lets a unit that tops several indicators
accumulate standard scores: in Brazil the maximum was 9.52 standard deviations and
clipping at the 1st and 99th percentiles brought it to 2.89 while leaving the ordering
unchanged at a rank correlation of 0.997. Those three figures are the 2022 panel; 2010 is
computed beside them and is higher on both counts.

  python3 analysis/brazil_winsorising.py [panel.xlsx]

Composite = mean of the eight indicators standardised by their population standard
deviation (ddof=0), equal weights, per year on that year's complete cases. Clipping is
applied to each indicator before standardising, as the paper describes.
Exits non-zero if any printed figure is not reproduced.
"""
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

XLSX = sys.argv[1] if len(sys.argv) > 1 else 'data/brazil_municipal_panel_2010_2022.xlsx'
IND = ['pop', 'dens', 'lit', 'water', 'sewer', 'bath', 'lfp', 'inc']
PRINTED = {'raw_max': (9.52, 2), 'clip_max': (2.89, 2), 'rho': (0.997, 3)}
# printed in the full paper's section 6.5.3, beside the same three figures
DISPERSION = {2010: {'sd': (0.656, 3), 'iqr': (0.94, 2), 'skew': (1.11, 2)},
              2022: {'sd': (0.647, 3), 'iqr': (0.89, 2), 'skew': (0.83, 2), 'top2': (5.73, 2),
                     'top3': (3.90, 2), 'above3': (11, 0)}}


def year_frame(panel, year):
    d = panel[['code'] + [f'{c}_{year}' for c in IND]].copy()
    d.columns = ['code'] + IND
    return d.dropna()


def z(X):
    return (X - X.mean()) / X.std(ddof=0)


def main():
    panel = pd.read_excel(XLSX, sheet_name='panel', dtype={'code': str})
    print('Winsorising, section 3 of the paper: the Brazilian composite')
    print(f'panel file: {XLSX}')
    print()
    got = {}
    for y in (2010, 2022):
        d = year_frame(panel, y)
        X = d[IND]
        comp = z(X).mean(axis=1)
        W = X.clip(lower=X.quantile(0.01), upper=X.quantile(0.99), axis=1)
        compw = z(W).mean(axis=1)
        rho = spearmanr(comp, compw).statistic
        top = d.loc[comp.idxmax(), 'code']
        ordered = comp.sort_values(ascending=False).values
        got[y] = dict(raw_max=comp.max(), raw_min=comp.min(), clip_max=compw.max(),
                      clip_min=compw.min(), rho=rho, top=top, n=len(d),
                      sd=comp.std(ddof=0), iqr=comp.quantile(0.75) - comp.quantile(0.25),
                      skew=float(pd.Series(comp).skew()), top2=ordered[1], top3=ordered[2],
                      above3=int((comp > 3).sum()))
        print(f'{y}: n = {len(d)}, largest municipality by composite {top}')
        print(f'  standardised composite      {comp.min():+.2f} to {comp.max():+.2f}')
        print(f'  winsorised then standardised {compw.min():+.2f} to {compw.max():+.2f}')
        print(f'  rank correlation of the two composites {rho:.3f}')
        print()
    r = got[2022]
    bad = 0
    for key, (want, dec) in PRINTED.items():
        v = r[key]
        ok = abs(round(v, dec) - want) < 10 ** (-dec) / 2 + 1e-12
        bad += 0 if ok else 1
        print(f'  {key:<10} recomputed {v:8.3f}   printed {want:8.3f}   {"MATCH" if ok else "DIFF"}')
    print()
    for y in (2010, 2022):
        for key, (want, dec) in DISPERSION[y].items():
            v = got[y][key]
            ok = abs(round(v, dec) - want) < 10 ** (-dec) / 2 + 1e-12
            bad += 0 if ok else 1
            print(f'  {y} {key:<8} recomputed {v:8.3f}   printed {want:8.3f}   {"MATCH" if ok else "DIFF"}')
    print()
    print('The printed figures are the 2022 panel; 2010 gives %.2f and %.2f.'
          % (got[2010]['raw_max'], got[2010]['clip_max']))
    print('WINSORISING REPRODUCED' if bad == 0 else '%d figures differ from the printed ones' % bad)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
