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
# ③ 分数刷新(2026-12-10 用户钦定:测试集=456 全量,fail 如实报)
#    双口径:共同有效 GM + 失败清单;失败惩罚 GM = 失败阵以对侧最慢有效值代入(模板协议)
import glob as _g
ALL = sorted(os.path.basename(p)[:-4] for p in _g.glob('/home/xueyizhou/spgemm-challenge/data/test_428/*.mtx'))
for arm in ('c23', 'cand'):
    vals, our_fail, ocn_fail = [], [], []
    for m in ALL:
        d = runs.get(m, {})
        o = ocn.get(m)
        if m in d and arm in d and d[arm] > 0 and o and o > 0:
            vals.append(math.log(d[arm] / o))
        else:
            if not (m in d and d.get(arm, 0) > 0): our_fail.append(m)
            if not (o and o > 0): ocn_fail.append(m)
    if vals:
        gm_valid = math.exp(float(np.mean(vals)))
        # 失败惩罚:缺侧以该侧全体最慢有效值代入
        worst_ours = max((d[arm] for m, d in runs.items() if arm in d and d[arm] > 0), default=0)
        worst_ocn = max((v for v in ocn.values() if v > 0), default=0)
        pen = list(vals)
        for m in our_fail:
            if ocn.get(m, 0) > 0: pen.append(math.log(worst_ours / ocn[m]))
        for m in ocn_fail:
            if m in runs and runs[m].get(arm, 0) > 0: pen.append(math.log(runs[m][arm] / worst_ocn))
        gm_pen = math.exp(float(np.mean(pen))) if pen else float('nan')
        print(f'③ 分数 {arm}÷ocean(456 口径):共同有效 {len(vals)} 阵 GM = {gm_valid:.4f};'
              f'失败惩罚 GM = {gm_pen:.4f};我方fail={len(our_fail)} oceanfail={len(ocn_fail)}')
        if our_fail[:5]: print(f'   我方fail例:{our_fail[:5]}')
        if ocn_fail[:5]: print(f'   oceanfail例:{ocn_fail[:5]}')
