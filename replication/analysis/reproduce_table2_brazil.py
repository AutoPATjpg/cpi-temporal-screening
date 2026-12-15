#!/usr/bin/env python3
"""Reproduce every Brazil figure printed in Table 2 of the CPI paper from the panel.

Usage:  python3 reproduce_table2_brazil.py [panel.xlsx]

Specification (the one used when the column was first computed):
  * eight indicators as they sit in the 'panel' sheet, no transformation;
  * composite = mean of the eight indicators standardised by their population
    standard deviation (ddof=0), equal weights;
  * Cronbach alpha = standardised alpha, k*rbar/(1+(k-1)*rbar), rbar = mean
    off-diagonal correlation;
  * first principal component = largest eigenvalue of the correlation matrix
    divided by the number of items;
  * alpha and PCA are computed per year on that year's complete cases
    (5,560 municipalities in 2010, 5,562 in 2022), because water is missing for a
    handful of municipalities;
  * drop-one = recompute the composite without one indicator, Spearman against
    the full composite, report the lowest over both years;
  * cross-year correlation = Spearman between the two composites on the
    municipalities complete in both years (5,555); median rank movement is the
    median of |rank 2010 - rank 2022| on that same set.

Exits non-zero if any printed value is not reproduced at its printed precision.
"""
import sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

XLSX = sys.argv[1] if len(sys.argv) > 1 else 'data/brazil_municipal_panel_2010_2022.xlsx'
IND = ['pop', 'dens', 'lit', 'water', 'sewer', 'bath', 'lfp', 'inc']
SIZE = ['pop', 'dens']


def load():
    panel = pd.read_excel(XLSX, sheet_name='panel', dtype={'code': str})
    printed = pd.read_excel(XLSX, sheet_name='printed_values')
    return panel, printed


def year_frame(panel, year, cols):
    d = panel[['code'] + [f'{c}_{year}' for c in cols]].copy()
    d.columns = ['code'] + cols
    return d.dropna()


def z(d, cols):
    X = d[cols]
    return (X - X.mean()) / X.std(ddof=0)


def alpha(Z):
    k = Z.shape[1]
    R = np.corrcoef(Z.values.T)
    rbar = R[np.triu_indices(k, 1)].mean()
    return k * rbar / (1 + (k - 1) * rbar)


def pc1(Z):
    ev = np.linalg.eigvalsh(np.corrcoef(Z.values.T))[::-1]
    return ev[0] / ev.sum() * 100


def compute(panel):
    out = {}
    for y in (2010, 2022):
        d8 = year_frame(panel, y, IND)
        Z8 = z(d8, IND)
        out[f'alpha_{y}'] = alpha(Z8)
        out[f'pc1_{y}'] = pc1(Z8)
        Z6 = z(year_frame(panel, y, [c for c in IND if c not in SIZE]), [c for c in IND if c not in SIZE])
        out[f'alpha6_{y}'] = alpha(Z6)
        comp = Z8.mean(axis=1)
        out[f'dropone_{y}'] = [spearmanr(comp, Z8.drop(columns=[c]).mean(axis=1)).statistic for c in IND]
        out[f'n_{y}'] = len(d8)
    out['dropone_min'] = min(min(out['dropone_2010']), min(out['dropone_2022']))

    d10 = year_frame(panel, 2010, IND).set_index('code')
    d22 = year_frame(panel, 2022, IND).set_index('code')
    common = d10.index.intersection(d22.index)
    c10 = z(d10.loc[common], IND).mean(axis=1)
    c22 = z(d22.loc[common], IND).mean(axis=1)
    out['corr_years'] = spearmanr(c10, c22).statistic
    out['n_all8'] = len(common)
    rk10 = c10.rank(ascending=False).values
    rk22 = c22.rank(ascending=False).values
    out['median_rank_move'] = float(np.median(np.abs(rk10 - rk22)))

    both = sum(1 for _, r in panel.iterrows()
               if sum(1 for c in IND if pd.notna(r[f'{c}_2010']) and pd.notna(r[f'{c}_2022'])) >= 2)
    out['n_both_2plus'] = both
    out['n_total'] = len(panel)
    return out


def main():
    panel, printed = load()
    r = compute(panel)
    print('Brazil column, Table 2 of the CPI paper: reproduction from the municipal panel')
    print(f'panel file: {XLSX}')
    print(f'municipalities in the panel: {r["n_total"]}')
    print(f'complete cases used: {r["n_2010"]} in 2010, {r["n_2022"]} in 2022, '
          f'{r["n_all8"]} complete in both years')
    print()
    rows, bad = [], 0
    for _, p in printed.iterrows():
        dec = int(p['decimals'])
        val = round(float(r[p['key']]), dec)
        tgt = float(p['printed'])
        ok = abs(val - tgt) < 10 ** (-dec) / 2 + 1e-12
        bad += 0 if ok else 1
        rows.append((p['statistic'], tgt, val, dec, 'MATCH' if ok else 'NOT MATCHED'))
    w = max(len(x[0]) for x in rows) + 2
    print(f'{"statistic":<{w}}{"printed":>12}{"computed":>12}{"difference":>12}   status')
    print('-' * (w + 50))
    for name, tgt, val, dec, st in rows:
        f = f'{{:,.{dec}f}}'
        print(f'{name:<{w}}{f.format(tgt):>12}{f.format(val):>12}{f.format(val - tgt):>12}   {st}')
    print()
    print(f'{len(rows) - bad} of {len(rows)} printed values reproduced at their printed precision; {bad} not reproduced.')
    print()
    print('Drop-one rank correlations with the full composite (Spearman)')
    print(f'{"indicator":<12}{"2010":>9}{"2022":>9}')
    for i, c in enumerate(IND):
        print(f'{c:<12}{r["dropone_2010"][i]:>9.4f}{r["dropone_2022"][i]:>9.4f}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
