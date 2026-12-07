#!/usr/bin/env python3
"""n1_predict.py —— qa-025 N1 预测表(答五 fe0cc32 修正版;答四铁序:先于任何 (a)(b)(c) 判定读数入库)。

答五修正(全部写死):
  B 表:旧表 bin5 起每 SM 块数错一档,已修——哈希 14/6/3/2/1(bin4/5/7/8/9)、两遍式 16/8/4/2/2
       (ncu launch__occupancy_limit,见 study/qa025_recompute/ncu_launch.py 的 [occ]);
  SM 数:114(不是 132;132 是外部模型答一给的错值;本机设备属性 multiProcessorCount=114,
       12-06 nvcc 五行程序实测确认,H100 PCIe);
  f = 1.77 GHz、T_launch = 1.8 µs(grid ≤ 8 的 HH 发射"时长对 max c"最小二乘,n1_first_compare §3,
       哈希 1.768 / 两遍式 1.773 分拟一致);
  事后式(修正式):T̂ = T_launch + [Σc/(114·B) + 0.5·max c]/f;grid ≤ 槽数(114·B)时 T̂ = T_launch + max c/f。
  归一 = 各核用自己的块数;原始 = 两侧都用哈希的块数(答五:初判用归一)。

两张表:
  compare/batch437/n1_predict_launch.csv —— 逐发射(mat,arm,bin,kern):n/n_zero/grid/Σc/max c/
    SMEM 需求字数/B_own/B_hash/T̂(事后式 归一+原始)/原式 T̂(max 形,并排用)。
    发射 = 该臂 .rt 里 bkid=bin 且 bit63=核 的行集;两重复分别成组取平均;grid = 行数(含零周期行)。
  compare/batch437/n1_predict.csv —— (阵,bin) 汇总:Σ比、发射时长比(nogate-bm2 ÷ off-hash,
    归一+原始)与 def 臂按门劈比;n ≥ 20 才入。旧表(max 式、旧 B 档、132)留档 n1_predict_v1_c3cc1ec.csv。

输入:reference/n1/rt/*.rt.gz(相位 A 热轮,库内 84 件)——不读任何 nsys/计时数据(铁序)。
用法:python3 -I tools/costmodel/n1_predict.py [repo_root=.] [--archive]
"""
import csv, glob, gzip, os, sys

NSM = 114        # 设备属性 multiProcessorCount 实测(12-06)
F0 = 1.77        # GHz
T0 = 1.8         # µs, T_launch
KAP = 0.5        # 尾项系数(答五事后式)
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}    # 哈希每 SM 块数(旧表 bin5 起错一档,已修)
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}    # 两遍式每 SM 块数(线程帽)
MASK = (1 << 63) - 1
ARMS = ('off', 'def', 'nogate')


def need_words(span):                   # hh_bm2_sv_off(cw),模式 2 的 SMEM 需求(字)
    cw = (span + 31) >> 5
    return (2 * cw + ((cw + 31) >> 5) + 2) & ~1


def load(path):
    out = []
    with gzip.open(path, 'rt') as f:
        for line in f:
            p = line.split()
            if len(p) < 9:
                continue
            c = int(p[6])
            out.append((int(p[8]), c >> 63, c & MASK, int(p[4])))
    return out


def that_post(grid, sc, mx, B):
    """事后式 T̂(µs);grid ≤ 槽数时 max c 项独占。"""
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3   # 答七:max c 硬下界


def that_orig(grid, sc, mx, B):
    """原式(答二 N1 案,max 形)——并排对照用,不是判定式。"""
    return T0 + max(sc / (NSM * B), mx) / F0 / 1e3


def groups(rows):
    g = {}
    for bk, k, c, sp in rows:
        if bk not in BH:
            continue
        x = g.setdefault((bk, k), [0, 0, 0, 0, 0])   # n, Σc, max c, SMEM 需求, n(零周期)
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
    return g


def main():
    root = '.'
    args = [a for a in sys.argv[1:] if a != '--archive']
    if args:
        root = args[0]
    rt = f'{root}/reference/n1/rt'
    mats = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob(f'{rt}/*.off.1.rt.gz')))
    lrows = []
    for m in mats:
        try:
            G = {a: (load(f'{rt}/{m}.{a}.1.rt.gz'), load(f'{rt}/{m}.{a}.2.rt.gz')) for a in ARMS}
        except FileNotFoundError:
            print(f'# 缺件跳过 {m}')
            continue
        for a in ARMS:
            g1, g2 = groups(G[a][0]), groups(G[a][1])
            for key in sorted(set(g1) | set(g2)):
                b, isb = key
                if key not in g1 or key not in g2:
                    print(f'# 单侧组跳过 {m}.{a} bin{b} {"bm2" if isb else "hash"}')
                    continue
                x1, x2 = g1[key], g2[key]
                if x1[0] + x1[4] != x2[0] + x2[4]:
                    print(f'# 两重复 grid 不一致 {m}.{a} bin{b}: {x1[0]+x1[4]} vs {x2[0]+x2[4]}')
                    continue
                grid = x1[0] + x1[4]
                Sc = (x1[1] + x2[1]) / 2
                MXc = (x1[2] + x2[2]) / 2
                Bown = BM[b] if isb else BH[b]
                lrows.append(dict(
                    mat=m, arm=a, bin=b, kern='bm2' if isb else 'hash',
                    n=round((x1[0] + x2[0]) / 2), n_zero=x1[4], grid=grid,
                    Sc=round(Sc), MXc=round(MXc), smem_need=max(x1[3], x2[3]),
                    B_own=Bown, B_hash=BH[b],
                    That_post_norm_us=round(that_post(grid, Sc, MXc, Bown), 2),
                    That_post_raw_us=round(that_post(grid, Sc, MXc, BH[b]), 2),
                    That_orig_norm_us=round(that_orig(grid, Sc, MXc, Bown), 2),
                ))
    with open(f'{root}/compare/batch437/n1_predict_launch.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(lrows[0].keys()))
        w.writeheader()
        w.writerows(lrows)
    print(f'逐发射表 {len(lrows)} 行 → compare/batch437/n1_predict_launch.csv')

    idx = {(r['mat'], r['arm'], r['bin'], r['kern']): r for r in lrows}
    srows = []
    for (m, a, b, k), r in sorted(idx.items()):
        if a != 'nogate' or k != 'bm2':
            continue
        h = idx.get((m, 'off', b, 'hash'))
        if not h or h['grid'] != r['grid'] or h['n'] < 20:
            continue
        d = idx.get((m, 'def', b, 'bm2'))
        srows.append(dict(
            mat=m, bin=b, n=h['n'], grid=h['grid'],
            Sc_hash=h['Sc'], Sc_bm2=r['Sc'], MXc_hash=h['MXc'], MXc_bm2=r['MXc'],
            sum_ratio=round(r['Sc'] / h['Sc'], 4),
            That_hash_norm_us=h['That_post_norm_us'], That_bm2_norm_us=r['That_post_norm_us'],
            pred_ratio_norm=round(r['That_post_norm_us'] / h['That_post_norm_us'], 4),
            pred_ratio_raw=round(r['That_post_raw_us'] / h['That_post_raw_us'], 4),
            pred_ratio_def_norm=round(d['That_post_norm_us'] / h['That_post_norm_us'], 4) if d else '',
            pred_ratio_def_raw=round(d['That_post_raw_us'] / h['That_post_raw_us'], 4) if d else '',
        ))
    out = f'{root}/compare/batch437/n1_predict.csv'
    if '--archive' in sys.argv and os.path.exists(out):
        os.replace(out, f'{root}/compare/batch437/n1_predict_v1_c3cc1ec.csv')
        print('旧表留档 → compare/batch437/n1_predict_v1_c3cc1ec.csv')
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(srows[0].keys()))
        w.writeheader()
        w.writerows(srows)
    print(f'汇总表 {len(srows)} 行 → compare/batch437/n1_predict.csv')
    for r in srows:
        print(f"{r['mat']:<14} bin{r['bin']} n={r['n']:>6} grid={r['grid']:>6} "
              f"Σ比={r['sum_ratio']:.3f} 发射比(归一)={r['pred_ratio_norm']:.3f} "
              f"(原始={r['pred_ratio_raw']:.3f}) def劈(归一)={r['pred_ratio_def_norm']}")


if __name__ == '__main__':
    main()
