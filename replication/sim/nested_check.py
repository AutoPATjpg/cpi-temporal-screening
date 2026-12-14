import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""Nested (leave-one-indicator-out) check of the recovered behavioural families.

The families of section 4.4 are a ward clustering of the error signature of all 62
indicators. In the evaluation of section 4.5 an indicator is hidden and its family is
asked which method wins, so the indicator's own signature took part in forming the
family it is then judged by. This script re-forms the clustering with each indicator
removed, places the held-out indicator by the nearest centroid (and, separately, by
its nearest neighbour), and asks whether the recommendation changes.
"""
import pickle, collections, json
import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster

METHODS = ('carry', 'interp', 'growth')
BANDS = [(0, 2, '0-2'), (3, 5, '3-5'), (6, 10, '6-10')]
DENS = ('annual', '3-yearly', '5-yearly', '10-yearly')


def band(g):
    for lo, hi, name in BANDS:
        if lo <= g <= hi:
            return name
    return '6-10'


def adjusted_rand_score(a, b):
    a = list(a); b = list(b)
    ua = {v: i for i, v in enumerate(sorted(set(a)))}
    ub = {v: i for i, v in enumerate(sorted(set(b)))}
    tab = np.zeros((len(ua), len(ub)))
    for x, y in zip(a, b):
        tab[ua[x], ub[y]] += 1
    c2 = lambda x: x * (x - 1) / 2.0
    s_ij = sum(c2(v) for v in tab.flatten()); s_a = sum(c2(v) for v in tab.sum(1))
    s_b = sum(c2(v) for v in tab.sum(0)); n = c2(len(a))
    exp = s_a * s_b / n if n else 0.0; mx = 0.5 * (s_a + s_b)
    return float((s_ij - exp) / (mx - exp)) if mx != exp else 1.0


def silhouette(X, labels):
    X = np.asarray(X); labels = np.asarray(labels); u = sorted(set(labels.tolist()))
    if len(u) < 2:
        return 0.0
    D = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(-1)); s = []
    for i in range(len(X)):
        own = [j for j in range(len(X)) if labels[j] == labels[i] and j != i]
        if not own:
            s.append(0.0); continue
        a = D[i, own].mean()
        b = min(D[i, [j for j in range(len(X)) if labels[j] == c]].mean() for c in u if c != labels[i])
        s.append((b - a) / max(a, b) if max(a, b) > 0 else 0.0)
    return float(np.mean(s))


import sys
B = pickle.load(open(sys.argv[1] if len(sys.argv)>1 else os.path.join(BASE, 'base120.pkl'), 'rb'))
fp, med = B['fp'], B['med']
idx = sorted(fp)
n = len(idx)
fam = [fp[i]['fam'] for i in idx]


def sig(i):
    v = []
    for b in ('0-2', '6-10'):
        for m in METHODS:
            vals = [med[(i, d, m, g)] for d in DENS for g in range(0, 11)
                    if (i, d, m, g) in med and band(g) == b and med[(i, d, m, g)] > 0]
            v.append(np.log(max(float(np.median(vals)) if vals else 1.0, 1e-3)))
    return v


X = np.array([sig(i) for i in idx])


def cluster(Xsub, k=3):
    Xs = (Xsub - Xsub.mean(0)) / Xsub.std(0)
    Z = linkage(Xs, 'ward')
    return Xs, Z, fcluster(Z, k, 'maxclust')


Xs, Z, L = cluster(X)
K2 = 3
sil = {k: round(silhouette(Xs, fcluster(Z, k, 'maxclust')), 3) for k in range(2, 9)}
sizes = sorted(collections.Counter(L.tolist()).values(), reverse=True)
ari = adjusted_rand_score(L, fam)
print('GATE  silhouette %s' % sil)
print('GATE  K=3 sizes %s (paper 21/4/37), silhouette %.3f (paper 0.33), ARI~family %.3f (paper 0.15)'
      % (sizes, sil[3], ari))
gate = sizes == [37, 21, 4] and abs(sil[3] - 0.331) < 0.01 and abs(ari - 0.154) < 0.01
print('GATE  %s' % ('PASSED' if gate else 'FAILED'))

# per-indicator, per-cell method error means (log scale), for leave-one-out group means
own = collections.defaultdict(lambda: [0.0, 0])
keys = collections.defaultdict(dict)
meta = {}
for r in B['rows']:
    k = (r['i'], r['dens'], r['T'], r['rep'])
    keys[k][r['method']] = r['rel']
    meta[k] = r['gap']
for k, dd in keys.items():
    i, dens, T, rep = k
    g = band(meta[k])
    for m, v in dd.items():
        own[(i, dens, g, m)][0] += np.log(max(v, 1e-3))
        own[(i, dens, g, m)][1] += 1


def group_pick(members, dens, g, exclude=None):
    vals = {}
    for m in METHODS:
        s = n_ = 0.0
        for j in members:
            if j == exclude:
                continue
            s2, n2 = own.get((j, dens, g, m), (0.0, 0))
            s += s2; n_ += n2
        vals[m] = np.exp(s / n_) if n_ > 0 else None
    best, bv = None, np.inf
    for m, v in vals.items():
        if v is not None and v < bv:
            best, bv = m, v
    return best


full_group = {i: [j for j in idx if L[idx.index(j)] == L[idx.index(i)]] for i in idx}
cells = [(d, b) for d in DENS for (_, _, b) in BANDS]

changed = {'centroid': set(), 'neighbour': set()}
rec_changes = {'centroid': 0, 'neighbour': 0}
total_cells = 0
set_equal = {'centroid': 0, 'neighbour': 0}
jacc = {'centroid': [], 'neighbour': []}

for pos, i in enumerate(idx):
    keep = [p for p in range(n) if p != pos]
    Xs2, Z2, L2 = cluster(X[keep])
    cent = np.array([Xs2[L2 == c].mean(0) for c in sorted(set(L2.tolist()))])
    labs = sorted(set(L2.tolist()))
    xi = (X[pos] - X[keep].mean(0)) / X[keep].std(0)
    near_c = labs[int(np.argmin(((cent - xi) ** 2).sum(1)))]
    d_near = ((Xs2 - xi) ** 2).sum(1)
    near_n = int(L2[int(np.argmin(d_near))])
    for tag, lab in (('centroid', near_c), ('neighbour', near_n)):
        loo_members = [idx[keep[p]] for p in range(len(keep)) if L2[p] == lab]
        full_members = [j for j in full_group[i] if j != i]
        if set(loo_members) == set(full_members):
            set_equal[tag] += 1
        inter = len(set(loo_members) & set(full_members)); uni = len(set(loo_members) | set(full_members))
        jacc[tag].append(inter / uni if uni else 1.0)
        if not (set(loo_members) & set(full_members)) or jacc[tag][-1] < 0.5:
            changed[tag].add(fp[i]['code'])
        for (d, b) in cells:
            total_cells += 1
            a = group_pick(full_group[i], d, b, exclude=i)
            c = group_pick(loo_members, d, b)
            if a != c:
                rec_changes[tag] += 1

print()
for tag in ('centroid', 'neighbour'):
    print('%-10s family changed %d of %d indicators (%.1f%%); identical member set in %d; mean Jaccard %.2f'
          % (tag, len(changed[tag]), n, 100 * len(changed[tag]) / n, set_equal[tag], float(np.mean(jacc[tag]))))
    print('           recommendation changed in %d of %d indicator-cells (%.1f%%)'
          % (rec_changes[tag], total_cells, 100 * rec_changes[tag] / total_cells))

# regret of the extracted-signature arm under full vs nested grouping
def regret_of(assignment):
    reg = []; hit = 0
    for k, dd in keys.items():
        i, dens, T, rep = k
        if len(dd) < 3:
            continue
        g = band(meta[k]); oracle = min(dd, key=dd.get)
        m = group_pick(assignment(i), dens, g)
        if m is None or m not in dd:
            continue
        reg.append(dd[m] - dd[oracle]); hit += (m == oracle)
    arr = np.array(reg)
    return float(np.median(arr)), float(np.mean(arr)), float(hit / len(arr)), len(arr)

med_full, mean_full, hit_full, ndec = regret_of(lambda i: full_group[i])
print('\nregret, extracted (signature) arm, full-62 clustering: median %.2f mean %.2f hit %.1f%% over %d decisions'
      % (med_full, mean_full, 100 * hit_full, ndec))
