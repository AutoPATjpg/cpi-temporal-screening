import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
import numpy as np, json, collections, itertools
import sim2
from sim2 import (FAMILIES, MECH_BY_FAM, RULES, RULE_P, TRANSFORMS, BENCH, TF, CAP,
                  YEARS, TARGETS, DENSITY, estimate, score, series, documented)
PHI=json.load(open(os.path.join(BASE, 'phi.json')))
CALF=list(PHI.keys())
POOL=dict(mu=float(np.median([v['mu'] for v in PHI.values()])),
          sd=float(np.median([v['sd'] for v in PHI.values()])),
          phi=float(np.median([v['phi'] for v in PHI.values()])))
def params(fam):
    return PHI[fam] if fam in PHI else POOL
def build_world(rng,n_per_family=8):
    out=[]
    for fam in FAMILIES:
        p=params(fam)
        for _ in range(n_per_family):
            mech=str(rng.choice(MECH_BY_FAM[fam]))
            rule=str(rng.choice(RULES,p=RULE_P)); tfs,tp=zip(*TRANSFORMS); tf=str(rng.choice(tfs,p=tp))
            bench=(BENCH[rule][rng.integers(len(BENCH[rule]))] if rule in BENCH else None)
            if bench is None: level=float(np.exp(rng.uniform(np.log(0.5),np.log(5000))))
            elif rule[0] in '345': level=float(bench*rng.uniform(0.55,1.6))
            else:
                lo,hi=bench; level=float(np.exp(rng.uniform(np.log(max(lo*1.02,1e-6)),np.log(hi*0.98))))
            out.append(dict(fam=fam,mech=mech,rule=rule,tf=tf,bench=bench,level=level,
                            mu=float(np.clip(p['mu'],-0.08,0.08)),sd=float(p['sd']),phi=float(p['phi']),
                            calibrated=fam in PHI))
    return out
def make_series(ind,rng):
    n=len(YEARS); d=np.zeros(n); eps=rng.normal(0,ind['sd']*np.sqrt(max(1e-9,1-ind['phi']**2)),n)
    for t in range(1,n): d[t]=ind['phi']*d[t-1]+eps[t]
    v=np.exp(np.log(ind['level'])+ind['mu']*(YEARS-YEARS[0])+d)
    i14=int(np.where(YEARS==2014)[0][0]); return v*(ind['level']/v[i14])

def internal_select(oy,ov,rule,tf,bench):
    """Leave-one-out on the documented points: which method predicts a documented year best?"""
    errs={m:[] for m in ('carry','interp','growth')}
    for k in range(len(oy)):
        yy=np.delete(oy,k); vv=np.delete(ov,k)
        if len(yy)<2: continue
        for m in errs:
            e,g=estimate(yy,vv,oy[k],m)
            if e and e>0: errs[m].append(abs(e-ov[k])/ov[k])
    best=min(errs,key=lambda m: np.median(errs[m]) if errs[m] else 9e9)
    med={m:(float(np.median(v)) if v else None) for m,v in errs.items()}
    return best,med

def run(seed,n_per_family=8):
    rng=np.random.default_rng(seed); world=build_world(rng,n_per_family); rows=[]
    wid=seed
    for k,ind in enumerate(world):
        v=make_series(ind,rng)
        for dens in DENSITY:
            doc=documented(ind,rng,dens)
            if len(doc)<2: continue
            oy,ov=YEARS[doc],v[doc]
            for T in TARGETS:
                truth=float(v[int(np.where(YEARS==T)[0][0])])
                if truth<=0: continue
                keep=oy!=T; y2,v2=oy[keep],ov[keep]
                if len(y2)<2: continue
                best,best_med=internal_select(y2,v2,ind['rule'],ind['tf'],ind['bench'])
                for scen in ('retrospective','realtime'):
                    if scen=='realtime':
                        m=y2<=T
                        if m.sum()<2: continue
                        yy,vv=y2[m],v2[m]
                    else: yy,vv=y2,v2
                    st=score(truth,ind['rule'],ind['tf'],ind['bench'])
                    for meth in ('carry','interp','growth'):
                        e,g=estimate(yy,vv,T,meth)
                        if e is None or e<=0: continue
                        se=score(e,ind['rule'],ind['tf'],ind['bench'])
                        rows.append(dict(wid=wid,iid=k,fam=ind['fam'],mech=ind['mech'],rule=ind['rule'],tf=ind['tf'],
                                         dens=dens,scen=scen,T=T,gap=int(g),method=meth,
                                         rel=abs(e-truth)/truth*100,
                                         score_err=(abs(se-st) if (se is not None and st is not None) else np.nan),
                                         best_method=best, best_err=best_med.get(best)))
    return rows

if __name__=='__main__':
    import time
    t0=time.time(); allrows=[]
    for s in range(40):
        allrows+=run(s)
        if s==0: print('one world rows',len(allrows),'secs',round(time.time()-t0,1))
    print('total rows',len(allrows),'secs',round(time.time()-t0,1))
    json.dump(allrows,open(os.path.join(BASE, 'rows.json'),'w'))
    # quick summary
    import collections
    by=collections.defaultdict(list)
    for r in allrows:
        if r['scen']=='retrospective':
            by[(r['dens'],r['method'])].append(r['rel'])
    for k in sorted(by):
        print('%-11s %-7s n=%6d median=%5.1f'%(k[0],k[1],len(by[k]),np.median(by[k])))