# -*- coding: utf-8 -*-
"""The nested (leave-one-indicator-out) check behind the leakage question of section 4.5.

The families of section 4.4 are a clustering of the measured error signature of all 62
indicators, and section 4.5 then asks an indicator's family which method wins for it, so
the indicator's own signature took part in forming the family that judges it. This check
rebuilds the clustering 62 times, each time without one indicator, and asks whether the
family and the recommendation change.

The simulation engine is not part of this package; its outputs are fixed in
data/family_leakage.json, which this script prints and checks.
"""
import json

D = json.load(open('data/family_leakage.json'))
g = D['meta']['gate']
print('gate: K=%d sizes %s (paper 21/4/37), silhouette %.3f, ARI against the printed families %.3f, %d decisions'
      % (g['k'], g['sizes'], g['silhouette'], g['ari_family'], g['decisions']))
ok = g['sizes'] == [37, 21, 4] and abs(g['silhouette'] - 0.331) < 0.01 and abs(g['ari_family'] - 0.154) < 0.01
print('gate %s' % ('PASSED' if ok else 'FAILED'))

for rule, r in D['family_change'].items():
    c = D['recommendation_change'][rule]
    print('%-18s family changed for %d of %d indicators (%.1f%%), mean Jaccard %.2f; '
          'recommendation changed in %d of %d indicator-cells (%.1f%%)'
          % (rule, r['indicators_changed'], r['of'], 100 * r['share'], r['mean_jaccard'],
             c['cells_changed'], c['of'], 100 * c['share']))

print()
print('%-46s %7s %7s %7s %8s' % ('arm', 'median', 'mean', 'hit%', 'n'))
for label, a in D['arms'].items():
    print('%-46s %7.2f %7.2f %6.1f%% %8d' % (label, a['median'], a['mean'], 100 * a['hit'], a['n']))

ref = D['arms']['own series (leave-one-out)']['median']
carry = D['arms']['always carry']['median']
cluster = D['arms']['extracted cluster K=5, full 62']['median']
nested = max(a['median'] for k, a in D['arms'].items() if 'nested' in k)
print()
print('median regret, lower is better: nested signature %.2f < extracted cluster %.2f < own series %.2f < always carry %.2f'
      % (nested, cluster, ref, carry))
same = nested <= cluster < ref < carry
print('the ranking is %s under the nested assignment' % ('the same' if same else 'CHANGED'))
print('LEAKAGE CHECK REPRODUCED' if ok and same else 'LEAKAGE CHECK DOES NOT MATCH THE PAPER')
