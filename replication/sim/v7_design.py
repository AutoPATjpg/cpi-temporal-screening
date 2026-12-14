import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""v7 design experiments.
1 definitional substitutes with a shared bias inside (dimension, mechanism)
2 correlated errors inside the same group: does cancellation survive?
3 realistic masking: whole dimensions and sources missing, against random masking
4 the measured outcome as a decision: rank inversion and band change
5 a second, perturbed calibration as a robustness check
6 cell counts for the decision table

The composite experiments place each indicator in the middle of its printed range so
that no score sits at a censoring bound; the raw-error results of the earlier sections
are measured before aggregation and are not affected by this choice.
"""
import numpy as np, json, collections
import fingerprint as F
from sim2 import estimate, score, documented, YEARS, TARGETS, DENSITY, TF

DIM = {'P': 'Productivity', 'ID': 'Infrastructure', 'QOL': 'Quality of life',
       'ESI': 'Equity', 'ES': 'Environment', 'UGL': 'Governance'}
METHODS = ('carry', 'interp', 'growth')
BIAS_M = 8.0
BIAS_SD = 4.0


def dim_of(code):
    for k in ('ESI', 'ES', 'QOL', 'ID', 'UGL', 'P'):
        if code.startswith(k):
            return DIM[k]
    return 'other'


def ar1(rng, n, sd, phi):
    d = np.zeros(n)
    eps = rng.normal(0, sd * np.sqrt(max(1e-9, 1 - phi ** 2)), n)
    for t in range(1, n):
        d[t] = phi * d[t - 1] + eps[t]
    return d


def place(sp, u, rng):
    """value that scores at position u (0-1) on the printed rule, avoiding the bounds"""
    rule, tf, b = sp['rule'], sp['tf'], sp['bench']
    f = TF[tf]
    if rule.startswith('1.1'):
        return 100.0 * u
    if rule[0] in '345':
        T = b if b is not None else 1.0
        if rule.startswith('3'):
            return T * (0.60 + 0.35 * u)
        if rule.startswith('4'):
            return T * (1.05 + 0.55 * (1 - u))
        return T * (1 + (0.05 + 0.30 * (1 - u)))
    lo, hi = b if b is not None else (1.0, 9.0)
    a, c = float(f(lo)), float(f(hi))
    xt = a + u * (c - a)
    if tf == 'none':
        return xt
    if tf == 'ln':
        return float(np.exp(xt))
    if tf == 'root4':
        return float(xt ** 4)
    if tf == 'root5':
        return float(xt ** 5)
    if tf == 'root2':
        return float(xt ** 2)
    return xt


def build_city(sps, rng, lam=0.0, cal=None, lam_city=0.0):
    groups = {}
    for i, sp in enumerate(sps):
        groups.setdefault((dim_of(sp['code']), sp['mech']), []).append(i)
    n = len(YEARS)
    common = {}
    city = ar1(rng, n, 0.10, 0.70)
    for g in groups:
        p = F.params(sps[groups[g][0]]['fam'])
        sd, phi = float(p['sd']), float(p['phi'])
        if cal:
            sd *= cal['sd']; phi = min(0.95, phi * cal['phi'])
        common[g] = ar1(rng, n, sd, phi)
    V = np.zeros((len(sps), n)); level = {}
    for i, sp in enumerate(sps):
        g = (dim_of(sp['code']), sp['mech'])
        p = F.params(sp['fam'])
        sd, phi = float(p['sd']), float(p['phi'])
        if cal:
            sd *= cal['sd']; phi = min(0.95, phi * cal['phi'])
        u = ar1(rng, n, sd, phi)
        d = lam_city * city + np.sqrt(max(0.0, 1 - lam_city ** 2)) * (lam * common[g] + np.sqrt(max(0.0, 1 - lam ** 2)) * u)
        mu = float(np.clip(p['mu'], -0.08, 0.08))
        if cal:
            mu *= cal['mu']
        v = np.exp(mu * (YEARS - YEARS[0]) + d)
        i14 = int(np.where(YEARS == 2014)[0][0])
        v = v / v[i14]
        lev = place(sp, float(rng.uniform(0.15, 0.85)), rng)
        V[i] = v * lev
        level[i] = lev
    return V, level, groups


def scores_of(sps, vals, level):
    sc = {}
    for i, sp in enumerate(sps):
        s = score(float(vals[i]), sp['rule'], sp['tf'], F.eff_bench(sp, level[i]))
        if s is not None:
            sc[i] = s
    return sc


def composite_scores(sps, sc):
    by = collections.defaultdict(list)
    for i, s in sc.items():
        by[dim_of(sps[i]['code'])].append(s)
    dims = {d: float(np.mean(v)) for d, v in by.items() if v}
    return float(np.mean(list(dims.values()))), dims


def composite(sps, vals, level):
    return composite_scores(sps, scores_of(sps, vals, level))


def band(x):
    return int(x // 10)


def recover(sps, V, doc, T, pick, method='carry'):
    oy = YEARS[doc]; keep = oy != T
    est = {}
    for i in pick:
        ov = V[i][doc]
        e, g = estimate(oy[keep], ov[keep], T, method)
        est[int(i)] = e if (e and e > 0) else None
    return est


def one_city(sps, rng, lam, cal, lam_city=0.0):
    V, level, groups = build_city(sps, rng, lam=lam, cal=cal, lam_city=lam_city)
    T = TARGETS[int(rng.integers(0, 2))]
    ti = int(np.where(YEARS == T)[0][0])
    return V, level, groups, T, ti


def run(reps=200, lam=0.0, cal=None, seed=7, lam_city=0.0):
    sps = F.specs()
    rng = np.random.default_rng(seed)
    dims = sorted({dim_of(sp['code']) for sp in sps})
    out = collections.defaultdict(list)
    for rep in range(reps):
        V, level, groups, T, ti = one_city(sps, rng, lam, cal, lam_city)
        truth = V[:, ti]
        c_true, _ = composite(sps, truth, level)
        doc = documented({}, rng, '5-yearly')
        if len(doc) < 3:
            continue
        # city B for the decision experiments: an independent draw
        VB, levelB, groupsB, TB, tiB = one_city(sps, rng, lam, cal, lam_city)
        truthB = VB[:, tiB]
        c_trueB, _ = composite(sps, truthB, levelB)
        for share in (0.10, 0.30, 0.50):
            k = int(round(share * len(sps)))
            pick = rng.choice(len(sps), k, replace=False)
            # temporal recovery
            est = truth.copy()
            rec = recover(sps, V, doc, T, pick, 'carry')
            for i, e in rec.items():
                if e is not None:
                    est[i] = e
            c_t, _ = composite(sps, est, level)
            out['temporal'].append((share, c_t - c_true))
            # definitional substitute, shared bias inside the group
            sc_t = scores_of(sps, truth, level)
            bias = {d: rng.normal(BIAS_M, BIAS_SD) for d in dims}
            sc_d = dict(sc_t)
            for i in pick:
                sc_d[i] = float(np.clip(sc_t[i] + bias[dim_of(sps[i]['code'])] + rng.normal(0, 3.0), 0, 100))
            c_d, _ = composite_scores(sps, sc_d)
            out['definitional'].append((share, c_d - c_true))
            # left empty: the indicator drops out of its dimension
            keep_idx = [i for i in range(len(sps)) if i not in set(pick.tolist())]
            sc = {}
            for i in keep_idx:
                s = score(float(truth[i]), sps[i]['rule'], sps[i]['tf'], F.eff_bench(sps[i], level[i]))
                if s is not None:
                    sc[i] = s
            by = collections.defaultdict(list)
            for i, s in sc.items():
                by[dim_of(sps[i]['code'])].append(s)
            c_e = float(np.mean([np.mean(v) for v in by.values() if v]))
            out['empty'].append((share, c_e - c_true))
            # decision outcomes at 30 per cent
            if abs(share - 0.30) < 1e-9:
                estB = truthB.copy()
                recB = recover(sps, VB, doc, TB, pick, 'carry')
                for i, e in recB.items():
                    if e is not None:
                        estB[i] = e
                c_tB, _ = composite(sps, estB, levelB)
                out['decision'].append((c_trueB - c_true, c_tB - c_t))
                out['band'].append((abs(c_true - 10 * round(c_true / 10)), abs(c_trueB - 10 * round(c_trueB / 10)),
                                    band(c_t) != band(c_true), band(c_tB) != band(c_trueB)))
                estdB = truthB.copy()
                scB = scores_of(sps, truthB, levelB)
                biasB = {d: rng.normal(BIAS_M, BIAS_SD) for d in dims}
                scdB = dict(scB)
                for i in pick:
                    scdB[i] = float(np.clip(scB[i] + biasB[dim_of(sps[i]['code'])] + rng.normal(0, 3.0), 0, 100))
                c_dB, _ = composite_scores(sps, scdB)
                out['decision_def'].append((c_trueB - c_true, c_dB - c_d))
        # block masking: two whole dimensions
        hide = set(dims[:2]) if rep % 2 == 0 else set(dims[2:4])
        idx = [i for i, sp in enumerate(sps) if dim_of(sp['code']) in hide]
        est_b = truth.copy()
        rec = recover(sps, V, doc, T, idx, 'carry')
        for i, e in rec.items():
            if e is not None:
                est_b[i] = e
        c_b, _ = composite(sps, est_b, level)
        out['block'].append((len(idx) / len(sps), c_b - c_true))
        sc_tb = scores_of(sps, truth, level)
        bd = {d: rng.normal(BIAS_M, BIAS_SD) for d in dims}
        sc_db = dict(sc_tb)
        for i in idx:
            sc_db[i] = float(np.clip(sc_tb[i] + bd[dim_of(sps[i]['code'])] + rng.normal(0, 3.0), 0, 100))
        c_db, _ = composite_scores(sps, sc_db)
        out['block_def'].append((len(idx) / len(sps), c_db - c_true))
        out['block_share'].append(len(idx) / len(sps))
    return out


def stats(v):
    a = np.abs(np.array(v))
    return dict(median=float(np.median(a)), p90=float(np.percentile(a, 90)),
                over5=float(np.mean(a > 5)), over10=float(np.mean(a > 10)), n=len(a))


def summarise(out):
    res = {}
    for key in ('temporal', 'definitional', 'empty'):
        for share in (0.10, 0.30, 0.50):
            v = [x[1] for x in out[key] if abs(x[0] - share) < 1e-9]
            if v:
                res['%s_%d' % (key, int(share * 100))] = stats(v)
    res['block'] = stats([x[1] for x in out['block']])
    res['block_def'] = stats([x[1] for x in out['block_def']])
    res['block_share'] = float(np.mean(out['block_share']))
    d = np.array(out['decision'])
    dd = np.array(out['decision_def'])
    dec = {}
    for lo, hi, lab in ((0, 1, 'under 1'), (1, 2, '1 to 2'), (2, 5, '2 to 5'), (5, 99, 'over 5')):
        m = (np.abs(d[:, 0]) >= lo) & (np.abs(d[:, 0]) < hi)
        if m.sum() >= 10:
            est = d[m, 1]
            inv = np.sign(est) != np.sign(d[m, 0])
            dec[lab] = dict(n=int(m.sum()), inversion=float(inv.mean()),
                            median_gap=float(np.median(np.abs(d[m, 0]))))
    res['rank'] = dec
    decd = {}
    for lo, hi, lab in ((0, 1, 'under 1'), (1, 2, '1 to 2'), (2, 5, '2 to 5'), (5, 99, 'over 5')):
        m = (np.abs(dd[:, 0]) >= lo) & (np.abs(dd[:, 0]) < hi)
        if m.sum() >= 10:
            est = dd[m, 1]
            decd[lab] = dict(n=int(m.sum()), inversion=float((np.sign(est) != np.sign(dd[m, 0])).mean()))
    res['rank_definitional'] = decd
    b = np.array([(x[0], x[1], int(x[2]), int(x[3])) for x in out['band']])
    res['band'] = dict(rate=float((b[:, 2].sum() + b[:, 3].sum()) / (2 * len(b))),
                       near=float(b[b[:, 0] < 2][:, 2].mean()) if (b[:, 0] < 2).any() else None,
                       far=float(b[b[:, 0] >= 3][:, 2].mean()) if (b[:, 0] >= 3).any() else None,
                       n=int(len(b)))
    return res


if __name__ == '__main__':
    allout = {}
    grid = [('independent', 0.0, 0.0, None), ('correlated in group', 0.6, 0.0, None),
            ('correlated across the city', 0.0, 0.6, None), ('both', 0.6, 0.6, None)]
    for name, lg, lc, cal in grid:
        o = run(reps=200, lam=lg, lam_city=lc, cal=cal, seed=301 + int(lg * 10) + int(lc * 10))
        st = summarise(o)
        allout[name] = st
        print('== %s' % name)
        for k in ('temporal_30', 'temporal_50', 'definitional_30', 'definitional_50', 'empty_30', 'block', 'block_def'):
            r = st[k]
            print('   %-16s median %5.2f p90 %5.2f P(>5) %4.1f%%' % (k, r['median'], r['p90'], 100 * r['over5']))
        print('   rank', {k: '%.0f%%/%d' % (100 * v['inversion'], v['n']) for k, v in st['rank'].items()})
        print('   band %.1f%% near %.0f%% far %.0f%%' % (100 * st['band']['rate'],
              100 * (st['band']['near'] or 0), 100 * (st['band']['far'] or 0)))
    for name, cal in (('perturbed calibration', dict(sd=1.3, phi=1.3, mu=1.5)),):
        o = run(reps=200, lam=0.6, lam_city=0.0, cal=cal, seed=777)
        st = summarise(o); allout[name] = st
        print('== %s' % name)
        for k in ('temporal_30', 'definitional_30', 'empty_30', 'block', 'block_def'):
            r = st[k]; print('   %-16s median %5.2f P(>5) %4.1f%%' % (k, r['median'], 100 * r['over5']))
        print('   band %.1f%%' % (100 * st['band']['rate']))
    json.dump(allout, open(os.path.join(BASE, 'v7_design.json'), 'w'), indent=1)
    print('saved v7_design.json')
