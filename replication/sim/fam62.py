import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""Recompute the paper's recovered behaviour families (K=3, sizes 37/21/4) from
base120.pkl exactly as nested_check.py defines the signature, and dump membership."""
import pickle, json
import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster

METHODS=('carry','interp','growth')
BANDS=[(0,2,'0-2'),(3,5,'3-5'),(6,10,'6-10')]
DENS=('annual','3-yearly','5-yearly','10-yearly')
def band(g):
    for lo,hi,n in BANDS:
        if lo<=g<=hi: return n
    return '6-10'
B=pickle.load(open(os.path.join(BASE, 'base120.pkl'),'rb'))
fp,med=B['fp'],B['med']; idx=sorted(fp)
def sig(i):
    v=[]
    for b in ('0-2','6-10'):
        for m in METHODS:
            vals=[med[(i,d,m,g)] for d in DENS for g in range(0,11)
                  if (i,d,m,g) in med and band(g)==b and med[(i,d,m,g)]>0]
            v.append(np.log(max(float(np.median(vals)) if vals else 1.0,1e-3)))
    return v
X=np.array([sig(i) for i in idx])
Xs=(X-X.mean(0))/X.std(0)
Z=linkage(Xs,'ward'); lab=fcluster(Z,3,'maxclust')
import collections
print('sizes',collections.Counter(lab))
out={fp[i]['code']:{'fam62':int(l),'paper_fam':fp[i]['fam']} for i,l in zip(idx,lab)}
json.dump(out,open(os.path.join(BASE, 'fam62.json'),'w'),indent=1)
for l in sorted(set(lab)):
    print('group',l,[fp[i]['code'] for i,x in zip(idx,lab) if x==l])
