# -*- coding: utf-8 -*-
"""Diff the calculation agent's cell list against the independent check.

Usage:
    python3 compare_cells.py <their-file.xlsx|.csv>

Their file is expected to hold one row per (indicator, year) with at least: a code, a year, and
either an accepted flag or a tolerance. Column names are matched loosely (Arabic or English,
any of: code/الكود, year/السنة, tol/التسامح, accepted/مقبول/داخل التسامح). Prints every cell
where the two disagree, then the counts.
"""
import csv, json, re, sys
import openpyxl

MINE = '/downloads/sim/family_tolerance_apply.json'

CODEC = ('code', 'الكود', 'كود', 'indicator')
YEARC = ('year', 'السنة', 'سنة')
TOLC = ('tol', 'التسامح', 'tolerance')
ACCC = ('accepted', 'مقبول', 'داخل التسامح', 'inside')


def load_rows(path):
    if path.endswith('.csv'):
        with open(path, encoding='utf-8') as f:
            return list(csv.DictReader(f))
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h).strip() if h is not None else '' for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:]]


def pick(row, names):
    for k in row:
        if k is None:
            continue
        for n in names:
            if str(k).strip().lower() == n.lower() or n in str(k):
                return row[k]
    return None


def as_bool(x):
    s = str(x).strip().lower()
    return s in ('1', 'true', 'yes', 'نعم', 'مقبول', 'داخل التسامح', 'y')


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


mine = json.load(open(MINE))
my = {}
for y, cells in mine['cells'].items():
    for c in cells:
        my[(c['code'], int(c['year']))] = c

path = sys.argv[1]
theirs = {}
for r in load_rows(path):
    code = pick(r, CODEC)
    year = num(pick(r, YEARC))
    if code is None or year is None:
        continue
    theirs[(str(code).strip(), int(year))] = dict(
        tol=num(pick(r, TOLC)), accepted=as_bool(pick(r, ACCC)) if pick(r, ACCC) is not None else None)

print('their rows: %d, my rows: %d' % (len(theirs), len(my)))
diffs = []
for k in sorted(set(my) & set(theirs)):
    a, b = my[k], theirs[k]
    if b['accepted'] is not None and a['accepted'] != b['accepted']:
        diffs.append((k, 'accept', a['accepted'], b['accepted'], a['tol'], b['tol'], a['err']))
    elif a['tol'] is not None and b['tol'] is not None and abs(a['tol'] - b['tol']) > 0.05:
        diffs.append((k, 'tol', a['tol'], b['tol'], None, None, a['err']))
print('differences: %d' % len(diffs))
for d in diffs:
    print('   %-10s %d  %-7s mine=%s theirs=%s   tol mine=%s theirs=%s  err=%s' % (
        d[0][0], d[0][1], d[1], d[2], d[3], d[4], d[5], d[6]))
missing = sorted(set(my) - set(theirs))
print('cells I have and they do not: %d %s' % (len(missing), missing[:10]))
extra = sorted(set(theirs) - set(my))
print('cells they have and I do not: %d %s' % (len(extra), extra[:10]))
