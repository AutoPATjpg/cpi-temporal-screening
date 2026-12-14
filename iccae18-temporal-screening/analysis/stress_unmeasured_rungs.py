# -*- coding: utf-8 -*-
"""Section 6.4 stress test: what happens if the 53 cells that rest on a rung the
experiment never measured carry twice the carry-rung error.

The 53 cells are the ones whose value comes from a recomposition of official
components (27) or from a substitute at another geographic level (26). Each
carries the error of the carry rung available for its series rather than a
measured error of its own method, so the stress doubles that error and drops the
cell from the score when the doubled error exceeds its tolerance.

Prints, for each assessment year: the published composite, the cells that leave,
and the composite and dimension scores that remain. The published values are
7 cells leaving in 2014 and 10 in 2024, composites of 46.9 on 15 cells and 59.8
on 13, and a governance dimension in 2024 of 90.9 on a single cell.
"""
import openpyxl, collections, re

WB = 'data/CPI_Alexandria_2014_2024_final_FINAL-f3699cd4.xlsx'
DIMS = ['P', 'ID', 'QOL', 'ESI', 'ES', 'UGL']
RECOMPOSED = 'إعادة حساب من مكونات رسمية'
SUBSTITUTE = ('تقدير/بديل قومي', 'بديل محافظة')

rows = [r for r in list(openpyxl.load_workbook(WB, data_only=True, read_only=True)['القيم النهائية'].iter_rows(values_only=True))[1:] if r[0]]


def num(x):
    try:
        return float(x)
    except Exception:
        return None


dim = lambda c: re.match(r'([A-Z]+)', c).group(1)


def composite(cells):
    dm = collections.defaultdict(list)
    for c, v in cells.items():
        dm[dim(c)].append(v['score'])
    dv = {k: sum(v) / len(v) for k, v in dm.items()}
    return sum(dv.values()) / len(dv), {k: round(v, 1) for k, v in dv.items()}, len(cells)


PUBLISHED = {'2014': dict(left=7, cells=15, comp=46.9),
             '2024': dict(left=10, cells=13, comp=59.8)}

ok = True
for year in ('2014', '2024'):
    cells = {}
    for r in rows:
        if str(r[4]) != year:
            continue
        code = str(r[0]).strip()
        if 'مستبعد' in str(r[19] or ''):
            continue
        score = num(r[14])
        if score is None or str(r[13]).strip() != 'نعم':
            continue
        method = str(r[10] or '').strip()
        cells[code] = dict(score=score, err=num(r[11]), tol=num(r[12]),
                           assumed=method == RECOMPOSED or method in SUBSTITUTE)
    base, _, nbase = composite(cells)
    kept = {c: v for c, v in cells.items()
            if not (v['assumed'] and v['err'] is not None and v['tol'] is not None and 2 * v['err'] > v['tol'])}
    left = sorted(c for c in cells if c not in kept)
    comp, dims, n = composite(kept)
    print('%s  base %.2f on %d cells, %d of them on an unmeasured rung' % (
        year, base, nbase, sum(1 for v in cells.values() if v['assumed'])))
    print('      stress: %d cells leave (%s)' % (len(left), ', '.join(left)))
    print('      stress composite %.2f on %d cells; %s' % (comp, n, ' '.join('%s %.1f' % (k, dims[k]) for k in DIMS if k in dims)))
    exp = PUBLISHED[year]
    match = (len(left) == exp['left'] and n == exp['cells'] and abs(comp - exp['comp']) < 0.05)
    ok = ok and match
    print('      published: %d leave, %d cells, %.1f -> %s' % (exp['left'], exp['cells'], exp['comp'], 'MATCH' if match else 'MISMATCH'))
    if year == '2024':
        gov = dims.get('UGL')
        print('      governance 2024: %s (published 90.9 on one cell) -> %s' % (
            gov, 'MATCH' if gov is not None and abs(gov - 90.9) < 0.05 else 'MISMATCH'))
        ok = ok and gov is not None and abs(gov - 90.9) < 0.05

# The harsher definition the paper warns against: double the error of every scored
# cell, not only of the 53 that rest on an unmeasured rung.
PUBLISHED_ALL = {'2014': dict(left=13, cells=9, comp=35.4),
                 '2024': dict(left=13, cells=10, comp=57.6)}
print()
print('harsher definition, every scored cell doubled (quoted in section 6.4):')
for year in ('2014', '2024'):
    cells = {}
    for r in rows:
        if str(r[4]) != year:
            continue
        if 'مستبعد' in str(r[19] or ''):
            continue
        score = num(r[14])
        if score is None or str(r[13]).strip() != 'نعم':
            continue
        cells[str(r[0]).strip()] = dict(score=score, err=num(r[11]), tol=num(r[12]))
    kept = {c: v for c, v in cells.items()
            if not (v['err'] is not None and v['tol'] is not None and 2 * v['err'] > v['tol'])}
    left = len(cells) - len(kept)
    comp, _, n = composite(kept)
    exp = PUBLISHED_ALL[year]
    match = left == exp['left'] and n == exp['cells'] and abs(comp - exp['comp']) < 0.05
    ok = ok and match
    print('   %s  %d cells leave, composite %.2f on %d cells (published %d, %.1f, %d) -> %s' % (
        year, left, comp, n, exp['left'], exp['comp'], exp['cells'], 'MATCH' if match else 'MISMATCH'))

print('ALL PUBLISHED STRESS VALUES REPRODUCED' if ok else 'STRESS VALUES DO NOT MATCH THE PAPER')
