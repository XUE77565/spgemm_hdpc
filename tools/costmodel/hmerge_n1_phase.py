#!/usr/bin/env python3
"""hmerge_n1_phase.py —— H 批夜1 相位拆分(外部模型请回:cand 的 +0.57% 从哪来)。
逐相位 GM(cand÷c23),取末次 hash-prof;分小阵(<1ms)/全体两栏。"""
import glob, math, os, re
from collections import defaultdict
import numpy as np
W = '/tmp/hmerge_n1'
PH = ('h2d', 'count_flop', 'mh_construct', 'mh_merge', 'est_scan', 'binning', 'accumulate',
      'retry', 'cnnz_scan', 'compact+sort', 'd2h')
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
P_RE = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')

def last_phases(path):
    cur = {}
    out = None
    for line in open(path, errors='ignore'):
        m = P_RE.search(line)
        if not m: continue
        k, v = m.group(1), float(m.group(2))
        if k.startswith('TOTAL'):
            out = cur; cur = {}
        else:
            cur[k] = cur.get(k, 0.0) + v
    return out or cur

runs = defaultdict(dict)
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]
    if '.' not in b: continue
    m, arm = b.rsplit('.', 1)
    if arm not in ('c23', 'cand'): continue
    ph = last_phases(p)
    if ph: runs[m][arm] = ph

ph_all, ph_small = defaultdict(list), defaultdict(list)
for m, d in runs.items():
    if 'c23' not in d or 'cand' not in d: continue
    b = d['c23']; c = d['cand']
    tot_b = sum(v for k, v in b.items() if k not in ('h2d', 'd2h'))
    for k in PH:
        if k in b and k in c and b[k] > 0.0005:   # >0.5µs 才计入(避免零除噪声)
            lr = math.log(max(c[k], 1e-6) / max(b[k], 1e-6))
            (ph_small if tot_b < 1.0 else ph_all).setdefault(k, []).append(lr)
    if True:
        tb = sum(v for k, v in b.items() if k not in ('h2d', 'd2h'))
        (ph_small if tb < 1.0 else ph_all).setdefault('__co__', []).append(
            math.log(max(sum(v for k, v in c.items() if k not in ('h2d', 'd2h')), 1e-6) / max(tb, 1e-6)))

for nm, tab in (('全体', ph_all), ('<1ms', ph_small)):
    print(f'== {nm} ==')
    for k in PH + ('__co__',):
        xs = tab.get(k)
        if not xs: continue
        print(f'  {k:14s} n={len(xs):4d} GM={math.exp(float(np.mean(xs))):.4f}')
