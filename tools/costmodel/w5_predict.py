#!/usr/bin/env python3
"""w5_predict.py —— +5 阵(cavity14/bcircuit/ex20/G58/meg4,答十一§四.2)发射级预测(铁序:先于其 nsys)。
式=定稿事后式(含下界);常数同 s2_predict;.rt 两重复各成行(答十:两种子分开命名之真两重复版)。"""
import csv, os
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
MASK = (1 << 63) - 1
def that(grid, sc, mx, B):
    return T0 + mx / F0 / 1e3 if grid <= NSM * B else T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3
def load(p):
    out = []
    for line in open(p):
        q = line.split()
        if len(q) < 9: continue
        c = int(q[6]); out.append((int(q[8]), c >> 63, c & MASK))
    return out
rows = []
rt = '/tmp/quietwin2/rt'
for m in ('cavity14', 'bcircuit', 'ex20', 'G58', 'meg4'):
    for a in ('off', 'def', 'nogate'):
        for rep in (1, 2):
            p = f'{rt}/{m}.{a}.{rep}.rt'
            if not os.path.exists(p): print(f'# 缺 {p}'); continue
            g = {}
            for bk, k, c in load(p):
                if bk not in BH: continue
                x = g.setdefault((bk, k), [0, 0, 0, 0])
                if c == 0: x[3] += 1; continue
                x[0] += 1; x[1] += c; x[2] = max(x[2], c)
            for (b, isb), (n_, sc, mx, nz) in sorted(g.items()):
                grid = n_ + nz
                Bown = BM[b] if isb else BH[b]
                rows.append(dict(mat=f'{m}.r{rep}', arm=a, bin=b, kern='bm2' if isb else 'hash', leg=0,
                                 n=n_, grid=grid, Sc=round(sc), MXc=round(mx), B_own=Bown, B_hash=BH[b],
                                 That_post_norm_us=round(that(grid, sc, mx, Bown), 2),
                                 That_post_raw_us=round(that(grid, sc, mx, BH[b]), 2)))
with open('compare/batch437/w5_predict.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f'{len(rows)} 发射行 → compare/batch437/w5_predict.csv')
