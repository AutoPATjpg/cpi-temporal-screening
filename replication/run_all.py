#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One command: regenerate every experiment in the paper, then print its numbers.

    python3 run_all.py              engine and analysis, about three minutes
    python3 run_all.py --engine     engine only, about two minutes
    python3 run_all.py --analysis   analysis only, seconds (reads data/)
    python3 run_all.py --long       also the long recovery-method run, about eleven minutes

The engine runs in sim/ and writes its outputs there; three of them are compared with the
copies shipped in data/, and the analysis scripts print the numbers the paper reports next to
the values they recompute.
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(ROOT, 'sim')

ENGINE = [
    ('sim2.py', 'the calibrated synthetic city: family parameters, rules and the series generator'),
    ('run_experiment.py', 'the method tournament of sections 4.2 to 4.3: 40 worlds, 184,209 decisions'),
    ('trace.py', 'the composite simulation of Table 15: 120 replicates, five hidden shares, three arms'),
    ('mnar_table.py', 'the masking that follows performance, Table 22, and its bounds check'),
    ('fingerprint.py', 'the behaviour fingerprints behind the recovered families of section 4.4'),
    ('fam62.py', 'the recovered families by indicator code (reads base120.pkl)'),
    ('v7_design.py', 'the design and bias runs behind Tables 15, 16 and 21'),
    ('sens_bias_runs.py', 'the four bias sensitivity runs of Table 21'),
    ('nested_arms.py', 'the recovery arms of Table 13, including the nested clustering'),
    ('nested_check.py', 'the check that the recovered families survive the nested assignment'),
]
COMPARE = [('mnar_table.json', 'data/mnar.json', 'Table 22 and its bounds check'),
           ('fam62.json', 'data/family_membership_62.json', 'the recovered families'),
           ('bias_sensitivity.json', 'data/bias_sensitivity.json', 'Table 21')]
ANALYSIS = ['final_numbers.py', 'v10b_numbers.py', 'stress_unmeasured_rungs.py', 'bias_sensitivity.py',
            'family_leakage.py', 'mnar.py', 'transfer_test.py', 'transfer_sensitivity.py',
            'global_layer.py', 'egypt_unemployment.py', 'egypt_coherence.py', 'inventory_counts.py', 'recovery_real.py',
            'reproduce_block_masking.py', 'reproduce_table2_brazil.py',
            'brazil_winsorising.py', 'density_term.py', 'unit_split.py', 'spread_gate.py', 'spread_band.py', 'mnar_test.py', 'families_test.py']
# The long run: the eight recovery methods over the 8,406 interior cells, M4 by iterative imputation.
# Left out of the default run because it takes about eleven minutes; `--long` runs it.
LONG = ['recovery_methods.py']


def panel_sizes():
    """The three panel counts the paper adds up, and the printed total of about 5,800 units."""
    import openpyxl

    def book(name):
        return openpyxl.load_workbook(os.path.join(ROOT, 'data', name), read_only=True)

    wb = book('brazil_municipal_panel_2010_2022.xlsx')
    br = sum(1 for _ in wb['panel'].iter_rows(min_row=2, values_only=True))
    wb = book('UNHabitat_global_city_panel_1990_2019.xlsx')
    cities = set()
    for r in wb['Panel_long'].iter_rows(min_row=2, values_only=True):
        if r[1]:
            cities.add((r[0], r[1]))
    gl = len(cities)
    wb = book('egypt_panel_27x11.xlsx')
    eg = sum(1 for _ in wb['Wide_27x11'].iter_rows(min_row=2, values_only=True))

    total = br + gl + eg
    print('\npanel sizes')
    print('  %s Brazilian municipalities, %d global cities, %d Egyptian governorates'
          % (format(br, ','), gl, eg))
    print('  units across the panels: %s + %d + %d = %s, printed about 5,800  %s'
          % (format(br, ','), gl, eg, format(total, ','), 'MATCH' if total == 5800 else 'DIFF'))
    return 0 if total == 5800 else 1


def run(script, cwd):
    t0 = time.time()
    p = subprocess.run([sys.executable, script], cwd=cwd, capture_output=True, text=True)
    return p.returncode, time.time() - t0, p.stdout, p.stderr


def main():
    fails = 0
    if '--analysis' not in sys.argv:
        print('engine')
        for script, what in ENGINE:
            rc, secs, out, err = run(script, SIM)
            print('  %-20s %5.1fs  %s  %s' % (script, secs, 'ok' if rc == 0 else 'FAILED', what))
            if rc != 0:
                fails += 1
                print('    ' + (err.strip().split('\n')[-1] if err.strip() else 'no error text'))
        print('\nregenerated against shipped')
        for made, shipped, what in COMPARE:
            a, b = os.path.join(SIM, made), os.path.join(ROOT, shipped)
            if not (os.path.exists(a) and os.path.exists(b)):
                print('  %-22s missing' % made); fails += 1; continue
            same = json.load(open(a)) == json.load(open(b))
            print('  %-22s %s  %s' % (made, 'MATCH' if same else 'DIFF', what))
            if not same:
                fails += 1
    if '--engine' in sys.argv:
        print('\n%s' % ('ALL ENGINE RUNS COMPLETED, no mismatch' if fails == 0 else '%d problem(s)' % fails))
        return 0 if fails == 0 else 1
    print('\nanalysis')
    for script in ANALYSIS:
        rc, secs, out, err = run(os.path.join('analysis', script), ROOT)
        tail = [l for l in out.strip().split('\n') if l.strip()][-2:]
        print('  %-28s %5.1fs  %s' % (script, secs, 'ok' if rc == 0 else 'FAILED'))
        for l in tail:
            print('      ' + l[:150])
        if rc != 0:
            fails += 1
    if '--long' in sys.argv:
        print('\nlong runs')
        for script in LONG:
            rc, secs, out, err = run(os.path.join('analysis', script), ROOT)
            tail = [l for l in out.strip().split('\n') if l.strip()][-2:]
            print('  %-28s %5.1fs  %s' % (script, secs, 'ok' if rc == 0 else 'FAILED'))
            for l in tail:
                print('      ' + l[:150])
            if rc != 0:
                fails += 1
    fails += panel_sizes()
    print('\n%s' % ('ALL RUNS COMPLETED, no mismatch' if fails == 0 else '%d problem(s)' % fails))
    return 0 if fails == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
