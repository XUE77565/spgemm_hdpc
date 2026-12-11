#!/usr/bin/env python3
"""rows_population.py —— 认证集里各把刀的"该动的阵"有多少(零 GPU,库内件)。
输入:compare/batch437/features.csv(n = 行数)、reference/confirm23.csv(adpt_ms)、
      compare/batch437/hmerge_n1_phase_permat.csv(夜 1 有 hash-prof 相位 = 走哈希管线)。
并核一二刀的条件是 A_rows ≤ 1024(K:6372 / scan_inclusive 小阵支);④ 的条件是 A_rows > 1024。
用法:python3 rows_population.py <repo>
"""
import csv, sys, collections, statistics as st
repo = sys.argv[1]
n = {r['mat']: int(r['n']) for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
def fl(x):
    try: return float(x)
    except Exception: return None
t = {r['mat']: fl(r['adpt_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
hashp = set(r['mat'] for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')))
mats = [m for m in t if t[m] and m in n]
print(f'confirm23 ∩ features:{len(mats)} 阵')
tab = collections.Counter()
for m in mats:
    tab[('哈希' if m in hashp else '非哈希', '行数≤1024' if n[m] <= 1024 else ('1024<行数<5000' if n[m] < 5000 else '行数≥5000'), '<1ms' if t[m] < 1.0 else '≥1ms')] += 1
for k in sorted(tab): print('  ', k, tab[k])
h_small = [m for m in mats if m in hashp and n[m] <= 1024]
print('走哈希且行数 ≤ 1024 的阵:', len(h_small), sorted((m, n[m], t[m]) for m in h_small))
nh = [m for m in mats if m not in hashp]
print(f'不走哈希的 {len(nh)} 阵:行数 ≤ 1024 的 {sum(1 for m in nh if n[m] <= 1024)},1024–5000 的 {sum(1 for m in nh if 1024 < n[m] < 5000)},≥5000 的 {sum(1 for m in nh if n[m] >= 5000)};行数中位 {st.median(n[m] for m in nh)}')
hs = [m for m in mats if m in hashp and t[m] < 1.0]
print(f'走哈希且 <1 ms 的 {len(hs)} 阵:行数中位 {st.median(n[m] for m in hs)},最小 {min(n[m] for m in hs)},>1024 的 {sum(1 for m in hs if n[m] > 1024)}')
