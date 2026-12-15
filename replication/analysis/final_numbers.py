# -*- coding: utf-8 -*-
"""Final v10 numbers on the calc agent's final file (flags = acceptance record, verified)."""
import openpyxl, collections, re, statistics as st, json
from decimal import Decimal, ROUND_HALF_UP
def r1(values):
    """Mean of the cells, rounded half up in decimal arithmetic: the workbook's own convention.

    The plain float mean of a set that lands on .05 comes out just under it (56.45 is
    56.44999999999999), which is why this averages in Decimal rather than in binary.
    """
    s = sum(Decimal(str(v)) for v in values)
    return float((s / Decimal(len(values))).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))
WB='data/CPI_Alexandria_2014_2024_final_FINAL-f3699cd4.xlsx'
V5='data/CPI_62_V2_Ladder_v5-1ee71d2f.xlsx'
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
res={}
for y in ('2014','2024'):
    d={}
    for r in rows:
        if str(r[4])!=y: continue
        c=str(r[0]).strip(); reason=str(r[19] or '')
        e,t,sc,g,flag=num(r[11]),num(r[12]),num(r[14]),num(r[8]),str(r[13]).strip()
        if 'مستبعد' in reason: cat='removed'
        elif num(r[5]) is None: cat='novalue'
        elif g is not None and g>10: cat='beyond'
        elif sc is None: cat='nobench' if flag=='نعم' else 'refused'
        elif flag=='نعم': cat='scored'
        elif g is not None and cap.get(c) is not None and g>cap[c]: cat='cap'
        else: cat='refused'
        d[c]=dict(cat=cat,row=r,tol=t,score=sc,err=e,gap=g)
    cats=collections.Counter(v['cat'] for v in d.values())
    sc=[c for c,v in d.items() if v['cat']=='scored']
    dm=collections.defaultdict(list)
    for c in sc: dm[dim(c)].append(float(d[c]['score']))
    dv={k:sum(v)/len(v) for k,v in dm.items()}
    comp=sum(dv.values())/len(dv)
    bmin=sum(sum(dm.get(k,[0]))/n_dim[k] for k in DIMS)/6
    bmax=sum((sum(dm.get(k,[0]))+100*(n_dim[k]-len(dm.get(k,[]))))/n_dim[k] for k in DIMS)/6
    tols=[v['tol'] for v in d.values() if v['tol'] is not None and v['cat'] in ('scored','refused','cap','nobench')]
    serr=[num(d[c]['row'][15]) for c in sc if num(d[c]['row'][15]) is not None]
    # cells whose gap exceeds the declared maximum lag of their indicator, and how many of
    # those sit inside the ten years the recovery test measured
    beyond=[c for c,v in d.items() if v['gap'] is not None and cap.get(c) is not None
            and v['gap']>cap[c]]
    beyond_in=[c for c in beyond if d[c]['gap']<=10 and d[c]['cat']!='removed']
    # removals split by the reason the workbook gives
    rule1=[c for c,v in d.items() if v['cat']=='removed' and 'proxy' not in str(v['row'][19] or '')]
    proxy=[c for c,v in d.items() if v['cat']=='removed' and 'proxy' in str(v['row'][19] or '')]
    res[y]=dict(cats=dict(cats), beyond_lag=len(beyond), beyond_lag_inside_ten=len(beyond_in),
                removed_rule1=len(rule1), removed_proxy=len(proxy),
                removed_rule1_codes=sorted(rule1),scored=len(sc),dims={k:r1(dm[k]) for k in DIMS},composite=round(comp,2),
        bmin=round(bmin,1),bmax=round(bmax,1),tol_n=len(tols),tol_med=round(st.median([t for t in tols if t>0]),1),
        tol_min=min([t for t in tols if t>0]),tol_max=max(tols),distinct=len(set(tols)),zeros=sum(1 for t in tols if t==0),
        serr=round(st.median(serr),2),codes=sorted(sc))
both=sorted(set(res['2014']['codes'])&set(res['2024']['codes']))
def comp_of(y,codes):
    dm=collections.defaultdict(list)
    for c in codes:
        for r in rows:
            if str(r[0]).strip()==c and str(r[4])==y: dm[dim(c)].append(float(r[14]))
    dv={k:sum(v)/len(v) for k,v in dm.items()}
    return round(sum(dv.values())/len(dv),1)
gaps={}
for r in rows: gaps.setdefault(str(r[0]).strip(),{})[str(r[4])]=r[8]
for y in ('2014', '2024'):
    counts = collections.Counter(dim(c) for c in res[y]['codes'])
    res[y]['scored_by_dimension'] = {k:counts[k] for k in DIMS}
res['both']=dict(n=len(both),codes=both,y2014=comp_of('2014',both),y2024=comp_of('2024',both),
                 samegap=sum(1 for c in both if gaps[c].get('2014')==gaps[c].get('2024')))
def cls(t):
    if 'إعادة حساب' in t: return 'recomposed'
    if 'قياس مطابق' in t: return 'measurement'
    if 'أقرب' in t: return 'carry'
    if 'نمو' in t: return 'growth'
    if any(k in t for k in ('بديل','تقدير','توزيع')): return 'substitute'
    return 'blank'
res['rung']={y:dict(collections.Counter(cls(str(rows[i][10] or '')) for i in range(len(rows))
    if str(rows[i][0]).strip() in res[y]['codes'] and str(rows[i][4])==y)) for y in ('2014','2024')}
def stdclass(c):
    s=std.get(c,'')
    if 'معكوس' in s or 'reversed' in s.lower(): return 'reversed'
    if 'هدف' in s or 'target' in s.lower(): return 'target'
    if not s.strip(): return 'none'
    return 'direct'
res['refused_std']={}
for y in ('2014','2024'):
    d={}
    for r in rows:
        if str(r[4])!=y: continue
        c=str(r[0]).strip(); reason=str(r[19] or '')
        if 'مستبعد' in reason or num(r[5]) is None: continue
        g=num(r[8]); sc=num(r[14]); flag=str(r[13]).strip()
        if g is not None and g>10: continue
        if sc is None: continue
        if flag=='نعم': continue
        d[c]=stdclass(c)
    res['refused_std'][y]=dict(collections.Counter(d.values()))
# acceptance check vs displayed columns
chk=[]
for r in rows:
    e,t,flag=num(r[11]),num(r[12]),str(r[13]).strip()
    if e is None or t is None or flag not in ('نعم','لا'): continue
    should='نعم' if e<=t else 'لا'
    if should!=flag: chk.append((str(r[0]),r[4],e,t,flag))
res['flag_exceptions']=chk
json.dump(res,open('/tmp/final_numbers.json','w'),ensure_ascii=False,indent=1,default=str)
print(json.dumps(res,ensure_ascii=False,indent=1,default=str))
print('\nConference Table 5 and full paper section 6.1, from the workbook itself')
for y in ('2014','2024'):
    print('  %s  beyond the declared lag %d, of them inside ten years %d | removed %d by rule 1 '
          'and %d as proxies' % (y, res[y]['beyond_lag'], res[y]['beyond_lag_inside_ten'],
                                  res[y]['removed_rule1'], res[y]['removed_proxy']))
print('  published: 9 and 15 beyond the lag, 6 and 13 inside ten years, 5 removed by rule 1 and 2 as proxies')
ok = (res['2014']['beyond_lag'], res['2024']['beyond_lag']) == (9, 15) and \
     (res['2014']['beyond_lag_inside_ten'], res['2024']['beyond_lag_inside_ten']) == (6, 13) and \
     res['2014']['removed_rule1'] == res['2024']['removed_rule1'] == 5 and \
     res['2014']['removed_proxy'] == res['2024']['removed_proxy'] == 2
for y, expected in (('2014', [5,8,3,3,2,1]), ('2024', [4,4,4,3,4,4])):
    found = list(res[y]['scored_by_dimension'].values())
    print('  %s: %s (total %d)' % (y, dict(zip(DIMS, found)), sum(found)))
    ok = ok and found == expected and sum(found) == res[y]['scored']
print('\n%s' % ('TABLE 5 COUNTS REPRODUCED' if ok else 'MISMATCH'))
raise SystemExit(0 if ok else 1)
