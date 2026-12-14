import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""Section 4.5 arms under the full-62 clustering and under the nested (leave-one-out) one."""
import pickle, collections, sys
import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster

METHODS = ('carry', 'interp', 'growth')
BANDS = [(0, 2, '0-2'), (3, 5, '3-5'), (6, 10, '6-10')]
DENS = ('annual', '3-yearly', '5-yearly', '10-yearly')
def band(g):
    for lo, hi, n in BANDS:
        if lo <= g <= hi: return n
    return '6-10'

B = pickle.load(open(os.path.join(BASE, 'base120.pkl'), 'rb'))
fp, med, rows = B['fp'], B['med'], B['rows']
idx = sorted(fp); n = len(idx); pos = {i: p for p, i in enumerate(idx)}

def sig(i):
    v = []
    for b in ('0-2', '6-10'):
        for m in METHODS:
            vals = [med[(i, d, m, g)] for d in DENS for g in range(0, 11)
                    if (i, d, m, g) in med and band(g) == b and med[(i, d, m, g)] > 0]
            v.append(np.log(max(float(np.median(vals)) if vals else 1.0, 1e-3)))
    return v

X = np.array([sig(i) for i in idx])
Xs = (X - X.mean(0)) / X.std(0)
L = fcluster(linkage(Xs, 'ward'), 3, 'maxclust')
# fingerprint clustering at K=5, the 'extracted cluster' arm of section 4.5
XF = np.array([[np.log(max(fp[i]['decay'] + 0.6, 1e-3)), np.log(max(fp[i]['level'], 1e-3)),
                np.log(max(fp[i]['sens'], 1e-3)), fp[i]['share']['interp']] for i in idx])
XFs = (XF - XF.mean(0)) / XF.std(0)
LF = fcluster(linkage(XFs, 'ward'), 5, 'maxclust')

own = collections.defaultdict(lambda: [0.0, 0]); keys = collections.defaultdict(dict); meta = {}
for r in rows:
    k = (r['i'], r['dens'], r['T'], r['rep'])
    keys[k][r['method']] = r['rel']; meta[k] = (r['gap'], r['internal'])
for k, dd in keys.items():
    i, dens, T, rep = k; g = band(meta[k][0])
    for m, v in dd.items():
        own[(i, dens, g, m)][0] += np.log(max(v, 1e-3)); own[(i, dens, g, m)][1] += 1

def gpick(members, dens, g, exclude=None):
    best, bv = None, np.inf
    for m in METHODS:
        s = nn = 0.0
        for j in members:
            if j == exclude: continue
            s2, n2 = own.get((j, dens, g, m), (0.0, 0)); s += s2; nn += n2
        if nn > 0:
            v = np.exp(s / nn)
            if v < bv: best, bv = m, v
    return best

def arm_stats(pickfn, label):
    reg, hit = [], 0
    for k, dd in keys.items():
        i, dens, T, rep = k
        if len(dd) < 3: continue
        g = band(meta[k][0]); oracle = min(dd, key=dd.get)
        m = pickfn(i, dens, g, dd)
        if m is None or m not in dd: continue
        reg.append(dd[m] - dd[oracle]); hit += (m == oracle)
    a = np.array(reg)
    return label, float(np.median(a)), float(a.mean()), float(hit / len(a)), len(a)

full_sig = {i: [j for j in idx if L[pos[j]] == L[pos[i]]] for i in idx}
full_clu = {i: [j for j in idx if LF[pos[j]] == LF[pos[i]]] for i in idx}

rows_out = []
rows_out.append(arm_stats(lambda i, d, g, dd: meta[(i, d, 0, 0)][1] if False else gpick(full_clu[i], d, g, exclude=i), 'extracted cluster K=5 (full 62)'))
rows_out.append(arm_stats(lambda i, d, g, dd: gpick(full_sig[i], d, g, exclude=i), 'extracted signature K=3 (full 62)'))
rows_out.append(arm_stats(lambda i, d, g, dd: 'carry', 'always carry'))
# own series arm
reg, hit = [], 0
for k, dd in keys.items():
    i, dens, T, rep = k
    if len(dd) < 3: continue
    oracle = min(dd, key=dd.get); m = meta[k][1] or 'carry'
    if m not in dd: continue
    reg.append(dd[m] - dd[oracle]); hit += (m == oracle)
a = np.array(reg)
rows_out.insert(0, ('own series (leave-one-out)', float(np.median(a)), float(a.mean()), float(hit / len(a)), len(a)))

# nested assignment
nested = {}
for p, i in enumerate(idx):
    keep = [q for q in range(n) if q != p]
    Xk = X[keep]; Xks = (Xk - Xk.mean(0)) / Xk.std(0)
    Lk = fcluster(linkage(Xks, 'ward'), 3, 'maxclust')
    labs = sorted(set(Lk.tolist()))
    cent = np.array([Xks[Lk == c].mean(0) for c in labs])
    xi = (X[p] - Xk.mean(0)) / Xk.std(0)
    c_cent = labs[int(np.argmin(((cent - xi) ** 2).sum(1)))]
    c_near = int(Lk[int(np.argmin(((Xks - xi) ** 2).sum(1)))])
    nested[i] = {t: [idx[keep[q]] for q in range(len(keep)) if Lk[q] == lab]
                 for t, lab in (('centroid', c_cent), ('neighbour', c_near))}
for t in ('centroid', 'neighbour'):
    rows_out.append(arm_stats(lambda i, d, g, dd, t=t: gpick(nested[i][t], d, g), 'extracted signature K=3 (nested, %s)' % t))

print('%-42s %7s %7s %7s %8s' % ('arm', 'median', 'mean', 'hit%', 'n'))
for label, med_, mean_, hit_, nn in rows_out:
    print('%-42s %7.2f %7.2f %6.1f%% %8d' % (label, med_, mean_, 100 * hit_, nn))
