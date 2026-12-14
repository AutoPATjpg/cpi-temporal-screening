# -*- coding: utf-8 -*-
"""The four bias sensitivity runs behind Table 21, written in the shape data/bias_sensitivity.json.

    python3 sens_bias_runs.py

sens_bias.py runs one strength per call and keeps a flat record per configuration; this script
runs the four strengths the paper reports and writes them under the run labels the table uses.
"""
import json
import os

import v7_design as V

BASE = os.path.dirname(os.path.abspath(__file__))

# run label in Table 21 -> configuration in sens_bias.py
CONFIGS = [('4 and 2', (4.0, 2.0)), ('7 and 4', (7.0, 4.0)),
           ('8 and 4', (8.0, 4.0)), ('12 and 8', (12.0, 8.0))]

meta = {
    'reps': 200,
    'seed': 301,
    'hidden_share': 0.3,
    'note': ('Median absolute error of the city composite in points for the independent-error design '
             'of section 4.8, at 30 and 50 per cent of the indicators substituted, as the size of the '
             'definitional bias moves. The bias is a shift in the score of the affected indicators '
             'shared inside the dimension, plus an idiosyncratic draw of 3 points per cell. The '
             'temporal and empty arms are drawn before the bias is applied, so they do not move '
             'between runs. Rank inversion is the share of runs in which two cities less than a point '
             'apart are ordered wrongly, over the 37 runs of that band in Table 16.'),
}

runs = {}
for label, (m, sd) in CONFIGS:
    V.BIAS_M, V.BIAS_SD = m, sd
    st = V.summarise(V.run(reps=200, lam=0.0, lam_city=0.0, cal=None, seed=301))
    runs[label] = {
        'definitional_30': round(st['definitional_30']['median'], 3),
        'empty_30': round(st['empty_30']['median'], 3),
        'temporal_30': round(st['temporal_30']['median'], 3),
        'definitional_50': round(st['definitional_50']['median'], 3),
        'rank_inversion_under1_definitional': round(100 * st['rank_definitional']['under 1']['inversion'], 1),
        'rank_inversion_under1_temporal': round(100 * st['rank']['under 1']['inversion'], 1),
        'rank_n': int(st['rank']['under 1']['n']),
    }
    print('%-8s %s' % (label, json.dumps(runs[label])), flush=True)

json.dump({'meta': meta, 'runs': runs}, open(os.path.join(BASE, 'bias_sensitivity.json'), 'w'),
          ensure_ascii=False, indent=1)
print('written bias_sensitivity.json')
