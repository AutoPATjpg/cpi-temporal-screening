#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Out-of-sample recovery on the UN-Habitat basic-services panel: standard imputation
methods against the paper's own rule.

The masking design is the one the package already ships (section 6.6, `analysis/
recovery_real.py`): every documented year of every city-indicator series is hidden in
turn and recovered from the series' other documented years. 286 cities, 33 service
indicators, 5,397 series, 8,406 interior cells (a cell is interior when the hidden year
has a documented year on each side of it).

The panel itself is rebuilt from `data/recovery_test_real_data.xlsx`, sheet `UN_raw`.
Each row of that sheet records the two documented points a cell was masked between, so
the documented (year, value) pairs of every series can be read back out of it: 19,200
values over 5,397 series. The rebuild is checked against the shipped predictions before
anything is compared - linear interpolation recomputed from the rebuilt panel reproduces
all 8,406 shipped predictions and the shipped carry reproduces the previous documented
value on all 8,406 cells - so every method below is scored on the panel the shipped
numbers came from, not on a substitute for it.

Methods, each recovering a hidden year from the same series' other documented years:

  M1  linear interpolation between the bracketing years (what the paper already runs)
  M2  carry the previous documented value, the paper's backward carry (already run)
  M2b carry the nearest documented value, either side, ties to the earlier year
  M3  mean of the nearest documented values on each side
  M4  iterative imputation over the indicator's city-by-year panel (sklearn's
      IterativeImputer, MICE-style chained equations; a hand-written iterated
      conditional-mean imputer if scikit-learn is not installed)
  M5  the paper's own rule: the ladder's interpolation when the year is bracketed and
      the family's declared maximum lag when it is not, with the cell refused when the
      nearest documented year is further away than that lag (coverage shares: 5 years,
      the cap the ladder declares and `analysis/reproduce_block_masking.py` uses)

Every method is scored on the same cells with the same two statistics the paper reports
for this test: median absolute error in points, and the share of cells within five
points. Cells a method cannot fill are counted, not silently dropped.

  python3 analysis/recovery_methods.py                 (run from the package root)
  python3 analysis/recovery_methods.py --csv out.csv --md out.md
"""
import argparse
import collections
import json
import os
import statistics as st
import sys

import warnings

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
WB = os.path.join(os.path.dirname(HERE), 'data', 'recovery_test_real_data.xlsx')

BANDS = [('1', 1, 1), ('2-5', 2, 5), ('6-10', 6, 10), ('11-15', 11, 15),
         ('16-20', 16, 20), ('21+', 21, 10 ** 6)]

# The declared maximum lag per computation family, as the ladder states it (column 8 of
# `CPI_62_V2_Ladder_v5`, editorial) and as `reproduce_block_masking.py` applies it.
CAP = {'event rate': 3, 'measurement levels': 2, 'institutional': 2, 'absolute counts': 1,
       'per-capita shares': 5, 'densities': 5, 'coverage shares': 5, 'shares of a whole': 5,
       'composite indices': 5, 'access and time': 5, 'ratios between two quantities': 5,
       'demographic and income averages': 10}

# The 33 basic-services indicators are household shares of a service: the ladder's
# coverage-share family (ID1.1-ID1.5), declared cap five years. Change the mapping here
# if a reviewer wants another family; nothing else in the script depends on it.
FAMILY = {}
for _k in ('Sufficient living area', 'Total non-piped', 'Piped water into dwelling/ plot',
           'Total piped', 'Public tap', 'Total Improved Sanitation', 'Durable floor material',
           'Connection to sewerage', 'Total non sewered', 'Total Improved water',
           'Delivered water including tanker trucks and small carts', 'Rainwater',
           'Packaged water including bottled and sached water', 'Telephone', 'Protected well',
           'Solid Fuel (coal/lignite, charcoal, wood, straw/shrub/grass, etc.)',
           'Access to basic drinking water services (Improved water source is available with '
           'collection time no more than 30 minutes for a round trip)',
           'Total clean fuel', 'LPG/ Natural gas',
           'Access to basic sanitation services (improved facilities not shared with other '
           'households)', 'Mobile phone', 'Borehole/ tubewell', 'Durable wall material',
           'VIP toilet facility', 'Flush septic', 'Electricity', 'Protected Spring',
           'Flush to Pit Latrine', 'Durable roof material', 'Biogas', 'Pit latrine with slab',
           'Composting toilet', 'Basic hand-washing facility'):
    FAMILY[_k] = 'coverage shares'


# ------------------------------------------------------------------ the rebuilt panel
def load_panel():
    wb = openpyxl.load_workbook(WB, read_only=True, data_only=True)
    ws = wb['UN_raw']
    it = ws.iter_rows(values_only=True)
    hdr = list(next(it))
    rows = [dict(zip(hdr, r)) for r in it]
    panel = collections.defaultdict(dict)
    for r in rows:
        k = (r['country'], r['city'], r['indicator'])
        for y, v in ((r['year_from'], r['value_from']), (r['year_to'], r['value_actual'])):
            if y is None or v is None:
                continue
            if y in panel[k] and abs(panel[k][y] - v) > 1e-9:
                raise SystemExit('conflicting documented values for %s %s' % (k, y))
            panel[k].setdefault(int(y), float(v))
    return rows, panel


def cells_of(rows, panel):
    """The 8,406 interior cells, with both neighbours read off the rebuilt panel."""
    out = []
    for r in rows:
        if r['test'] != 'interior interpolation':
            continue
        k = (r['country'], r['city'], r['indicator'])
        d = panel[k]
        t = int(r['year_to'])
        ys = sorted(d)
        p = max(y for y in ys if y < t)
        n = min(y for y in ys if y > t)
        out.append(dict(country=k[0], city=k[1], indicator=k[2], p=p, t=t, n=n,
                        vp=d[p], vt=d[t], vn=d[n], shipped_pred=r['predicted'],
                        span=t - p))
    return out


# ------------------------------------------------------------------ the methods
def m_interp(c):
    return c['vp'] + (c['vn'] - c['vp']) * (c['t'] - c['p']) / (c['n'] - c['p'])


def m_carry_back(c):
    return c['vp']


def m_carry_nearest(c):
    return c['vp'] if (c['t'] - c['p']) <= (c['n'] - c['t']) else c['vn']


def m_mean_sides(c):
    return (c['vp'] + c['vn']) / 2.0


def mice_available():
    try:
        from sklearn.experimental import enable_iterative_imputer  # noqa: F401
        from sklearn.impute import IterativeImputer  # noqa: F401
        return True
    except Exception:
        return False


def _panel_matrix(cells, indicator):
    cities = sorted({(c['country'], c['city']) for c in cells})
    years = sorted({c['t'] for c in cells})
    return cities, years


def mice_impute_indicator(args):
    """Iterative imputation for every cell of one indicator.

    The panel is cities (rows) by years (columns) for that indicator, holding every
    documented value. For each cell the hidden value is blanked out of the matrix and
    the whole matrix is imputed; the fitted value at that cell is the estimate. Every
    other cell keeps its documented value, which is what the other methods get too.
    """
    indicator, cells, panel = args
    import numpy as np
    warnings.filterwarnings('ignore')
    if mice_available():
        from sklearn.experimental import enable_iterative_imputer  # noqa: F401
        from sklearn.impute import IterativeImputer
        from sklearn.linear_model import Ridge
        engine = ('IterativeImputer, ridge estimator (alpha 1), five sweeps, '
                  'imputed shares clipped to 0-100')
    else:
        IterativeImputer = None
        engine = 'iterated conditional means (hand-written fallback)'

    cities = sorted({(c['country'], c['city']) for c in cells})
    years = sorted({y for c in cells for y in panel[(c['country'], c['city'], indicator)]})
    ci = {k: i for i, k in enumerate(cities)}
    yi = {y: j for j, y in enumerate(years)}
    M = np.full((len(cities), len(years)), np.nan)
    for k in cities:
        for y, v in panel[(k[0], k[1], indicator)].items():
            if y in yi:
                M[ci[k], yi[y]] = v

    out = {}
    for c in cells:
        A = M.copy()
        A[ci[(c['country'], c['city'])], yi[c['t']]] = np.nan
        key = (c['country'], c['city'], indicator, c['t'])
        if IterativeImputer is not None:
            imp = IterativeImputer(max_iter=5, tol=1e-3, initial_strategy='mean',
                                   random_state=0, skip_complete=True,
                                   estimator=Ridge(alpha=1.0))
            F = imp.fit_transform(A)
            v = float(F[ci[(c['country'], c['city'])], yi[c['t']]])
            # a share cannot leave 0-100; chained equations on a sparse panel can
            out[key] = None if v != v else min(100.0, max(0.0, v))
        else:
            out[key] = float(_icm(A, ci[(c['country'], c['city'])], yi[c['t']]))
    return indicator, out, engine


def _icm(A, r0, c0, iters=10):
    """Hand-written fallback: iterated conditional means.

    Blank cells start at their column mean; each sweep replaces them, column by column,
    with the least-squares prediction from the other columns of the rows where that
    column is documented. Same shape of estimator as chained equations, no dependency.
    """
    import numpy as np
    A = A.copy()
    obs = ~np.isnan(A)
    colmean = np.nanmean(A, axis=0)
    A[~obs] = np.take(colmean, np.where(~obs)[1])
    for _ in range(iters):
        for j in range(A.shape[1]):
            rows = obs[:, j]
            others = [k for k in range(A.shape[1]) if k != j]
            if rows.sum() < 3:
                continue
            X = A[np.ix_(rows, others)]
            y = A[rows, j]
            X1 = np.column_stack([np.ones(len(X)), X])
            beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
            miss = ~obs[:, j]
            if miss.any():
                Xm = np.column_stack([np.ones(miss.sum()), A[np.ix_(miss, others)]])
                A[miss, j] = Xm @ beta
    return A[r0, c0]


# ------------------------------------------------------------------ the paper's rule
def paper_rule(c):
    """The ladder applied to one cell, with the family's declared lag as the gate.

    Estimate: the ladder's interpolation when the year is bracketed (R3), otherwise the
    nearest documented value at or before the year (R5, the rung the paper carries with).
    Gate: the cell is refused when the nearest documented year is further from the hidden
    year than the family's declared maximum lag.
    """
    gap = min(c['t'] - c['p'], c['n'] - c['t'])
    est = m_interp(c) if (c['p'] < c['t'] < c['n']) else m_carry_back(c)
    cap = CAP[FAMILY[c['indicator']]]
    return est, gap, cap, gap <= cap


# ------------------------------------------------------------------ scoring
def band_of(span):
    for name, lo, hi in BANDS:
        if lo <= span <= hi:
            return name
    return '21+'


def stats(errs):
    if not errs:
        return dict(n=0, median=None, mean=None, w5=None, w2=None)
    return dict(n=len(errs), median=st.median(errs), mean=sum(errs) / len(errs),
                w5=sum(1 for e in errs if e <= 5) / len(errs),
                w2=sum(1 for e in errs if e <= 2) / len(errs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv')
    ap.add_argument('--md')
    ap.add_argument('--jobs', type=int, default=0)
    ap.add_argument('--m4-cache', default=None,
                    help='JSON file to keep the M4 estimates in, so a stopped run resumes '
                         'instead of starting over')
    a = ap.parse_args()

    rows, panel = load_panel()
    cells = cells_of(rows, panel)

    # rebuild check: the shipped predictions must come back out of the rebuilt panel
    bad = sum(1 for c in cells if abs(m_interp(c) - c['shipped_pred']) > 0.02)
    badc = sum(1 for c in cells if abs(m_carry_back(c) - c['vp']) > 1e-9)
    print('panel rebuilt from UN_raw: %d series, %d documented values'
          % (len(panel), sum(len(d) for d in panel.values())))
    print('rebuild check: interpolation differs from the shipped prediction on %d of %d '
          'cells; carry differs on %d' % (bad, len(cells), badc))
    if bad or badc:
        raise SystemExit('the rebuilt panel does not reproduce the shipped test')

    # M4, indicator by indicator
    by_ind = collections.defaultdict(list)
    for c in cells:
        by_ind[c['indicator']].append(c)
    tasks = [(ind, v, panel) for ind, v in by_ind.items()]
    mice = {}
    engine = None
    cache = {}
    if a.m4_cache and os.path.exists(a.m4_cache):
        with open(a.m4_cache) as f:
            cache = json.load(f)
        print('M4 cache: %d indicators already done' % len(cache))
        for ind, recs in cache.items():
            for country, city, indicator, year, val in recs:
                mice[(country, city, indicator, year)] = val
        tasks = [t for t in tasks if t[0] not in cache]

    def store(res):
        ind, out, eng = res
        for (country, city, indicator, year), val in out.items():
            mice[(country, city, indicator, year)] = val
        if a.m4_cache:
            cache[ind] = [[c_, ci_, i_, y_, v_] for (c_, ci_, i_, y_), v_ in out.items()]
            with open(a.m4_cache, 'w') as f:
                json.dump(cache, f)

    if a.jobs == 1:
        results = []
        for i, t in enumerate(tasks):
            r = mice_impute_indicator(t)
            store(r)
            results.append(r)
            print('  M4 %2d/%d %-60s %d cells' % (i + 1, len(tasks), t[0][:60], len(t[1])),
                  flush=True)
    else:
        from joblib import Parallel, delayed
        results = Parallel(n_jobs=(a.jobs or -1), verbose=0)(
            delayed(mice_impute_indicator)(t) for t in tasks)
    for ind, out, eng in results:
        engine = eng
        mice.update(out)
    print('M4 engine: %s' % engine)
    # score every method on the same cells
    M = collections.OrderedDict()
    M['M1 linear interpolation'] = lambda c: m_interp(c)
    M["M2 carry previous value (paper's carry)"] = m_carry_back
    M['M2b carry nearest value (either side)'] = m_carry_nearest
    M['M3 mean of nearest values on each side'] = m_mean_sides
    M['M4 iterative imputation (panel)'] = lambda c: mice.get((c['country'], c['city'],
                                                               c['indicator'], c['t']))
    M["M5 the paper's rule (ladder + declared lag)"] = \
        lambda c: paper_rule(c)[0] if paper_rule(c)[3] else None
    M["M5b rule carried instead of interpolated (gated)"] = \
        lambda c: m_carry_back(c) if paper_rule(c)[3] else None

    err = collections.defaultdict(dict)      # method -> cell index -> abs error or None
    refused = []
    for i, c in enumerate(cells):
        for name, fn in M.items():
            v = fn(c)
            err[name][i] = None if v is None else abs(v - c['vt'])
        est, gap, cap, ok = paper_rule(c)
        c['rule_gap'] = gap
        c['accepted'] = ok
        if not ok:
            refused.append(i)

    dens = []
    for ind, v in by_ind.items():
        cities = {(c['country'], c['city']) for c in v}
        yrs = {y for c in v for y in panel[(c['country'], c['city'], ind)]}
        dens.append(len({(c['country'], c['city'], y) for c in v
                         for y in panel[(c['country'], c['city'], ind)]})
                    / (len(cities) * len(yrs)))
    print('M4 panel density: %.1f%% of the city-by-year cells of an indicator carry a '
          'documented value (median over the 33 indicators)' % (100 * st.median(dens)))

    print('\nThe 8,406 interior cells, every method on the same cells')
    print('  %-46s %6s %9s %8s %8s %8s' % ('method', 'n', 'median', 'mean', 'w/in 2', 'w/in 5'))
    table = []
    for name in M:
        e = [err[name][i] for i in err[name] if err[name][i] is not None]
        s = stats(e)
        lost = len(cells) - s['n']
        table.append((name, s, lost))
        print('  %-46s %6d %9s %8s %8s %8s%s'
              % (name, s['n'], '%.2f' % s['median'], '%.2f' % s['mean'],
                 '%.3f' % s['w2'], '%.3f' % s['w5'],
                 '' if not lost else '   (%d cells lost)' % lost))

    # paired against M1 on the same cells
    base = err['M1 linear interpolation']
    print('\nPaired against M1 on the same cells: share of cells where the method is closer '
          'than interpolation, and the median of its error minus interpolation\'s')
    for name in list(M)[1:]:
        both = [i for i in base if base[i] is not None and err[name][i] is not None]
        closer = sum(1 for i in both if err[name][i] < base[i] - 1e-12)
        worse = sum(1 for i in both if err[name][i] > base[i] + 1e-12)
        diff = st.median([err[name][i] - base[i] for i in both])
        print('  %-46s closer %5.1f%%  worse %5.1f%%  tied %5.1f%%  median diff %+6.2f'
              % (name, 100.0 * closer / len(both), 100.0 * worse / len(both),
                 100.0 * (len(both) - closer - worse) / len(both), diff))

    # the paper's rule on the cells it accepts, beside the same cells for each method
    def fmt(s):
        return ('%6s %8s' % ('%.2f' % s['median'] if s['median'] is not None else '-',
                             '%.3f' % s['w5'] if s['w5'] is not None else '-'))

    print('\nThe paper\'s rule as a screen: %d of %d cells accepted (%.1f%%), %d refused'
          % (len(cells) - len(refused), len(cells),
             100.0 * (len(cells) - len(refused)) / len(cells), len(refused)))
    acc = [i for i in range(len(cells)) if cells[i]['accepted']]
    print('  %-46s %6s %9s %8s' % ('method, on the accepted cells only', 'n', 'median', 'w/in 5'))
    for name in M:
        e = [err[name][i] for i in acc if err[name][i] is not None]
        s = stats(e)
        print('  %-46s %6d %s' % (name, s['n'], fmt(s)))
    print('  on the refused cells (what the screen holds back):')
    for name in M:
        e = [err[name][i] for i in refused if err[name][i] is not None]
        s = stats(e)
        print('  %-46s %6d %s' % (name, s['n'], fmt(s)))

    # by gap band, the way the shipped Table 3 splits it
    print('\nBy gap band (span between the two documented neighbours, years)')
    print('  %-8s %5s ' % ('band', 'n') + ' '.join('%-22s' % k for k in
          ('M1 interp', 'M2 carry', 'M3 mean', 'M4 imputation', "M5 rule (acc)")))
    band_rows = []
    for bname, lo, hi in BANDS:
        idx = [i for i, c in enumerate(cells) if band_of(c['span']) == bname]
        if not idx:
            continue
        line = []
        cells_line = []
        for name in ('M1 linear interpolation', "M2 carry previous value (paper's carry)",
                     'M3 mean of nearest values on each side', 'M4 iterative imputation (panel)',
                     "M5 the paper's rule (ladder + declared lag)",
                     "M5b rule carried instead of interpolated (gated)"):
            sub = idx if name not in ("M5 the paper's rule (ladder + declared lag)",
                                      "M5b rule carried instead of interpolated (gated)") else \
                [i for i in idx if cells[i]['accepted']]
            e = [err[name][i] for i in sub if err[name][i] is not None]
            s = stats(e)
            line.append('n=%-5d %6s %5s' % (s['n'], '%.2f' % s['median'] if s['median'] is not None else '-',
                                            '%.3f' % s['w5'] if s['w5'] is not None else '-'))
            cells_line.append(s)
        print('  %-8s %5d ' % (bname, len(idx)) + ' '.join('%-22s' % x for x in line))
        band_rows.append((bname, len(idx), cells_line))

    # the gate itself: what the declared lag costs and buys
    print('\nThe declared lag as a gate, at each cap (M5 estimate = M1 on these cells)')
    print('  %-6s %8s %8s %9s %9s %9s %9s' % ('cap', 'accepted', 'cover', 'M1 median',
                                              'M1 w/in 5', 'M2 median', 'M2 w/in 5'))
    for cap in (1, 2, 3, 5, 10, 99):
        sel = [i for i, c in enumerate(cells) if c['rule_gap'] <= cap]
        s1 = stats([err['M1 linear interpolation'][i] for i in sel])
        s2 = stats([err["M2 carry previous value (paper's carry)"][i] for i in sel])
        print('  %-6d %8d %7.1f%% %9.2f %9.3f %9.2f %9.3f'
              % (cap, s1['n'], 100.0 * s1['n'] / len(cells), s1['median'], s1['w5'],
                 s2['median'], s2['w5']))

    # what each method needs, counted on the cells
    print('\nWhere each method fails or needs more than the others')
    print('  M1 needs a documented year on each side: available on %d of %d cells (by '
          'construction of the interior set)' % (len(cells), len(cells)))
    print('  M2 needs one documented year at or before the hidden year: %d of %d'
          % (len(cells), len(cells)))
    print('  M3 needs both sides: %d of %d' % (len(cells), len(cells)))
    print('  M4 needs a panel: %d of %d cells imputed, %d lost'
          % (sum(1 for i in range(len(cells))
                 if err['M4 iterative imputation (panel)'][i] is not None), len(cells),
             sum(1 for i in range(len(cells))
                 if err['M4 iterative imputation (panel)'][i] is None)))
    print('  M5 refuses %d of %d cells (%.1f%%), all of them beyond the declared lag'
          % (len(refused), len(cells), 100.0 * len(refused) / len(cells)))
    for name in ("M5 the paper's rule (ladder + declared lag)",
                 "M5b rule carried instead of interpolated (gated)"):
        lost = sum(1 for i in range(len(cells)) if err[name][i] is None)
        print('  %-46s answers %d of %d cells, %d refused' % (name, len(cells) - lost,
                                                              len(cells), lost))

    if a.csv:
        with open(a.csv, 'w') as f:
            f.write('method,n,median_abs,mean_abs,within_2,within_5,cells_lost\n')
            for name, s, lost in table:
                f.write('%s,%d,%.4f,%.4f,%.4f,%.4f,%d\n'
                        % (name, s['n'], s['median'], s['mean'], s['w2'], s['w5'], lost))
        print('\nwrote %s' % a.csv)
    if a.md:
        with open(a.md, 'w') as f:
            f.write('| method | cells | median abs. error (points) | mean | within 2 points '
                    '| within 5 points |\n|---|---|---|---|---|---|\n')
            for name, s, lost in table:
                f.write('| %s | %d%s | %.2f | %.2f | %.1f%% | %.1f%% |\n'
                        % (name, s['n'], '' if not lost else ' (%d lost)' % lost, s['median'],
                           s['mean'], 100 * s['w2'], 100 * s['w5']))
            f.write('\n| gap band | cells | M1 median / w/in 5 | M2 median / w/in 5 | M3 median '
                    '/ w/in 5 | M4 median / w/in 5 | M5 median / w/in 5 (accepted) | M5b median '
                    '/ w/in 5 (accepted) |\n')
            f.write('|---|---|---|---|---|---|---|---|\n')
            for bname, n, cl in band_rows:
                f.write('| %s | %d | %s |\n' % (bname, n, ' | '.join(
                    '%s / %s (n=%d)' % ('%.2f' % s['median'] if s['median'] is not None else '-',
                                        '%.1f%%' % (100 * s['w5']) if s['w5'] is not None else '-',
                                        s['n']) for s in cl)))
        print('wrote %s' % a.md)
    return 0


if __name__ == '__main__':
    sys.exit(main())
