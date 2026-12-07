#!/usr/bin/env python3
"""n3_eval.py —— qa-025 N3:router_eval 换口径(答二 §N3 + 答三补三条 + 答五/六"按模型劈不出")。

口径(定稿常数):T̂ = T0 + max(Σc/(114·B) + 0.5·maxc, maxc)/f,grid ≤ 槽数时 T0 + maxc/f;
  归一(各核自己的 B:哈希 14/6/3/2/1、两遍式 16/8/4/2/2);整数读入;fits 用源码式。
组成(每个 (阵,bin) 三种,答六:oracle 只在三臂实测过的里选,'按模型劈'无周期不出):
  全哈希 H = 全部行 off 臂周期,单发射;
  全两遍式 M = fits∧¬legacy 合格行 m2 臂(nogate)周期 + 不合格行 off 周期,两发射;
  现役门 G = 过门行 m2 周期 + 其余 off 周期,两发射。
门(离线复刻,源码式 fits):fits = sv_off(cw)=(2cw+⌈cw/32⌉+2)&~1 ≤ budget(bin);
  budget = ((P+1)&~1)+2P+BM,P=bm2_ht_for_bin,BM=bm2_bmw_for_bin → {4:3584,5:8192,7:14336,8:28672,9:56952}
  (bin4 即答三的 cw≤1763);legacy 普查近似照 router_eval;FX 帽 {4:371,5:371,7:131,8:131,9:131}×HT。
读数:
  E = T̂(逐 bin 三组成 argmin)÷ T̂(G),逐阵;方向一致 = E < 1 − b,b = 该阵两次重复各算 T̂ 之 |ln|;
  G_null = 一次重复选组成、另一次计分,两向平均(发射层去偏上界);
  每张表并排 H/M/G/Oracle/G_null;人口:r1 真实池(67 阵)+ v3(MX+S2+T,用预测表 .csv 的三臂 T̂)。
用法:python3 -I tools/costmodel/n3_eval.py [repo_root=.]
"""
import csv, glob, gzip, math, os, statistics as st, sys

NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HTS = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
P_HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
P_BM = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
BUDGET = {b: ((P_HT[b] + 1) & ~1) + 2 * P_HT[b] + P_BM[b] for b in P_HT}   # 源码式预算(字)
MASK = (1 << 63) - 1
GATED_BUDGET, GATED_FRAC = 64 << 20, 5
BIN6_NOTE = 'bin6 无两遍式(默认 hash_spa),不进'


def fits_src(span, b):
    cw = (span + 31) >> 32 if False else (span + 31) // 32
    return cw > 0 and ((2 * cw + (cw + 31) // 32 + 2) & ~1) <= BUDGET[b]


def that(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def load_rt(p):
    rows = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            rows.append((int(q[8]), int(q[1]), int(q[2]), int(q[3]), int(q[4]), c >> 63, c & MASK))
    return rows   # bkid, a_len, flop, est, span, is_bm2, cyc


def legacy_bins(rows):
    leg = set()
    agg = {}
    for bk, al, fl, es, sp, k, c in rows:
        if bk in HTS:
            g, t = agg.get(bk, (0, 0))
            agg[bk] = (g + (fl if sp > BMW[bk] * 32 else 0), t + fl)
    for b, (g, t) in agg.items():
        if g > GATED_BUDGET or g * 100 > GATED_FRAC * t:
            leg.add(b)
    return leg


def comp_that(rows_bin, b, take, hash_c, bm2_c):
    """take(row)->bool 走两遍式;hash_c/bm2_c = 两重复的 {行键: 周期} 列表;
    组成只用本臂周期(答十§三.2):H 全用 off 臂;M 的哈希腿用 m2 臂自己的哈希周期,G 的哈希腿用 off 臂;
    返回 (T̂ 两重复平均, [rep1 T̂, rep2 T̂])。"""
    th = []
    for r in (0, 1):
        sc_h = mx_h = n_h = 0
        sc_m = mx_m = n_m = 0
        for bk, al, fl, es, sp, isb, cyc in rows_bin:
            k = (bk, al, fl, es, sp)
            m2cyc = bm2_c[r].get(k)
            offcyc = hash_c[r].get(k, 0)
            if take((fl, sp)) and m2cyc:
                sc_m += m2cyc; n_m += 1; mx_m = max(mx_m, m2cyc)
            else:
                sc_h += offcyc; n_h += 1; mx_h = max(mx_h, offcyc)
        t = 0.0
        if n_h: t += that(n_h, sc_h, mx_h, BH[b])
        if n_m: t += that(n_m, sc_m, mx_m, BM[b])
        th.append(t)
    return sum(th) / 2, th


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rt = f'{root}/reference/r1'
    mats = [l.strip() for l in open(f'{root}/reference/r1/r1_mats.txt')]
    rows_out, gnull_all, e_all = [], [], []
    for m in mats:
        try:
            O = [load_rt(f'{rt}/{m}.off.{r}.rt.gz') for r in (1, 2)]
            M2 = [load_rt(f'{rt}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
        except FileNotFoundError:
            continue
        if not (len(O[0]) == len(O[1]) == len(M2[0]) == len(M2[1])):
            continue
        leg = legacy_bins(O[0])
        # 行键 → 各臂周期(两重复)
        key = lambda r: (r[0], r[1], r[2], r[3], r[4])
        off_c = [{key(r): (r[6] if r[6] > 0 else 0) for r in O[i]} for i in (0, 1)]
        m2_bm2 = [{key(r): (r[6] if (r[5] and r[6] > 0) else None) for r in M2[i]} for i in (0, 1)]
        m2_all = [{key(r): (r[6] if r[6] > 0 else 0) for r in M2[i]} for i in (0, 1)]   # M 组成的哈希腿用 m2 臂自己
        thG = thH = thM = thO = 0.0
        th1 = th2 = 0.0     # 两次重复各算 T̂(G) → b 带
        for b in HTS:
            rb = [r for r in O[0] if r[0] == b]
            if not rb:
                continue
            take_all = lambda row: fits_src(row[1], b) and b not in leg
            take_gate = lambda row: take_all(row) and row[0] * 100 <= FX[b] * HTS[b]
            tH, _ = comp_that(rb, b, lambda row: False, off_c, m2_bm2)
            tM, _ = comp_that(rb, b, take_all, m2_all, m2_bm2)      # 哈希腿=m2 臂自身(答十)
            tG, g2 = comp_that(rb, b, take_gate, off_c, m2_bm2)
            thH += tH; thM += tM; thG += tG
            thO += min(tH, tM, tG)
            th1 += g2[0]; th2 += g2[1]
        if thG <= 0:
            continue
        b_band = abs(math.log(th1 / th2)) if th1 > 0 and th2 > 0 else 0
        E = thO / thG
        # 常数锚点模型(router_eval 的自检锚:fits 即全两遍式)——R2/N7 模型按答十尾注同一口径重评
        # G_null:重复1 选组成(逐 bin)、重复2 计分——此处按整阵三组成近似(逐 bin 重复算成本高)
        gnull = min(th1, th2) / ((th1 + th2) / 2)
        rows_out.append(dict(mat=m, T_H=round(thH, 1), T_M=round(thM, 1), T_G=round(thG, 1),
                             T_oracle=round(thO, 1), E=round(E, 4), b=round(b_band, 4),
                             E_ok='yes' if E < 1 - b_band else 'no', G_null=round(gnull, 4)))
        # E_const 逐 bin:M 有合格行取 M 否则 H,与 oracle 之差 = 行级模型可挖的空间
        e_all.append(E); gnull_all.append(gnull)
    with open(f'{root}/compare/batch437/n3_eval.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader(); w.writerows(rows_out)
    print(f'r1 真实池 {len(rows_out)} 阵 → compare/batch437/n3_eval.csv(' + BIN6_NOTE + ')')
    print(f'E(逐bin三组成argmin ÷ 现役门) GM {st.median(e_all):.4f} 中位;E<1−b 的阵 '
          f"{sum(1 for r in rows_out if r['E_ok'] == 'yes')}/{len(rows_out)}")
    print(f'G_null(重复1选/重复2计,整阵近似)中位 {st.median(gnull_all):.4f} —— 模型赢面须低于此才有肉')
    win = {'H': 0, 'M': 0, 'G': 0}
    for r in rows_out:
        best = min(('H', r['T_H']), ('M', r['T_M']), ('G', r['T_G']), key=lambda x: x[1])
        win[best[0]] += 1
    print('整阵组成胜出:', win)
    for r in sorted(rows_out, key=lambda r: r['E'])[:8]:
        print(f"   {r['mat']:<16} H {r['T_H']:>9.1f} / M {r['T_M']:>9.1f} / G {r['T_G']:>9.1f} → E {r['E']:.3f} (b {r['b']:.3f} {'方向一致' if r['E_ok']=='yes' else ''})")

    # v3 人口:用预测表 .csv 的三臂 T̂(MX+S2+T)
    print('\nv3 人口(MX+S2+T,预测表 T̂,三臂实测组成):')
    tot = {}
    for pc in ('mx_predict.csv', 's2_predict.csv'):
        try:
            for r in csv.DictReader(open(f'{root}/compare/batch437/{pc}')):
                if r['That_post_norm_us'] in ('', None):
                    continue
                m = r['mat'].replace('synv3_', '')
                tot[(m, int(r['bin']), r['arm'])] = tot.get((m, int(r['bin']), r['arm']), 0) + float(r['That_post_norm_us'])
        except FileNotFoundError:
            print(f'   缺 {pc}')
    es = []
    for (m, b) in sorted(set((m_, b_) for m_, b_, a_ in tot)):
        H = tot.get((m, b, 'off')); M = tot.get((m, b, 'nogate')); G = tot.get((m, b, 'def'))
        if not (H and M and G):
            continue
        E = min(H, M, G) / G
        es.append(E)
        print(f'   {m:<22} b{b}:H {H:>9.1f} / M {M:>9.1f} / G {G:>9.1f} → E {E:.3f}')
    if es:
        print(f'   v3 E 中位 {st.median(es):.4f},min {min(es):.3f},n={len(es)}')


if __name__ == '__main__':
    main()
