# -*- coding: utf-8 -*-
"""Section 2: the counts behind the thirty published reports.

Reads data/CPI_reports_inventory_full_2026-12-14-5ebc51fb.xlsx, sheet Reports, and counts the
reports, the countries, the two groups, how many state a condition for accepting a substitute
and how many measure what a substitution did. These are the numbers the first paragraph of
section 2 prints.
"""
import os
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data/CPI_reports_inventory_full_2026-12-14-5ebc51fb.xlsx')
PUBLISHED = dict(reports=30, countries=8, saudi=16, international=14, rules=0, effects=2)


def main():
    ws = openpyxl.load_workbook(SRC, data_only=True, read_only=True)['Reports']
    rows = list(ws.iter_rows(values_only=True))
    head = rows[0]
    d = [dict(zip(head, r)) for r in rows[1:] if r[0]]
    saudi = sum(1 for x in d if str(x['Country']).strip() == 'Saudi Arabia')
    got = dict(reports=len(d), countries=len({str(x['Country']).strip() for x in d}),
               saudi=saudi, international=len(d) - saudi,
               rules=sum(1 for x in d if str(x['States a rule for accepting a substitute?']).strip() == 'Yes'),
               effects=sum(1 for x in d if str(x['Measures effect of compensation?']).strip() == 'Yes'))
    ok = got == PUBLISHED
    print('reports %d (paper %d), countries %d (paper %d), Saudi %d (paper %d), international %d (paper %d)'
          % (got['reports'], PUBLISHED['reports'], got['countries'], PUBLISHED['countries'],
             got['saudi'], PUBLISHED['saudi'], got['international'], PUBLISHED['international']))
    print('state a rule for accepting a substitute %d (paper %d), measure what a substitution did %d (paper %d)'
          % (got['rules'], PUBLISHED['rules'], got['effects'], PUBLISHED['effects']))
    print('\n%s' % ('INVENTORY COUNTS REPRODUCED' if ok else 'MISMATCH'))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
