import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""Calibrated synthetic city: truth known, documentation density as a design factor."""
import numpy as np, json, collections
CAL=json.load(open(os.path.join(BASE, 'calib.json')))
FAM_PARAMS={}
MAP={'event rate':'event rates','share of a whole':'shares of a whole','density':'densities','per-capita':'per-capita shares'}
for v in CAL.values(): FAM_PARAMS.setdefault(MAP[v['family']],[]).append((v['mu'],v['sd'],v['rho']))
FAM_MED={k:(float(np.median([x[0] for x in v])),float(np.median([x[1] for x in v])),float(np.median([x[2] for x in v]))) for k,v in FAM_PARAMS.items()}
POOLED=(float(np.mean([v['mu'] for v in CAL.values()])),float(np.mean([v['sd'] for v in CAL.values()])),float(np.mean([v['rho'] for v in CAL.values()])))
FAMILIES=['shares of a whole','coverage shares','densities','event rates','per-capita shares','composite indices',
          'demographic and income averages','measurement levels','access and time','ratios between two quantities',
          'institutional and procedural','absolute counts']
MECH_BY_FAM={
 'shares of a whole':['household surveys','administrative records','censuses','spatial analysis'],
 'coverage shares':['administrative records','censuses','household surveys'],
 'densities':['administrative records','censuses','national accounts','spatial analysis'],
 'event rates':['vital statistics','administrative records','household surveys'],
 'per-capita shares':['national accounts','administrative records','spatial analysis'],
 'composite indices':['household surveys','spatial analysis','national accounts'],
 'demographic and income averages':['vital statistics','household surveys','censuses'],
 'measurement levels':['technical measurement','censuses'],
 'access and time':['spatial analysis','transport surveys'],
 'ratios between two quantities':['household surveys','spatial analysis'],
 'institutional and procedural':['institutional assessment'],
 'absolute counts':['administrative records']}
RULES=['2.1 linear direct','2.2 linear reversed','1.1 none','3 minimum target','5 single target','4 maximum target']
RULE_P=[19/62,16/62,11/62,7/62,6/62,3/62]
TRANSFORMS=[('none',48/62),('ln',6/62),('root4',5/62),('root5',2/62),('root2',1/62)]
BENCH={'2.1 linear direct':[(714.64,108818.96),(6315,44773),(30.5,75.0),(470,87088),(0.001,3.0)],
       '2.2 linear reversed':[(2.92,40.53),(1.0,28.2),(2.2,181.6),(25.45,6159.11),(0.24,0.63),(0.02,81.29),(0.01,40.31)],
       '3 minimum target':[80.0,100.0,14.0],
       '5 single target':[15000.0,20.0],
       '4 maximum target':[30.0,60.0]}
TF={'none':lambda v:v,'ln':np.log,'root4':lambda v:np.power(v,0.25),'root5':lambda v:np.power(v,0.2),'root2':np.sqrt}
CAP={'event rates':3,'measurement levels':2,'institutional and procedural':2,'absolute counts':1,
     'shares of a whole':5,'coverage shares':5,'densities':5,'per-capita shares':5,'composite indices':5,
     'demographic and income averages':10,'access and time':5,'ratios between two quantities':5}
YEARS=np.arange(1990,2026); TARGETS=[2014,2024]
DENSITY={'annual':(1,0.10),'3-yearly':(3,0.10),'5-yearly':(5,0.10),'10-yearly':(10,0.05)}

def build_world(rng,n_per_family=8):
    out=[]
    for fam in FAMILIES:
        p=FAM_PARAMS.get(fam)
        for _ in range(n_per_family):
            mu,sd,rho=(FAM_MED[fam] if p else POOLED)
            mu=float(np.clip(mu,-0.08,0.08)); sd=float(np.clip(sd,0.02,0.25)); rho=float(np.clip(rho,0.0,0.95))
            mech=str(rng.choice(MECH_BY_FAM[fam]))
            rule=str(rng.choice(RULES,p=RULE_P)); tfs,tp=zip(*TRANSFORMS); tf=str(rng.choice(tfs,p=tp))
            bench=(BENCH[rule][rng.integers(len(BENCH[rule]))] if rule in BENCH else None)
            if bench is None: level=float(np.exp(rng.uniform(np.log(0.5),np.log(5000))))
            elif rule[0] in '345': level=float(bench*rng.uniform(0.55,1.6))
            else:
                lo,hi=bench; level=float(np.exp(rng.uniform(np.log(max(lo*1.02,1e-6)),np.log(hi*0.98))))
            out.append(dict(fam=fam,mech=mech,rule=rule,tf=tf,bench=bench,mu=mu,sd=sd,rho=rho,level=level,
                            calibrated=fam in FAM_PARAMS))
    return out

def series(ind,rng):
    n=len(YEARS); d=np.zeros(n); eps=rng.normal(0,ind['sd'],n)
    for t in range(1,n): d[t]=d[t-1]+eps[t]          # random walk in the log level: smooth series, growth sd = calibrated
    v=np.exp(np.log(ind['level'])+ind['mu']*(YEARS-YEARS[0])+d)
    i14=int(np.where(YEARS==2014)[0][0]); return v*(ind['level']/v[i14])

def documented(ind,rng,dens):
    step,miss=DENSITY[dens]; idx=[]
    for i,y in enumerate(YEARS):
        if (y-YEARS[0])%step==0 and rng.random()>miss: idx.append(i)
    return np.array(idx)

def estimate(oy,ov,T,method):
    if len(oy)==0: return None,None
    o=np.argsort(oy); oy=oy[o]; ov=ov[o]
    near=int(np.argmin(np.abs(oy-T))); gap=abs(int(oy[near])-T)
    if method=='carry': return float(ov[near]),gap
    if method=='interp':
        left=np.where(oy<T)[0]; right=np.where(oy>T)[0]
        if len(left) and len(right):
            i,j=left[-1],right[0]; w=(T-oy[i])/(oy[j]-oy[i]); return float(ov[i]+w*(ov[j]-ov[i])),gap
        side=left if len(left) else right
        if len(side)>=2:
            i,j=((side[-2],side[-1]) if len(left) else (side[0],side[1]))
            slope=(ov[j]-ov[i])/(oy[j]-oy[i])
            est=ov[j]+slope*(T-oy[j]) if len(left) else ov[i]+slope*(T-oy[i])
            if est>0: return float(est),gap
        return float(ov[near]),gap
    if method=='growth':
        if len(oy)>=3:
            g=(np.log(ov[-1])-np.log(ov[0]))/(oy[-1]-oy[0])
            if np.isfinite(g): return float(ov[near]*np.exp(g*(T-oy[near]))),gap
        return float(ov[near]),gap
    raise ValueError(method)

def score(x,rule,tf,bench):
    if rule.startswith('1.1'): return float(min(100.0,max(0.0,x)))
    f=TF[tf]
    try: xt=float(f(x))
    except Exception: return None
    if bench is None: return None
    if rule.startswith('2.1'): lo,hi=bench; a,b=float(f(lo)),float(f(hi)); s=100*(xt-a)/(b-a)
    elif rule.startswith('2.2'): lo,hi=bench; a,b=float(f(lo)),float(f(hi)); s=100*(1-(xt-a)/(b-a))
    elif rule.startswith('3'): s=100.0 if xt>=bench else 100*xt/bench
    elif rule.startswith('4'): s=100.0 if xt<=bench else 100*bench/xt
    else: s=100*(1-abs(xt-bench)/bench)
    return float(min(100.0,max(0.0,s)))

def one_world(seed,n_per_family=8):
    rng=np.random.default_rng(seed); inds=build_world(rng,n_per_family); rows=[]
    for ind in inds:
        v=series(ind,rng)
        for dens in DENSITY:
            doc=documented(ind,rng,dens)
            if len(doc)<2: continue
            oy,ov=YEARS[doc],v[doc]
            for T in TARGETS:
                truth=float(v[int(np.where(YEARS==T)[0][0])])
                if truth<=0: continue
                keep=oy!=T; oy2,ov2=oy[keep],ov[keep]
                if len(oy2)<2: continue
                for scen in ('retrospective','realtime'):
                    if scen=='realtime':
                        m=oy2<=T
                        if m.sum()<2: continue
                        yy,vv=oy2[m],ov2[m]
                    else: yy,vv=oy2,ov2
                    for meth in ('carry','interp','growth'):
                        est,gap=estimate(yy,vv,T,meth)
                        if est is None or est<=0: continue
                        sc_t=score(truth,ind['rule'],ind['tf'],ind['bench'])
                        sc_e=score(est,ind['rule'],ind['tf'],ind['bench'])
                        rows.append((ind['fam'],ind['mech'],ind['rule'],ind['tf'],dens,scen,T,gap,meth,
                                     abs(est-truth)/truth*100,
                                     (abs(sc_e-sc_t) if (sc_t is not None and sc_e is not None) else np.nan)))
    return rows

if __name__=='__main__':
    import time
    t0=time.time(); rows=one_world(1)
    print('rows',len(rows),'secs',round(time.time()-t0,1))
    import collections
    by=collections.defaultdict(list)
    for r in rows: by[(r[4],r[8])].append(r[9])
    for k in sorted(by):
        v=np.array(by[k]); print('%-12s %-8s n=%5d median=%5.1f'%(k[0],k[1],len(v),np.median(v)))