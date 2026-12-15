#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit-level split of the screening rule: does it hold up on units it was not fitted on?

THE OBJECTION. The rule's behaviour families, its documentation densities and its family
tolerances were all formed on the same index the rule is then applied to, so the performance
it reports has no independent check. This script supplies the check a unit-level split can
supply: every unit (municipality, city) falls in exactly one half, the family tolerance and
the error model are fitted on the calibration half only, and the rule is then applied, with
no refitting, to the test half.

ENVIRONMENTS
  brazil  municipal panel 2010 -> 2022, a twelve-year carry-forward, 5,562 municipalities,
          seven indicators across four of the paper's arithmetic families. Rebuilt from
          data/brazil_municipal_panel_2010_2022.xlsx; reproduces the shipped BR_summary
          medians and within-five-point shares of data/recovery_test_real_data.xlsx.
  global  UN-Habitat city panel, earliest -> latest documented year of each city-indicator,
          203 cities, eleven basic-services indicators, gaps of 2 to 28 years, every
          indicator a bounded share. From data/UNHabitat_global_city_panel_1990_2019.xlsx.

THE RULE, as fitted per family on the calibration half only
  u      dispersion of the indicator across the cell's five nearest other units (the
         the base year: u_abs = 1.4826 * MAD in the indicator's own units, u_rel = the same
         divided by the neighbour median, in per cent. Neither uses a target-year value or
         the cell's own value. Neighbours are the five nearest units in the standardised
         base-year values of every indicator.
  tau_f  the family tolerance: the median error of family f on the calibration half, in the
         chosen scale. This is the package's own construction; in analysis/transfer_test.py
         the tolerance is the median realised error of the family.
  k_f    the error model: the family's scale, median(error) / median(u * gap-term), fitted
         on the calibration half.
  Rules:
    R0  accept iff u <= tau_f                    (the package's transfer-test form)
    R1  accept iff k_f * u * sqrt(gap) <= tau_f  (with the temporal error model)
  Scales:
    points    u_abs and errors in the indicator's own units. Within a family the units agree
              in both environments, so this is the paper's transfer-test form and the
              reported point measures are the ones it screens on.
    relative  u_rel and errors in per cent of the value, the scale of the paper's expected
              error column. Reported because the rule's screening claim is about relative
              error, and the verdict should not depend on the scale chosen here.
  In Brazil every cell has the same twelve-year gap, so the gap term is inert there and R1
  is the same rule as a version without it.

SPLITS, both fixed before any number is computed
  random   units shuffled with a fixed seed and dealt into halves
  cluster  each state (brazil) or country (global) goes wholly to one half, so the test half
           is a set of places the calibration half never saw
Both directions are run, so neither half is privileged.

MEASURES
  coverage            share of cells the rule accepts
  median |error|      of accepted cells, in points over the percentage-share cells
  within five points  share of accepted cells whose error is at most five points
  gain                one minus the ratio of the accepted cells' median error to the median
                      error of every cell in the same half. Error levels differ between halves
                      for reasons that have nothing to do with the rule, so what the rule is
                      worth is its gain over accepting everything, and the degradation that
                      matters is the change in that gain when it is applied to held-out units.

Run from the package root:  python3 analysis/unit_split.py [--knn 5]
Writes analysis/unit_split_results.json and analysis/unit_split_table.md.
"""
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

warnings.filterwarnings('ignore', category=RuntimeWarning)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
SEED = 20261215
KNN = 5
RULES = ('R0', 'R1')
SCALES = ('points', 'relative')
COMBOS = [(r, s) for r in RULES for s in SCALES]

BR_IND = [('ID1.1', 'bath', True), ('ID1.2', 'water', True), ('ID1.3', 'sewer', True),
          ('ID1.6', 'dens', False), ('P1.3', 'inc', False),
          ('P3.2', 'lfp', True), ('QOL2.1', 'lit', True)]
BR_GAP = 12.0


# ------------------------------------------------------------------ units and dispersion

def _standardise(X):
    Z = np.array(X, float)
    med = np.nanmedian(Z, axis=0)
    r, c = np.where(np.isnan(Z))
    Z[r, c] = med[c]
    sd = Z.std(axis=0)
    sd[sd == 0] = 1.0
    return (Z - Z.mean(axis=0)) / sd


def dispersion(X, k=None):
    """(u_abs, u_rel) per cell: dispersion of indicator j across the k nearest other units."""
    k = KNN if k is None else k
    n, m = X.shape
    Z = _standardise(X)
    _, nn = cKDTree(Z).query(Z, k=min(k + 1, n))
    nn = nn[:, 1:]
    a = np.full((n, m), np.nan)
    r = np.full((n, m), np.nan)
    for j in range(m):
        vals = X[nn, j]
        med = np.nanmedian(vals, axis=1)
        mad = 1.4826 * np.nanmedian(np.abs(vals - med[:, None]), axis=1)
        a[:, j] = mad
        den = np.abs(med)
        den[den < 1e-6] = np.nan
        r[:, j] = 100.0 * mad / den
    return a, r


# ------------------------------------------------------------------ environments

def cells_brazil():
    p = pd.read_excel(os.path.join(DATA, 'brazil_municipal_panel_2010_2022.xlsx'),
                      sheet_name='panel')
    fams = json.load(open(os.path.join(DATA, 'family_membership_62.json')))
    X0 = p[[c + '_2010' for _, c, _ in BR_IND]].to_numpy(float)
    Ua, Ur = dispersion(X0)
    code = p['code'].astype(str)
    parts = []
    for j, (ind, col, is_pct) in enumerate(BR_IND):
        pred = p[col + '_2010'].to_numpy(float)
        truth = p[col + '_2022'].to_numpy(float)
        ok = (np.isfinite(pred) & np.isfinite(truth) & (truth > 0)
              & np.isfinite(Ua[:, j]) & np.isfinite(Ur[:, j]))
        parts.append(pd.DataFrame(dict(
            unit=code[ok].values, cluster=code.str[:2][ok].values, indicator=ind,
            family=fams[ind]['paper_fam'], gap=BR_GAP, pred=pred[ok], truth=truth[ok],
            u_abs=Ua[ok, j], u_rel=Ur[ok, j], is_pct=bool(is_pct),
            covariate=p['pop_2010'].to_numpy(float)[ok])))
    return finish(pd.concat(parts, ignore_index=True))


def cells_global():
    pl = pd.read_excel(os.path.join(DATA, 'UNHabitat_global_city_panel_1990_2019.xlsx'),
                       sheet_name='Panel_long')
    pl['unit'] = pl['country'].astype(str) + ' | ' + pl['city'].astype(str)
    inds = sorted(pl['indicator'].unique())
    wide = pl.pivot_table(index='unit', columns='indicator', values='value_early')
    wide = wide.reindex(columns=inds)
    Ua, Ur = dispersion(wide.to_numpy(float))
    pos = {u: i for i, u in enumerate(wide.index)}
    jpos = {c: j for j, c in enumerate(inds)}
    ii = np.array([pos[u] for u in pl['unit']])
    jj = np.array([jpos[c] for c in pl['indicator']])
    df = pd.DataFrame(dict(
        unit=pl['unit'].values, cluster=pl['country'].astype(str).values,
        indicator=pl['indicator'].values,
        # every UN-Habitat basic-services indicator is a coverage share of households
        family='coverage shares',
        gap=pl['gap'].astype(float).values,
        pred=pl['value_early'].astype(float).values,
        truth=pl['value_late'].astype(float).values,
        u_abs=Ua[ii, jj], u_rel=Ur[ii, jj], is_pct=True,
        covariate=pl['n_years'].astype(float).values))
    keep = (np.isfinite(df.u_abs) & np.isfinite(df.u_rel) & np.isfinite(df.pred)
            & np.isfinite(df.truth) & (df.truth > 0))
    print('  global panel: %d of %d city-indicator rows usable (%d dropped: no dispersion '
          'estimate, or a zero or missing target value)' % (keep.sum(), len(pl),
                                                            (~keep).sum()))
    return finish(df[keep])


def finish(df):
    df = df.copy()
    df['rel'] = (df.pred - df.truth).abs() / df.truth * 100.0
    df['abs'] = (df.pred - df.truth).abs()
    return df.reset_index(drop=True)


# ------------------------------------------------------------------ the rule

def _col(cells, rule, scale):
    u = cells['u_abs'] if scale == 'points' else cells['u_rel']
    err = cells['abs'] if scale == 'points' else cells['rel']
    q = u.to_numpy(float)
    if rule == 'R1':
        q = q * np.sqrt(cells['gap'].to_numpy(float))
    return q, err.to_numpy(float)


def calibrate(cells, rule, scale):
    """Family tolerance and error model, fitted on the calibration half only."""
    par = {}
    for fam, sub in cells.groupby('family'):
        q, err = _col(sub, rule, scale)
        tau = float(np.median(err))
        med_q = float(np.median(q))
        k = 1.0 if rule == 'R0' else (tau / med_q if med_q > 0 else np.nan)
        par[fam] = dict(k=k, tau=tau, n=int(len(sub)), med_q=med_q)
    return par


def apply_rule(cells, par, rule, scale):
    q, _ = _col(cells, rule, scale)
    k = cells['family'].map(lambda f: par[f]['k']).to_numpy(float)
    tau = cells['family'].map(lambda f: par[f]['tau']).to_numpy(float)
    ehat = k * q
    return ehat, tau, ehat <= tau


def score(cells, par, rule, scale):
    ehat, tau, acc = apply_rule(cells, par, rule, scale)
    d = cells.assign(ehat=ehat, acc=acc)
    a = d[d.acc]
    p = d[d.is_pct]
    ap = a[a.is_pct]
    med_all, med_acc = float(d['rel'].median()), float(a['rel'].median())
    pabs_all = float(p['abs'].median())
    pabs_acc = float(ap['abs'].median()) if len(ap) else float('nan')
    w5_all = float((p['abs'] <= 5).mean()) if len(p) else float('nan')
    w5_acc = float((ap['abs'] <= 5).mean()) if len(ap) else float('nan')
    return dict(
        n=int(len(d)), cov=float(acc.mean()),
        med_rel_all=med_all, med_rel_acc=med_acc,
        med_abs_all=pabs_all, med_abs_acc=pabs_acc,
        w5_all=w5_all, w5_acc=w5_acc,
        gain_rel=1.0 - med_acc / med_all if med_all > 0 else float('nan'),
        gain_pts=1.0 - pabs_acc / pabs_all if pabs_all > 0 else float('nan'),
        gain_w5=w5_acc - w5_all,
        med_hat=float(d['ehat'].median()),
        model_ratio=float(np.median(_col(d, rule, scale)[1]) / d['ehat'].median())
        if d['ehat'].median() > 0 else float('nan'),
    )


# ------------------------------------------------------------------ splits

def deal(units, seed=SEED):
    u = np.array(sorted(units))
    perm = np.random.default_rng(seed).permutation(len(u))
    h = len(u) // 2
    return set(u[perm[:h]]), set(u[perm[h:]])


def halves(cells, kind, seed=SEED):
    if kind == 'random':
        A, B = deal(cells['unit'].unique(), seed)
        key = cells['unit']
    else:
        A, B = deal(cells['cluster'].unique(), seed)
        key = cells['cluster']
    return cells[key.isin(A)].copy(), cells[key.isin(B)].copy()


def seed_robustness(name, cells, rule, scale, seeds=20):
    """The same split test over many random assignments of units to halves."""
    rows = []
    for k in range(seeds):
        A, B = halves(cells, 'random', SEED + k)
        par = calibrate(A, rule, scale)
        ins, oos = score(A, par, rule, scale), score(B, par, rule, scale)
        rows.append(dict(env=name, rule=rule, scale=scale, seed=SEED + k,
                         ins_cov=100 * ins['cov'], oos_cov=100 * oos['cov'],
                         ins_gain=100 * ins['gain_pts'], oos_gain=100 * oos['gain_pts'],
                         d_gain=100 * (oos['gain_pts'] - ins['gain_pts']),
                         d_gain_rel=100 * (oos['gain_rel'] - ins['gain_rel']),
                         d_cov=100 * (oos['cov'] - ins['cov']),
                         d_w5=100 * (oos['w5_acc'] - ins['w5_acc']),
                         ins_med=ins['med_abs_acc'], oos_med=oos['med_abs_acc']))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ reporting

def f2(x, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '-'
    return ('%.' + str(nd) + 'f') % x


def run_env(name, cells):
    print('\n' + '=' * 118)
    print('%s: %d cells, %d units, %d indicators, %d families, median gap %g years'
          % (name, len(cells), cells['unit'].nunique(), cells['indicator'].nunique(),
             cells['family'].nunique(), float(cells['gap'].median())))
    print('  families: %s' % '; '.join('%s %d cells' % (f, n) for f, n in
                                       cells['family'].value_counts().items()))
    p = cells[cells.is_pct]
    print('  accepting every cell: median |error| %s points over the share cells, %.1f%% '
          'within five points, median |relative error| %s%%'
          % (f2(p['abs'].median()), 100 * (p['abs'] <= 5).mean(), f2(cells['rel'].median())))

    rows = []
    for rule, scale in COMBOS:
        par = calibrate(cells, rule, scale)
        rows.append(dict(env=name, split='none (pooled)', direction='-', rule=rule,
                         scale=scale, sample='in-sample', **score(cells, par, rule, scale)))
    for kind in ('random', 'cluster'):
        A, B = halves(cells, kind)
        for direction, cal, tst in (('A->B', A, B), ('B->A', B, A)):
            for rule, scale in COMBOS:
                par = calibrate(cal, rule, scale)
                rows.append(dict(env=name, split=kind, direction=direction, rule=rule,
                                 scale=scale, sample='in-sample',
                                 **score(cal, par, rule, scale)))
                rows.append(dict(env=name, split=kind, direction=direction, rule=rule,
                                 scale=scale, sample='out-of-sample',
                                 **score(tst, par, rule, scale)))
    t = pd.DataFrame(rows)

    print('\n  %-16s %-5s %-4s %-8s %-14s %6s %7s %8s %8s %7s %7s %7s'
          % ('split', 'dir', 'rule', 'scale', 'sample', 'cells', 'cov%', 'med|e|pt',
             'acc|e|pt', 'acc w5%', 'gain pt%', 'gain rel%'))
    for r in t.itertuples():
        print('  %-16s %-5s %-4s %-8s %-14s %6d %7.1f %8s %8s %7.1f %7.1f %7.1f'
              % (r.split, r.direction, r.rule, r.scale, r.sample, r.n, 100 * r.cov,
                 f2(r.med_abs_all), f2(r.med_abs_acc), 100 * r.w5_acc,
                 100 * r.gain_pts, 100 * r.gain_rel))
    return t


def degradation(t):
    k = ['env', 'split', 'direction', 'rule', 'scale']
    rows = []
    for key, g in t[t.split != 'none (pooled)'].groupby(k):
        ins = g[g['sample'] == 'in-sample'].iloc[0]
        oos = g[g['sample'] == 'out-of-sample'].iloc[0]
        rows.append(dict(zip(k, key), **dict(
            ins_cov=100 * ins['cov'], oos_cov=100 * oos['cov'],
            d_cov=100 * (oos['cov'] - ins['cov']),
            ins_med=ins['med_rel_acc'], oos_med=oos['med_rel_acc'],
            ins_med_abs=ins['med_abs_acc'], oos_med_abs=oos['med_abs_acc'],
            d_med=oos['med_rel_acc'] - ins['med_rel_acc'],
            d_med_pct=100 * (oos['med_rel_acc'] / ins['med_rel_acc'] - 1),
            ins_gain=100 * ins['gain_rel'], oos_gain=100 * oos['gain_rel'],
            d_gain=100 * (oos['gain_rel'] - ins['gain_rel']),
            ins_gain_pts=100 * ins['gain_pts'], oos_gain_pts=100 * oos['gain_pts'],
            d_gain_pts=100 * (oos['gain_pts'] - ins['gain_pts']),
            ins_w5=100 * ins['w5_acc'], oos_w5=100 * oos['w5_acc'],
            d_w5=100 * (oos['w5_acc'] - ins['w5_acc']))))
    return pd.DataFrame(rows)


def per_family(name, cells, rule, scale):
    A, B = halves(cells, 'random')
    pa, pb = calibrate(A, rule, scale), calibrate(B, rule, scale)
    rows = []
    for fam in sorted(pa):
        for half, s_, other in (('A', A, pb), ('B', B, pa)):
            sub = s_[s_['family'] == fam]
            if not len(sub):
                continue
            # within a family the units agree in both environments, so the family's own
            # absolute error is the comparable measure even where the pooled table keeps to
            # percentage-share cells only
            oos = score(sub.assign(is_pct=True), other, rule, scale)
            rows.append(dict(env=name, rule=rule, scale=scale, family=fam, test_half=half,
                             n=int(len(sub)),
                             tau_fit=other.get(fam, {}).get('tau', np.nan),
                             tau_own=calibrate(sub, rule, scale)[fam]['tau'],
                             k_fit=other.get(fam, {}).get('k', np.nan),
                             cov_oos=oos['cov'], med_abs_acc=oos['med_abs_acc'],
                             med_abs_all=oos['med_abs_all'], gain_pts=oos['gain_pts'],
                             w5_acc=oos['w5_acc'], w5_all=oos['w5_all'],
                             med_rel_acc=oos['med_rel_acc'], med_rel_all=oos['med_rel_all'],
                             gain_rel=oos['gain_rel']))
    f = pd.DataFrame(rows)
    print('\n  per family, %s, rule %s on the %s scale '
          '(each half scored with the other half\'s parameters)' % (name, rule, scale))
    print('  %-32s %-4s %6s %10s %10s %7s %9s %9s %7s %7s'
          % ('family', 'half', 'cells', 'tau_fit', 'tau_own', 'cov%', 'acc|e|', 'all|e|',
             'gain%', 'w5 acc%'))
    for r in f.itertuples():
        acc = r.med_abs_acc if scale == 'points' else r.med_rel_acc
        all_ = r.med_abs_all if scale == 'points' else r.med_rel_all
        gain = r.gain_pts if scale == 'points' else r.gain_rel
        print('  %-32s %-4s %6d %10s %10s %7.1f %9s %9s %7.1f %7.1f'
              % (r.family[:32], r.test_half, r.n, f2(r.tau_fit, 3), f2(r.tau_own, 3),
                 100 * r.cov_oos, f2(acc), f2(all_), 100 * gain, 100 * r.w5_acc))
    return f


def signals(name, cells):
    """What predicts the carry-forward error on units nobody calibrated on (test half)."""
    _, B = halves(cells, 'random')
    rows = []
    for label, col in (('local dispersion, relative (%)', 'u_rel'),
                       ('local dispersion, own units', 'u_abs'),
                       ('gap between the two years (years)', 'gap'),
                       ('population (brazil) / documented years (global)', 'covariate'),
                       ('level of the base-year value', 'pred')):
        if B[col].nunique() < 3:
            continue
        rho = float(B[[col, 'rel']].corr(method='spearman').iloc[0, 1])
        rows.append(dict(env=name, predictor=label, spearman_rho=rho, n=int(len(B))))
        print('    %-52s rho with |relative error| %+.3f' % (label, rho))
    return pd.DataFrame(rows)


def naive(name, cells):
    """Out-of-sample gain of accepting a half on a plain covariate instead of on the rule."""
    A, B = halves(cells, 'random')
    thr = float(np.median(A['covariate']))
    acc = B['covariate'] >= thr            # larger population, or more documented years
    a, p = B[acc], B[B.is_pct]
    ap = a[a.is_pct]
    return dict(env=name, rule='half the units, chosen on a covariate',
                cov=float(acc.mean()),
                med_abs_acc=float(ap['abs'].median()), med_abs_all=float(p['abs'].median()),
                gain_pts=1 - float(ap['abs'].median()) / float(p['abs'].median()),
                w5_acc=float((ap['abs'] <= 5).mean()), w5_all=float((p['abs'] <= 5).mean()))


def main():
    global KNN
    if '--knn' in sys.argv:                    # how many neighbours form the donor set
        KNN = int(sys.argv[sys.argv.index('--knn') + 1])
        print('donor set: %d nearest units' % KNN)
    br = cells_brazil()
    print('\nbrazil panel loaded')
    gl = cells_global()
    t = pd.concat([run_env('brazil', br), run_env('global', gl)], ignore_index=True)
    d = degradation(t)

    print('\n' + '=' * 118)
    print('what predicts the error on the test half')
    print('  brazil')
    sig = [signals('brazil', br)]
    print('  global')
    sig.append(signals('global', gl))
    sig = pd.concat(sig, ignore_index=True)

    fam = pd.concat([per_family('brazil', br, 'R1', 'points'),
                     per_family('global', gl, 'R1', 'points'),
                     per_family('brazil', br, 'R0', 'points')], ignore_index=True)

    nv = pd.DataFrame([naive('brazil', br), naive('global', gl)])
    print('\n  a rule that accepts on a covariate instead, out of sample')
    print('  %-8s %-40s %7s %9s %9s %7s'
          % ('env', 'rule', 'cov%', 'acc|e|pt', 'gain pt%', 'acc w5%'))
    for r in nv.itertuples():
        print('  %-8s %-40s %7.1f %9s %9.1f %7.1f'
              % (r.env, r.rule, 100 * r.cov, f2(r.med_abs_acc), 100 * r.gain_pts,
                 100 * r.w5_acc))

    print('\n' + '=' * 118)
    print('degradation on units the rule was not calibrated on '
          '(out-of-sample minus in-sample, same half)')
    print('  %-8s %-8s %-5s %-4s %-8s %8s %8s %9s %9s %9s'
          % ('env', 'split', 'dir', 'rule', 'scale', 'd_cov pp', 'd_med%', 'd_gain pp',
             'ins gain', 'oos gain'))
    for r in d.itertuples():
        print('  %-8s %-8s %-5s %-4s %-8s %8.1f %8s %9.1f %9.1f %9.1f'
              % (r.env, r.split, r.direction, r.rule, r.scale, r.d_cov, f2(r.d_med_pct),
                 r.d_gain, r.ins_gain, r.oos_gain))

    summ = (d.groupby(['env', 'split', 'rule', 'scale'])
            .agg(cov=('oos_cov', 'mean'), dcov=('d_cov', 'mean'),
                 m_in=('ins_med_abs', 'mean'), m_out=('oos_med_abs', 'mean'),
                 w_in=('ins_w5', 'mean'), w_out=('oos_w5', 'mean'),
                 g_in=('ins_gain_pts', 'mean'), g_out=('oos_gain_pts', 'mean'),
                 dg=('d_gain_pts', 'mean'), dw5=('d_w5', 'mean'),
                 gr_in=('ins_gain', 'mean'), gr_out=('oos_gain', 'mean'),
                 dgr=('d_gain', 'mean')).reset_index())
    print('\n  mean over the two directions: the paper\'s measures, in-sample against '
          'held-out units')
    print('  %-8s %-8s %-4s %-8s %8s %9s %9s %9s %8s %8s %9s %9s %8s'
          % ('env', 'split', 'rule', 'scale', 'cov% oos', 'med|e| in', 'med|e| out',
             'change %', 'w5 in%', 'w5 out%', 'gain pt in', 'gain pt out', 'd_gain'))
    for r in summ.itertuples():
        print('  %-8s %-8s %-4s %-8s %8.1f %9s %9s %9s %8.1f %8.1f %9.1f %9.1f %+8.1f'
              % (r.env, r.split, r.rule, r.scale, r.cov, f2(r.m_in), f2(r.m_out),
                 f2(100 * (r.m_out / r.m_in - 1)), r.w_in, r.w_out, r.g_in, r.g_out, r.dg))

    print('\n' + '=' * 118)
    print('the same test over twenty random assignments of units to halves')
    print('  %-8s %-4s %-8s %8s %8s %10s %10s %10s %10s %10s'
          % ('env', 'rule', 'scale', 'gain in', 'gain out', 'd_gain mean', 'sd',
             'd_cov mean', 'd_w5 mean', 'sd'))
    sr = pd.concat([seed_robustness('brazil', br, r, s_) for r in RULES for s_ in SCALES]
                   + [seed_robustness('global', gl, r, s_) for r in RULES for s_ in SCALES],
                   ignore_index=True)
    srg = sr.groupby(['env', 'rule', 'scale']).agg(
        gi=('ins_gain', 'mean'), go=('oos_gain', 'mean'), dg=('d_gain', 'mean'),
        dg_sd=('d_gain', 'std'), dc=('d_cov', 'mean'), dw=('d_w5', 'mean'),
        dw_sd=('d_w5', 'std'), dgr=('d_gain_rel', 'mean')).reset_index()
    for r in srg.itertuples():
        print('  %-8s %-4s %-8s %8.1f %8.1f %10.2f %10.2f %10.2f %10.2f %10.2f'
              % (r.env, r.rule, r.scale, r.gi, r.go, r.dg, r.dg_sd, r.dc, r.dw, r.dw_sd))

    res = dict(
        seed_robustness=dict(rows=sr.to_dict('records'), summary=srg.to_dict('records')),
        meta=dict(seed=SEED, knn=KNN, rules=list(RULES), scales=list(SCALES),
                  brazil=dict(cells=int(len(br)), units=int(br.unit.nunique()),
                              indicators=int(br.indicator.nunique()),
                              families=sorted(br.family.unique()),
                              median_gap=float(br.gap.median())),
                  global_=dict(cells=int(len(gl)), units=int(gl.unit.nunique()),
                               indicators=int(gl.indicator.nunique()),
                               families=sorted(gl.family.unique()),
                               median_gap=float(gl.gap.median()))),
        runs=t.to_dict('records'), degradation=d.to_dict('records'),
        summary=summ.to_dict('records'), per_family=fam.to_dict('records'),
        signals=sig.to_dict('records'), naive=nv.to_dict('records'))
    json.dump(res, open(os.path.join(ROOT, 'analysis', 'unit_split_results.json'), 'w'),
              indent=1)

    L = ['# Unit-level split of the screening rule: calibration half against test half', '',
         'Generated by `analysis/unit_split.py`. Seed %d; five nearest units for the '
         'dispersion estimate; `points` is the indicator\'s own units, `relative` is per cent '
         'of the value.' % SEED, '',
         '## Every run', '',
         '| environment | split | direction | rule | scale | sample | cells | coverage % | '
         'median \\|error\\| of all cells | median \\|error\\| of accepted | accepted within '
         '5 points % | all cells within 5 points % | gain (points) % | gain (relative) % |',
         '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in t.itertuples():
        L.append('| %s | %s | %s | %s | %s | %s | %d | %.1f | %s | %s | %.1f | %.1f | %.1f '
                 '| %.1f |' % (r.env, r.split, r.direction, r.rule, r.scale, r.sample, r.n,
                               100 * r.cov, f2(r.med_abs_all), f2(r.med_abs_acc),
                               100 * r.w5_acc, 100 * r.w5_all, 100 * r.gain_pts,
                               100 * r.gain_rel))
    L += ['', '## Degradation (out-of-sample minus in-sample, same half)', '',
          '| environment | split | direction | rule | scale | coverage oos % | median '
          '\\|relative error\\| in-sample % | out-of-sample % | change % | gain in-sample pp '
          '| gain out-of-sample pp | change in gain pp | change in within-5 pp |',
          '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in d.itertuples():
        L.append('| %s | %s | %s | %s | %s | %.1f | %s | %s | %s | %.1f | %.1f | %+.1f | %+.1f |'
                 % (r.env, r.split, r.direction, r.rule, r.scale, r.oos_cov, f2(r.ins_med),
                    f2(r.oos_med), f2(r.d_med_pct), r.ins_gain, r.oos_gain, r.d_gain, r.d_w5))
    L += ['', '## The paper\'s measures, mean over the two directions', '',
          'In-sample means the rule is fitted and scored on the same units, which is the '
          'paper\'s procedure. Held-out means it is fitted on one half and scored on the '
          'other. Median errors are in points over the percentage-share cells; gain is one '
          'minus the ratio of the accepted cells\' median error to the median error of every '
          'cell in the same half.', '',
          '| environment | split | rule | scale | coverage held-out % | median \\|error\\| '
          'in-sample | held-out | change % | within 5 points in-sample % | held-out % | gain '
          'in-sample pp | held-out pp | change in gain pp | change in coverage pp |',
          '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in summ.itertuples():
        L.append('| %s | %s | %s | %s | %.1f | %s | %s | %s | %.1f | %.1f | %.1f | %.1f | %+.1f '
                 '| %+.1f |'
                 % (r.env, r.split, r.rule, r.scale, r.cov, f2(r.m_in), f2(r.m_out),
                    f2(100 * (r.m_out / r.m_in - 1)), r.w_in, r.w_out, r.g_in, r.g_out, r.dg,
                    r.dcov))
    L += ['', '## Per family, each half scored with the other half\'s parameters', '',
          '| environment | rule | scale | family | test half | cells | tolerance fitted on '
          'the other half | own tolerance | coverage % | median \\|error\\| accepted | median '
          '\\|error\\| all cells | gain % | accepted within 5 points % |',
          '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in fam.itertuples():
        acc = r.med_abs_acc if r.scale == 'points' else r.med_rel_acc
        all_ = r.med_abs_all if r.scale == 'points' else r.med_rel_all
        gain = r.gain_pts if r.scale == 'points' else r.gain_rel
        L.append('| %s | %s | %s | %s | %s | %d | %s | %s | %.1f | %s | %s | %.1f | %.1f |'
                 % (r.env, r.rule, r.scale, r.family, r.test_half, r.n, f2(r.tau_fit, 3),
                    f2(r.tau_own, 3), 100 * r.cov_oos, f2(acc), f2(all_), 100 * gain,
                    100 * r.w5_acc))
    L += ['', '## Twenty random assignments of units to halves', '',
          '| environment | rule | scale | gain in-sample pp | gain held-out pp | change in '
          'gain mean pp | s.d. | change in coverage mean pp | change in within-5 mean pp | '
          's.d. |', '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in srg.itertuples():
        L.append('| %s | %s | %s | %.1f | %.1f | %+.2f | %.2f | %+.2f | %+.2f | %.2f |'
                 % (r.env, r.rule, r.scale, r.gi, r.go, r.dg, r.dg_sd, r.dc, r.dw, r.dw_sd))
    L += ['', '## What predicts the error on the test half', '',
          '| environment | predictor | Spearman rho with \\|relative error\\| | cells |',
          '| --- | --- | --- | --- |']
    for r in sig.itertuples():
        L.append('| %s | %s | %+.3f | %d |' % (r.env, r.predictor, r.spearman_rho, r.n))
    L += ['', '## A rule that accepts on a covariate instead, out of sample', '',
          '| environment | rule | coverage % | median \\|error\\| accepted | gain % | '
          'accepted within 5 points % |', '| --- | --- | --- | --- | --- | --- |']
    for r in nv.itertuples():
        L.append('| %s | %s | %.1f | %s | %.1f | %.1f |'
                 % (r.env, r.rule, 100 * r.cov, f2(r.med_abs_acc), 100 * r.gain_pts,
                    100 * r.w5_acc))
    open(os.path.join(ROOT, 'analysis', 'unit_split_table.md'), 'w').write('\n'.join(L) + '\n')
    print('\n  headline, rule R1 on points, held out against in sample')
    for r in summ[(summ['rule'] == 'R1') & (summ['scale'] == 'points')].itertuples():
        print('    %-7s %-8s coverage %4.1f%%  median %s against %s points  gain %4.1f%% '
              'against %4.1f%%' % (r.env, r.split, r.cov, f2(r.m_out), f2(r.m_in), r.g_out,
                                   r.g_in))
    print('written analysis/unit_split_results.json and analysis/unit_split_table.md')
    return 0


if __name__ == '__main__':
    sys.exit(main())
