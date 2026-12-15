"""TEST TWO, the other families: does the band belong to the rule or to coverage shares?

Two bases in the package carry time series outside the coverage-share family:

  data/alexandria_block_masking_series.csv  9 Alexandria series, 4 families: event rate,
                                            share of a whole, density, per-capita
  data/egypt_series_62.xlsx sheet P3.1_unemployment
                                            27 governorates over the years of the yearbook,
                                            share of a whole, annual

For every family: the ladder's order (interpolation against carry), the spread-to-error
relation, and the gap-band widths, all in relative error (per cent of the hidden value) so the
families' different units do not decide the answer. Coverage shares are recomputed the same way
from the UN panel for comparison.
"""
import sys, csv, collections, statistics as st
import recovery_methods as R
import openpyxl
from pathlib import Path

BASE = str(Path(__file__).resolve().parents[1] / "data")
BANDS = [('1', 1, 1), ('2-5', 2, 5), ('6-10', 6, 10), ('11+', 11, 10 ** 6)]


def spearman(x, y):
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
    rx, ry = ranks(x), ranks(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float('nan')


def med(v):
    return st.median(v) if v else float('nan')


def band_of(span):
    for name, lo, hi in BANDS:
        if lo <= span <= hi:
            return name
    return '11+'


def cells_from_series(series, family_of):
    """Every documented year that has a documented year on each side, masked in turn."""
    out = []
    for (name, fam), d in series.items():
        ys = sorted(d)
        for i in range(1, len(ys) - 1):
            p, t, n = ys[i - 1], ys[i], ys[i + 1]
            vp, vt, vn = d[p], d[t], d[n]
            if not vt:
                continue
            est = vp + (vn - vp) * (t - p) / (n - p)
            out.append(dict(series=name, family=fam, p=p, t=t, n=n, vp=vp, vt=vt, vn=vn,
                            span=t - p, gap=min(t - p, n - t),
                            e_interp=abs(est - vt) / abs(vt),
                            e_carry=abs(vp - vt) / abs(vt),
                            spread=abs(vn - vp) / abs(vt)))
    return out


# ---------------------------------------------------------------- Alexandria series
alex = collections.defaultdict(dict)
fam_of = {}
with open(BASE + '/alexandria_block_masking_series.csv') as f:
    for r in csv.DictReader(f):
        alex[(r['indicator'], r['family'])][int(r['year'])] = float(r['value'])
        fam_of[r['indicator']] = r['family']
alex_cells = cells_from_series(alex, fam_of)

# ---------------------------------------------------------------- Egypt unemployment
wb = openpyxl.load_workbook(BASE + '/egypt_series_62.xlsx', read_only=True, data_only=True)
ws = wb['P3.1_unemployment']
it = ws.iter_rows(values_only=True)
hdr = list(next(it))
egy = collections.defaultdict(dict)
for r in it:
    row = dict(zip(hdr, r))
    if row['governorate'] and row['year'] and row['total'] is not None:
        egy[('P3.1 unemployment, ' + str(row['governorate']), 'share of a whole')][int(row['year'])] = float(row['total'])
egy_cells = cells_from_series(egy, None)

# ---------------------------------------------------------------- coverage shares
rows, panel = R.load_panel()
un = collections.defaultdict(dict)
for k, d in panel.items():
    un[('%s | %s, %s' % (k[2], k[0], k[1]), 'coverage shares')] = {y: v for y, v in d.items()}
un_cells = cells_from_series(un, None)

print('cells available for an interior masking test')
for label, cs in (('coverage shares (UN panel)', un_cells), ('Alexandria series', alex_cells),
                  ('Egypt unemployment panel', egy_cells)):
    fams = collections.Counter(c['family'] for c in cs)
    print('  %-28s %5d cells  %s' % (label, len(cs), dict(fams)))

HDR = '%-22s %5s %9s %9s %9s %8s' % ('family', 'cells', 'interp med', 'carry med', 'carry beats', 'rho spread')


def block(cs, label):
    print('\n%s' % label)
    print(HDR)
    byfam = collections.defaultdict(list)
    for c in cs:
        byfam[c['family']].append(c)
    for fam in sorted(byfam, key=lambda f: -len(byfam[f])):
        v = byfam[fam]
        beats = sum(1 for c in v if c['e_carry'] < c['e_interp']) / len(v)
        print('%-22s %5d %9.3f %9.3f %8.0f%% %8s'
              % (fam[:22], len(v), med([c['e_interp'] for c in v]),
                 med([c['e_carry'] for c in v]), 100 * beats,
                 '%+.2f' % spearman([c['spread'] for c in v],
                                    [c['e_interp'] for c in v]) if len(v) > 5 else '-'))


block(un_cells, 'Coverage shares, the family the paper\'s test exercises (relative error)')
block(alex_cells, 'The Alexandria series, four families (relative error)')
block(egy_cells, 'The Egyptian unemployment panel (relative error)')

print('\nGap-band medians of relative error, per family: does the band travel?')
print('%-22s %-8s %5s %9s %9s' % ('family', 'band', 'cells', 'interp', 'carry'))
for label, cs in (('coverage shares', un_cells), ('Alexandria', alex_cells), ('Egypt', egy_cells)):
    byfam = collections.defaultdict(list)
    for c in cs:
        byfam[c['family']].append(c)
    for fam in sorted(byfam, key=lambda f: -len(byfam[f])):
        v = byfam[fam]
        for bname, lo, hi in BANDS:
            sub = [c for c in v if band_of(c['span']) == bname]
            if len(sub) < 5:
                continue
            print('%-22s %-8s %5d %9.3f %9.3f' % (fam[:22], bname, len(sub),
                                                  med([c['e_interp'] for c in sub]),
                                                  med([c['e_carry'] for c in sub])))

print('\nThe declared cap against the band each family actually shows')
for label, cs in (('coverage shares', un_cells), ('Alexandria', alex_cells), ('Egypt', egy_cells)):
    byfam = collections.defaultdict(list)
    for c in cs:
        byfam[c['family']].append(c)
    for fam in sorted(byfam, key=lambda f: -len(byfam[f])):
        v = byfam[fam]
        inside = [c for c in v if c['gap'] <= R.CAP.get(fam, 5)]
        outside = [c for c in v if c['gap'] > R.CAP.get(fam, 5)]
        print('  %-20s cap %2d years: inside %4d cells median %.3f | outside %4d cells median %s'
              % (fam[:20], R.CAP.get(fam, 5), len(inside), med([c['e_interp'] for c in inside]),
                 len(outside), '%.3f' % med([c['e_interp'] for c in outside]) if outside else '-'))

print('\nChecks on the interpretation of the family comparison')
base_interiors = R.cells_of(rows, panel)
zero_targets = sum(c['vt'] == 0 for c in base_interiors)
assert len(base_interiors) - zero_targets == len(un_cells)
print('basic-services interiors: %s; zero targets excluded: %s; relative-error sample: %s'
      % (len(base_interiors), zero_targets, len(un_cells)))
for label, cs in (('basic services', un_cells), ('Alexandria', alex_cells), ('Egypt', egy_cells)):
    for family in sorted({c['family'] for c in cs}):
        sub = [c for c in cs if c['family'] == family]
        r = spearman([abs(c['vn'] - c['vp']) for c in sub], [c['e_interp'] for c in sub])
        n_long = sum(c['span'] > 5 for c in sub)
        print('%s, %s: raw spread vs relative error rho %+.2f; preceding gaps >5 years: %d'
              % (label, family, r, n_long))
