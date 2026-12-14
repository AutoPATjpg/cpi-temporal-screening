# -*- coding: utf-8 -*-
"""v10 numbers on the calc agent's corrected file: tolerance from the file's cell table, cap on."""
import openpyxl, collections, re, statistics as st, json
import numpy as np
WB='/downloads/CPI_Alexandria_2014_2024_final_FINAL-f3699cd4.xlsx'
V5='/downloads/CPI_62_V2_Ladder_v5-1ee71d2f.xlsx'
DIMS=['P','ID','QOL','ESI','ES','UGL']
rows=[r for r in list(openpyxl.load_workbook(WB,data_only=True,read_only=True)['القيم النهائية'].iter_rows(values_only=True))[1:] if r[0]]
def num(x):
    try: return float(x)
    except: return None
dim=lambda c: re.match(r'([A-Z]+)',c).group(1)
cap={}; std={}
for r in list(openpyxl.load_workbook(V5,data_only=True,read_only=True)['V2_ladder_62'].iter_rows(values_only=True))[1:]:
    if not r[1]: continue
    c=str(r[1]).strip(); m=re.match(r'\s*(\d+)',str(r[15] or ''))
    cap[c]=int(m.group(1)) if m else None; std[c]=str(r[6] or '')
n_dim=collections.Counter(dim(str(r[0]).strip()) for r in rows if str(r[4])=='2014')

def judge(mult=1.0):
    """returns per year: dict code -> dict(cat,row,tol,score)"""
    out={}
    for y in ('2014','2024'):
        d={}
        for r in rows:
            if str(r[4])!=y: continue
            c=str(r[0]).strip(); reason=str(r[19] or '')
            e,t,sc,g=num(r[11]),num(r[12]),num(r[14]),num(r[8])
            flag=str(r[13]).strip()
            if 'مستبعد' in reason: d[c]=dict(cat='removed',row=r,tol=t,score=sc); continue
            if num(r[5]) is None: d[c]=dict(cat='novalue',row=r,tol=t,score=sc); continue
            if g is not None and g>10: d[c]=dict(cat='beyond',row=r,tol=t,score=sc); continue
            if sc is None: d[c]=dict(cat='nobench',row=r,tol=t,score=sc); continue
            if e is None or t is None: d[c]=dict(cat='noerr',row=r,tol=t,score=sc); continue
            if g is not None and cap.get(c) is not None and g>cap[c]:
                d[c]=dict(cat='cap',row=r,tol=t,score=sc); continue
            te=t
            if mult==1.0 and flag=='لا' and e<=t: te=e-0.001   # full-precision refusal of a rounded tie
            ok = e <= te*mult
            d[c]=dict(cat='scored' if ok else 'refused',row=r,tol=t,score=sc)
        out[y]=d
    return out

J=judge()
res={}
for y in ('2014','2024'):
    d=J[y]; cats=collections.Counter(v['cat'] for v in d.values())
    sc=[c for c,v in d.items() if v['cat']=='scored']
    dm=collections.defaultdict(list)
    for c in sc: dm[dim(c)].append(float(d[c]['score']))
    dv={k:sum(v)/len(v) for k,v in dm.items()}
    comp=sum(dv.values())/len(dv)
    bmin=sum(sum(dm.get(k,[0]))/n_dim[k] for k in DIMS)/6
    bmax=sum((sum(dm.get(k,[0]))+100*(n_dim[k]-len(dm.get(k,[]))))/n_dim[k] for k in DIMS)/6
    tols=[v['tol'] for v in d.values() if v['tol'] is not None and v['cat'] in ('scored','refused','cap','nobench')]
    serr=[num(d[c]['row'][15]) for c in sc if num(d[c]['row'][15]) is not None]
    res[y]=dict(cats=dict(cats),scored=len(sc),dims={k:round(dv[k],1) for k in DIMS},composite=round(comp,2),
                bmin=round(bmin,1),bmax=round(bmax,1),tol_n=len(tols),tol_med=round(st.median(tols),1),
                tol_min=min(tols),tol_max=max(tols),tol_distinct=len(set(tols)),
                serr_med=round(st.median(serr),2),codes=sorted(sc))
both=sorted(set(res['2014']['codes'])&set(res['2024']['codes']))
sc_of=lambda y,c: float(J[y][c]['score'])
def comp_of(y,codes):
    dm=collections.defaultdict(list)
    for c in codes: dm[dim(c)].append(sc_of(y,c))
    dv={k:sum(v)/len(v) for k,v in dm.items()}
    return round(sum(dv.values())/len(dv),1)
res['both']=dict(n=len(both),codes=both,y2014=comp_of('2014',both),y2024=comp_of('2024',both),
                 samegap=sum(1 for c in both if J['2014'][c]['row'][8]==J['2024'][c]['row'][8]))
def cls(t):
    if 'إعادة حساب' in t: return 'recomposed'
    if 'قياس مطابق' in t: return 'measurement'
    if 'أقرب' in t: return 'carry'
    if 'نمو' in t: return 'growth'
    if any(k in t for k in ('بديل','تقدير','توزيع')): return 'substitute'
    return 'blank'
res['rung']={y:dict(collections.Counter(cls(str(J[y][c]['row'][10] or '')) for c in res[y]['codes'])) for y in ('2014','2024')}
def stdclass(c):
    s=std.get(c,'')
    if 'معكوس' in s or 'reversed' in s.lower(): return 'reversed'
    if 'هدف' in s or 'target' in s.lower(): return 'target'
    if not s.strip(): return 'none'
    return 'direct'
res['refused_std']={y:dict(collections.Counter(stdclass(c) for c,v in J[y].items() if v['cat'] in ('refused','cap'))) for y in ('2014','2024')}
curve=[]
for m in (0.5,0.75,1,1.25,1.5,2,3,5):
    Jm=judge(m); row=[m]
    for y in ('2014','2024'):
        d=Jm[y]; sc=[c for c,v in d.items() if v['cat']=='scored']
        dm=collections.defaultdict(list)
        for c in sc: dm[dim(c)].append(float(d[c]['score']))
        dv={k:sum(v)/len(v) for k,v in dm.items()}
        serr=[num(d[c]['row'][15]) for c in sc if num(d[c]['row'][15]) is not None]
        row+=[len(sc),round(sum(dv.values())/len(dv),1),round(st.median(serr),1) if serr else None]
    curve.append(row)
res['curve']=curve
json.dump(res,open('/tmp/v10b_numbers.json','w'),ensure_ascii=False,indent=1,default=str)
print(json.dumps({k:v for k,v in res.items()},ensure_ascii=False,indent=1,default=str)[:2600])
print('CURVE'); [print(r) for r in curve]
