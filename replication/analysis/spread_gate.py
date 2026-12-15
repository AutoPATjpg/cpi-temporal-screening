"""A spread gate on the same 8,406 interior cells, against the five-year cap.

Spread of a cell = the absolute difference in points between the two documented values that
bracket it (|next documented value - previous documented value|). A spread gate accepts a cell
when its spread is at or below a threshold.

Reported for every operating point: coverage, median absolute error of the accepted cells,
share within five points, and the same two statistics on relative error, so the absolute
metric does not decide the answer.

Compared with: the five-year cap as the paper applies it (accept when the nearest documented
year is within five years), the density gate (accept only the densest documentation bands),
accepting every cell, and the combination of cap and spread threshold.
"""
import sys, collections, statistics as st
sys.path.insert(0, '/workspace/cpi-temporal-screening/replication/analysis')
import recovery_methods as R

BANDS = ['annual', '3-yearly', '5-yearly', '10-yearly']


def band_of_spacing(sp):
    return 'annual' if sp <= 1.5 else '3-yearly' if sp <= 3.5 else '5-yearly' if sp <= 5.5 else '10-yearly'


def med(v):
    return st.median(v) if v else float('nan')


def share(v, k):
    return sum(1 for x in v if x <= k) / len(v) if v else float('nan')


def quantile(v, q):
    s = sorted(v)
    return s[min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))]


rows, panel = R.load_panel()
cells = R.cells_of(rows, panel)
for c in cells:
    k = (c['country'], c['city'], c['indicator'])
    ys = sorted(panel[k])
    sp = st.median([ys[i + 1] - ys[i] for i in range(len(ys) - 1)]) if len(ys) > 1 else 99
    c['density'] = band_of_spacing(sp)
    c['err'] = abs(R.m_interp(c) - c['vt'])
    c['rel'] = c['err'] / c['vt'] if c['vt'] else float('nan')
    c['spread'] = abs(c['vn'] - c['vp'])
    est, gap, cap, ok = R.paper_rule(c)
    c['rule_gap'] = gap
    c['cap_ok'] = ok

N = len(cells)
relc = [c for c in cells if c['rel'] == c['rel']]
print('cells %d interior; %d with a non-zero hidden value for the relative-error columns' % (N, len(relc)))
print('spread: median %.1f, quartiles %.1f / %.1f / %.1f, p90 %.1f, max %.1f points'
      % (med([c['spread'] for c in cells]), quantile([c['spread'] for c in cells], 0.25),
         quantile([c['spread'] for c in cells], 0.5), quantile([c['spread'] for c in cells], 0.75),
         quantile([c['spread'] for c in cells], 0.9), max(c['spread'] for c in cells)))


def row(sel, label):
    e = [c['err'] for c in sel]
    r = [c['rel'] for c in sel if c['rel'] == c['rel']]
    return '%-26s %6d %7.1f%% %9.2f %8.3f %10.3f %9.3f' % (
        label, len(sel), 100.0 * len(sel) / N, med(e), share(e, 5), med(r), share(r, 0.05))


HDR = '%-26s %6s %8s %9s %8s %10s %9s' % ('operating point', 'cells', 'cover', 'median',
                                          'w/in 5', 'median rel', 'rel w/in 5%')
print('\nA. Accept every cell, and the paper\'s cap as it applies it')
print(HDR)
print(row(cells, 'accept every cell'))
for cap in (1, 2, 3, 5, 10):
    print(row([c for c in cells if c['rule_gap'] <= cap], 'cap %d years' % cap))

print('\nB. The density gate, by the densest bands admitted')
print(HDR)
for k in (1, 2, 3, 4):
    print(row([c for c in cells if BANDS.index(c['density']) < k], 'bands: ' + '+'.join(BANDS[:k])))

print('\nC. The spread gate, threshold swept')
print(HDR)
grid = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 10, 12.5, 15, 20, 25, 30, 40, 50, 75, 100]
for t in grid:
    print(row([c for c in cells if c['spread'] <= t], 'spread <= %g points' % t))

print('\nD. Matched comparison: at the coverage each cap gate gives, what does the spread gate do?')
print(HDR)
for cap in (1, 2, 3, 5, 10):
    sel = [c for c in cells if c['rule_gap'] <= cap]
    cov = len(sel) / N
    tau = quantile([c['spread'] for c in cells], cov)
    print(row(sel, 'cap %d years' % cap))
    print(row([c for c in cells if c['spread'] <= tau], '  spread <= %.2f (same cover)' % tau))

print('\nE. Matched the other way: at the median error each cap gate gives, how much coverage '
      'does the spread gate hold?')
for cap in (1, 2, 3, 5, 10):
    sel = [c for c in cells if c['rule_gap'] <= cap]
    target = med([c['err'] for c in sel])
    best = None
    for i in range(1, 1001):
        tau = quantile([c['spread'] for c in cells], i / 1000.0)
        sub = [c for c in cells if c['spread'] <= tau]
        if med([c['err'] for c in sub]) <= target:
            best = (tau, len(sub), med([c['err'] for c in sub]))
    print('  cap %2d years: coverage %5.1f%%, median %.2f  ->  spread gate reaches that median at '
          'spread <= %.2f with coverage %5.1f%% (median %.2f)'
          % (cap, 100.0 * len(sel) / N, target, best[0], 100.0 * best[1] / N, best[2]))

print('\nF. The combination: five-year cap and spread threshold together')
print(HDR)
print(row(cells, 'no gate'))
print(row([c for c in cells if c['cap_ok']], 'cap 5 only'))
for t in (1, 2, 3, 5, 7.5, 10, 15, 20, 30):
    print(row([c for c in cells if c['cap_ok'] and c['spread'] <= t], 'cap 5 and spread <= %g' % t))

print('\nG. Do the two gates pick out the same cells?')
ref = [c for c in cells if not c['cap_ok']]
print('  the cap refuses %d cells; their median spread %.1f points, against %.1f on the cells it accepts'
      % (len(ref), med([c['spread'] for c in ref]), med([c['spread'] for c in cells if c['cap_ok']])))
for t in (5, 10, 20):
    big = [c for c in cells if c['spread'] > t]
    print('  spread > %-3g points: %4d cells, of which the cap also refuses %3d (%.0f%%)'
          % (t, len(big), sum(1 for c in big if not c['cap_ok']),
             100.0 * sum(1 for c in big if not c['cap_ok']) / len(big)))

print('\nH. The spread gate where the cap cannot reach: cells the cap accepts')
print(HDR)
acc = [c for c in cells if c['cap_ok']]
print(row(acc, 'cap 5 accepted'))
for t in (2, 5, 10, 20, 30):
    print(row([c for c in acc if c['spread'] <= t], '  of those, spread <= %g' % t))
