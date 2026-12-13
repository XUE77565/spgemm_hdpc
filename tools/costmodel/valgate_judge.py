#!/usr/bin/env python3
"""valgate_judge.py —— 值级差分门判定(容差版)。
背景:原子加法累加顺序非确定 → 同件自比也有最后 1-2 ulp 差(已实证),
位级 cmp 是错工具。正确门 = 三层:结构同(nnz/维) + 位置逐条同(含顺序) + 数值容差。
容差:|a-b| ≤ 4 ulp(以 |b| 的相邻浮点距近似)或相对 1e-12,取宽。
用法:python3 valgate_judge.py  ← 判 /tmp/overnight/valgate/{base,new}/*.mtx
"""
import glob, math, os, sys

B = '/tmp/overnight/valgate'
TOL_REL = 1e-12


def parse(p):
    rows = []
    with open(p) as f:
        hdr = f.readline()                    # %%MatrixMarket
        dim = f.readline().split()
        r, c, n = int(dim[0]), int(dim[1]), int(dim[2])
        for line in f:
            q = line.split()
            if len(q) >= 3:
                rows.append((int(q[0]), int(q[1]), float(q[2])))
    return (r, c, n), rows


def ulp_diff(a, b):
    if a == b:
        return 0
    m = max(abs(a), abs(b))
    if m == 0:
        return 0
    return abs(a - b) / (math.ulp(m) if m > 1e-290 else 1e-290)


def main():
    # 双文件模式(s2valgate 用):judge a.mtx b.mtx → 单对判定;无参 = 原批量扫目录模式
    # 12-13 修:按条双尺(ulp≤4 或 相对≤1e-12 任一过)——纯 ulp 尺对大值/cancellation 失真
    # (bcsstk38 值 1e20,相对 1e-16 的顺序差被算成 1e16 ulp;同态自比已证非确定是既有的)
    if len(sys.argv) == 3:
        (db, rb), (dn, rn) = parse(sys.argv[1]), parse(sys.argv[2])
        if db != dn or len(rb) != len(rn):
            print(f'结构:base{db}n={len(rb)} vs new{dn}n={len(rn)}'); return 1
        # 行尺度:cancellation 条目(真和≈0,两序残差±tiny)须用该行最大量级的绝对容差判
        row_max = {}
        for x, y in zip(rb, rn):
            r = x[0]
            row_max[r] = max(row_max.get(r, 0.0), abs(x[2]), abs(y[2]))
        gmax = max(row_max.values()) if row_max else 0.0
        pos_bad = val_bad = worst = 0
        for x, y in zip(rb, rn):
            u = ulp_diff(x[2], y[2])
            m = max(abs(x[2]), abs(y[2]))
            rel = abs(x[2] - y[2]) / m if m > 0 else 0.0
            rscale = max(row_max.get(x[0], 0.0), gmax * 1e-30)
            a3 = abs(x[2] - y[2]) <= 1e-12 * rscale
            if x[0] != y[0] or x[1] != y[1]:
                pos_bad += 1
            elif u > 4 and rel > 1e-12 and not a3:
                val_bad += 1
            worst = max(worst, u)
        print(f'位置错 {pos_bad} 条,三尺不过 {val_bad} 条,最大 {worst:.1f} ulp')
        return 0 if (pos_bad == 0 and val_bad == 0) else 1
    npass = nfail = 0
    fails = []
    worst_all = 0.0
    mats = sorted(os.path.basename(p)[:-4] for p in glob.glob(f'{B}/base/*.mtx'))
    print(f'{len(mats)} 对可比;门:结构+位置逐条同,数值 ≤ 4 ulp')
    for m in mats:
        pb, nb = f'{B}/base/{m}.mtx', f'{B}/new/{m}.mtx'
        if not os.path.exists(nb):
            fails.append((m, 'new 缺件')); nfail += 1; continue
        (db, rb), (dn, rn) = parse(pb), parse(nb)
        if db != dn or len(rb) != len(rn):
            fails.append((m, f'结构:base{db}n={len(rb)} vs new{dn}n={len(rn)}')); nfail += 1; continue
        pos_bad = sum(1 for x, y in zip(rb, rn) if x[0] != y[0] or x[1] != y[1])
        worst = max(ulp_diff(x[2], y[2]) for x, y in zip(rb, rn))
        worst_all = max(worst_all, worst)
        if pos_bad or worst > 4:
            fails.append((m, f'位置错 {pos_bad} 条,最大 {worst:.1f} ulp')); nfail += 1
        else:
            npass += 1
    print(f'过 {npass} / 败 {nfail};全体最大数值差 {worst_all:.1f} ulp')
    for m, why in fails[:12]:
        print(f'  ✗ {m}: {why}')
    return 0 if nfail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
