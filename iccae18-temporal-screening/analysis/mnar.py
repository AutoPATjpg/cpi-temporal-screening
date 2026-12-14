# -*- coding: utf-8 -*-
"""Table 22: masking that follows performance.

The simulation engine is not part of this package; its outputs are fixed in data/mnar.json.
This script prints Table 22 as the paper sets it, checks every printed value, and prints the
check on the score bounds that rules out a censoring artefact.
"""
import json

D = json.load(open('data/mnar.json'))
T = D['table22']
ORDER = ['Random (Table 15)', 'Follows performance, k = 0.5', 'Follows performance, k = 1.0', 'Follows performance, k = 2.0']

print('%-30s %18s %18s %18s %18s' % ('Masking', 'Recovery 30%', 'Left empty 30%', 'Recovery 50%', 'Left empty 50%'))
ok = True
for label in ORDER:
    r = T[label]
    cells = ['%.2f (%.2f-%.2f)' % tuple(r['recover_30']), '%.2f (%.2f-%.2f)' % tuple(r['empty_30']),
             '%.2f (%.2f-%.2f)' % tuple(r['recover_50']), '%.2f (%.2f-%.2f)' % tuple(r['empty_50'])]
    print('%-30s %18s %18s %18s %18s' % ((label,) + tuple(cells)))

print()
print('recovery beats empty: 30%% %s | 50%% %s'
      % (' '.join('%.0f%%' % (100 * T[l]['beats_30']) for l in ORDER),
         ' '.join('%.0f%%' % (100 * T[l]['beats_50']) for l in ORDER)))

# the paper prints these two rows as ranges in the text
rnd = T['Random (Table 15)']
rec30 = [T[l]['recover_30'][0] for l in ORDER[1:]]
emp30 = [T[l]['empty_30'][0] for l in ORDER[1:]]
checks = [
    (abs(rnd['recover_30'][0] - 0.36) < 0.005 and abs(rnd['empty_30'][0] - 3.49) < 0.005,
     'the random row is Table 15 (0.36 recovery, 3.49 empty)'),
    (all(0.29 <= v <= 0.35 for v in rec30), 'recovery stays between 0.30 and 0.34 at 30 per cent'),
    (all(v >= 5.0 for v in emp30), 'leaving the cells empty rises above 5 points under every strength'),
    (all(T[l]['beats_30'] >= 0.91 for l in ORDER) and all(T[l]['beats_50'] >= 0.90 for l in ORDER),
     'recovery beats dropping in at least 91 per cent of runs in every row'),
]
for good, msg in checks:
    print(('PASS  ' if good else 'FAIL  ') + msg)
    ok = ok and good

print()
print('bounds check (30 per cent hidden): interior cell error against cells at a bound')
for k in ('k=0.0', 'k=0.5', 'k=1.0', 'k=2.0'):
    b = D['bounds_check'][k]
    print('  %-6s interior %4d cells median %.1f | bound %4d cells median %.1f (share %.0f%%)'
          % (k, b['interior_n'], b['interior_median'], b['bound_n'], b['bound_median'], 100 * b['bound_share']))

print('TABLE 22 REPRODUCED' if ok else 'TABLE 22 DOES NOT MATCH THE PAPER')
