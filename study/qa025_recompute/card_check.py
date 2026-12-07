#!/usr/bin/env python3
"""card_check.py —— 答(八):卡间对照表 mx_cross.txt 的核对(只读库内文件)。
用法:python3 -I card_check.py <repo_root>
1. 由表内 16 行重算 ln 的中位、|ln| 中位、范围;按时长分两半看;
2. 卡 0 一列对库里 mx_launches.csv:同 (阵,臂,核,grid,block) 的簇、12 个热轮(2 进程×6)的中位。
卡 1 的原始件(/tmp/mx1card)不在库里,卡 1 一列核不了。
"""
import csv, collections, math, re, statistics as st, sys
root = sys.argv[1]
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
rows = []
for line in open(f'{root}/compare/batch437/mx_cross.txt'):
    m = re.match(r'\s+(\S+)\s+(\S+)\s+(\S+)\s+grid\s+(\d+): 卡1\s+([\d.]+) / 卡0\s+([\d.]+)\s+ln ([+-][\d.]+)', line)
    if m:
        rows.append((m[1], m[2], m[3], int(m[4]), float(m[5]), float(m[6]), float(m[7])))
ln = [math.log(r[4] / r[5]) for r in rows]
print(f'[1] {len(rows)} 行;ln 中位 {st.median(ln):+.4f},|ln| 中位 {st.median(map(abs, ln)):.4f},范围 {min(ln):+.4f}~{max(ln):+.4f};正 {sum(x > 0 for x in ln)} 负 {sum(x < 0 for x in ln)}')
print(f'    表内 ln 与由两列重算的最大差 {max(abs(a - r[6]) for a, r in zip(ln, rows)):.4f}(两列只有一位小数)')
big = [x for x, r in zip(ln, rows) if r[5] >= 1000]; small = [x for x, r in zip(ln, rows) if r[5] < 1000]
print(f'    时长 ≥1 ms 的 {len(big)} 个:中位 {st.median(big):+.4f};<1 ms 的 {len(small)} 个:中位 {st.median(small):+.4f}')
# 卡 0
P = collections.defaultdict(list)
for r in csv.DictReader(open(f'{root}/compare/batch437/mx_launches.csv')):
    P[(r['mat'].replace('synv3_', ''), r['arm'], r['cyc'])].append(r)
C = collections.defaultdict(list)
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns']))
    n = len(v) // 7
    for rd in range(1, 7):
        seen = collections.Counter()
        for r in v[rd * n:(rd + 1) * n]:
            if r['name'] in KNAME:
                k = (m, a, KNAME[r['name']], int(r['grid']), int(r['block']))
                C[k + (seen[k],)].append(int(r['dur_ns']) / 1e3); seen[k] += 1
med = collections.defaultdict(list)
for (m, a, k, g, b, j), ds in C.items():
    if len(ds) == 12: med[(m, a, k, g)].append(round(st.median(ds), 1))
miss = 0
for r in rows:
    c = med.get((r[0], r[1], r[2], r[3]), [])
    if not any(abs(x - r[5]) <= 0.051 for x in c):
        miss += 1; print('    卡0 对不上:', r, c)
print(f'[2] 卡 0 一列 {len(rows)} 行里,与 mx_launches.csv 重算的簇中位对不上的 {miss} 行;MX1/MX2 在库里的 HH 簇共 {sum(len(v) for (m,a,k,g),v in med.items() if m.startswith(("MX1","MX2")))} 个')
