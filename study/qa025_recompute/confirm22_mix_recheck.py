#!/usr/bin/env python3
"""confirm22_mix_recheck.py -- 核第二评审的"confirm22 续跑沿用读数",并看它对预测表的底(答二十七把 confirm22 的 Ocean 当 10+10)有多大影响。
只读库内件:reference/run_confirm22_final.log(三次启动)、reference/confirm22_1130.csv(终表)、compare/batch437/prevconf/prevconf_permat.csv(m3 臂)、
compare/batch437/batch_437.csv(10-15 批 OCN 臂,10+10)、reference/confirm23.csv。不运行任何项目程序。
用法: python3 confirm22_mix_recheck.py <repo>
"""
import csv, re, sys, math, collections
repo = sys.argv[1]
def fl(x):
    try:
        v = float(x); return v if v > 0 else None
    except Exception: return None
L = open(f'{repo}/reference/run_confirm22_final.log', errors='replace').read().splitlines()
starts = [i for i, l in enumerate(L) if l.startswith('# confirm22 认证批启动')]
print('三次启动:'); [print('  第', k + 1, '次 行', i + 1, L[i][2:90]) for k, i in enumerate(starts)]
ROW = re.compile(r'^\[(\d+)/428\]\s+(\S+)\s+ADPT16=(\S*)\s+OCN16=(\S*)')
def sess(a, b):
    d = collections.OrderedDict()
    for l in L[a:b]:
        m = ROW.match(l)
        if m: d[m.group(2)] = (fl(m.group(3)), fl(m.group(4)), int(m.group(1)))
    return d
S1 = sess(starts[0], starts[1]); S3 = sess(starts[2], len(L))
F = {r['mat']: (fl(r['adpt_ms']), fl(r['ocn_ms'])) for r in csv.DictReader(open(f'{repo}/reference/confirm22_1130.csv'))}
r3 = lambda v: None if v is None else round(v, 3)
both = one = chg = 0; carried, redo = [], []
for m, (a1, o1, idx) in S1.items():
    fa, fo = F.get(m, (None, None))
    ea, eo = r3(a1) == fa, r3(o1) == fo
    if ea and eo: both += 1
    elif ea or eo: one += 1
    else: chg += 1
    (carried if eo else redo).append(m)
print(f'\n首场 {len(S1)} 行对终表:两列都相同 {both},只一列相同 {one},两列都变 {chg}')
print(f'  Ocean 一列沿用首场(11-30 11:40–12:56,10+10)的 {len(carried)} 阵;重测(12-01 02:43 起,配置已在 11-30 15:39 改成 1+1)的 {len(redo)} 阵')
idx = lambda S: sorted(S1[m][2] for m in S)
print(f'  沿用的阵在名单里的序号: {idx(carried)[0]}–{idx(carried)[-1]}(中位 {idx(carried)[len(carried)//2]});重测的: {idx(redo)[0]}–{idx(redo)[-1]}(中位 {idx(redo)[len(redo)//2]})')
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
BANDS = [(0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9)]
name = lambda lo, hi: f'{lo}–{hi if hi < 1e8 else "∞"}'
print('\n终表的 Ocean 按带:沿用(10+10)与重测(1+1)各多少阵;重测的阵上 终表 Ocean ÷ 首场 Ocean(同一批阵,1+1 对 10+10,隔半天)')
for lo, hi in BANDS:
    s = [m for m in F if F[m][1] and lo <= F[m][1] < hi and m in S1]
    c = [m for m in s if m in set(carried)]; r = [m for m in s if m not in set(carried) and S1[m][1]]
    print(f'  ocn {name(lo, hi):<8} n={len(s):>3} 沿用 {len(c):>3} 重测 {len(r):>3}' + (f' | 重测阵 终表÷首场 Ocean GM {gm([F[m][1] / S1[m][1] for m in r]):.3f}' if r else ''))
# 预测表的底 R = m3 臂 ÷ Ocean,三种 Ocean
P = {r['mat']: float(r['m3_us']) / 1000 for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
O22 = {m: v[1] for m, v in F.items()}; O1 = {m: v[1] for m, v in S1.items()}
O15 = {r['mat']: fl(r['ms']) for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')) if r['arm'] == 'OCN'}
O23 = {r['mat']: fl(r['ocn_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
com = [m for m in P if O22.get(m) and O1.get(m) and O15.get(m) and O23.get(m)]
print(f'\n预测表的底 R = m3 臂(预演夜)÷ Ocean,四种 Ocean,共同有效 {len(com)} 阵;带按各自那一列 Ocean 的耗时分')
cur = [0.501, 0.401, 1.009, 1.410, 1.373, 1.129, 0.746, 0.994]; Ap = [0.675, 0.664, 1.407, 1.718, 1.659, 1.239, 0.822, 1.290]
A = [0.945, 0.804, 1.452, 1.736, 1.665, 1.241, 0.823, 1.373]; Bv = [1.240, 1.020, 1.714, 1.937, 1.789, 1.363, 0.846, 1.582]
res = {}
for tag, O in (('confirm23(1+1)', O23), ('confirm22 终表(混)', O22), ('confirm22 首场(10+10)', O1), ('10-15 批(10+10)', O15)):
    rs = [gm([P[m] / O[m] for m in com if lo <= O[m] < hi]) for lo, hi in BANDS] + [gm([P[m] / O[m] for m in com])]
    ns = [sum(1 for m in com if lo <= O[m] < hi) for lo, hi in BANDS] + [len(com)]
    res[tag] = rs
    print(f'  {tag:<22} ' + ' '.join(f'{r:.3f}({n})' for r, n in zip(rs, ns)))
print('\n预测区间(下沿 = R + (A扣剖析器−现行),上沿 = 下沿 + (B−A)),三种 10+10 的底:')
labs = [name(lo, hi) for lo, hi in BANDS] + ['全集']
for tag in ('confirm22 终表(混)', 'confirm22 首场(10+10)', '10-15 批(10+10)'):
    print(f'  {tag:<22} ' + ' | '.join(f'{labs[i]} {res[tag][i] + Ap[i] - cur[i]:.2f}–{res[tag][i] + Ap[i] - cur[i] + Bv[i] - A[i]:.2f}' for i in range(8)))
env_lo = [min(res[t][i] for t in ('confirm22 终表(混)', 'confirm22 首场(10+10)', '10-15 批(10+10)')) + Ap[i] - cur[i] for i in range(8)]
env_hi = [max(res[t][i] for t in ('confirm22 终表(混)', 'confirm22 首场(10+10)', '10-15 批(10+10)')) + Ap[i] - cur[i] + Bv[i] - A[i] for i in range(8)]
print('  三种底的包络:          ' + ' | '.join(f'{labs[i]} {env_lo[i]:.2f}–{env_hi[i]:.2f}' for i in range(8)))
