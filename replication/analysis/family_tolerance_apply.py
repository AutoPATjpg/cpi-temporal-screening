# -*- coding: utf-8 -*-
"""Apply the family-cell tolerance to the Alexandria file.

The rule Main set on 14 December 2026: the tolerance of a cell is the median measured error of
its own cell — behaviour family x documentation density x gap band — and a cell with fewer than
100 cases is widened (first to the neighbouring gap band, then to all bands, then to all
densities) with the widening recorded.

Gates kept from the run: the seven indicators removed by the entry rule, cells with no value, a
gap beyond the ten years the experiment measured, a carry outside the indicator's declared lag,
and cells with no printed benchmark (no score).

This is an independent check on the calculation agent's figures, not a replacement for them.
"""
import collections, json, re
import numpy as np
import fingerprint as F
import openpyxl

WB = '/downloads/CPI_Alexandria_2014_2024_final_FINAL-5525e271.xlsx'
V5 = '/downloads/CPI_62_V2_Ladder_v5-1ee71d2f.xlsx'
MIN_CELL = 100


def band(g):
    return '0-2' if g <= 2 else ('3-5' if g <= 5 else '6-10')


sps = F.specs()
ext = json.load(open('/downloads/sim/extract_v5.json'))
cs = ext['cluster_sig']
sizes = collections.Counter(cs.values())
# declared mapping (methodology item 13b): B = per-capita shares; A = densities, composite indices,
# measurement levels, demographic and income averages, ratios between two quantities; C = the rest.
# It is a declared link, not an experimental result.
A_FAMS = {'كثافات', 'مؤشرات مركبة ومعاملات', 'مستويات القياس', 'متوسطات ديموغرافية ودخلية', 'نسب بين كميتين مختلفتين'}
B_FAMS = {'أنصبة فردية'}
FAM_OF_CODE = {}
_ws = openpyxl.load_workbook(WB, data_only=True, read_only=True)['القيم النهائية']
for _r in list(_ws.iter_rows(values_only=True))[1:]:
    if _r[0] and str(_r[0]).strip():
        _af = str(_r[3]).strip()
        FAM_OF_CODE[str(_r[0]).strip()] = 'B' if _af in B_FAMS else ('A' if _af in A_FAMS else 'C')
fam = {s['code']: FAM_OF_CODE.get(s['code'], 'C') for s in sps}

cap = {}
for r in list(openpyxl.load_workbook(V5, data_only=True, read_only=True)['V2_ladder_62'].iter_rows(values_only=True))[1:]:
    if not r[1]:
        continue
    m = re.match(r'\s*(\d+)', str(r[15] or ''))
    cap[str(r[1]).strip()] = int(m.group(1)) if m else None

# measured cells
rows = F.run(reps=120)[1]
raw = collections.defaultdict(list)
for r in rows:
    raw[(fam[sps[r['i']]['code']], r['dens'], band(r['gap']), r['method'])].append(r['rel'])


def lookup(f, dens, b, meth):
    """median of the cell, widened until it holds MIN_CELL cases; returns (median, source)"""
    steps = [(f, dens, b, meth),
             (f, dens, '0-5' if b in ('0-2', '3-5') else '3-10', meth),
             (f, dens, 'all', meth),
             (f, 'all', 'all', meth)]
    for k in steps:
        if k[2] in ('0-5', '3-10', 'all') or k[1] == 'all':
            pool = []
            for (ff, dd, bb, mm), v in raw.items():
                if ff != k[0] or mm != k[3]:
                    continue
                if k[1] != 'all' and dd != k[1]:
                    continue
                if k[2] == '0-5' and bb not in ('0-2', '3-5'):
                    continue
                if k[2] == '3-10' and bb not in ('3-5', '6-10'):
                    continue
                pool += v
            if len(pool) >= MIN_CELL:
                return round(float(np.median(pool)), 1), k
        else:
            v = raw.get(k, [])
            if len(v) >= MIN_CELL:
                return round(float(np.median(v)), 1), k
    v = raw.get((f, dens, b, meth), [])
    return (round(float(np.median(v)), 1) if v else None), ('insufficient',)


wb = openpyxl.load_workbook(WB, data_only=True, read_only=True)
vr = [r for r in list(wb['القيم النهائية'].iter_rows(values_only=True))[1:] if r[0] and str(r[0]).strip()]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


sub = lambda c: re.match(r'([A-Z]+\d)', c).group(1)
n_sub = collections.Counter(sub(str(r[0]).strip()) for r in vr if int(r[4]) == 2014)

summary = {}
cells_all = {}
for y in (2014, 2024):
    cells, widen, rows_out = [], collections.Counter(), []
    for r in vr:
        if int(r[4]) != y:
            continue
        c = str(r[0]).strip()
        err, sc, g, reason = num(r[11]), num(r[14]), num(r[8]), str(r[19] or '')
        if 'مستبعد' in reason or num(r[5]) is None:
            continue
        if g is not None and g > 10:
            continue
        if g is not None and cap.get(c) is not None and g > cap[c]:
            continue
        m = re.search(r'خلية\s+([ABC])/([A-Za-z0-9\-]+)', reason)
        if not m or err is None or sc is None:
            continue
        f, dens = m.group(1), m.group(2)
        meth = 'growth' if 'تمديد نمو' in reason else 'carry'
        tol, src = lookup(f, dens, band(g), meth)
        if tol is None:
            continue
        widen[src[2] if src[0] != 'insufficient' else 'insufficient'] += 1
        acc = err <= tol
        rows_out.append(dict(code=c, year=y, family=f, density=dens, band=band(g), method=meth,
                             gap=g, err=round(err, 2), tol=round(tol, 2), accepted=bool(acc),
                             score=sc, source='%s/%s' % (src[0], src[2]) if src[0] != 'insufficient' else 'insufficient'))
        if acc:
            cells.append((c, sc, err, tol))
    dims = collections.defaultdict(list)
    for c, s, _, _ in cells:
        dims[re.match(r'([A-Z]+)', c).group(1)].append(s)
    dv = {k: float(np.mean(v)) for k, v in dims.items()}
    comp = float(np.mean(list(dv.values()))) if dv else float('nan')
    summary[y] = dict(accepted=len(cells), composite=comp, dims={k: round(v, 1) for k, v in sorted(dv.items())},
                      widening=dict(widen))
    cells_all[y] = rows_out
    print('%d: accepted %d, composite %.1f' % (y, len(cells), comp))
    print('   dimensions', summary[y]['dims'])
    print('   tolerance source', summary[y]['widening'])

json.dump({'summary': {'%d' % y: summary[y] for y in summary},
           'cells': {'%d' % y: cells_all[y] for y in cells_all}},
          open('/downloads/sim/family_tolerance_apply.json', 'w'), ensure_ascii=False, indent=1)
