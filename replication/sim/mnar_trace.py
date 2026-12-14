# -*- coding: utf-8 -*-
"""MNAR on the harness of trace.py (the one behind Table 15).

Same 120 cities, same 62 indicators, same arms and same composite; the only change is how
the hidden set is drawn. k=0 keeps the random draw of trace.py and reproduces its numbers;
k>0 weights each indicator by exp(-k * z) on its standardised score, so the weaker the
indicator, the more likely it is hidden.
"""
import sys, collections
import numpy as np
import trace as TR

INDS = TR.INDS
SHARES = (0.1, 0.2, 0.3, 0.4, 0.5)   # the full loop of trace.py, so k=0 draws identically
REPORT = (0.3, 0.5)


def pick(scores, codes, p, k, rng):
    n = int(round(p * len(codes)))
    if k == 0:
        idx = rng.choice(len(INDS), size=n, replace=False)
        return set(INDS[i]['code'] for i in idx)
    # weight every indicator of the pool: scored ones by their standardised score, the rest at
    # the mean, so the number hidden stays p * 62 and the draw stays comparable with k=0
    pool = list(codes)
    v = np.array([scores[c] if scores.get(c) is not None else np.nan for c in pool], dtype=float)
    mu = np.nanmean(v); sd = np.nanstd(v) or 1.0
    z = np.where(np.isnan(v), 0.0, (v - mu) / sd)
    g = rng.gumbel(size=len(pool))
    order = np.argsort(-(-k * z + g))
    return set(pool[j] for j in order[:n])


def one_rep(seed, k, restrict=False):
    rng = np.random.default_rng(seed)
    truth = {}; obs = {}; sc_full = {}
    for ind in INDS:
        v = TR.series(ind, rng); dy = TR.doc_years(ind, rng); oy = TR.YEARS[dy]; ov = v[dy]
        T = 2024; iT = int(np.where(TR.YEARS == T)[0][0])
        truth[ind['code']] = float(v[iT])
        keep = oy != T; obs[ind['code']] = (oy[keep], ov[keep])
        sc_full[ind['code']] = TR.score(float(v[iT]), ind)
    inds = INDS
    if restrict:
        inds = [i for i in INDS if sc_full.get(i['code']) is not None and 5 <= sc_full[i['code']] <= 95]
        if len(inds) < 20:
            return []
    codes = [i['code'] for i in inds]
    sub_sc = {c: sc_full[c] for c in codes}
    cpi_true, dims_true = TR.aggregate(sub_sc, inds)
    out = []
    for p in SHARES:
        hs = pick(sc_full, codes, p, k, rng)
        for arm in ('recover', 'empty', 'carry'):
            sc = {c: sc_full[c] for c in codes}
            for ind in inds:
                c = ind['code']
                if c not in hs:
                    continue
                oy, ov = obs[c]
                if len(oy) < 2:
                    sc[c] = None; continue
                if arm == 'empty':
                    sc[c] = None; continue
                if arm == 'carry':
                    e, _ = TR.estimate(oy, ov, 2024, 'carry')
                else:
                    best, err = TR.loo_best(oy, ov)
                    if err is None or err * 100 > 15:
                        sc[c] = None; continue
                    e, _ = TR.estimate(oy, ov, 2024, best)
                sc[c] = TR.score(e, ind) if e and e > 0 else None
            cpi, _ = TR.aggregate(sc, inds)
            out.append(dict(p=p, arm=arm, err=(abs(cpi - cpi_true) if cpi is not None else None)))
    return out


def run(k, restrict=False, reps=120):
    rows = []
    for s in range(reps):
        rows += one_rep(s, k, restrict)
    by = collections.defaultdict(list)
    for r in rows:
        if r['err'] is not None:
            by[(r['p'], r['arm'])].append(r['err'])
    res = {}
    for p in REPORT:
        if not by[(p, 'recover')] or not by[(p, 'empty')]:
            res[p] = dict(rec_median=float('nan'), rec_iqr=(float('nan'),) * 2,
                          emp_median=float('nan'), emp_iqr=(float('nan'),) * 2, beats=float('nan'), n=0)
            continue
        rec = np.array(by[(p, 'recover')]); emp = np.array(by[(p, 'empty')])
        res[p] = dict(rec_median=float(np.median(rec)), rec_iqr=(float(np.percentile(rec, 25)), float(np.percentile(rec, 75))),
                      emp_median=float(np.median(emp)), emp_iqr=(float(np.percentile(emp, 25)), float(np.percentile(emp, 75))),
                      beats=float((rec < emp).mean()), n=len(rec))
    return res


if __name__ == '__main__':
    restrict = 'restrict' in sys.argv
    for k in (0.0, 0.5, 1.0, 2.0):
        r = run(k, restrict)
        print('k=%.1f%s  ' % (k, ' (5-95 only)' if restrict else '') +
              '  '.join('%.0f%%: recover %.2f (%.2f-%.2f) empty %.2f (%.2f-%.2f) beats %.0f%%'
                        % (100 * p, v['rec_median'], v['rec_iqr'][0], v['rec_iqr'][1],
                           v['emp_median'], v['emp_iqr'][0], v['emp_iqr'][1], 100 * v['beats'])
                        for p, v in r.items()), flush=True)
