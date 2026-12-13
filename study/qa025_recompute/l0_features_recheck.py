#!/usr/bin/env python3
"""l0_features_recheck.py -- 核第二评审的两条:(1) compare/batch437/features.csv 的 nnz / max_row 与运行时日志(read done、[adapt] 行)差多少处,
按两套特征代入现役分发权重(src/structural_params.cuh:245),n<5000 的阵里路由翻转几个;(2) mrg3_labels.csv 与 heldout_72.txt 同名几个。
只读库内 csv 与 log。用法: python3 l0_features_recheck.py <repo>
"""
import csv, re, sys, math, os
repo = sys.argv[1]
W = (-1.8680, -1.4486, -0.1625, 0.0472, 15.6170)      # DISPATCH_MODEL: w_flop, w_n, w_maxrow, w_skew, bias
def score(n, nnz, mr):
    avg = nnz / n if n else 0; skew = mr / avg if avg > 0 else 0
    return W[0] * math.log10(max(nnz * nnz / max(n, 1), 1)) + W[1] * math.log10(n) + W[2] * math.log10(max(mr, 1)) + W[3] * math.log10(max(skew, 1)) + W[4]
F = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
RD = re.compile(r'read done: (\d+) x (\d+), nnz=(\d+)'); AD = re.compile(r'\[adapt\] n=(\d+) maxrow=(\d+)')
dn = dm = tot = 0; flips = []; small = 0
for m, f in F.items():
    p = f'{repo}/compare/batch437/prof/{m}__ADPT.log'
    if not os.path.exists(p): continue
    s = open(p, errors='replace').read(); a = RD.search(s); b = AD.search(s)
    if not (a and b): continue
    tot += 1
    n, nnz_f, mr_f = int(f['n']), int(f['nnz']), int(float(f['max_row'])); nnz_l, mr_l = int(a.group(3)), int(b.group(2))
    dn += nnz_f != nnz_l; dm += mr_f != mr_l
    if n < 5000:
        small += 1
        s_f, s_l = score(n, nnz_f, mr_f), score(n, nnz_l, mr_l)
        if (s_f < 0) != (s_l < 0): flips.append((m, nnz_f, mr_f, round(s_f, 4), nnz_l, mr_l, round(s_l, 4)))
print(f'有日志可对的阵 {tot}:nnz 不同 {dn} 处,max_row 不同 {dm} 处')
print(f'n<5000 的 {small} 阵里,两套特征代入现役权重后路由不同的 {len(flips)} 个:')
for x in flips: print('  %s: features.csv nnz=%d maxrow=%d score=%+.4f | 日志 nnz=%d maxrow=%d score=%+.4f' % x)
M = {r['mat'] for r in csv.DictReader(open(f'{repo}/compare/batch437/mrg3_labels.csv'))}
H = {l.strip() for l in open(f'{repo}/compare/batch437/heldout_72.txt') if l.strip()}
print(f'mrg3_labels {len(M)} 阵,heldout_72 {len(H)} 阵,同名 {len(M & H)} 个: {sorted(M & H)}')
