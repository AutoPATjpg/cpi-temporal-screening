# -*- coding: utf-8 -*-
"""Table 21: how the cost of a definitional substitute moves with the size of the bias.

The simulation engine behind section 4 is not part of this package; its outputs are
fixed as data. This script reads data/bias_sensitivity.json, which holds the three
sensitivity runs behind Table 21 of section 6.4 and the crossover run the text cites,
and prints the table as the paper sets it, then checks every printed value.

The bias is the shift applied to the score of the substituted indicators, shared inside
the dimension, plus an idiosyncratic draw of 3 points per cell. Everything else in the
design is held fixed: 200 replicates, the seed of the independent row of Table 15, 30 and
50 per cent of the indicators substituted, independent errors.
"""
import json

DATA = json.load(open('data/bias_sensitivity.json'))
RUNS = DATA['runs']
ORDER = ['4 and 2', '8 and 4', '12 and 8']

# the values as Table 21 prints them
PRINTED = {'4 and 2': ('1.01', '1.81', '0.33', '1.70', '22%'),
           '8 and 4': ('2.06', '1.81', '0.33', '3.40', '30%'),
           '12 and 8': ('2.96', '1.81', '0.33', '5.01', '32%')}

head = ['Bias', 'Definitional 30%', 'Left empty 30%', 'Temporal 30%', 'Definitional 50%', 'Rank inverted']
print('%-12s %16s %14s %12s %15s %13s' % tuple(head))
ok = True
for label in ORDER:
    r = RUNS[label]
    row = ('%.2f' % r['definitional_30'], '%.2f' % r['empty_30'], '%.2f' % r['temporal_30'],
           '%.2f' % r['definitional_50'], '%.0f%%' % r['rank_inversion_under1_definitional'])
    print('%-12s %16s %14s %12s %15s %13s' % ((label,) + row))
    if row != PRINTED[label]:
        ok = False
        print('   MISMATCH against the paper: %s' % (PRINTED[label],))

cross = RUNS['7 and 4']
print()
print('crossover cited in section 6.4: at a mean of 7 and a standard deviation of 4 the definitional '
      'substitute costs %.2f against %.2f for leaving the cells empty' % (cross['definitional_30'], cross['empty_30']))
ok = ok and abs(cross['definitional_30'] - 1.80) < 0.01 and abs(cross['empty_30'] - 1.81) < 0.01

temporal = set(round(RUNS[l]['temporal_30'], 2) for l in RUNS)
empty = set(round(RUNS[l]['empty_30'], 2) for l in RUNS)
print('control: temporal arm %s, empty arm %s (must each hold one value across every run)' % (
    sorted(temporal), sorted(empty)))
ok = ok and len(temporal) == 1 and len(empty) == 1

print('TABLE 21 REPRODUCED' if ok else 'TABLE 21 DOES NOT MATCH THE PAPER')
