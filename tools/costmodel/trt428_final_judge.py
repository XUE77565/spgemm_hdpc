#!/usr/bin/env python3
"""trt428_final_judge.py —— 428 T̂ 路由器 confirm 终极判定(官方 compute-only 口径)。
口径(铁律,confirm_adpt11_428.py:48 同款):compute_only = TOTAL(GPU) − h2d − d2d 的 h2d/d2h
(hash-prof 优先,mrg3-prof 回退;各取最后一轮)。
判定:逐阵 trt÷def 两 pass 几何均;臂自噪 |ln|>0.15 无效;A/A 分带对照。
用法:python3 trt428_final_judge.py <目录>  ← /tmp/trt428(快核)或 /tmp/trt428_slowkernel(慢核对照)
"""
import glob, math, os, re, sys
from collections import defaultdict
import numpy as np

W = sys.argv[1] if len(sys.argv) > 1 else '/tmp/trt428'
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
H2D = re.compile(r'\[hash-prof\] h2d\s+([\d.]+)')
D2H = re.compile(r'\[hash-prof\] d2h\s+([\d.]+)')
M3H = re.compile(r'\[mrg3-prof\] h2d\s+([\d.]+)')
M3D = re.compile(r'\[mrg3-prof\] d2h\s+([\d.]+)')

def compute_only(path):
    s = open(path, errors='ignore').read()
    t = TOT.findall(s)
    if not t:
        return None
    h = H2D.findall(s) or M3H.findall(s)
    d = D2H.findall(s) or M3D.findall(s)
    return float(t[-1]) - (float(h[-1]) if h else 0) - (float(d[-1]) if d else 0)

runs = defaultdict(dict)
for p in glob.glob(f'{W}/*.p?.log'):
    b = os.path.basename(p).rsplit('.', 3)
    if len(b) < 4:
        continue
    c = compute_only(p)
    if c and c > 0:
        runs[b[0]].setdefault(b[1], {})[b[2]] = c

AA = {'<1': 0.28, '1-5': 0.23, '5-20': 0.10, '20-100': 0.13, '>100': 0.14}
def band(t):
    for lo, hi, k in [(0, 1, '<1'), (1, 5, '1-5'), (5, 20, '5-20'), (20, 100, '20-100'), (100, 1e18, '>100')]:
        if lo <= t < hi:
            return AA[k]
    return 0.14

lrs, rows = [], []
n_invalid = n_merge3 = 0
for m, d in runs.items():
    if len(d.get('def', {})) < 2 or len(d.get('trt', {})) < 2:
        continue
    g1, g2 = d['def']['p1'], d['def']['p2']
    h1, h2 = d['trt']['p1'], d['trt']['p2']
    aa, bb = abs(math.log(g1 / g2)), abs(math.log(h1 / h2))
    if aa > 0.15 or bb > 0.15:
        n_invalid += 1
        continue
    lr = (math.log(h1 / g1) + math.log(h2 / g2)) / 2
    mid = (g1 + g2 + h1 + h2) / 4
    lrs.append((lr, mid))
    rows.append((m, math.exp(lr), mid))
    if mid > 5:
        n_merge3 += 0  # (占位:>5ms 计数在下)

gm = math.exp(float(np.mean([x[0] for x in lrs]))) if lrs else float('nan')
big = [x for x in lrs if x[1] > 5]
gmb = math.exp(float(np.mean([x[0] for x in big]))) if big else float('nan')
wins = sum(1 for lr, mid in lrs if lr < -band(mid))
losses = sum(1 for lr, mid in lrs if lr > band(mid))
print(f'{os.path.basename(W)}:{len(lrs)} 阵有效(自噪≤0.15;无效 {n_invalid}) — compute-only 口径')
print(f'  GM(trt÷def) = {gm:.4f}   [>5ms 子集 {len(big)} 阵 GM = {gmb:.4f}]')
print(f'  赢超带 {wins} / 输超带 {losses} / 带内 {len(lrs)-wins-losses}')
rows.sort(key=lambda x: x[1])
print('  赢 3:', [(m, round(r, 3)) for m, r, _ in rows[:3]])
print('  输 3:', [(m, round(r, 3)) for m, r, _ in rows[-3:]])
