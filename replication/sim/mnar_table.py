# -*- coding: utf-8 -*-
"""Compile Table 22 and its bounds check from the two masking runs.

    python3 mnar_table.py

Runs the performance-following masking on the harness of trace.py at four strengths
(mnar_trace.py) and the per-cell check that rules out a censoring artefact (mnar_cells.py),
then writes mnar_table.json in the shape of data/mnar.json, which the paper's Table 22 reads.
"""
import json
import os
import numpy as np

import trace as TR
import mnar_trace as M
import mnar_cells as C

BASE = os.path.dirname(os.path.abspath(__file__))
LABEL = {0.0: 'Random (Table 15)', 0.5: 'Follows performance, k = 0.5',
         1.0: 'Follows performance, k = 1.0', 2.0: 'Follows performance, k = 2.0'}

meta = {
    'design': ('Masking that follows performance, on the harness of Table 15 (trace.py): 62 indicators, '
               '120 simulated cities, one target year (2024), composite = mean of dimension means, arms '
               'recover/empty/carry. The probability that an indicator is hidden is weighted by '
               'exp(-k times its standardised score); k=0 is the random draw of Table 15 and reproduces '
               'it exactly.'),
    'reps': 120,
    'target_year': 2024,
    'limit': ('One target year, so the harness cannot say whether performance-following masking would '
              'reverse the direction of a comparison between two years.'),
}

table = {}
for k in (0.0, 0.5, 1.0, 2.0):
    r = M.run(k)
    a, b = r[0.3], r[0.5]
    table[LABEL[k]] = {
        'recover_30': [round(a['rec_median'], 2), round(a['rec_iqr'][0], 2), round(a['rec_iqr'][1], 2)],
        'empty_30': [round(a['emp_median'], 2), round(a['emp_iqr'][0], 2), round(a['emp_iqr'][1], 2)],
        'recover_50': [round(b['rec_median'], 2), round(b['rec_iqr'][0], 2), round(b['rec_iqr'][1], 2)],
        'empty_50': [round(b['emp_median'], 2), round(b['emp_iqr'][0], 2), round(b['emp_iqr'][1], 2)],
        'beats_30': round(a['beats'], 2),
        'beats_50': round(b['beats'], 2),
    }
    print('%-30s recover 30%% %.2f empty 30%% %.2f beats %.0f%%' % (LABEL[k], a['rec_median'], a['emp_median'], 100 * a['beats']), flush=True)

bounds = {'note': ('Per hidden cell at 30 per cent hidden: median score error of the recovered value, '
                   'interior cells (true score 5 to 95) against cells at a bound (<=5 or >=95).')}
for k in (0.0, 0.5, 1.0, 2.0):
    interior, bound = C.cells(k)
    bounds['k=%.1f' % k] = {
        'interior_n': len(interior), 'interior_median': round(float(np.median(interior)), 1),
        'bound_n': len(bound), 'bound_median': round(float(np.median(bound)), 1) if bound else None,
        'bound_share': round(len(bound) / max(1, len(bound) + len(interior)), 2),
    }
    print('k=%.1f  interior %d median %.1f | bound %d median %.1f' % (
        k, len(interior), np.median(interior), len(bound), np.median(bound) if bound else float('nan')), flush=True)

json.dump({'meta': meta, 'table22': table, 'bounds_check': bounds},
          open(os.path.join(BASE, 'mnar_table.json'), 'w'), ensure_ascii=False, indent=1)
print('written mnar_table.json')
