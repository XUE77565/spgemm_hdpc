#!/usr/bin/env python3
"""v31_predict.py —— v3.1 三轴格发射级预测(铁序:先于 nsys 入库)。
读 /tmp/v31col/rt/*.rt(V_* 格);式=定稿事后式(含下界);
每种子各臂自己的 .rt,分开出预测行。"""
import csv, glob, os

NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
MASK = (1 << 63) - 1


def that(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def groups(path):
    g = {}
    for line in open(path):
        q = line.split()
        if len(q) < 9:
            continue
        c = int(q[6])
        bk, k, cyc = int(q[8]), c >> 63, c & MASK
        if bk not in BH:
            continue
        x = g.setdefault((bk, k), [0, 0, 0, 0])
        if cyc == 0:
            x[3] += 1
            continue
        x[0] += 1
        x[1] += cyc
        x[2] = max(x[2], cyc)
    return g


def main():
    rt = '/tmp/v31col/rt'
    mats = sorted(set(os.path.basename(p).rsplit('.', 3)[0]
                      for p in glob.glob(f'{rt}/*.off.1.rt')))
    rows = []
    for m in mats:
        for a in ('off', 'def', 'nogate'):
            for rep, seed in ((1, 's0'), (2, 's1')):
                p = f'{rt}/{m}.{a}.{rep}.rt'
                if not os.path.exists(p):
                    continue
                for (b, isb), (n_, sc, mx, nz) in sorted(groups(p).items()):
                    grid = n_ + nz
                    Bown = BM[b] if isb else BH[b]
                    rows.append(dict(
                        mat=f'{m}.{seed}', arm=a, bin=b, kern='bm2' if isb else 'hash', leg=0,
                        n=n_, grid=grid, Sc=round(sc), MXc=round(mx),
                        B_own=Bown, B_hash=BH[b],
                        That_post_norm_us=round(that(grid, sc, mx, Bown), 2),
                        That_post_raw_us=round(that(grid, sc, mx, BH[b]), 2)))
    with open('compare/batch437/v31_predict.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'{len(rows)} 发射行(阵 {len(mats)})→ compare/batch437/v31_predict.csv')


if __name__ == '__main__':
    main()
