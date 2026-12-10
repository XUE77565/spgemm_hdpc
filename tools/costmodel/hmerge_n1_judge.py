#!/usr/bin/env python3
"""hmerge_n1_judge.py —— H 批合入夜1 判定(compute-only 铁律)。
臂:c23(认证线)/ cand(spgemm_test, H批+R1 默认)/ aa(cand 复跑,噪声底)/ ocn(ocean 分母)。
出:①cand÷c23 逐阵 GM(H 批对认证线的计时等效性)②A/A 噪声底 ③我方÷ocean 分数刷新(c23 与 cand 各一列)。
"""
import glob, json, math, os, re
from collections import defaultdict
import numpy as np

W = '/tmp/hmerge_n1'
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
H2D = re.compile(r'\[hash-prof\] h2d\s+([\d.]+)')
D2H = re.compile(r'\[hash-prof\] d2h\s+([\d.]+)')
M3H = re.compile(r'\[mrg3-prof\] h2d\s+([\d.]+)')
M3D = re.compile(r'\[mrg3-prof\] d2h\s+([\d.]+)')
T_RE = re.compile(r'^Time:\s+([\d.]+)', re.M)

def compute_only(path):
    s = open(path, errors='ignore').read()
    t = TOT.findall(s)
    if not t:
        return None
    h = H2D.findall(s) or M3H.findall(s)
    d = D2H.findall(s) or M3D.findall(s)
    return float(t[-1]) - (float(h[-1]) if h else 0) - (float(d[-1]) if d else 0)

runs = defaultdict(dict)
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]
    if '.' not in b or 'nohup' in b:
        continue
    m, arm = b.rsplit('.', 1)
    if arm not in ('c23', 'cand', 'aa'):
        continue
    c = compute_only(p)
    if c and c > 0:
        runs[m][arm] = c

ocn = {}
for p in glob.glob(f'{W}/ocn/*.log'):
    m = os.path.basename(p)[:-4]
    mt = re.search(r'OCEAN_TIME=([0-9.]+)', open(p, errors='ignore').read())
    if mt:
        ocn[m] = float(mt.group(1))

# ① cand÷c23(H 批等效性)
lrs, tails = [], []
for m, d in runs.items():
    if 'c23' not in d or 'cand' not in d:
        continue
    lr = math.log(d['cand'] / d['c23'])
    lrs.append((lr, d['c23']))
    tails.append((m, d['cand'] / d['c23']))
if lrs:
    print(f'① cand÷c23(H批计时等效):{len(lrs)} 阵,GM = {math.exp(float(np.mean([x[0] for x in lrs]))):.4f}')
    tails.sort(key=lambda x: x[1])
    print(f'   最快3:{[(m, round(r, 3)) for m, r in tails[:3]]}')
    print(f'   最慢3:{[(m, round(r, 3)) for m, r in tails[-3:]]}')
# ② A/A
aa = [abs(math.log(d['cand'] / d['aa'])) for m, d in runs.items() if 'cand' in d and 'aa' in d and d['aa'] > 0 and d['cand'] > 0]
if aa:
    a = np.array(aa)
    print(f'② A/A(cand 两跑)|ln|:n={len(a)} p50={np.median(a):.4f} p90={np.percentile(a, 90):.4f} max={a.max():.4f}')
# ③ 分数刷新(456 全量口径,fail 如实报;独立验证版)
import numpy as _np, math as _m
_ALL=sorted(os.path.basename(p)[:-4] for p in glob.glob('/home/xueyizhou/spgemm-challenge/data/test_428/*.mtx'))
for _arm in ('c23','cand'):
    _v=[_m.log(runs[m][_arm]/ocn[m]) for m in _ALL if _arm in runs.get(m,{}) and m in ocn and ocn[m]>0 and runs[m][_arm]>0]
    _of=[m for m in _ALL if not(_arm in runs.get(m,{}) and runs[m][_arm]>0)]
    _xf=[m for m in _ALL if m not in ocn or ocn[m]<=0]
    if _v:
        print(f'③ {_arm}÷ocean:共同有效 {len(_v)} GM = {_m.exp(float(_np.mean(_v))):.4f};我方fail={len(_of)} oceanfail={len(_xf)}')
        if _of[:4]: print(f'   我方fail:{_of[:4]}')
        if _xf[:4]: print(f'   oceanfail:{_xf[:4]}')
