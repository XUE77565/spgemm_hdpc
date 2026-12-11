#!/usr/bin/env python3
"""mrg3_phase_train.py —— 训练账 merge3 相位表(答二十一§三:立 merge3 scan 刀前 PLAYBOOK D.1 取证)。
数据:/tmp/overnight/valgate_knife/*.new.log(train_disp 61 阵,adaptive 派发,末次 mrg3-prof);
对照:外部模型从测试账(10-15 ADPT 臂 61 阵)出的中位 bnd10/flop10/fscan32/merge27/rscan32/compact13/co125。
"""
import glob, os, re
from collections import defaultdict
import numpy as np
W = '/tmp/overnight/valgate_knife'
P_RE = re.compile(r'\[mrg3-prof\] (\S+)\s+([\d.]+) ms')
PH = ('bnd', 'flop', 'fscan', 'merge', 'rscan', 'compact')
rows = {}
for p in sorted(glob.glob(f'{W}/*.new.log')):
    m = os.path.basename(p)[:-8]
    cur, out = {}, None
    for line in open(p, errors='ignore'):
        mm = P_RE.search(line)
        if not mm: continue
        k, v = mm.group(1), float(mm.group(2))
        if k.startswith('TOTAL'): out = cur; cur = {}
        else: cur[k] = cur.get(k, 0.0) + v
    if out and out.get('fscan') is not None:
        rows[m] = out
print(f'训练账 merge3 派发:{len(rows)} 阵(train_disp 61 中)')
co = lambda d: sum(v for k, v in d.items() if k not in ('h2d', 'd2h'))
vals = defaultdict(list)
for m, d in rows.items():
    for k in PH: vals[k].append(d.get(k, 0) * 1e3)
    vals['compute_only'].append(co(d) * 1e3)
print(f'{"相位":10s} {"中位µs":>8s} {"p10":>7s} {"p90":>7s} {"占co":>6s}')
cot = float(np.median(vals['compute_only']))
for k in PH + ('compute_only',):
    xs = sorted(vals[k])
    med = float(np.median(xs))
    print(f'{k:10s} {med:8.1f} {xs[len(xs)//10]:7.1f} {xs[9*len(xs)//10]:7.1f} {med/cot:6.1%}')
fscan_r = [vals['fscan'][i] / max(1, cot) for i in range(len(rows))]
rscan_r = [vals['rscan'][i] / max(1, cot) for i in range(len(rows))]
print(f'fscan+rscan 合计:中位 {float(np.median(vals["fscan"])) + float(np.median(vals["rscan"])):.1f}µs,占 co 中位 {float(np.median(fscan_r)) + float(np.median(rscan_r)):.1%}')
# 预账:两刀各省(按 hash 侧刀④同款换法的实测比例 est_scan 0.766 → 省 23%;保守取省一半相位时间)
fs, rs = float(np.median(vals['fscan'])), float(np.median(vals['rscan']))
print(f'预账(hash 侧 est_scan 实测 0.766 同款):两 scan 相位 -23% ≈ 省 {(fs+rs)*0.23:.1f}µs/乘法 → 该人口 co {-((fs+rs)*0.23/cot):.1%}')
