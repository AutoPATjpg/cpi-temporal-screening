"""Does the density term separate better from worse cells on the global panel?

The paper's density term is the documentation-density design factor of the simulation
engine (sim/sim2.py, DENSITY): annual, 3-yearly, 5-yearly, 10-yearly. On the real panel a
series is put in the band of its own documentation cadence, the median spacing between its
consecutive documented years: <=1.5 annual, <=3.5 3-yearly, <=5.5 5-yearly, else 10-yearly.

Everything is computed on the cells the paper's rule answers (interpolation inside the
five-year cap for coverage shares), and repeated on all 8,406 interior cells as a check.
"""
import sys, collections, statistics as st
sys.path.insert(0, '/workspace/cpi-temporal-screening/replication/analysis')
import recovery_methods as R

BANDS = ['annual', '3-yearly', '5-yearly', '10-yearly']


def band_of_spacing(sp):
    if sp <= 1.5:
        return 'annual'
    if sp <= 3.5:
        return '3-yearly'
    if sp <= 5.5:
        return '5-yearly'
    return '10-yearly'


def ranks(v):
    s = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[s[k]] = avg
        i = j + 1
    return r


def spearman(x, y):
    rx, ry = ranks(x), ranks(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float('nan')


def med(v):
    return st.median(v) if v else float('nan')


def w5(v):
    return sum(1 for e in v if e <= 5) / len(v) if v else float('nan')


rows, panel = R.load_panel()
cells = R.cells_of(rows, panel)

for c in cells:
    k = (c['country'], c['city'], c['indicator'])
    ys = sorted(panel[k])
    sp = st.median([ys[i + 1] - ys[i] for i in range(len(ys) - 1)]) if len(ys) > 1 else 99
    c['density'] = band_of_spacing(sp)
    c['spacing'] = sp
    c['err'] = abs(R.m_interp(c) - c['vt'])
    est, gap, cap, ok = R.paper_rule(c)
    c['rule_gap'] = gap
    c['accepted'] = ok
    c['local_spread'] = abs(c['vn'] - c['vp'])

# base-year cross-city dispersion per indicator: the earliest year in which at least 20
# cities carry a documented value for that indicator
disp = {}
byind = collections.defaultdict(list)
for c in cells:
    byind[c['indicator']].append(c)
for ind, cs in byind.items():
    years = sorted({y for c in cs for y in panel[(c['country'], c['city'], ind)]})
    base = None
    for y in years:
        vals = [panel[(c['country'], c['city'], ind)][y] for c in cs
                if y in panel[(c['country'], c['city'], ind)]]
        if len(vals) >= 20:
            base = (y, vals)
            break
    if base is None:
        y, vals = years[0], [panel[(c['country'], c['city'], ind)][years[0]] for c in cs
                             if years[0] in panel[(c['country'], c['city'], ind)]]
    else:
        y, vals = base
    vals = sorted(vals)
    q1 = vals[int(0.25 * (len(vals) - 1))]
    q3 = vals[int(0.75 * (len(vals) - 1))]
    disp[ind] = dict(base_year=y, n=len(vals), iqr=q3 - q1, sd=st.pstdev(vals) if len(vals) > 1 else 0.0,
                     med=st.median(vals))
    for c in cs:
        c['disp'] = disp[ind]['iqr']
        c['disp_sd'] = disp[ind]['sd']

acc = [c for c in cells if c['accepted']]
print('cells: %d interior, %d answered by the rule, %d refused' % (len(cells), len(acc), len(cells) - len(acc)))

print('\n1. The cells the rule answers, by the density term\'s own bands')
print('   %-10s %6s %9s %8s %9s %9s' % ('band', 'cells', 'median', 'w/in 5', 'median gap', 'median spread'))
for b in BANDS:
    v = [c for c in acc if c['density'] == b]
    if not v:
        print('   %-10s %6d' % (b, 0))
        continue
    print('   %-10s %6d %9.2f %8.3f %9.1f %9.1f'
          % (b, len(v), med([c['err'] for c in v]), w5([c['err'] for c in v]),
             med([c['rule_gap'] for c in v]), med([c['local_spread'] for c in v])))

bi = {b: i + 1 for i, b in enumerate(BANDS)}
print('\n   Spearman on the answered cells: |error| vs density band %+0.3f, vs gap %+0.3f, '
      'vs local spread of the two neighbours %+0.3f'
      % (spearman([c['err'] for c in acc], [bi[c['density']] for c in acc]),
         spearman([c['err'] for c in acc], [c['rule_gap'] for c in acc]),
         spearman([c['err'] for c in acc], [c['local_spread'] for c in acc])))

# ---------------------------------------------------------------- control 1: base-year dispersion
print('\n2. Controlling for base-year cross-city dispersion (IQR of the indicator across '
      'cities in its base year), indicators split into terciles')
inds = sorted(byind)
order = sorted(inds, key=lambda i: disp[i]['iqr'])
third = len(order) // 3
groups = {'low': order[:third], 'middle': order[third:2 * third], 'high': order[2 * third:]}
print('   %-8s %5s %8s %s' % ('stratum', 'inds', 'IQR med', ' '.join('%-24s' % b for b in BANDS)))
for name, ids in groups.items():
    line = []
    for b in BANDS:
        v = [c['err'] for c in acc if c['density'] == b and c['indicator'] in set(ids)]
        line.append('n=%-5d %6s' % (len(v), '%.2f' % med(v) if v else '-'))
    print('   %-8s %5d %8.1f %s' % (name, len(ids), med([disp[i]['iqr'] for i in ids]),
                                    ' '.join('%-24s' % x for x in line)))
for name, ids in groups.items():
    v = [c['err'] for c in acc if c['indicator'] in set(ids)]
    print('   within %-7s: |error| vs density band %+0.3f (n=%d)'
          % (name, spearman(v, [bi[c['density']] for c in acc if c['indicator'] in set(ids)]), len(v)))

# ---------------------------------------------------------------- control 2: local spread
print('\n3. Controlling for the local spread of the two bracketing observations (points), '
      'answered cells split into quartiles')
vals = sorted(c['local_spread'] for c in acc)
cuts = [vals[int(q * (len(vals) - 1))] for q in (0.25, 0.5, 0.75)]
print('   quartile cuts: %.1f / %.1f / %.1f points' % tuple(cuts))
for qi in range(4):
    lo = -1 if qi == 0 else cuts[qi - 1]
    hi = cuts[qi] if qi < 3 else 10 ** 9
    sub = [c for c in acc if lo < c['local_spread'] <= hi]
    line = []
    for b in BANDS:
        v = [c['err'] for c in sub if c['density'] == b]
        line.append('n=%-5d %6s' % (len(v), '%.2f' % med(v) if v else '-'))
    print('   Q%d (%.1f-%.1f) %5d %s' % (qi + 1, max(lo, 0), min(hi, 999), len(sub),
                                        ' '.join('%-24s' % x for x in line)))
    if len(sub) > 30:
        print('      |error| vs density band %+0.3f'
              % spearman([c['err'] for c in sub], [bi[c['density']] for c in sub]))

# ---------------------------------------------------------------- check on every cell
print('\n4. Same table on all 8,406 interior cells (answered or not), for a check')
print('   %-10s %6s %9s %8s' % ('band', 'cells', 'median', 'w/in 5'))
for b in BANDS:
    v = [c for c in cells if c['density'] == b]
    print('   %-10s %6d %9.2f %8.3f' % (b, len(v), med([c['err'] for c in v]), w5([c['err'] for c in v])))
print('   Spearman on all cells: |error| vs density band %+0.3f'
      % spearman([c['err'] for c in cells], [bi[c['density']] for c in cells]))

print('\n5. The density term against the dispersion term, both as three-level orderings')
print('   %-10s %8s %8s %8s' % ('band', 'cells', 'med IQR', 'med err'))
for b in BANDS:
    v = [c for c in acc if c['density'] == b]
    print('   %-10s %8d %8.1f %8.2f' % (b, len(v), med([c['disp'] for c in v]),
                                        med([c['err'] for c in v])))
