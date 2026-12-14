# -*- coding: utf-8 -*-
"""Is the MNAR result a bound artefact? Per hidden cell, the score error of the recovered
value, split by whether the true score sits within 5 points of 0 or 100.

    from mnar_cells import cells
    interior, bound = cells(2.0)
"""
import numpy as np
import trace as TR
import mnar_trace as M


def cells(k, reps=120):
    interior = []
    bound = []
    for s in range(reps):
        rng = np.random.default_rng(s)
        sc_full = {}
        obs = {}
        for ind in TR.INDS:
            v = TR.series(ind, rng); dy = TR.doc_years(ind, rng); oy = TR.YEARS[dy]; ov = v[dy]
            T = 2024; iT = int(np.where(TR.YEARS == T)[0][0])
            keep = oy != T; obs[ind['code']] = (oy[keep], ov[keep])
            sc_full[ind['code']] = TR.score(float(v[iT]), ind)
        codes = [i['code'] for i in TR.INDS]
        for p in (0.1, 0.2, 0.3, 0.4, 0.5):
            hs = M.pick(sc_full, codes, p, k, rng)
            if abs(p - 0.3) > 1e-9:
                continue
            for ind in TR.INDS:
                c = ind['code']
                if c not in hs or sc_full.get(c) is None:
                    continue
                oy, ov = obs[c]
                if len(oy) < 2:
                    continue
                best, err = TR.loo_best(oy, ov)
                if err is None or err * 100 > 15:
                    continue
                e, _ = TR.estimate(oy, ov, 2024, best)
                se = TR.score(e, ind) if e and e > 0 else None
                if se is None:
                    continue
                d = abs(se - sc_full[c])
                (bound if (sc_full[c] <= 5 or sc_full[c] >= 95) else interior).append(d)
    return interior, bound


if __name__ == '__main__':
    for k in (0.0, 0.5, 1.0, 2.0):
        interior, bound = cells(k)
        print('k=%.1f  interior cells %4d median %.1f  |  bound cells %4d median %.1f  (share at bound %.0f%%)'
              % (k, len(interior), np.median(interior), len(bound), np.median(bound) if bound else float('nan'),
                 100 * len(bound) / max(1, len(bound) + len(interior))), flush=True)
