#!/usr/bin/env python3
"""base_10plus10.py —— 把"今天的相位和比值"的 Ocean 一侧从 confirm23(Ocean 1+1)换成 confirm22(Ocean 10+10,11-30 11:40 起跑,在改配置之前)(零 GPU)。
输入:compare/batch437/prevconf/prevconf_permat.csv(预演夜的 c23 / m3 臂,相位和,DBG 件)、reference/confirm22_1130.csv、reference/confirm23.csv、
      compare/l0_337/b_337.csv。带按 confirm22 的 Ocean 耗时分。
用法:python3 base_10plus10.py <repo>
"""
import csv, sys, math
repo = sys.argv[1]
def fl(x):
    try:
        v = float(x); return v if v > 0 else None
    except Exception: return None
P = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
O22 = {r['mat']: fl(r['ocn_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm22_1130.csv'))}
O23 = {r['mat']: fl(r['ocn_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
L337 = set(r['mat'] for r in csv.DictReader(open(f'{repo}/compare/l0_337/b_337.csv')))
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
com = [m for m in P if O22.get(m) and O23.get(m)]
print(f'共同有效 {len(com)} 阵')
def row(tag, s):
    if not s: return
    a = gm([float(P[m]['m3_us'])/1000/O23[m] for m in s]); b = gm([float(P[m]['m3_us'])/1000/O22[m] for m in s])
    c = gm([float(P[m]['c23_us'])/1000/O23[m] for m in s]); d = gm([float(P[m]['c23_us'])/1000/O22[m] for m in s])
    print(f'  {tag:<16} n={len(s):>3} | m3 臂 ÷ Ocean(1+1) {a:.3f} → ÷ Ocean(10+10) {b:.3f} | c23 臂 {c:.3f} → {d:.3f} | Ocean(1+1)÷Ocean(10+10) {gm([O23[m]/O22[m] for m in s]):.3f}')
row('全部', com); row('337 清单', [m for m in com if m in L337]); row('其余 91 阵', [m for m in com if m not in L337])
for lo, hi in ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9)):
    row(f'ocn {lo}–{hi if hi < 1e8 else "∞"} ms', [m for m in com if lo <= O22[m] < hi])
