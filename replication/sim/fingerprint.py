import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""v5: behaviour fingerprints per indicator, families extracted from the measurement.
The experiment is run on the indicator itself (its own printed rule, transform and
benchmark); the families are read off the measured behaviour, not assumed."""
import numpy as np, json, collections, re, itertools
import openpyxl
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import pdist
from sim2 import RULES, TRANSFORMS, BENCH, TF, YEARS, TARGETS, DENSITY, estimate, score, documented
from run_experiment import params

RNGSEED = 20261213
REPS = 200

FAM_EN = {
 'نسب من كل':'shares of a whole',
 'نسب تغطية':'coverage shares',
 'كثافات':'densities',
 'معدلات حدثية':'event rates',
 'أنصبة فردية':'per-capita shares',
 'مؤشرات مركبة ومعاملات':'composite indices',
 'مستويات القياس':'measurement levels',
 'نسب بين كميتين مختلفتين':'ratios between two quantities',
 'متوسطات ديموغرافية ودخلية':'demographic and income averages',
 'مؤسسية وإجرائية':'institutional and procedural',
 'وصول وزمن':'access and time',
 'أعداد مطلقة':'absolute counts',
}
MECH_EN = {
 'سجلات إدارية ومرافق':'administrative records',
 'مسوح اقتصادية وأسرية':'household surveys',
 'تعدادات':'censuses',
 'تحليل مكاني':'spatial analysis',
 'حسابات وطنية':'national accounts',
 'قياسات فنية':'technical measurement',
 'إحصاءات حيوية':'vital statistics',
 'حسابات مالية محلية':'local financial accounts',
 'مسوح تنقل':'transport surveys',
 'تقييم مؤسسي':'institutional assessment',
}
RULE_EN = {'2.1':'2.1 linear direct','2.2':'2.2 linear reversed','1.1':'1.1 none',
           '3':'3 minimum target','5':'5 single target','4':'4 maximum target'}
TF_EN = {'لا يوجد':'none','ln':'ln','جذر رابع (⁴√)':'root4','جذر خامس (⁵√)':'root5','جذر تربيعي (√)':'root2'}


def num(s):
    return float(s.replace(',', ''))


def parse_bench(txt, rule):
    t = str(txt or '')
    if rule.startswith('1.1'):
        return None
    if rule[0] in '345':
        m = re.search(r'([0-9][0-9,\.]*)', t)
        return num(m.group(1)) if m else None
    lo = re.search(r'(?:Min|من)\s*([0-9][0-9,\.]*)', t)
    hi = re.search(r'(?:Max|إلى|إلي)\s*([0-9][0-9,\.]*)', t)
    if lo and hi:
        a, b = sorted((num(lo.group(1)), num(hi.group(1))))
        return (a if a > 0 else b * 0.01, b)
    nums = re.findall(r'[0-9][0-9,\.]*', t)
    if len(nums) >= 2:
        a, b = sorted((num(nums[0]), num(nums[1])))
        return (a if a > 0 else b * 0.01, b)
    return None


def eff_bench(sp, level):
    """benchmark used for scoring: the printed one, or a reference range where the
    metadata prints none (threefold range around the level, or the level itself as target)"""
    if sp['bench'] is not None:
        return sp['bench']
    if sp['rule'][0] in '345':
        return level
    if sp['rule'].startswith('1.1'):
        return None
    return (level / 3.0, level * 3.0)


def specs():
    wb = openpyxl.load_workbook(os.path.join(BASE, '..', 'data', 'CPI_62_V2_Ladder_v5-1ee71d2f.xlsx'), data_only=True)
    ws = wb['V2_ladder_62']
    out = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        code = str(r[1]).strip()
        fam_ar = re.sub(r'\s*\[.*', '', str(r[4])).strip()
        fam = FAM_EN[fam_ar]
        mech = MECH_EN[str(r[3]).strip()]
        rule_ar = str(r[6])
        m = re.search(r'([0-9]\.[0-9])', rule_ar)
        key = m.group(1) if m else rule_ar.strip()[0]
        rule = RULE_EN[key]
        tf = TF_EN[str(r[7]).strip()]
        bench = parse_bench(r[8], rule)
        out.append(dict(code=code, fam=fam, mech=mech, rule=rule, tf=tf, bench=bench))
    return out


def one_series(sp, rng):
    p = params(sp['fam'])
    mu = float(np.clip(p['mu'], -0.08, 0.08)); sd = float(p['sd']); phi = float(p['phi'])
    n = len(YEARS); d = np.zeros(n)
    eps = rng.normal(0, sd * np.sqrt(max(1e-9, 1 - phi ** 2)), n)
    for t in range(1, n):
        d[t] = phi * d[t - 1] + eps[t]
    v = np.exp(np.log(1.0) + mu * (YEARS - YEARS[0]) + d)
    i14 = int(np.where(YEARS == 2014)[0][0])
    v = v * (1.0 / v[i14])
    # place the 2014 value inside the printed benchmark where one exists
    b = sp['bench']
    if b is None:
        level = float(np.exp(rng.uniform(np.log(0.5), np.log(5000))))
    elif sp['rule'][0] in '345':
        level = float(b * rng.uniform(0.55, 1.6))
    else:
        lo, hi = b
        level = float(np.exp(rng.uniform(np.log(max(lo * 1.02, 1e-6)), np.log(hi * 0.98))))
    v = v * (level / v[i14])
    return v, level


def sensitivity(sp, truth, eff):
    """points of standardised score per 10 per cent error in the raw value"""
    st = score(truth, sp['rule'], sp['tf'], eff)
    if st is None:
        return np.nan
    up = score(truth * 1.10, sp['rule'], sp['tf'], eff)
    dn = score(truth * 0.90, sp['rule'], sp['tf'], eff)
    if up is None or dn is None:
        return np.nan
    return float((abs(up - st) + abs(dn - st)) / 2.0)


def run(reps=REPS):
    sps = specs()
    rows = []
    sens = collections.defaultdict(list)
    rng = np.random.default_rng(RNGSEED)
    for i, sp in enumerate(sps):
        for rep in range(reps):
            v, level = one_series(sp, rng)
            eff = eff_bench(sp, level)
            for dens, (step, miss) in DENSITY.items():
                doc = documented(dict(), rng, dens)
                if len(doc) < 2:
                    continue
                oy, ov = YEARS[doc], v[doc]
                for T in TARGETS:
                    ti = int(np.where(YEARS == T)[0][0])
                    truth = float(v[ti])
                    if truth <= 0:
                        continue
                    s = sensitivity(sp, truth, eff)
                    if np.isfinite(s):
                        sens[i].append(s)
                    keep = oy != T
                    y2, v2 = oy[keep], ov[keep]
                    if len(y2) < 2:
                        continue
                    st = score(truth, sp['rule'], sp['tf'], eff)
                    internal = None
                    if len(y2) >= 3:
                        ee = {m: [] for m in ('carry', 'interp', 'growth')}
                        for kk in range(len(y2)):
                            yy = np.delete(y2, kk); vv = np.delete(v2, kk)
                            for m in ee:
                                est, _g = estimate(yy, vv, y2[kk], m)
                                if est and est > 0:
                                    ee[m].append(abs(est - v2[kk]) / v2[kk])
                        mm = {m: (float(np.median(v)) if v else np.inf) for m, v in ee.items()}
                        internal = min(mm, key=mm.get)
                    for meth in ('carry', 'interp', 'growth'):
                        e, g = estimate(y2, v2, T, meth)
                        if e is None or e <= 0:
                            continue
                        se = score(e, sp['rule'], sp['tf'], eff)
                        rows.append(dict(i=i, dens=dens, T=T, gap=int(g), method=meth,
                                         rel=abs(e - truth) / truth * 100,
                                         score_err=(abs(se - st) if (se is not None and st is not None) else None),
                                         internal=internal, rep=rep, n_doc=len(y2)))
    return sps, rows, {i: float(np.median(v)) for i, v in sens.items()}


def fingerprint(sps, rows, sens, ref_dens='5-yearly'):
    by = collections.defaultdict(list)
    for r in rows:
        by[(r['i'], r['dens'], r['method'], r['gap'])].append(r['rel'])
    med = {k: float(np.median(v)) for k, v in by.items()}
    fp = {}
    for i, sp in enumerate(sps):
        # decay slope: log median rel error against log gap, for the method that wins
        per_method = {}
        for m in ('carry', 'interp', 'growth'):
            pts = [(g, med[(i, d, m, g)]) for d in DENSITY for g in range(1, 11)
                   if (i, d, m, g) in med and med[(i, d, m, g)] > 0]
            agg = collections.defaultdict(list)
            for g, val in pts:
                agg[g].append(val)
            pts = sorted((g, float(np.median(v))) for g, v in agg.items())
            if len(pts) >= 3:
                x = np.log([p[0] for p in pts]); y = np.log([p[1] for p in pts])
                per_method[m] = float(np.polyfit(x, y, 1)[0])
        if not per_method:
            continue
        # winner: lowest median error over all reference-base cells
        tot = {}
        for m in ('carry', 'interp', 'growth'):
            vals = [med[(i, ref_dens, m, g)] for g in range(0, 11) if (i, ref_dens, m, g) in med]
            if not vals:
                vals = [med[(i, d, m, g)] for d in DENSITY for g in range(0, 11) if (i, d, m, g) in med]
            tot[m] = float(np.mean(vals)) if vals else np.inf
        win = min(tot, key=tot.get)
        # win share across every (density, gap) cell of the indicator
        cells = collections.defaultdict(dict)
        for (j, d, m, g), val in med.items():
            if j == i:
                cells[(d, g)][m] = val
        wins = collections.Counter(min(c, key=c.get) for c in cells.values() if c)
        n = sum(wins.values()) or 1
        lvl = med.get((i, ref_dens, win, 3), med.get((i, ref_dens, win, 2), np.nan))
        fp[i] = dict(code=sp['code'], fam=sp['fam'], mech=sp['mech'], rule=sp['rule'], tf=sp['tf'],
                     decay=float(np.median(list(per_method.values()))),
                     decay_win=per_method.get(win, np.nan),
                     win=win, share={m: wins[m] / n for m in ('carry', 'interp', 'growth')},
                     level=float(lvl) if np.isfinite(lvl) else float(np.nanmedian(list(tot.values()))),
                     sens=sens.get(i, np.nan),
                     err={m: tot[m] for m in tot})
    return fp, med


def main():
    sps, rows, sens = run()
    fp, med = fingerprint(sps, rows, sens)
    idx = sorted(fp)
    X = np.array([[np.log(max(fp[i]['decay'], 1e-3)), np.log(max(fp[i]['level'], 1e-3)),
                   np.log(max(fp[i]['sens'], 1e-3)), fp[i]['share']['interp']] for i in idx])
    Z = linkage(X, 'ward')
    from scipy.cluster.hierarchy import cophenet
    coph, _ = cophenet(Z, pdist(X))
    out = dict(n=len(idx), cophenet=float(coph), clusters={}, fp={str(i): fp[i] for i in idx})
    for k in range(3, 9):
        lab = fcluster(Z, k, 'maxclust')
        out['clusters'][k] = [int(x) for x in lab]
        out.setdefault('sizes', {})[k] = collections.Counter(lab.tolist())
    json.dump(out, open(os.path.join(BASE, 'fp.json'), 'w'), default=str)
    print('indicators', len(idx), 'cophenet', round(coph, 3))
    for k in range(3, 9):
        print('k=%d sizes' % k, sorted(collections.Counter(out['clusters'][k]).values(), reverse=True))
    # describe k=5
    for k in (4, 5, 6):
        lab = np.array(out['clusters'][k])
        print('=== k', k)
        for c in sorted(set(lab)):
            mem = [idx[j] for j in range(len(idx)) if lab[j] == c]
            wins = collections.Counter(fp[i]['win'] for i in mem)
            fams = collections.Counter(fp[i]['fam'] for i in mem)
            print(' cluster %d n=%d win=%s decay=%.2f level=%.1f sens=%.1f topfam=%s' % (
                c, len(mem), dict(wins),
                np.median([fp[i]['decay'] for i in mem]),
                np.median([fp[i]['level'] for i in mem]),
                np.median([fp[i]['sens'] for i in mem]),
                fams.most_common(2)))


if __name__ == '__main__':
    main()
