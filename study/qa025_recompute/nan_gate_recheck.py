#!/usr/bin/env python3
"""nan_gate_recheck.py -- 核第二评审的"值级门对 NaN 假阳性",并看今晚的关门表受不受影响。不调用库里的脚本:
把 scripts/verify_sorted_truth.py:105-113 的 L3 判式、:78-83 的 L1 软判、scripts/l3_diag.py:112-118 的 nerr 算式、
scripts/s2_valgate_close.py 的终判式各照抄成一行,在合成数上看 NaN / inf 怎么走。再读 compare/s2valgate/close_table.csv 的计数。
用法: python3 nan_gate_recheck.py <repo>
"""
import csv, math, sys
import numpy as np
repo = sys.argv[1]
nan, inf = float('nan'), float('inf')
print('(1) verify_sorted_truth 的 L3:rel = |v−ref| / max(|ref|, 1e-300);rel > tol 才记错')
for v in (1.0, 3.0, nan, inf):
    ref = 1.0; rel = abs(v - ref) / max(abs(ref), 1e-300)
    print(f'    got={v}: rel={rel} → {"记错" if rel > 1e-9 else "不记错(PASS)"};max(0.0, rel) = {max(0.0, rel)}')
print('(2) verify_sorted_truth 的 L1 软判:列集合不同的行,若"绝对值 > eps 的列"两边相同就算 benign;eps 由行内最大绝对值定')
c = [(0, nan), (1, 2.0), (5, 7.0)]; t = {0: 1.0, 1: 2.0}        # 转储多出第 5 列,且行内第一个值是 NaN
eps = 1e-12 * (max((abs(v) for _, v in c), default=1.0) + max((abs(v) for v in t.values()), default=1.0) + 1e-300)
cz = sorted(j for j, v in c if abs(v) > eps); tz = sorted(j for j, v in t.items() if abs(v) > eps)
print(f'    行内首值为 NaN 时 eps = {eps} → cz = {cz}, tz = {tz} → {"benign(L1 不记)" if cz == tz else "L1 记错"}')
print('(3) l3_diag 的 nerr 与 NERR_MAX(numpy 的 max 会传播 NaN),以及关门脚本的终判 nerr <= 1e-10')
for tag, dv, want, scale in (('NaN 落在乘积和 > 0 的条目', [1.0, nan], [1.0, 2.0], [1.0, 2.0]),
                             ('inf 落在乘积和 > 0 的条目', [1.0, inf], [1.0, 2.0], [1.0, 2.0]),
                             ('NaN 落在乘积和 = 0 的条目(结构之外)', [1.0, nan], [1.0, 0.0], [1.0, 0.0]),
                             ('正常', [1.0, 2.0], [1.0, 2.0], [1.0, 2.0])):
    dv, want, scale = np.array(dv), np.array(want), np.array(scale)
    diff = np.abs(dv - want)
    with np.errstate(divide='ignore', invalid='ignore'):
        nerr = np.where(scale > 0, diff / np.where(scale > 0, scale, 1.0), np.where(diff > 0, np.inf, 0.0))
    nmax = float(nerr.max())
    print(f'    {tag}: NERR_MAX = {nmax} → 终判 {"PASS" if nmax <= 1e-10 else "FAIL"}')
rows = list(csv.DictReader(open(f'{repo}/compare/s2valgate/close_table.csv')))
v = [r['verdict'] for r in rows]
num = [float(r['NERR_MAX']) for r in rows if r['NERR_MAX'] not in ('', '-')]
print(f'(4) close_table.csv: {len(rows)} 行;verdict 计数 { {k: v.count(k) for k in sorted(set(v))} }')
print(f'    没判的行: {[(r["mat"], r["arm"], r["verdict"]) for r in rows if r["verdict"] != "PASS"]}')
print(f'    NERR_MAX 是数的 {len(num)} 行,其中非有限的 {sum(1 for x in num if not math.isfinite(x))} 行;范围 {min(num):.3e} – {max(num):.3e}')
arms = {}
for r in rows: arms.setdefault(r['arm'] if not r['arm'].startswith('s2r') else 's2', set()).add(r['mat'])
print('    各段的阵数: ' + ', '.join(f'{k}={len(s)}' for k, s in sorted(arms.items())))
print(f'    应有 60×2 + 3×21 = {60 * 2 + 3 * 21} 份转储;判了且 PASS 的 {v.count("PASS")} 份')
