"""TEST ONE, MNAR: is being documented related to the value?

Base: the same panel as the recovery test, rebuilt from the package (286 cities, 33 coverage
shares, 1990-2019). A cell is documented when the city has a value for that indicator in that
year. Everything is reported per indicator and pooled.

What can and cannot be tested here is stated with the numbers: MCAR can be tested; MAR against
MNAR cannot, without an assumption the data do not carry.
"""
import sys, collections, statistics as st
import numpy as np
from scipy.stats import chi2
import recovery_methods as R


def spearman(x, y):
    def ranks(v):
        s = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[s[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(x), ranks(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float('nan')


def chi2_sf(x, k):
    """Chi-square tail; using SciPy avoids reliance on the removed numpy.math alias."""
    return float(chi2.sf(x, k))


def little_mcar(M):
    """Little's (1988) test on a matrix with NaN. Returns (d2, df, p) or None."""
    import math
    n, p = M.shape
    obs = ~np.isnan(M)
    if obs.all():
        return None
    # EM for the multivariate normal with missing data
    mu = np.nanmean(M, axis=0)
    mu = np.where(np.isnan(mu), 0.0, mu)
    C = np.zeros((p, p))
    for j in range(p):
        for k in range(p):
            m = obs[:, j] & obs[:, k]
            if m.sum() > 1:
                C[j, k] = np.cov(M[m, j], M[m, k])[0, 1]
    for j in range(p):
        if C[j, j] <= 0:
            C[j, j] = 1e-6
    C += np.eye(p) * 1e-3
    for _ in range(60):
        T1 = np.zeros(p)
        T2 = np.zeros((p, p))
        for i in range(n):
            o = obs[i]
            x = M[i, o]
            if o.all():
                T1 += M[i]
                T2 += np.outer(M[i], M[i])
                continue
            if not o.any():
                T1 += mu
                T2 += C + np.outer(mu, mu)
                continue
            Coo = C[np.ix_(o, o)]
            Cmo = C[np.ix_(~o, o)]
            try:
                sol = np.linalg.solve(Coo, (x - mu[o]))
            except np.linalg.LinAlgError:
                sol = np.linalg.pinv(Coo) @ (x - mu[o])
            full = mu.copy()
            full[o] = x
            full[~o] = mu[~o] + Cmo @ sol
            T1 += full
            T2 += np.outer(full, full)
            if (~o).any():
                try:
                    B = np.linalg.solve(Coo, C[np.ix_(o, ~o)])
                except np.linalg.LinAlgError:
                    B = np.linalg.pinv(Coo) @ C[np.ix_(o, ~o)]
                T2[np.ix_(~o, ~o)] += C[np.ix_(~o, ~o)] - Cmo @ B
        mu = T1 / n
        C = T2 / n - np.outer(mu, mu)
        C += np.eye(p) * 1e-6
    # patterns
    pats = collections.defaultdict(list)
    for i in range(n):
        pats[tuple(np.where(obs[i])[0])].append(i)
    d2 = 0.0
    df = 0
    for pat, idx in pats.items():
        if not pat:
            continue
        idx = np.array(idx)
        o = np.array(pat)
        ybar = M[np.ix_(idx, o)].mean(axis=0)
        diff = ybar - mu[o]
        S = C[np.ix_(o, o)]
        try:
            d2 += len(idx) * float(diff @ np.linalg.solve(S, diff))
        except np.linalg.LinAlgError:
            d2 += len(idx) * float(diff @ np.linalg.pinv(S) @ diff)
        df += len(pat)
    df -= p
    if df <= 0:
        return None
    return d2, df, chi2_sf(d2, df)


rows, panel = R.load_panel()
cities = sorted({(k[0], k[1]) for k in panel})
years = list(range(1990, 2020))
inds = sorted({k[2] for k in panel})
print('panel: %d indicators, %d cities, %d years' % (len(inds), len(cities), len(years)))

cov = {}
for ind in inds:
    M = np.full((len(cities), len(years)), np.nan)
    ci = {c: i for i, c in enumerate(cities)}
    for (country, city), i in ci.items():
        for y, v in panel.get((country, city, ind), {}).items():
            if 1990 <= y <= 2019:
                M[i, y - 1990] = v
    cov[ind] = M
allcells = sum(M.size for M in cov.values())
doc = sum(int((~np.isnan(M)).sum()) for M in cov.values())
print('documented cells: %d of %d (%.1f%%)' % (doc, allcells, 100.0 * doc / allcells))

print('\n1. Is documentation related to the year? (share of cities documented in that year)')
trend = []
for ind in inds:
    M = cov[ind]
    share = (~np.isnan(M)).sum(axis=0) / M.shape[0]
    yrs = [y for y in years if share[y - 1990] > 0]
    if len(yrs) < 5:
        continue
    trend.append((ind, spearman(yrs, [share[y - 1990] for y in yrs])))
pos = sum(1 for _, r in trend if r > 0)
print('  indicators with a computable trend: %d; positive in %d, negative in %d; median rho %+0.3f'
      % (len(trend), pos, len(trend) - pos, st.median([r for _, r in trend])))
print('  the five strongest: ' + '; '.join('%s %+.2f' % (i[:28], r)
                                           for i, r in sorted(trend, key=lambda t: -abs(t[1]))[:5]))

print('\n2. Is the documented level related to how much of that year is documented?')
diffs = []
for ind in inds:
    M = cov[ind]
    share = (~np.isnan(M)).sum(axis=0) / M.shape[0]
    vals = {y: M[~np.isnan(M[:, y - 1990]), y - 1990] for y in years if share[y - 1990] > 0}
    if len(vals) < 4:
        continue
    lo = [y for y in vals if share[y - 1990] <= st.median([share[t - 1990] for t in vals])]
    hi = [y for y in vals if y not in lo]
    ml = st.median([v for y in lo for v in vals[y]])
    mh = st.median([v for y in hi for v in vals[y]])
    diffs.append((ind, ml - mh, len(lo), len(hi)))
print('  indicators compared: %d; low-coverage years show a higher median level in %d of them'
      % (len(diffs), sum(1 for _, d, _, _ in diffs if d > 0)))
print('  median (low-coverage level - high-coverage level): %+.2f points; quartiles %+.2f / %+.2f'
      % (st.median([d for _, d, _, _ in diffs]),
         sorted(d for _, d, _, _ in diffs)[len(diffs) // 4],
         sorted(d for _, d, _, _ in diffs)[3 * len(diffs) // 4]))

print('\n3. Little\'s MCAR test on each indicator matrix (normality assumed, so a rejection can '
      'come from shape as well as from missingness)')
res = []
for ind in inds:
    M = cov[ind]
    keep = ~np.isnan(M).all(axis=1)
    out = little_mcar(M[keep])
    if out:
        res.append((ind, out))
rej = [r for r in res if r[1][2] < 0.05]
print('  indicators tested: %d; MCAR rejected at 5%% in %d, not rejected in %d'
      % (len(res), len(rej), len(res) - len(rej)))
if res:
    print('  median p %.2g; smallest p %.2g (%s)' % (st.median([r[1][2] for r in res]),
                                                     min(r[1][2] for r in res),
                                                     min(res, key=lambda r: r[1][2])[0][:40]))
    for ind, (d2, df, p) in sorted(res, key=lambda r: r[1][2])[:3]:
        print('    %-42s d2 %8.1f df %3d p %.2g' % (ind[:42], d2, df, p))

print('\n4. Does the probability that a cell is documented move with the indicator\'s level and '
      'its cross-city spread? (indicator-year level, 33 indicators)')
xs, ys, zs = [], [], []
for ind in inds:
    M = cov[ind]
    for y in years:
        col = M[:, y - 1990]
        o = ~np.isnan(col)
        if o.sum() >= 5:
            xs.append(float(o.mean()))              # share documented that year
            ys.append(float(np.nanmean(col)))       # level among the documented
            zs.append(float(np.nanstd(col)))        # cross-city spread among the documented
print('  indicator-years with at least five cities: %d' % len(xs))
print('  rho(share documented, level) %+0.3f; rho(share documented, cross-city spread) %+0.3f'
      % (spearman(xs, ys), spearman(xs, zs)))

print('\n5. What the selection does to the measured error, on the shipped test')
print('  the paper measures error on interior cells only, 8,406 of the 19,200 documented values')
for kind in ('interior interpolation', 'interior carry-forward', 'last-year carry-forward',
             'last-year linear extrapolation'):
    errs = [float(r['abs_err']) for r in rows if r['test'] == kind]
    print('  %s: %d cells; median %.2f points; %.1f%% within five' %
          (kind, len(errs), st.median(errs), 100 * sum(e <= 5 for e in errs) / len(errs)))
print('  The two last-year medians suggest the scale of wider error, not a panel-wide median.')
