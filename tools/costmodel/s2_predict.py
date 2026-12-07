#!/usr/bin/env python3
"""s2_predict.py —— qa-025 规模格+过渡区格发射级预测(铁序:先于 S2/T 的 nsys 入库)。

式与常数同 n1_predict.py 定稿版(答六):T̂ = T0 + [Σc/(114·B) + 0.5·max c]/f,grid ≤ 槽数时
T0 + max c/f;B:哈希 14/6/3/2/1、两遍式 16/8/4/2/2(表;SMEM 逐发射核在判定侧);
归一 = 各核自己的块数,原始 = 都用哈希的。各臂只用自己臂采的周期;.rt 两重复平均。
输入:/tmp/s2col/rt/*.rt(采集驱动 rt 段产物)
输出:compare/batch437/s2_predict.csv(逐发射)
用法:python3 -I tools/costmodel/s2_predict.py
"""
import collections, csv, glob, os, sys

NSM = 114
F0 = 1.77
T0 = 1.8
KAP = 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
MASK = (1 << 63) - 1


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + (sc / (NSM * B) + KAP * mx) / F0 / 1e3


def load(p):
    out = []
    with open(p) as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            out.append((int(q[8]), c >> 63, c & MASK))
    return out


def groups(rows):
    g = {}
    for bk, k, c in rows:
        if bk not in BH:
            continue
        x = g.setdefault((bk, k), [0, 0, 0, 0])   # n, Σc, max c, n(零周期)
        if c == 0:
            x[3] += 1
            continue
        x[0] += 1
        x[1] += c
        if c > x[2]:
            x[2] = c
    return g


def main():
    rt = '/tmp/s2col/rt'
    mats = sorted(set(os.path.basename(p).split('.')[0]
                      for p in glob.glob(f'{rt}/*.off.1.rt')))
    rows = []
    for m in mats:
        try:
            G = {a: (load(f'{rt}/{m}.{a}.1.rt'), load(f'{rt}/{m}.{a}.2.rt')) for a in ('off', 'def', 'nogate')}
        except FileNotFoundError:
            print(f'# 缺件跳过 {m}')
            continue
        for a, (r1, r2) in G.items():
            g1, g2 = groups(r1), groups(r2)
            for key in sorted(set(g1) | set(g2)):
                b, isb = key
                if key not in g1 or key not in g2:
                    print(f'# 单侧组跳过 {m}.{a} bin{b}')
                    continue
                x1, x2 = g1[key], g2[key]
                if x1[0] + x1[3] != x2[0] + x2[3]:
                    print(f'# 两重复 grid 不一致 {m}.{a} bin{b}')
                    continue
                grid = x1[0] + x1[3]
                Sc = (x1[1] + x2[1]) / 2
                MXc = (x1[2] + x2[2]) / 2
                Bown = BM[b] if isb else BH[b]
                rows.append(dict(
                    mat=m, arm=a, bin=b, kern='bm2' if isb else 'hash',
                    n=round((x1[0] + x2[0]) / 2), grid=grid,
                    Sc=round(Sc), MXc=round(MXc), B_own=Bown, B_hash=BH[b],
                    That_post_norm_us=round(that_post(grid, Sc, MXc, Bown), 2),
                    That_post_raw_us=round(that_post(grid, Sc, MXc, BH[b]), 2),
                ))
    out = 'compare/batch437/s2_predict.csv'
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'{len(rows)} 发射行(阵 {len(mats)})→ {out};深度档分布:')
    dc = collections.Counter()
    for r in rows:
        d = r['grid'] / (NSM * r['B_own'])
        dc['≤1' if d <= 1 else ('1-2' if d < 2 else '≥2')] += 1
    print('  ', dict(dc))


if __name__ == '__main__':
    main()
