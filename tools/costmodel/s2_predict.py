#!/usr/bin/env python3
"""s2_predict.py —— qa-025 规模格+过渡区格发射级预测 v2(答七 §四.2/§五.2 改;铁序:先于 nsys 入库)。

v2(答七):
  式子加 max c 硬下界:T̂ = T0 + max(Σc/(114·B) + 0.5·max c, max c)/f,grid ≤ 槽数时 T0 + max c/f;
  两种子**分开命名**($m.1.rt=seed0 → 名 s0;**$m.2.rt 实为 seed0 第 2 遍**(首链 rt 段两遍都读 seed0,答九§三)→ 名 s1 但周期是 seed0 的,时长才是 seed1 的——nsys 的 cyc2=seed1 才真),各自出预测行,不平均;
  legacy 形态([bm2-stat] leg=1)的发射:bin4/5/7 取 B=16/7/4(SMEM 读数,答七§五.2),出 T̂;
  bin8/9 的 legacy 没有读过 SMEM 需求,不出 T̂(记 leg=1 行)。
常数同定稿版:NSM=114、f=1.77、T0=1.8、κ=0.5;B 表:哈希 14/6/3/2/1、两遍式 16/8/4/2/2。
输入:/tmp/s2col/rt/*.rt + *.log;输出:compare/batch437/s2_predict.csv。
用法:python3 -I tools/costmodel/s2_predict.py
"""
import collections, csv, glob, os

NSM = 114
F0 = 1.77
T0 = 1.8
KAP = 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
LEG_B = {4: 16, 5: 7, 7: 4}        # legacy 形态的块数(SMEM 读数,答七)
MASK = (1 << 63) - 1


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3   # 答七:max c 硬下界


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


def legacy_bins(rt_dir, m, a):
    bins = set()
    p = f'{rt_dir}/{m}.{a}.1.log'
    if not os.path.exists(p):
        return bins
    for line in open(p, errors='replace'):
        if line.startswith('[bm2-stat]'):
            kv = dict(s.split('=') for s in line.split()[1:])
            if kv.get('leg') == '1':
                bins.add(int(kv['bin']))
    return bins


def main():
    rt = '/tmp/s2col/rt'
    mats = sorted(set(os.path.basename(p).rsplit('.', 3)[0]
                      for p in glob.glob(f'{rt}/*.off.1.rt')))
    rows = []
    for m in mats:
        for a in ('off', 'def', 'nogate'):
            leg = legacy_bins(rt, m, a)
            for rep, seed in ((1, 's0'), (2, 's1')):
                p = f'{rt}/{m}.{a}.{rep}.rt'
                if not os.path.exists(p):
                    print(f'# 缺件 {m}.{a}.{rep}')
                    continue
                g = groups(load(p))
                for (b, isb), (n_, sc, mx, nz) in sorted(g.items()):
                    grid = n_ + nz
                    isleg = b in leg
                    Bown = (LEG_B.get(b) if isleg else (BM[b] if isb else BH[b]))
                    rows.append(dict(
                        mat=f'{m}.{seed}', arm=a, bin=b, kern='bm2' if isb else 'hash', leg=1 if isleg else 0,
                        n=n_, grid=grid, Sc=round(sc), MXc=round(mx),
                        B_own=Bown if Bown else '', B_hash=BH[b],
                        That_post_norm_us=round(that_post(grid, sc, mx, Bown), 2) if Bown else '',
                        That_post_raw_us=round(that_post(grid, sc, mx, BH[b]), 2) if Bown else '',
                    ))
    out = 'compare/batch437/s2_predict.csv'
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    nleg = sum(1 for r in rows if r['leg'])
    dc = collections.Counter()
    for r in rows:
        if not r['B_own']:
            continue
        d = r['grid'] / (NSM * r['B_own'])
        dc['≤1' if d <= 1 else ('1-2' if d < 2 else ('2-4' if d < 4 else '≥4'))] += 1
    print(f'{len(rows)} 发射行(阵 {len(mats)},seed 分开命名)→ {out};legacy 行 {nleg};深度档 {dict(dc)}')


if __name__ == '__main__':
    main()
