#!/usr/bin/env python3
"""v31_cells_recheck.py —— 从库内 compare/batch437/trouter_v31_cells.csv(be11e7f)独立复算
qa-027 五c 的表:router/gate、oracle/gate、全 M/gate、全 H/gate 的逐阵 GM,改动格的输赢。
只读 csv;不读 /tmp,不跑项目程序。用法:python3 v31_cells_recheck.py <repo>
"""
import csv, math, re, sys, statistics as st
from collections import defaultdict, Counter
repo = sys.argv[1]
rows = list(csv.DictReader(open(f'{repo}/compare/batch437/trouter_v31_cells.csv')))
for r in rows:
    for k in ('pTH', 'pTM', 'pTG', 'aTH', 'aTM', 'aTG'): r[k] = float(r[k])
    r['bin'] = int(r['bin']); r['n'] = int(r['n'])
act = lambda r, d: {'H': r['aTH'], 'M': r['aTM'], 'G': r['aTG']}[d]
prd = lambda r, d: {'H': r['pTH'], 'M': r['pTM'], 'G': r['pTG']}[d]
per = defaultdict(lambda: Counter())
for r in rows:
    m = per[r['mat']]
    m['G'] += r['aTG']; m['R'] += act(r, r['dec']); m['O'] += min(r['aTH'], r['aTM'], r['aTG'])
    m['H'] += r['aTH']; m['M'] += r['aTM']; m['PG'] += r['pTG']; m['PR'] += prd(r, r['dec'])
gm = lambda f: math.exp(st.mean(math.log(f(m)) for m in per.values()))
se = lambda f: st.stdev([math.log(f(m)) for m in per.values()]) / math.sqrt(len(per))
print(f'阵 {len(per)},格 {len(rows)}')
for nm, f in (('router/gate 预测', lambda m: m['PR'] / m['PG']), ('router/gate 实测', lambda m: m['R'] / m['G']),
              ('oracle/gate', lambda m: m['O'] / m['G']), ('全M/gate', lambda m: m['M'] / m['G']), ('全H/gate', lambda m: m['H'] / m['G'])):
    print(f'  {nm:18s} GM {gm(f):.4f}  (ln 的标准误 {se(f):.4f})')
tot = Counter()
for m in per.values(): tot.update(m)
print('  合计 µs:gate %.0f router %.0f oracle %.0f 全M %.0f 全H %.0f' % (tot['G'], tot['R'], tot['O'], tot['M'], tot['H']))
chg = [r for r in rows if r['dec'] != 'G']
print(f'改动格 {len(chg)}:', dict(Counter(r['dec'] for r in chg)))
for d in 'MH':
    s = [r for r in chg if r['dec'] == d]
    b = sum(1 for r in s if act(r, d) < r['aTG'] * 0.999); w = sum(1 for r in s if act(r, d) > r['aTG'] * 1.001)
    gain = sum(r['aTG'] - act(r, d) for r in s)
    worst = max((act(r, d) - r['aTG'] for r in s), default=0)
    print(f'  G→{d}: {len(s)} 格,实测快 {b} / 慢 {w} / 平 {len(s)-b-w};合计省 {gain:.0f} µs;最差 {worst:+.1f} µs')
print('裁决 × 实测最优:', sorted(Counter((r['dec'], r['oracle']) for r in rows).items()))
# 按 bin
print('按 bin:格数 / 裁决分布 / gate→router 合计 µs / 全M 合计')
for b in sorted(set(r['bin'] for r in rows)):
    s = [r for r in rows if r['bin'] == b]
    print(f'  bin{b}: {len(s):3d} {dict(Counter(r["dec"] for r in s))}  G {sum(r["aTG"] for r in s):9.0f} → R {sum(act(r, r["dec"]) for r in s):9.0f}  M {sum(r["aTM"] for r in s):9.0f}  H {sum(r["aTH"] for r in s):9.0f}')
# 族:名字去掉种子后缀(synv3_<族>_<参数>_<seed>);看 G→M 的收益集中在哪几族
fam = lambda n: re.sub(r'_[0-9]+$', '', n)
fg = defaultdict(float)
for r in chg:
    fg[(fam(r['mat']).split('_b')[0], r['dec'])] += r['aTG'] - act(r, r['dec'])
print('改动格收益按名字前缀:', sorted(((k, round(v)) for k, v in fg.items()), key=lambda x: -x[1])[:8])
top = sorted(chg, key=lambda r: r['aTG'] - act(r, r['dec']), reverse=True)[:5]
print('收益最大的 5 格:', [(r['mat'], r['bin'], r['dec'], round(r['aTG'] - act(r, r['dec']))) for r in top])
print('这 5 格占 G→M 合计收益的比例: %.1f%%' % (100 * sum(r['aTG'] - act(r, r['dec']) for r in top) / max(1e-9, sum(r['aTG'] - act(r, r['dec']) for r in chg if r['dec'] == 'M'))))
