#!/usr/bin/env python3
"""n3_eval.py —— qa-025 N3 v2(答十一§二/§四.1 口径)。

v2 改(答十一):
  周期**按行号**取(四件 .rt 行号逐行相同;特征键 72.8% 不唯一);
  去掉 13 个 dense 阵(dense13.txt;HH 周期全零,E 恒 1)→ 有效 54;
  r1 的现役门一列标**借周期,仅诊断**(r1 无 def 臂且为冷启动轮,答十三节4);
  b = 两次重复各算 E 之差(答十);选噪线 = 同组成两遍逐 bin 取小÷平均(不是 1−tanh(b/2) 恒等式);
  加"逐 bin 三选一 ÷ 三基线最好"列,三基线 Σ 并排;
  v3 去总中位、MX 逐阵;**真阵正式表 = N1 14 阵**(三臂自己的周期与时长,predict/clusters csv)。
口径:T̂ 含下界、归一 B、整数读入、源码式 fits(budget=hh_smem_words(P,BM,0,0));oracle=三组成两遍平均 argmin,无逐行 argmin。
"""
import collections, csv, gzip, math, os, statistics as st, sys

NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HTS = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
P_HT, P_BM = HTS, BMW
BUDGET = {b: ((P_HT[b] + 1) & ~1) + 2 * P_HT[b] + P_BM[b] for b in P_HT}
GATED_BUDGET, GATED_FRAC = 64 << 20, 5


def fits_src(span, b):
    cw = (span + 31) // 32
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
            rows.append((int(q[8]), int(q[2]), int(q[4]), c >> 63, c & ((1 << 63) - 1)))
    return rows   # bkid, flop, span, is_bm2, cyc —— 行号即下标


def legacy_bins(rows):
    agg = {}
    for bk, fl, sp, k, c in rows:
        if bk in HTS:
            g, t = agg.get(bk, (0, 0))
            agg[bk] = (g + (fl if sp > BMW[bk] * 32 else 0), t + fl)
    return {b for b, (g, t) in agg.items() if g > GATED_BUDGET or g * 100 > GATED_FRAC * t}


def comp(rows_idx, b, take, hash_c, bm2_c):
    """rows_idx=行号列表;hash_c/bm2_c=按行号的周期数组(两重复);返回 [rep1 T̂, rep2 T̂]。"""
    th = []
    for r in (0, 1):
        sh = mh = nh = 0; sm = mm = nm = 0
        for i in rows_idx:
            if take(i) and bm2_c[r][i]:
                sm += bm2_c[r][i]; nm += 1; mm = max(mm, bm2_c[r][i])
            else:
                sh += hash_c[r][i]; nh += 1; mh = max(mh, hash_c[r][i])
        t = 0.0
        if nh: t += that(nh, sh, mh, BH[b])
        if nm: t += that(nm, sm, mm, BM[b])
        th.append(t)
    return th


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rt = f'{root}/reference/r1'
    dense13 = {l.strip() for l in open(f'{rt}/dense13.txt')} if os.path.exists(f'{rt}/dense13.txt') else set()
    mats = [l.strip() for l in open(f'{rt}/r1_mats.txt')]
    out = []
    noise_all = []
    for m in mats:
        if m in dense13:
            continue
        try:
            O = [load_rt(f'{rt}/{m}.off.{r}.rt.gz') for r in (1, 2)]
            M2 = [load_rt(f'{rt}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
        except FileNotFoundError:
            continue
        if not (len(O[0]) == len(O[1]) == len(M2[0]) == len(M2[1])):
            continue
        leg = legacy_bins(O[0])
        off_c = [[r[4] for r in O[i]] for i in (0, 1)]
        m2_bm2 = [[(r[4] if r[3] else 0) for r in M2[i]] for i in (0, 1)]
        m2_all = [[r[4] for r in M2[i]] for i in (0, 1)]
        sumH = sumM = sumG = sumO = 0.0
        E_reps = []
        comp_noise = []
        for b in HTS:
            idx = [i for i, r in enumerate(O[0]) if r[0] == b]
            if not idx:
                continue
            take_all = lambda i: fits_src(O[0][i][2], b) and b not in leg
            take_gate = lambda i: take_all(i) and O[0][i][1] * 100 <= FX[b] * HTS[b]
            tH = comp(idx, b, lambda i: False, off_c, m2_bm2)
            tM = comp(idx, b, take_all, m2_all, m2_bm2)      # M 哈希腿=m2 臂自身
            tG = comp(idx, b, take_gate, off_c, m2_bm2)       # 借周期,仅诊断(答十一)
            sumH += sum(tH) / 2; sumM += sum(tM) / 2; sumG += sum(tG) / 2
            best = min(sum(tH) / 2, sum(tM) / 2, sum(tG) / 2)
            sumO += best
            # 该 bin 的两遍选噪:同组成取两遍最小÷平均
            for t in (tH, tM, tG):
                if sum(t) > 0:
                    comp_noise.append(min(t) / (sum(t) / 2))
            # E 逐重复(用各重复自己的周期算的组成 T̂ 逐 bin 取小)
            E_reps.append(tuple(min(tH[r], tM[r], tG[r]) / tG[r] if tG[r] > 0 else 1.0 for r in (0, 1)))
        if sumG <= 0:
            continue
        E1 = sum(e[0] for e in E_reps); E2 = sum(e[1] for e in E_reps)
        n_ = len(E_reps)
        b_band = abs(E1 / n_ - E2 / n_)
        E = sumO / sumG
        best_base = min(sumH, sumM, sumG)
        out.append(dict(mat=m, sumH=round(sumH, 1), sumM=round(sumM, 1), sumG=round(sumG, 1),
                        E_gate=round(E, 4), E_best=round(sumO / best_base, 4), E_fixM=round(sumO / sumM, 4) if sumM else '', b=round(b_band, 4),
                        ok='yes' if E < 1 - b_band else 'no'))
        noise_all += comp_noise
    with open(f'{root}/compare/batch437/n3_eval.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    print(f'r1 有效 {len(out)} 阵(13 dense 已去;现役门列=借周期仅诊断):')
    tH = sum(r['sumH'] for r in out); tM = sum(r['sumM'] for r in out); tG = sum(r['sumG'] for r in out)
    tO = sum(r['E_gate'] * r['sumG'] for r in out)  # sumO=E×sumG
    print(f'   池合计 µs:全哈希 {tH:.1f} / 全两遍式 {tM:.1f} / 现役门(借) {tG:.1f} / 三选一 {tO:.1f}'
          f' → ÷现役门 {tO/tG:.4f};**÷固定基线(全两遍式,池最小) {tO/tM:.4f}**;÷逐阵最好基线中位',
          st.median(r['E_best'] for r in out))
    print('   选噪线(同组成两遍逐bin取小÷平均)中位', round(st.median(noise_all), 4))
    print(f"   E<1−b 的阵 {sum(1 for r in out if r['ok'] == 'yes')}/{len(out)};÷最好基线<1−b:",
          sum(1 for r in out if r['E_best'] < 1 - r['b']))
    # N1 14 阵正式表(三臂自己的周期与时长)
    print('\nN1 14 阵(正式;各臂自己的 T̂ 与实测;÷ 全两遍式):')
    B4 = f'{root}/compare/batch437'
    tp, tmz = collections.defaultdict(float), collections.defaultdict(float)
    for r in csv.DictReader(open(f'{B4}/n1_predict_launch.csv')):
        tp[(r['mat'], int(r['bin']), r['arm'])] += float(r['That_post_norm_us'])
    for r in csv.DictReader(open(f'{B4}/n1_judge_clusters.csv')):
        tmz[(r['mat'], int(r['bin']), r['arm'])] += float(r['dur'])
    n1m = sorted({k[0] for k in tp})
    Et = Em = Mt = Mz = 0.0
    for m in n1m:
        bins_ = {b for (mm, b, a) in tp if mm == m} & {b for (mm, b, a) in tmz if mm == m}
        et = em = mt = mz = 0.0
        for b in bins_:
            H = tp.get((m, b, 'off')); M = tp.get((m, b, 'nogate')); G = tp.get((m, b, 'def'))
            if not (H and M and G):
                continue
            # 同组成去重(答十二§一):def 无哈希腿且其 bm2 发射 grid==nogate → 与 nogate 同组成,不算独立候选
            ghash = tp.get((m, b, 'def'), 0) - (tp.get((m, b, 'def'), 0) or 0)  # 占位
            cand = [H, M] if abs(G - M) / M < 0.02 else [H, M, G]
            et += min(cand); mt += M
            Hd = tmz.get((m, b, 'off')); Md = tmz.get((m, b, 'nogate')); Gd = tmz.get((m, b, 'def'))
            if Hd and Md and Gd:
                candd = [Hd, Md] if abs(Gd - Md) / Md < 0.02 else [Hd, Md, Gd]
                em += min(candd); mz += Md
        if mt > 0 and mz > 0:
            print(f'   {m:<14} T̂:三选一÷全两遍式 {et/mt:.4f};实测 {em/mz:.4f}')
        Et += et; Em += em; Mt += mt; Mz += mz
    print(f'   **池合计:T̂ {Et:.1f} ÷ {Mt:.1f} = {Et/Mt:.4f};实测 {Em:.1f} ÷ {Mz:.1f} = {Em/Mz:.4f}(答十二:0.9973/0.9981 口径)')
    # v3:MX 逐阵(去总中位)
    print('\nv3 MX 逐阵(E=逐bin三选一÷现役门;预测表 T̂):')
    tot = collections.defaultdict(lambda: collections.defaultdict(float))
    for r in csv.DictReader(open(f'{B4}/mx_predict.csv')):
        if r['That_post_norm_us']:
            tot[r['mat'].replace('synv3_', '')][r['arm']] += float(r['That_post_norm_us'])
    for m, d in sorted(tot.items()):
        if all(k in d for k in ('off', 'nogate', 'def')):
            print(f"   {m:<12} H {d['off']:>9.1f} / M {d['nogate']:>9.1f} / G {d['def']:>9.1f} → E {min(d.values())/d['def']:.3f}")


if __name__ == '__main__':
    main()
