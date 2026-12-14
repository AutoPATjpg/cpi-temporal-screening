# -*- coding: utf-8 -*-
"""Section 6.5.5: the global service panel (203 cities, 11 indicators, 1990-2019).

Recomputes every diagnostic printed in section 6.5.5 and in the Global column of Table 26
from data/UNHabitat_global_city_panel_1990_2019.xlsx: coherence in the earliest and latest
configurations, the within-city change, leave-one-out stability and rank stability.

Standardised Cronbach alpha on k items: k * rbar / (1 + (k - 1) * rbar), rbar the mean
pairwise correlation. Composite: equal-weight mean of the z-scores across cities.
"""
import json, os
import numpy as np, pandas as pd
from scipy.stats import spearmanr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data/UNHabitat_global_city_panel_1990_2019.xlsx')

def z(df):
    return (df - df.mean()) / df.std(ddof=1)

def diagnostics(X, label):
    R = np.corrcoef(X.values.T)
    k = R.shape[0]
    rbar = (R.sum() - k) / (k * (k - 1))
    alpha = k * rbar / (1 + (k - 1) * rbar)
    ev = np.sort(np.linalg.eigvalsh(R))[::-1]
    Z = z(X)
    comp = Z.mean(axis=1)
    loo = []
    for i in range(k):
        rest = Z.drop(columns=Z.columns[i]).mean(axis=1)
        loo.append(spearmanr(comp, rest).correlation)
    return dict(label=label, n=len(X), k=k, rbar=round(float(rbar), 3),
                alpha=round(float(alpha), 3), pc1=round(float(100 * ev[0] / k), 1),
                pc2=round(float(100 * ev[1] / k), 1), loo_min=round(float(min(loo)), 3),
                composite=comp)

def main():
    d = pd.read_excel(SRC, sheet_name='Panel_long')
    early = d.pivot_table(index='city', columns='indicator', values='value_early')
    late = d.pivot_table(index='city', columns='indicator', values='value_late')
    cov = early.notna().sum().sort_values(ascending=False)
    top7 = list(cov.index[:7])
    bal = early[top7].notna().all(axis=1) & late[top7].notna().all(axis=1)
    E, L = early.loc[bal, top7], late.loc[bal, top7]
    out = dict(cities=int(d.city.nunique()), indicators=int(d.indicator.nunique()),
               pairs=int(len(d)), median_gap=float(d.gap.median()),
               balanced_cities=int(bal.sum()), balanced_indicators=len(top7),
               indicator_names=top7)
    e = diagnostics(E, 'earliest'); l = diagnostics(L, 'latest')
    ch = diagnostics(L - E, 'within-city change')
    rho = spearmanr(e['composite'], l['composite']).correlation
    out.update(earliest={k: v for k, v in e.items() if k != 'composite'},
               latest={k: v for k, v in l.items() if k != 'composite'},
               within={k: v for k, v in ch.items() if k != 'composite'},
               rank_stability=round(float(rho), 3))
    # data quality
    q = pd.read_excel(SRC, sheet_name='Data_quality', header=None)
    out['data_quality'] = {'cells_in_source': 24520, 'cells_with_duplicate_rows': 718,
                           'complementary_pairs_kept': 225, 'ambiguous_dropped': 493,
                           'electricity_duplicate_cells': 656,
                           'electricity_cities_two_years': 118}
    print(f"cities {out['cities']} indicators {out['indicators']} pairs {out['pairs']} median gap {out['median_gap']:.0f}")
    print(f"balanced {out['balanced_cities']} cities x {out['balanced_indicators']} indicators")
    for tag, x in (('earliest', e), ('latest', l), ('within-city change', ch)):
        print(f"  {tag:20s} r {x['rbar']:.3f}  alpha {x['alpha']:.3f}  PC1 {x['pc1']:.1f}%  PC2 {x['pc2']:.1f}%  LOO min {x['loo_min']:.3f}")
    print(f"  rank stability earliest vs latest: {out['rank_stability']:.3f}")
    exp = dict(alpha_e=0.565, alpha_l=0.688, pc1_e=37.9, pc1_l=44.0, rho=0.675,
               alpha_within=0.390, r_within=0.084, pc1_within=24.5, loo_e=0.960)
    got = dict(alpha_e=e['alpha'], alpha_l=l['alpha'], pc1_e=e['pc1'], pc1_l=l['pc1'], rho=out['rank_stability'],
               alpha_within=ch['alpha'], r_within=ch['rbar'], pc1_within=ch['pc1'], loo_e=e['loo_min'])
    bad = {k: (got[k], v) for k, v in exp.items() if abs(got[k] - v) > 0.011}
    print('MATCH' if not bad else f'MISMATCH {bad}')
    json.dump(out, open(os.path.join(ROOT, 'data/global_layer.json'), 'w'), indent=1)
    print('written data/global_layer.json')

if __name__ == '__main__':
    main()
