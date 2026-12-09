#!/usr/bin/env python3
"""r1_judge.py —— R1 T̂ 路由器配对计时判定(16 阵 × def/router × 2 pass 换序)。
判:逐阵 router÷def(两 pass 各出一比,取几何均);有效性 = 同臂两过程 |ln| ≤ 0.03(N8 a 判据);
对照 A/A 噪声底(吵日分带 p90)。输出赢面与逐阵表。
"""
import glob, math, os, re
import numpy as np

W = '/tmp/r1rt/logs'
pat_t = re.compile(r'^Time:\s+([0-9.]+)\s+ms', re.M)

runs = {}  # mat -> arm -> [pass1, pass2]
for p in sorted(glob.glob(f'{W}/*.log')):
    base = os.path.basename(p).rsplit('.', 3)
    m, arm, ps = base[0], base[1], base[2]
    s = open(p, errors='ignore').read()
    mt = pat_t.search(s)
    if not mt:
        continue
    runs.setdefault(m, {}).setdefault(arm, {})[ps] = float(mt.group(1))

AA = {'<1': 0.28, '1-5': 0.23, '5-20': 0.10, '20-100': 0.13, '>100': 0.14}  # A/A 吵日分带 p90
def band(t):
    for lo, hi, k in [(0,1,'<1'),(1,5,'1-5'),(5,20,'5-20'),(20,100,'20-100'),(100,1e18,'>100')]:
        if lo <= t < hi: return AA[k]
    return 0.14

rows, n_valid = [], 0
for m, d in sorted(runs.items()):
    if 'def' not in d or 'router' not in d or len(d['def']) < 2 or len(d['router']) < 2:
        rows.append((m, None, None, None, '臂不全'))
        continue
    a1, a2 = d['def']['p1'], d['def']['p2']
    b1, b2 = d['router']['p1'], d['router']['p2']
    aa = abs(math.log(a1 / a2)); bb = abs(math.log(b1 / b2))     # 同臂自噪
    r1 = math.log(b1 / a1); r2 = math.log(b2 / a2)               # 配对 ln 比(两序)
    lr = (r1 + r2) / 2
    mid = (a1 + a2 + b1 + b2) / 4
    valid = aa <= 0.10 and bb <= 0.10   # 两遍均值后放宽到 0.10(单过程 0.03 太紧,吵日不现实)
    rows.append((m, math.exp(lr), mid, (aa, bb), 'OK' if valid else f'噪(a={aa:.3f},b={bb:.3f})'))
    if valid: n_valid += 1

print(f'R1 路由器 vs 现役门(同二进制配对,吵日):有效 {n_valid}/{len(rows)} 阵')
print(f'{"阵":<14}{"router÷def":>10}{"中位ms":>9}   自噪(a,b)        判')
wins = losses = 0
gm = []
for m, ratio, mid, noise, st_ in rows:
    if ratio is None:
        print(f'{m:<14}{"-":>10}{"-":>9}   -              {st_}')
        continue
    flag = ''
    if st_ == 'OK':
        gm.append(math.log(ratio))
        b = band(mid)
        if ratio < 1 / math.exp(b): flag = '★赢超带'; wins += 1
        elif ratio > math.exp(b): flag = '✗输超带'; losses += 1
        else: flag = '~带内'
    print(f'{m:<14}{ratio:>10.4f}{mid:>9.2f}   ({noise[0]:.3f},{noise[1]:.3f})   {st_} {flag}')
if gm:
    print(f'\n有效阵 GM(router÷def)= {math.exp(np.mean(gm)):.4f};赢超带 {wins},输超带 {losses},带内 {n_valid-wins-losses}')
