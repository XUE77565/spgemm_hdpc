#!/usr/bin/env python3
"""est_rows_model.py —— germany_osm 的 est_scan 1.822 是噪声还是机理(零 GPU;库内件 + 判定全文里的三个读数)。
机理:刀④ 在 est 的两处先发一个 int→ll 升位核(每行读 4 B 写 8 B),再让 cub 扫 ll→ll(每行读 8 B 写 8 B),
     合计每行 28 B;原来 thrust 带 transform 迭代器一趟读 4 B 写 8 B,每行 12 B。28/12 = 2.33。
输入:compare/batch437/hmerge_n1_phase_permat.csv(夜 1;c23 = thrust 形态;cand 臂的源码树 = 电池的 base)、
      compare/batch437/features.csv(行数)、reference/confirm23.csv、compare/batch437/knife_rt_judge.txt 里 est_scan 的读数(抄在下面)。
做法:① est_scan 对行数的分箱中位;② 刀后 = F2 + r × (base − F1)+,F1 = 小阵的固定项,F2 = 0.7658 × F1,
      r 用 germany_osm 的 1.822 定,与 2.33 比;③ 拿另一个可核的读数(atmosmodd 0.981)检验;④ 只对行数 ≥ 500 万的阵外推。
②④ 是算术,不是读数。用法:python3 est_rows_model.py <repo>
"""
import csv, math, sys, statistics as st, collections
repo = sys.argv[1]
R_POOL, R_ATM, R_GER, R_REST_MAX = 0.7658, 0.981, 1.822, 0.909     # knife_rt_judge.txt:est_scan 的 GM、最慢三阵
n = {r['mat']: int(r['n']) for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
def fl(x):
    try: return float(x)
    except Exception: return None
t = {r['mat']: fl(r['adpt_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
M = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')):
    M[r['mat']][r['phase']] = (float(r['base_us']), float(r['cand_us']))
PH = ('count_flop', 'mh_construct', 'mh_merge', 'est_scan', 'binning', 'accumulate', 'retry', 'cnnz_scan', 'compact+sort')
mats = [m for m in M if m in n]
print('① 夜 1 的 est_scan(c23 臂,thrust 形态)对行数:')
edges = [0, 1e5, 1e6, 1.5e6, 2.5e6, 5e6, 9e6, 1.3e7, 3e7]
for lo, hi in zip(edges, edges[1:]):
    S = [M[m]['est_scan'][0] for m in mats if lo <= n[m] < hi]
    if S: print(f'   {lo/1e6:5.2f}–{hi/1e6:5.2f} 百万行:{len(S):3d} 阵,中位 {st.median(S):6.1f} µs(最小 {min(S):.0f},最大 {max(S):.0f})')
F1 = st.median(M[m]['est_scan'][1] for m in mats if n[m] < 1e5)      # cand 臂 = 电池 base 的源码树
F2 = R_POOL * F1
eg = M['germany_osm']['est_scan'][1]
r = (R_GER * eg - F2) / (eg - F1)
print(f'② 固定项 F1 = {F1:.1f} µs(行数 < 10 万的阵,cand 臂中位),刀后 F2 = {F2:.1f} µs;germany_osm:{n["germany_osm"]/1e6:.2f} 百万行,base {eg:.0f} µs,'
      f'刀后 {R_GER*eg:.0f} µs → 每行增量成本的倍数 r = {r:.2f}(访存量之比 2.33)')
ea = M['atmosmodd']['est_scan'][1]
print(f'③ 检验 atmosmodd:{n["atmosmodd"]/1e6:.2f} 百万行,base {ea:.0f} µs(在固定项附近);模型给 {(F2 + r*max(0, ea-F1))/ea:.2f},判定全文是 {R_ATM};'
      f'实测刀后 ≈ {R_ATM*ea:.1f} µs,比 F2 多 {R_ATM*ea-F2:.1f} µs。百万行量级上模型偏低,只在大行数处可用')
big = sorted(((n[m], m) for m in mats if n[m] >= 5e6 and t.get(m)), reverse=True)
print(f'④ 认证集里行数 ≥ 500 万且走哈希的 {len(big)} 阵(刀后 = F2 + r × (base − F1)):')
tot = []
for nn, m in big:
    e = M[m]['est_scan'][1]; co = sum(M[m][p][1] for p in PH)
    d = F2 + r * max(0, e - F1) - e
    tot.append((m, nn, co, e, d, d / co))
    print(f'     {m:22s} {nn/1e6:6.2f} 百万行  compute-only {co:9.0f} µs  est_scan {e:5.0f} → {e+d:5.0f} µs({(e+d)/e:.2f}×)  占 compute-only {100*d/co:+.2f}%')
print(f'   其中 compute-only > 8 ms(不在电池里)的 {sum(1 for x in tot if x[2] > 8000)} 阵;增量占 compute-only 的中位 {100*st.median(x[5] for x in tot):+.2f}%,最大 {100*max(x[5] for x in tot):+.2f}%')
print(f'   常驻缓冲 8 B × 行数:road_usa {8*n["road_usa"]/2**20:.0f} MB')
