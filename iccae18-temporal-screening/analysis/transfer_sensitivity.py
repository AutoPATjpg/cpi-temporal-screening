# -*- coding: utf-8 -*-
"""Sensitivity of the section 6.5 transfer test: no internet column, no coded-as-zero
values in turnout and slums, and a tighter homicide bound."""
import json, collections
import numpy as np, pandas as pd
from scipy.stats import spearmanr
import transfer_test as T

df, M = T.load()
out = {}
variants = {'no_internet': M.drop(columns=['ID3.1'])}
Mz = M.copy(); Mz.loc[Mz['UGL1.1'] == 0, 'UGL1.1'] = np.nan; Mz.loc[Mz['ESI2.1'] == 0, 'ESI2.1'] = np.nan
variants['no_zeros'] = Mz
Mh = M.copy(); Mh.loc[Mh['QOL3.1'] > 30, 'QOL3.1'] = np.nan
variants['homicide30'] = Mh
for name, Mv in variants.items():
    Sv = T.scores(Mv); Cf = T.composite(Sv, list(Mv.columns))
    cv = Mv.notna().sum(); core = [c for c in Mv.columns if cv[c] >= 290]
    cm = Mv[core].notna().all(axis=1).values
    r, _, _ = T.cells(Sv, Mv, np.where(cm)[0], core, Cf[cm], 15, ctry=df.country.values[cm])
    out[name] = dict(n_core=len(core), complete=int(cm.sum()), table=r)
    print(f'{name}: {len(core)} indicators, {cm.sum()} cities, ' +
          ' '.join(f"{k} {r[k]['country']['rho']:.3f}/{r[k]['country']['mae']:.2f} vs {r[k]['empty']['rho']:.3f}" for k in r))
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
json.dump(out, open(os.path.join(ROOT,'data/transfer_sensitivity.json'),'w'), indent=1)
print('written data/transfer_sensitivity.json')
