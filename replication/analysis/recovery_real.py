#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Out-of-sample recovery on real data: the masking test of section 6.6.

Hides documented values in two panels whose truth is published, recovers them with the
rule's own methods, and prints every number section 6.6 reports. Each block also prints
MATCH or DIFF against the summary sheet shipped inside the workbook.

  python3 analysis/recovery_real.py            (run from the package root)
"""
import os
import statistics as st
import sys

import openpyxl

WB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                  'data', 'recovery_test_real_data.xlsx')


def rows(wb, name):
    ws = wb[name]
    it = ws.iter_rows(values_only=True)
    hdr = next(it)
    for r in it:
        yield dict(zip(hdr, r))


def spearman(x, y):
    def rank(v):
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
    rx, ry = rank(x), rank(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den


def within(v, k):
    return sum(1 for a in v if a <= k) / len(v)


def main():
    wb = openpyxl.load_workbook(WB, read_only=True, data_only=True)
    ok = True

    # ---------- Brazil: carry 2010 -> 2022, twelve-year gap ----------
    br = {}
    for r in rows(wb, 'BR_raw'):
        br.setdefault(r['code'], []).append(r)
    shipped = {r['code']: r for r in rows(wb, 'BR_summary')}
    print('Brazil, carry-forward across twelve years (5,570 municipalities)')
    print('  %-8s %-45s %6s %8s %8s %8s' % ('code', 'indicator', 'n', 'median', 'w/in 2', 'w/in 5'))
    for code, v in sorted(br.items()):
        ae = [x['abs_err'] for x in v]
        med, w2, w5 = st.median(ae), within(ae, 2), within(ae, 5)
        print('  %-8s %-45s %6d %8.2f %8.3f %8.3f' % (code, v[0]['indicator'], len(ae), med, w2, w5))
        if code in shipped:
            s = shipped[code]
            same = (abs(med - s['median_abs']) < 0.01 and abs(w2 - s['within_2pp']) < 0.001
                    and abs(w5 - s['within_5pp']) < 0.001 and len(ae) == s['n'])
            ok &= same
            print('           %s against BR_summary (median %.4f, w/in 2 %.4f, w/in 5 %.4f)'
                  % ('MATCH' if same else 'DIFF', s['median_abs'], s['within_2pp'], s['within_5pp']))

    shares = [x for c, v in br.items() if c != 'context' for x in v]
    print('\n  pooled over the seven indicators, %d cells: median |error| %.2f points'
          % (len(shares), st.median([x['abs_err'] for x in shares])))
    print('  share of cells inside that median (a median passes half by construction): %.3f'
          % within([x['abs_err'] for x in shares], st.median([x['abs_err'] for x in shares])))
    print('  rank correlation of |error| with the value, per indicator:')
    for code, v in sorted(br.items()):
        print('    %-8s %-45s %+.3f' % (code, v[0]['indicator'][:45],
                                        spearman([x['abs_err'] for x in v], [x['value_actual'] for x in v])))
    pct = [x for x in shares if x['code'] in ('ID1.1', 'ID1.2', 'ID1.3', 'P3.2', 'QOL2.1')]
    print('  pooled over the five percentage shares: %+.3f' % spearman(
        [x['abs_err'] for x in pct], [x['value_actual'] for x in pct]))
    print('  rank correlation of |error| with population: %+.3f over the shares, %+.3f over every row'
          % (spearman([x['abs_err'] for x in pct], [x['pop'] for x in pct]),
             spearman([x['abs_err'] for x in shares], [x['pop'] for x in shares])))

    # ---------- correlations, within-indicator ranks ----------
    def rank(v):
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

    def pearson(x, y):
        n = len(x)
        mx, my = sum(x) / n, sum(y) / n
        num = sum((a - mx) * (b - my) for a, b in zip(x, y))
        den = (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5
        return num / den

    def pooled(pred, col):
        X, Y = [], []
        for code, v in br.items():
            if not pred(code):
                continue
            X += rank([r['abs_err'] for r in v])
            Y += rank([r[col] for r in v])
        return pearson(X, Y), len(X)

    bounded = lambda c: c in ('QOL2.1', 'ID1.1', 'ID1.2', 'ID1.3', 'P3.2')
    unbounded = lambda c: c in ('ID1.6', 'P1.3')
    print('\nRank correlation of |error| with the value, ranked inside each indicator')
    corr = {}
    for label, pred, col in (('bounded shares', bounded, 'value_actual'),
                             ('unbounded indicators', unbounded, 'value_actual'),
                             ('all eight, against value', lambda c: True, 'value_actual'),
                             ('all eight, against population', lambda c: True, 'pop')):
        rho, n = pooled(pred, col)
        corr[label] = (rho, n)
        print('  %-32s %+.3f  (n=%d)' % (label, rho, n))
    shipped_corr = {(r['Definition'] or '')[:32]: r for r in rows(wb, 'Correlations')}
    for key, want in (('bounded shares', -0.473), ('unbounded indicators', 0.567),
                      ('all eight, against value', -0.065), ('all eight, against population', 0.032)):
        same = abs(corr[key][0] - want) < 0.001
        ok &= same
        print('  %s %s (shipped %.3f)' % ('MATCH' if same else 'DIFF', key, want))

    # ---------- global panel ----------
    un = {}
    for r in rows(wb, 'UN_raw'):
        un.setdefault(r['test'], []).append(r)
    un_cities = {(r['country'], r['city']) for r in rows(wb, 'UN_raw')}
    un_ind = {r['indicator'] for r in rows(wb, 'UN_raw')}
    un_series = {(r['country'], r['city'], r['indicator']) for r in rows(wb, 'UN_raw')}
    print('\nGlobal arm, the UN-Habitat basic-services file: %d cities, %d service indicators, '
          '%d city-indicator series' % (len(un_cities), len(un_ind), len(un_series)))
    print('  (the coherence panel of 203 cities and 11 indicators is a subset of this file)')
    ushipped = {r['test']: r for r in rows(wb, 'UN_summary')}
    for t, v in un.items():
        ae = [x['abs_err'] for x in v]
        med, w5 = st.median(ae), within(ae, 5)
        print('  %-30s n=%5d median=%5.2f w/in 2=%.3f w/in 5=%.3f'
              % (t, len(ae), med, within(ae, 2), w5))
        if t in ushipped:
            s = ushipped[t]
            same = (abs(med - s['median_abs']) < 0.01 and abs(w5 - s['within_5pp']) < 0.001
                    and len(ae) == s['n'])
            ok &= same
            print('       %s against UN_summary' % ('MATCH' if same else 'DIFF'))

    key = lambda r: (r['country'], r['city'], r['indicator'], r['year_from'], r['year_to'])
    ic = {key(r): r for r in un['interior interpolation']}
    cc = {key(r): r for r in un['interior carry-forward']}
    both = [k for k in ic if k in cc]
    better = sum(1 for k in both if ic[k]['abs_err'] < cc[k]['abs_err'])
    worse = sum(1 for k in both if ic[k]['abs_err'] > cc[k]['abs_err'])
    print('\n  paired cells where both methods are available: %d' % len(both))
    print('    interpolation lower in %.3f, carry lower in %.3f, ties %.3f'
          % (better / len(both), worse / len(both), (len(both) - better - worse) / len(both)))
    print('    median |error| interpolation %.2f against carry %.2f'
          % (st.median([ic[k]['abs_err'] for k in both]), st.median([cc[k]['abs_err'] for k in both])))

    def binned(test):
        out = {}
        for r in un[test]:
            g = r['gap']
            b = ('1' if g <= 1 else '2-5' if g <= 5 else '6-10' if g <= 10 else
                 '11-15' if g <= 15 else '16-20' if g <= 20 else '21+')
            out.setdefault(b, []).append(r['abs_err'])
        return out
    print('\n  by gap (years): n, median |error|, share within five points')
    for t in ('interior interpolation', 'interior carry-forward', 'last-year carry-forward',
              'last-year linear extrapolation'):
        print('  %s' % t)
        for b in ('1', '2-5', '6-10', '11-15', '16-20', '21+'):
            v = binned(t).get(b)
            if v:
                print('    %-6s n=%5d median=%6.2f w/in 5=%.3f' % (b, len(v), st.median(v), within(v, 5)))

    print('\n%s' % ('ALL BLOCKS MATCH' if ok else 'MISMATCH against the shipped summary sheets'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
