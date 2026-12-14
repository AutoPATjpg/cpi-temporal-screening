import os
BASE = os.path.dirname(os.path.abspath(__file__))

# -*- coding: utf-8 -*-
"""Error tracing: hide a share of the 62 CPI indicators, recover them, and measure the effect on
sub-dimension, dimension and the city composite. Simulated on the real 62-indicator structure."""
import numpy as np, json, collections, re, openpyxl
PHI=json.load(open(os.path.join(BASE, 'phi.json')))
POOL=dict(mu=float(np.median([v['mu'] for v in PHI.values()])),sd=float(np.median([v['sd'] for v in PHI.values()])),phi=float(np.median([v['phi'] for v in PHI.values()])))
FAMMAP={'نسب من كل':'shares of a whole','نسب تغطية':'coverage shares','كثافات':'densities','معدلات حدثية':'event rates',
        'أنصبة فردية':'per-capita shares','مؤشرات مركبة ومعاملات':'composite indices','متوسطات ديموغرافية ودخلية':'demographic and income averages',
        'مستويات القياس':'measurement levels','وصول وزمن':'access and time','نسب بين كميتين مختلفتين':'ratios between two quantities',
        'مؤسسية وإجرائية':'institutional and procedural','أعداد مطلقة':'absolute counts'}
TF={'لا يوجد':'none','ln':'ln','جذر رابع (⁴√)':'root4','جذر خامس (⁵√)':'root5','جذر تربيعي (√)':'root2'}
F={'none':lambda v:v,'ln':np.log,'root4':lambda v:np.power(v,0.25),'root5':lambda v:np.power(v,0.2),'root2':np.sqrt}
def load_indicators():
    wb=openpyxl.load_workbook(os.path.join(BASE, '..', 'data', 'CPI_62_V2_Ladder_v5-1ee71d2f.xlsx'),data_only=True)
    ws=wb['V2_ladder_62']; out=[]
    for r in list(ws.iter_rows(values_only=True))[1:]:
        if not r[0]: continue
        code=r[1]; fam=FAMMAP.get(re.sub(r'\s*\[.*','',str(r[4])).strip(),'shares of a whole')
        rule=str(r[6]).split('/')[0].strip(); tf=TF.get(str(r[7]),'none')
        b=str(r[8] or '')
        m=re.search(r'Min\s*([\d,\.]+).*?Max\s*([\d,\.]+)',b)
        bench=None
        if m: bench=(float(m.group(1).replace(',','')),float(m.group(2).replace(',','')))
        else:
            m2=re.search(r'X\*\s*=\s*([\d,\.]+)',b)
            if m2: bench=float(m2.group(1).replace(',',''))
        dim=re.match(r'([A-Z]+)',code).group(1)
        sub=re.match(r'([A-Z]+\d)',code).group(1)
        out.append(dict(code=code,fam=fam,rule=rule,tf=tf,bench=bench,dim=dim,sub=sub))
    return out
INDS=load_indicators()
YEARS=np.arange(1990,2026)
def series(ind,rng):
    p=PHI.get(ind['fam'],POOL)
    sd=p['sd']; phi=p['phi']
    n=len(YEARS); d=np.zeros(n); eps=rng.normal(0,sd*np.sqrt(max(1e-9,1-phi**2)),n)
    for t in range(1,n): d[t]=phi*d[t-1]+eps[t]
    b=ind['bench']
    if b is None: level=np.exp(rng.uniform(np.log(0.5),np.log(5000)))
    elif isinstance(b,float): level=b*rng.uniform(0.55,1.6)
    else:
        lo,hi=b
        if hi<=lo: hi=lo*2
        level=np.exp(rng.uniform(np.log(max(lo*1.02,1e-9)),np.log(hi*0.98)))
    v=np.exp(np.log(level)+np.clip(p['mu'],-0.08,0.08)*(YEARS-YEARS[0])+d)
    i=np.where(YEARS==2014)[0][0]; return v*(level/v[i])
def doc_years(ind,rng):
    step={'vital statistics':1,'administrative records':1,'national accounts':1,'households surveys':3,'censuses':10}.get(ind.get('mech',''),1)
    idx=[i for i,y in enumerate(YEARS) if (y-YEARS[0])%step==0 and rng.random()>0.15]
    return np.array(idx)
def score(x,ind):
    rule=ind['rule']; tf=ind['tf']; b=ind['bench']
    if rule.startswith('1.1'): return float(min(100,max(0,x)))
    if b is None: return None
    try: xt=float(F[tf](x))
    except Exception: return None
    if rule.startswith('2.1'):
        lo,hi=b; a,c=float(F[tf](lo)),float(F[tf](hi)); s=100*(xt-a)/(c-a)
    elif rule.startswith('2.2'):
        lo,hi=b; a,c=float(F[tf](lo)),float(F[tf](hi)); s=100*(1-(xt-a)/(c-a))
    elif rule.startswith('3'): s=100.0 if xt>=b else 100*xt/b
    elif rule.startswith('4'): s=100.0 if xt<=b else 100*b/xt
    else: s=100*(1-abs(xt-b)/b)
    return float(min(100,max(0,s)))
def estimate(oy,ov,T,meth):
    o=np.argsort(oy); oy=oy[o]; ov=ov[o]
    near=int(np.argmin(np.abs(oy-T))); gap=abs(int(oy[near])-T)
    if meth=='carry': return float(ov[near]),gap
    if meth=='interp':
        left=np.where(oy<T)[0]; right=np.where(oy>T)[0]
        if len(left) and len(right):
            i,j=left[-1],right[0]; return float(ov[i]+(ov[j]-ov[i])*(T-oy[i])/(oy[j]-oy[i])),gap
        side=left if len(left) else right
        if len(side)>=2:
            i,j=((side[-2],side[-1]) if len(left) else (side[0],side[1]))
            sl=(ov[j]-ov[i])/(oy[j]-oy[i]); e=ov[j]+sl*(T-oy[j]) if len(left) else ov[i]+sl*(T-oy[i])
            if e>0: return float(e),gap
        return float(ov[near]),gap
    if meth=='growth':
        if len(oy)>=3:
            g=(np.log(ov[-1])-np.log(ov[0]))/(oy[-1]-oy[0])
            if np.isfinite(g): return float(ov[near]*np.exp(g*(T-oy[near]))),gap
        return float(ov[near]),gap
def loo_best(oy,ov):
    errs={m:[] for m in ('carry','interp','growth')}
    for k in range(len(oy)):
        yy=np.delete(oy,k); vv=np.delete(ov,k)
        if len(yy)<2: continue
        for m in errs:
            e,g=estimate(yy,vv,oy[k],m)
            if e and e>0: errs[m].append(abs(e-ov[k])/ov[k])
    best=min(errs,key=lambda m: np.median(errs[m]) if errs[m] else 9e9)
    return best,(np.median(errs[best]) if errs[best] else None)
def aggregate(scores_by_code,inds):
    # scores_by_code: dict code->score or None
    subs=collections.defaultdict(list); dims=collections.defaultdict(list)
    for ind in inds:
        s=scores_by_code.get(ind['code'])
        if s is None: continue
        subs[ind['sub']].append(s); dims[ind['dim']].append(s)
    sub_val={k:np.mean(v) for k,v in subs.items()}
    dim_val={}
    for d in dims:
        parts=[sub_val[s] for s in sub_val if s.startswith(d)]
        if parts: dim_val[d]=np.mean(parts)
    cpi=float(np.mean(list(dim_val.values()))) if dim_val else None
    return cpi,dim_val
def one_rep(seed):
    rng=np.random.default_rng(seed)
    truth={}; obs={}; sc_full={}
    for ind in INDS:
        v=series(ind,rng); dy=doc_years(ind,rng); oy=YEARS[dy]; ov=v[dy]
        T=2024; iT=int(np.where(YEARS==T)[0][0])
        truth[ind['code']]=float(v[iT])
        keep=oy!=T; obs[ind['code']]=(oy[keep],ov[keep])
        sc_full[ind['code']]=score(float(v[iT]),ind)
    cpi_true,dims_true=aggregate(sc_full,INDS)
    out=[]
    for p in (0.1,0.2,0.3,0.4,0.5):
        hidden=rng.choice(len(INDS),size=int(round(p*len(INDS))),replace=False)
        hs=set(INDS[i]['code'] for i in hidden)
        arms={}
        for arm in ('recover','empty','carry'):
            sc=dict(sc_full)
            for ind in INDS:
                if ind['code'] not in hs: continue
                oy,ov=obs[ind['code']]
                if len(oy)<2:
                    sc[ind['code']]=None; continue
                if arm=='empty': sc[ind['code']]=None; continue
                if arm=='carry': e,_=estimate(oy,ov,2024,'carry')
                else:
                    best,err=loo_best(oy,ov)
                    if err is None or err*100>15: sc[ind['code']]=None; continue
                    e,_=estimate(oy,ov,2024,best)
                sc[ind['code']]=score(e,ind) if e and e>0 else None
            cpi,dims=aggregate(sc,INDS)
            out.append(dict(p=p,arm=arm,cpi_err=(abs(cpi-cpi_true) if cpi is not None else None),
                            dim_err={d:abs(dims[d]-dims_true[d]) for d in dims if d in dims_true}))
    return out
if __name__=='__main__':
    import sys, time
    t0=time.time(); rows=[]
    for s in range(120): rows+=one_rep(s)
    print('reps done', time.time()-t0)
    by=collections.defaultdict(list)
    for r in rows: by[(r['p'],r['arm'])].append(r['cpi_err'])
    print('%-6s %-9s %8s %8s %8s'%('share','arm','n','median','IQR'))
    for p in (0.1,0.2,0.3,0.4,0.5):
        for arm in ('recover','empty','carry'):
            v=np.array([x for x in by[(p,arm)] if x is not None])
            print('%-6.0f%% %-9s %8d %8.2f   %.2f-%.2f'%(p*100,arm,len(v),np.median(v),np.percentile(v,25),np.percentile(v,75)))
    # dimension errors at 50%
    dd=collections.defaultdict(list)
    for r in rows:
        if r['p']==0.5:
            for d,e in r['dim_err'].items(): dd[(d,r['arm'])].append(e)
    print('\nDimension error at 50% hidden (median points)')
    for d in sorted(set(k[0] for k in dd)):
        print('  %-4s'%d, ' '.join('%s=%.1f'%(a,np.median(dd[(d,a)])) for a in ('recover','empty','carry') if dd[(d,a)]))
    json.dump(rows,open(os.path.join(BASE, 'trace_rows.json'),'w'))