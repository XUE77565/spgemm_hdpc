#!/usr/bin/env python3
"""mx_predict.py —— qa-025 MX 四阵发射级预测(我方版本;答五铁序:预测先于 MX nsys 入库)。

式与常数同 n1_predict.py(答五 fe0cc32 修正版):
  T̂ = T_launch + [Σc/(114·B) + 0.5·max c]/f;grid ≤ 槽数(114·B)时 T̂ = T_launch + max c/f。
  NSM=114(设备属性 12-06 实测)、f=1.77 GHz、T_launch=1.8 µs、κ=0.5;
  B:哈希 14/6/3/2/1(bin4/5/7/8/9)、两遍式 16/8/4/2/2;归一 = 各核自己的块数,原始 = 都用哈希的。
各臂只用自己那一臂采的周期(答五:行周期随发射里的同伴变,MX4 bin8 同行同核 +27%);
每臂单次采数(reference/mx 只有 .1 一件)。
legacy 形态的发射([bm2-stat] leg=1,本批 = MX4 的 bin5/bin7)块数未核对,不出 T̂(记 leg=1)。

输入:reference/mx/synv3_{MX1_b4b8,MX2_b7b9,MX3_b5b8,MX4_split}.{off,def,nogate}.1.rt.gz + .log
输出:compare/batch437/mx_predict.csv(逐发射)+ stdout 每 bin 汇总比(nogate÷off、def÷off)。
用法:python3 -I tools/costmodel/mx_predict.py [repo_root=.]
"""
import collections, csv, gzip, os, sys

NSM = 114
F0 = 1.77
T0 = 1.8
KAP = 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
MASK = (1 << 63) - 1
MATS = ('MX1_b4b8', 'MX2_b7b9', 'MX3_b5b8', 'MX4_split')


def need_words(span):
    cw = (span + 31) >> 5
    return (2 * cw + ((cw + 31) >> 5) + 2) & ~1


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3   # 答七:加 max c 硬下界


def load(path):
    out = []
    with gzip.open(path, 'rt') as f:
        for line in f:
            p = line.split()
            if len(p) < 9:
                continue
            c = int(p[6])
            out.append((int(p[1]), int(p[8]), c >> 63, c & MASK, int(p[4])))
    return out


def legacy_bins(repo, m):
    """.log 里 [bm2-stat] leg=1 的 bin(块数未核对,不出预测)。"""
    bins = set()
    for a in ('def', 'nogate'):
        p = f'{repo}/reference/mx/synv3_{m}.{a}.1.log'
        if not os.path.exists(p):
            continue
        for line in open(p, errors='replace'):
            if line.startswith('[bm2-stat]'):
                kv = dict(s.split('=') for s in line.split()[1:])
                if kv.get('leg') == '1':
                    bins.add(int(kv['bin']))
    return bins


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rows = []
    for m in MATS:
        leg = legacy_bins(root, m)
        for a in ('off', 'def', 'nogate'):
            g = collections.defaultdict(lambda: [0, 0, 0, 0, 0])   # n, Σc, max c, SMEM 需求, n(零周期)
            for alen, bk, k, c, sp in load(f'{root}/reference/mx/synv3_{m}.{a}.1.rt.gz'):
                if bk not in BH:
                    continue
                x = g[(bk, k)]
                if c == 0:
                    x[4] += 1
                    continue
                x[0] += 1
                x[1] += c
                if c > x[2]:
                    x[2] = c
                if k:
                    nw = need_words(sp)
                    if nw > x[3]:
                        x[3] = nw
            for (b, isb), (n, sc, mx, need, nz) in sorted(g.items()):
                grid = n + nz
                Bown = BM[b] if isb else BH[b]
                rows.append(dict(
                    mat=m, arm=a, bin=b, kern='bm2' if isb else 'hash',
                    n=n, n_zero=nz, grid=grid, Sc=round(sc), MXc=round(mx),
                    smem_need=need, B_own=Bown, B_hash=BH[b],
                    leg=1 if b in leg else 0,
                    That_post_norm_us='' if b in leg else round(that_post(grid, sc, mx, Bown), 1),
                    That_post_raw_us='' if b in leg else round(that_post(grid, sc, mx, BH[b]), 1),
                ))
    with open(f'{root}/compare/batch437/mx_predict.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'{len(rows)} 发射行 → compare/batch437/mx_predict.csv(leg=1 行不出 T̂)')
    print('阵            臂       bin 核    grid    Σc/M  maxc/k  T̂归一µs  T̂原始µs')
    for r in rows:
        tn = f"{r['That_post_norm_us']:>9}" if r['That_post_norm_us'] != '' else '    legacy'
        tr = f"{r['That_post_raw_us']:>9}" if r['That_post_raw_us'] != '' else '    legacy'
        print(f"{r['mat']:<13} {r['arm']:<7} {r['bin']:>3} {r['kern']:<4} {r['grid']:>6} {r['Sc']/1e6:>7.2f} {r['MXc']/1e3:>7.1f} {tn} {tr}")
    tot = collections.defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r['That_post_norm_us'] == '':
            continue
        tot[(r['mat'], r['bin'], r['arm'])][0] += r['That_post_norm_us']
        tot[(r['mat'], r['bin'], r['arm'])][1] += r['That_post_raw_us']
    print('\n每 bin 合计 T̂ 之比(该 bin 非 legacy 发射的 T̂ 和):')
    print('阵            bin  nogate÷off 归一  原始    def÷off 归一')
    for (m, b) in sorted(set((m_, b_) for m_, b_, _ in tot)):
        o, d, g_ = tot.get((m, b, 'off')), tot.get((m, b, 'def')), tot.get((m, b, 'nogate'))
        if not o or not g_:
            continue
        print(f"{m:<13} {b:>3}      {g_[0]/o[0]:>8.3f}     {g_[1]/o[1]:>7.3f}     "
              + (f"{d[0]/o[0]:>7.3f}" if d else '      -'))


if __name__ == '__main__':
    main()
