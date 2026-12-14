# -*- coding: utf-8 -*-
"""Section 6.5: the transfer test on the UN-Habitat Global CPI base (333 cities, 48
countries, one year per city).

Every number quoted in section 6.5 and in Table 23 comes from this script.  The base
file is data/UNHabitat_CPI_global_base_2016.xlsx (ArcGIS item
7623998f6c6848009c9cbee2415b5c47, 'Table 4: City Prosperity Index. Global CPI. Base
Data. 2016'); data/family_membership_62.json carries the recovered behaviour families
of section 4.4 (K=3, sizes 37/21/4) keyed by indicator code.

Single year per city, so the substitutes are cross-city, not temporal: the country
mean, the five nearest cities, and the nearest city.  Scores are percentile scores
within the sample, not the printed benchmark scores of section 5, so the result is
about the order of cities, not their level.
"""
import json, collections
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from scipy.cluster.hierarchy import linkage, fcluster

import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, 'data/UNHabitat_CPI_global_base_2016.xlsx')
FAMS = json.load(open(os.path.join(ROOT, 'data/family_membership_62.json')))
OUT  = os.path.join(ROOT, 'data/transfer_test.json')
REPS, REPS_EG = 40, 30

MAP = {'City Product per capita':'P1.1','Unemployment Rate':'P3.1',
 'Improved Shelter (multi variable)':'ID1.1','Access to Improved Water':'ID1.2',
 'Physicians Density':'ID2.1','Internet Access':'ID3.1','Use of Public Transport':'ID4.1',
 'Average Daily Travel Time':'ID4.2','Traffic Fatalities':'ID4.4',
 'Life Expectancy at Birth':'QOL1.1','Under-Five Mortality Rate':'QOL1.2',
 'Literacy Rate':'QOL2.1','Mean Years of Schooling':'QOL2.2','Homicide rate':'QOL3.1',
 'Gini Coefficient':'ESI1.1','Slum Households':'ESI2.1','Youth Unemployment':'ESI2.2',
 'Equitable Secondary School Enrollment':'ESI3.1','CO2 Emissions':'ES1.3',
 'Share of renewable energy consumption':'ES3.1','Voter Turnout':'UGL1.1'}
LOWER = ['P3.1','ID4.4','QOL1.2','QOL3.1','ESI1.1','ESI2.1','ESI2.2','ES1.3']
TARGET = {'ID4.2':30.0}
PARITY = ['ESI3.1']

def load():
    raw = pd.read_excel(BASE, sheet_name='City Prosperity Index', header=None)
    cols = [5,6,8,9,10,11,12,13,14,15,17,18,19,20,21,23,24,25,26,27,29,30,31,32,34]
    name = {j: str(raw.iloc[4, j]).strip() for j in cols}
    body = raw.iloc[5:]; body = body[body[2].notna() & body[0].notna()]
    df = pd.DataFrame({'country': body[0].astype(str).str.strip(), 'city': body[2].astype(str).str.strip(),
                       'year': pd.to_numeric(body[3], errors='coerce')})
    for j, nm in name.items(): df[nm] = pd.to_numeric(body[j], errors='coerce')
    M = pd.DataFrame({c: df[nm] for nm, c in MAP.items()})
    # cleaning rule: unit first, then bounds; a cell outside the bounds is dropped
    med = M['ID2.1'].groupby(df.country).transform('median')
    M.loc[med > 20, 'ID2.1'] = M.loc[med > 20, 'ID2.1'] / 100.0        # per 100,000 -> per 1,000
    M.loc[M['ESI3.1'] > 3, 'ESI3.1'] = M.loc[M['ESI3.1'] > 3, 'ESI3.1'] / 100.0
    for c, lo, hi in (('ID2.1',0.05,10.0),('ID3.1',0.0,100.0),('QOL2.2',0.0,20.0),
                      ('QOL3.1',0.0,100.0),('ESI3.1',0.0,3.0)):
        M.loc[(M[c] < lo) | (M[c] > hi), c] = np.nan
    return df, M

def pct(v):
    v = np.asarray(v, float); out = np.full(len(v), np.nan); ok = ~np.isnan(v)
    if ok.sum() < 3: return out
    out[ok] = 100.0 * (np.argsort(np.argsort(v[ok])) + 0.5) / ok.sum()
    return out

def scores(M):
    S = pd.DataFrame(index=M.index)
    for c in M.columns:
        x = M[c].values.astype(float)
        y = (-x if c in LOWER else -np.abs(x - TARGET[c]) if c in TARGET
             else -np.abs(x - 1.0) if c in PARITY else x)
        S[c] = pct(y)
    return S

DIM = {}
for c in MAP.values():
    for k in ('UGL','QOL','ESI','ID','ES','P'):
        if c.startswith(k): DIM[c] = k; break

def composite(Sm, cols):
    dims = collections.defaultdict(list)
    for c in cols: dims[DIM[c]].append(c)
    P = np.vstack([np.nanmean(Sm[cs].values, axis=1) for cs in dims.values()])
    with np.errstate(invalid='ignore'):
        return np.nanmean(P, axis=0)

def ari(a, b):
    a = list(map(int, a)); b = list(map(int, b))
    ua = {v:i for i,v in enumerate(sorted(set(a)))}; ub = {v:i for i,v in enumerate(sorted(set(b)))}
    tab = np.zeros((len(ua), len(ub)))
    for x, y in zip(a, b): tab[ua[x], ub[y]] += 1
    c2 = lambda x: x*(x-1)/2.0
    s_ij = sum(c2(v) for v in tab.flatten()); s_a = sum(c2(v) for v in tab.sum(1))
    s_b = sum(c2(v) for v in tab.sum(0)); n = c2(len(a))
    exp = s_a*s_b/n if n else 0.0; mx = 0.5*(s_a+s_b)
    return float((s_ij-exp)/(mx-exp)) if mx != exp else 1.0

def cells(S, M, idx, core, cf, reps, ctry=None, levels=(0.30,0.50), schemes=((None,'random'),(1.0,'mnar1.0'))):
    n, m = len(idx), len(core)
    Sc = S.iloc[idx][core].values.copy()
    ctry = np.asarray(ctry if ctry is not None else ['x']*n)
    rng = np.random.default_rng(20261214)
    out, ind_err = {}, collections.defaultdict(lambda: collections.defaultdict(list))
    abst = collections.defaultdict(lambda: collections.defaultdict(list))
    for lev in levels:
        nm = max(1, int(round(lev*m)))
        for k, kn in schemes:
            rh = collections.defaultdict(list); ma = collections.defaultdict(list); t10 = collections.defaultdict(list)
            for r in range(reps):
                A = Sc.copy(); masked = {}
                for i in range(n):
                    if k is None:
                        idxm = rng.choice(m, size=nm, replace=False)
                    else:
                        z = (Sc[i]-np.nanmean(Sc[i]))/(np.nanstd(Sc[i])+1e-9)
                        w = np.exp(-k*z); w = w/w.sum()
                        idxm = rng.choice(m, size=nm, replace=False, p=w)
                    masked[i] = idxm; A[i, idxm] = np.nan
                D = np.nanmean((A[:,None,:]-A[None,:,:])**2, axis=2); np.fill_diagonal(D, np.inf)
                order = np.argsort(D, axis=1)
                tol_now = {}
                if abst[lev]:
                    for f, cs_ in abst[lev].items():
                        tol_now[f] = float(np.median([x[1] for x in cs_]))
                F = {a: Sc.copy() for a in ('carry1','donor5','country')}
                for i in range(n):
                    nb = order[i]
                    for j in masked[i]:
                        t = Sc[i, j]
                        F['carry1'][i,j] = Sc[nb[0], j]
                        don = Sc[nb[:5], j]; F['donor5'][i,j] = np.nanmean(don)
                        col = Sc[:, j]; same = (ctry == ctry[i])
                        vals = col[same & ~np.isnan(col)]
                        F['country'][i,j] = np.mean(vals) if len(vals) else np.nanmean(col)
                        for a in F: ind_err[a][(lev, core[j])].append(abs(F[a][i,j]-t))
                        est = 1.4826*np.median(np.abs(don-np.median(don)))
                        abst[lev][FAMS[core[j]]['fam62']].append((est, abs(F['donor5'][i,j]-t)))
                F['empty'] = A
                G = F['donor5'].copy()
                for i in range(n):
                    for j in masked[i]:
                        don = Sc[order[i][:5], j]
                        est = 1.4826*np.median(np.abs(don-np.median(don)))
                        if est > tol_now.get(FAMS[core[j]]['fam62'], np.inf): G[i, j] = np.nan
                F['rule_abstain'] = G
                for a in F:
                    comp = composite(pd.DataFrame(F[a], columns=core), core)
                    ok = ~np.isnan(comp) & ~np.isnan(cf)
                    rh[a].append(spearmanr(comp[ok], cf[ok]).correlation)
                    ma[a].append(np.nanmean(np.abs(comp[ok]-cf[ok])))
                    t10[a].append(len(set(np.argsort(-comp[ok])[:10]) & set(np.argsort(-cf[ok])[:10])))
            out[f'{kn}@{int(lev*100)}'] = {a: dict(rho=round(float(np.nanmedian(rh[a])),3),
                                                   mae=round(float(np.nanmedian(ma[a])),2),
                                                   top10=int(np.median(t10[a]))) for a in F}
    return out, ind_err, abst

def signature(S, M, idx, core, seed, reps=10):
    n, m = len(idx), len(core)
    Sc = S.iloc[idx][core].values.copy()
    rng = np.random.default_rng(seed)
    err = collections.defaultdict(lambda: collections.defaultdict(list))
    for lev in (0.30, 0.50):
        nm = max(1, int(round(lev*m)))
        for _ in range(reps):
            A = Sc.copy(); masked = {}
            for i in range(n):
                idxm = rng.choice(m, size=nm, replace=False); masked[i] = idxm; A[i, idxm] = np.nan
            D = np.nanmean((A[:,None,:]-A[None,:,:])**2, axis=2); np.fill_diagonal(D, np.inf)
            order = np.argsort(D, axis=1)
            for i in range(n):
                nb = order[i]
                for j in masked[i]:
                    t = Sc[i, j]
                    err['carry1'][(lev, core[j])].append(abs(Sc[nb[0], j]-t))
                    err['donor5'][(lev, core[j])].append(abs(np.nanmean(Sc[nb[:5], j])-t))
                    col = Sc[:, j]
                    err['country'][(lev, core[j])].append(abs(np.nanmean(col)-t))
    X = np.array([[np.median(err['carry1'][(l,c)]), np.median(err['donor5'][(l,c)]),
                   np.median(err['country'][(l,c)])] for c in core for l in (0.30, 0.50)])
    X = X.reshape(len(core), 6)
    Xs = (X-X.mean(0))/(X.std(0)+1e-12)
    lab = fcluster(linkage(Xs,'ward'), 3, 'maxclust')
    return lab

def main():
    df, M = load()
    S = scores(M)
    Cfull = composite(S, list(M.columns))
    cov = M.notna().sum()
    core = [c for c in M.columns if cov[c] >= 290]
    complete = M[core].notna().all(axis=1).values
    idx = np.where(complete)[0]
    res = dict(base=dict(cities=int(len(df)), countries=int(df.country.nunique()),
                         cells=int(M.notna().sum().sum()), cells_of=int(M.shape[0]*M.shape[1]),
                         core=core, n_core=len(core), complete=int(complete.sum()),
                         years={int(k):int(v) for k,v in df.year.value_counts().items()}))
    print(f'cities {len(df)} countries {df.country.nunique()} cells {M.notna().sum().sum()}/{M.shape[0]*M.shape[1]}')
    print(f'core {len(core)} complete {complete.sum()}')
    table, ind_err, abst = cells(S, M, idx, core, Cfull[idx], REPS, ctry=df.country.values[idx])
    res['table'] = table
    for k, v in table.items():
        print(f'  {k:12s} ' + ' '.join(f"{a}:{v[a]['rho']:.3f}/{v[a]['mae']:.2f}/{v[a]['top10']}" for a in v))
    # per-indicator signature, families, ARI
    sig = []
    for c in core:
        sig.append([np.median(ind_err['carry1'][(0.30,c)]), np.median(ind_err['carry1'][(0.50,c)]),
                    np.median(ind_err['donor5'][(0.30,c)]), np.median(ind_err['donor5'][(0.50,c)]),
                    np.median(ind_err['country'][(0.30,c)]), np.median(ind_err['country'][(0.50,c)])])
    X = np.array(sig); Xs = (X-X.mean(0))/(X.std(0)+1e-12)
    lab = fcluster(linkage(Xs,'ward'), 3, 'maxclust')
    sizes = collections.Counter(lab); paper = [FAMS[c]['fam62'] for c in core]
    a = ari(lab, paper)
    res['families'] = dict(sizes={int(k):int(v) for k,v in sizes.items()}, ari=round(a,3),
                           groups={int(l):[c for c,x in zip(core,lab) if x==l] for l in sorted(set(lab))})
    print('families', dict(sizes), 'ARI', round(a,3))
    res['per_indicator'] = {c: dict(zip(['c30','c50','d30','d50','k30','k50'], map(float, row))) for c,row in zip(core,sig)}
    for c,row in zip(core,sig): print(f'  {c:7s} k30 {row[4]:5.1f} k50 {row[5]:5.1f} d30 {row[2]:5.1f} c30 {row[0]:5.1f}')
    # abstention
    abst_out = {}
    for lev, fams in abst.items():
        tol = {f: float(np.median([x[1] for x in cells_])) for f, cells_ in fams.items()}
        acc = {f: float(np.mean([x[0] <= tol[f] for x in cells_])) for f, cells_ in fams.items()}
        abst_out[str(lev)] = dict(tolerance={f: round(t,2) for f,t in tol.items()},
                                  accepted={f: round(100*v,0) for f,v in acc.items()},
                                  accepted_all=round(100*float(np.mean([x[0] <= tol[f] for f,cells_ in fams.items() for x in cells_])),0))
        print(f'  abstention {lev}: tol {abst_out[str(lev)]["tolerance"]} accepted {abst_out[str(lev)]["accepted"]} all {abst_out[str(lev)]["accepted_all"]}%')
    res['abstention'] = abst_out
    stab = []
    for seed in (1, 2, 3, 4, 5, 6):
        lab_s = signature(S, M, idx, core, seed)
        stab.append(dict(seed=seed, sizes=sorted([int(v) for v in collections.Counter(lab_s).values()], reverse=True),
                         ari=round(ari(lab_s, paper), 3)))
        print('  stability seed', seed, stab[-1]['sizes'], stab[-1]['ari'])
    res['family_stability'] = stab
    # Egypt
    eg = df.country.str.contains('Egypt', case=False).values
    EG = ['P1.1','P3.1','ID3.1','ID1.2','QOL1.1','QOL2.1','ES3.1','ESI1.1','ESI2.2','QOL2.2','QOL1.2','QOL3.1','ID2.1']
    cce = eg & M[EG].notna().all(axis=1).values
    ide = np.where(cce)[0]
    eg_res, eg_ind, _ = cells(S, M, ide, EG, Cfull[ide], REPS_EG, ctry=df.country.values[ide])
    res['egypt'] = dict(n=len(EG), complete=int(cce.sum()), table=eg_res)
    print(f'Egypt: {len(EG)} indicators, {cce.sum()} complete cities')
    for k,v in eg_res.items():
        print(f'  {k:12s} ' + ' '.join(f"{a}:{v[a]['rho']:.3f}/{v[a]['mae']:.2f}/{v[a]['top10']}" for a in v))
    json.dump(res, open(OUT,'w'), indent=1)
    print('written', OUT)

if __name__ == '__main__':
    main()
