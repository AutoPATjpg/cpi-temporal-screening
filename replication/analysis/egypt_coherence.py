# -*- coding: utf-8 -*-
"""Table 2, Egypt column: the coherence of the 27-governorate panel in both configurations.

Reads data/egypt_panel_27x11.xlsx, sheet Long_all_values, and recomputes the mean pairwise
correlation, the standardised Cronbach alpha and the first-component share reported in
section 6.5.4 and in the Egypt column of Table 2.

Six indicators are carried into both configurations, so that the two are compared like for
like: P3.1, P3.2, QOL1.4, QOL2.1, ESI3.1 and ESI3.3. P1.2 old-age dependency is 7.0 for
every governorate in 2015, so it has no variance and cannot enter a correlation matrix in
the earlier year, and it is left out of both configurations rather than out of one; adding
it back to the later configuration, where it does vary, moves alpha from 0.305 to 0.404.

North Sinai prints no latest-year bars in the pocketbook and is missing cells in both
configurations, so every statistic here is listwise on n = 26.

Standardised Cronbach alpha on k items: k * rbar / (1 + (k - 1) * rbar), rbar the mean
pairwise correlation. PC1 is the first eigenvalue of the correlation matrix as a share of
the total.
"""
import os
import numpy as np, pandas as pd
from scipy.stats import spearmanr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data/egypt_panel_27x11.xlsx')
SIX = ['P3.1', 'P3.2', 'QOL1.4', 'QOL2.1', 'ESI3.1', 'ESI3.3']
CONST = 'P1.2'
PUBLISHED = {'earliest': (-0.04, -0.302, 40.2), 'latest': (0.07, 0.305, 46.4)}
PUBLISHED_LOO = 0.801      # Table 2, Egypt column, leave-one-out rho (min), earlier configuration
PUBLISHED_STABILITY = 0.461  # Table 2, Egypt column, rank stability between the two configurations
TOL = {'rbar': 0.002, 'alpha': 0.002, 'pc1': 0.1}


def year_key(y):
    """'2012/2013' is the printed two-year label; its first year orders the configuration."""
    return int(str(y).split('/')[0])


def matrix(d, codes, which):
    cols = {}
    for code in codes:
        sub = d[d['code'] == code]
        year = sub['y'].min() if which == 'earliest' else sub['y'].max()
        cols[code] = sub[sub['y'] == year].set_index('governorate')['value']
    return pd.DataFrame(cols).dropna()


def stats(X):
    R = np.corrcoef(X.values.T)
    k = R.shape[0]
    rbar = (R.sum() - k) / (k * (k - 1))
    alpha = k * rbar / (1 + (k - 1) * rbar)
    ev = np.sort(np.linalg.eigvalsh(R))[::-1]
    Z = (X - X.mean()) / X.std(ddof=1)
    comp = Z.mean(axis=1)
    loo = [spearmanr(comp, Z.drop(columns=[c]).mean(axis=1)).correlation for c in Z.columns]
    return dict(n=len(X), k=k, rbar=float(rbar), alpha=float(alpha), pc1=float(100 * ev[0] / k),
                loo_min=float(min(loo)), comp=comp)


def main():
    d = pd.read_excel(SRC, sheet_name='Long_all_values')
    d['y'] = d['year'].map(year_key)
    fails = 0
    print('Egypt, 27 governorates, six indicators, listwise')
    for which in ('earliest', 'latest'):
        s = stats(matrix(d, SIX, which))
        pr, pa, pp = PUBLISHED[which]
        ok = (abs(s['rbar'] - pr) <= TOL['rbar'] and abs(s['alpha'] - pa) <= TOL['alpha']
              and abs(s['pc1'] - pp) <= TOL['pc1'])
        fails += 0 if ok else 1
        print('  %-8s n=%d k=%d  rbar %+.4f (paper %+.2f)  alpha %+.4f (paper %+.3f)  '
              'PC1 %.2f (paper %.1f)  %s'
              % (which, s['n'], s['k'], s['rbar'], pr, s['alpha'], pa, s['pc1'], pp,
                 'ok' if ok else 'MISMATCH'))
    early, late = stats(matrix(d, SIX, 'earliest')), stats(matrix(d, SIX, 'latest'))
    ok_loo = abs(early['loo_min'] - PUBLISHED_LOO) <= TOL['alpha']
    print('  leave-one-out rho (min), earlier configuration %.3f (paper %.3f)  %s'
          % (early['loo_min'], PUBLISHED_LOO, 'ok' if ok_loo else 'MISMATCH'))
    common = early['comp'].index.intersection(late['comp'].index)
    stab = float(spearmanr(early['comp'][common], late['comp'][common]).correlation)
    ok_stab = abs(stab - PUBLISHED_STABILITY) <= TOL['alpha']
    print('  rank stability between the two configurations %.3f (paper %.3f)  %s'
          % (stab, PUBLISHED_STABILITY, 'ok' if ok_stab else 'MISMATCH'))
    fails += (0 if ok_loo else 1) + (0 if ok_stab else 1)
    s7 = stats(matrix(d, SIX + [CONST], 'latest'))
    print('  later configuration with old-age dependency added back: k=%d alpha %+.4f, '
          'which does not reproduce the published 0.305' % (s7['k'], s7['alpha']))
    print('\n%s' % ('EGYPT COHERENCE REPRODUCED' if fails == 0 else '%d mismatch(es)' % fails))
    return 0 if fails == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
