# -*- coding: utf-8 -*-
"""Section 6.5.4: the Egyptian unemployment series (P3.1, 27 governorates, 2011-2023).

Recomputes the numbers printed in section 6.5.4 and Table 26 from
data/egypt_series_62.xlsx: the cross-governorate means, the rank correlations between
configurations, the Alexandria trajectory, and the row-level check that the printed
total lies between the male and the female rate.
"""
import json, os
import numpy as np, pandas as pd
from scipy.stats import spearmanr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data/egypt_series_62.xlsx')

def main():
    d = pd.read_excel(SRC, sheet_name='P3.1_unemployment')
    p = d.pivot_table(index='governorate', columns='year', values='total')
    bad = [(r.governorate, r.year) for r in d.itertuples()
           if not (min(r.female, r.male) <= r.total <= max(r.female, r.male))]
    means = {int(c): round(float(p[c].mean()), 1) for c in p.columns}
    rho = {}
    for a, b in ((2011, 2016), (2016, 2023), (2020, 2023), (2011, 2023)):
        sub = p[[a, b]].dropna()
        rho[f'{a}-{b}'] = dict(rho=round(float(spearmanr(sub[a], sub[b]).correlation), 3), n=int(len(sub)))
    alex = {int(c): float(p.loc['Alexandria', c]) for c in p.columns}
    out = dict(rows=int(len(d)), governorates=int(p.shape[0]), years=[int(c) for c in p.columns],
               qc_exceptions=len(bad), means=means, rank=rho,
               alexandria=alex, north_sinai_years=int(p.loc['North Sinai'].notna().sum()))
    print(f"rows {out['rows']} governorates {out['governorates']} years {out['years']}")
    print('  QC: total between male and female -> exceptions', out['qc_exceptions'])
    print('  means by year', means)
    for k, v in rho.items():
        print(f'  rank {k}: rho {v["rho"]:.3f} (n={v["n"]})')
    print('  Alexandria', alex)
    exp = {'rows': 266, 'qc': 0, '2011-2016': 0.524, '2020-2023': 0.603, '2011-2023': 0.459,
           'mean2011': 12.3, 'mean2016': 13.0, 'mean2023': 8.7, 'alex2011': 19.7, 'alex2023': 9.1}
    got = {'rows': out['rows'], 'qc': out['qc_exceptions'], '2011-2016': rho['2011-2016']['rho'],
           '2020-2023': rho['2020-2023']['rho'], '2011-2023': rho['2011-2023']['rho'],
           'mean2011': means[2011], 'mean2016': means[2016], 'mean2023': means[2023],
           'alex2011': alex[2011], 'alex2023': alex[2023]}
    bad2 = {k: (got[k], v) for k, v in exp.items() if abs(got[k] - v) > 0.011}
    print('MATCH' if not bad2 else f'MISMATCH {bad2}')
    json.dump(out, open(os.path.join(ROOT, 'data/egypt_unemployment.json'), 'w'), indent=1)
    print('written data/egypt_unemployment.json')

if __name__ == '__main__':
    main()
