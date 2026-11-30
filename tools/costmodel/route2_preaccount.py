#!/usr/bin/env python3
"""route2_preaccount.py —— 路线②(FX 门 131 → 400/500)的零 GPU 预账。

逐行 flop/HT(HT = 该行 bin 的表长),门:行进两遍式当且仅当 flop/HT ≤ FX/100。
新放进乘积占比 new_fx = ΣF(1.31 < flop/HT ≤ fx)/ΣF(HH 行);
按影子无门比 r 近似 R_partial = 1 − (1 − r)·new_fx,得逐阵与全集 GM 乘子。
用法:python3 -I tools/costmodel/route2_preaccount.py
"""
import os, sys, struct, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_prep import HT, DUMP
from wb_predict import shadow


BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}   # hh_bm_words_for_bin:位图词数预算(fits 的代理)
BM2_BINS = np.array([4, 5, 7, 8, 9])                           # HH_BM2_BINS 默认 0x3b0 = bin4/5/7/8/9;bin6 默认走 hash_spa(HASH_H69=2 才进 HH),bin0-3 无两遍式(fx2_v2 对账定谳)
GATED_FLOP_BUDGET = 64 << 20; GATED_FRAC = 5                   # HH_GATED_FLOP_BUDGET / _FRAC:超则 bin 翻 legacy,整 bin 不走两遍式


def legacy_bins(bk, flop, span):
    """普查判据的离线近似:某 bin 内 span > 位图列数的行乘积 > 64M 或 > 5% → 该 bin legacy。"""
    leg = set()
    for b in BM2_BINS:
        m = bk == b
        if not m.any():
            continue
        g = flop[m & (span > BMW[b] * 32)].sum(); t = flop[m].sum()
        if g > GATED_FLOP_BUDGET or g * 100 > GATED_FRAC * t:
            leg.add(int(b))
    return leg


def admitted_mask(bk, x, cfg, flop, span, cw):
    """收行三条件(src/hh_bm2.cuh 与发射器):span>0;fits(位图词 ≤ 该 bin 预算);再 FX 门(整数式 flop×100 ≤ FX×HT)。"""
    ok = np.zeros(len(bk), bool)
    for bins, fx in cfg:
        ht = np.array([HT[b] for b in bk], dtype=np.int64)
        ok |= np.isin(bk, list(bins)) & (span > 0) & (cw <= np.array([BMW.get(b, 0) for b in bk])) & (flop.astype(np.int64) * 100 <= fx * ht)
    return ok


def main():
    SH = shadow(); recs = []
    LOW = {4, 5}; HIGH = {7, 8, 9}
    CFG = {'131 全 bin(现默认)': [(LOW | HIGH, 131)],
           '① FX=371(bin4-5)+FX2=131(bin7-9)': [(LOW, 371), (HIGH, 131)],
           '② FX=371 全 bin': [(LOW | HIGH, 371)],
           '对照 FX=500 全 bin': [(LOW | HIGH, 500)]}
    for fn in sorted(os.listdir(DUMP)):
        if not fn.endswith('.bin'):
            continue
        m = fn[:-4]
        if m not in SH:
            continue
        with open(f'{DUMP}/{fn}', 'rb') as f:
            n, _ = struct.unpack('<ii', f.read(8)); a = [np.frombuffer(f.read(4 * n), dtype='<i4').copy() for _ in range(5)]
        flop, bk, span = a[2], a[3], a[1]; hh = np.isin(bk, BM2_BINS)          # 只看 bin4-9(两遍式的人口)
        if not hh.any():
            continue
        bkh = bk[hh]; fh = flop[hh]; sh = span[hh]; cwh = (sh.astype(np.int64) + 31) >> 5
        leg = legacy_bins(bk, flop, span); nl = ~np.isin(bkh, list(leg))
        ht = np.array([HT[b] for b in bkh], float); x = fh.astype(float) / ht; F = fh.astype(float); tot = F.sum()
        b_lo = np.isin(bkh, list(LOW)); b_hi = ~b_lo
        rec = dict(mat=m, r=SH[m]['r'], t=SH[m]['t_off'], medx=float(np.median(x)), nrows=int(hh.sum()), frac_lo=F[b_lo].sum() / tot, legacy=sorted(leg))
        for name, cfg in CFG.items():
            ok = admitted_mask(bkh, x, cfg, fh, sh, cwh) & nl; rec[name] = F[ok].sum() / tot; rec[name + '_lo'] = F[ok & b_lo].sum() / tot; rec[name + '_hi'] = F[ok & b_hi].sum() / tot
        rec['bins'] = {int(b): int((bkh == b).sum()) for b in set(bkh.tolist())}
        recs.append(rec)
    print(f'有影子比且有 HH 行的阵:{len(recs)}')
    base = '131 全 bin(现默认)'
    for name in list(CFG)[1:]:
        new = np.array([r[name] - r[base] for r in recs]); new_lo = np.array([r[name + '_lo'] - r[base + '_lo'] for r in recs]); new_hi = np.array([r[name + '_hi'] - r[base + '_hi'] for r in recs])
        r = np.array([x['r'] for x in recs]); R = np.clip(1 - (1 - r) * new, 0.05, None); aff = new >= 0.05
        print(f'\n=== {name} ===')
        print(f'  预测 GM 乘子(全 {len(R)} 阵)= {np.exp(np.mean(np.log(R))):.4f};受影响(新放≥5%){aff.sum()} 阵,其中赢 {((r < 0.97) & aff).sum()} 平 {((r >= 0.97) & (r <= 1.05) & aff).sum()} 输 {((r > 1.05) & aff).sum()}')
        print(f'  新放≥20% 的阵 {int((new >= 0.2).sum())};其中增量在 bin7-9 占该阵新放 ≥50% 的阵 {int(((new >= 0.2) & (new_hi >= 0.5 * np.maximum(new, 1e-9))).sum())}:{[x["mat"] for x in recs if (x[name]-x[base]) >= 0.2 and (x[name+"_hi"]-x[base+"_hi"]) >= 0.5*(x[name]-x[base])]}')
        print(f'  受影响且实测输的:{[(x["mat"], round(x["r"], 3), f"{(x[name]-x[base])*100:.0f}%") for x in recs if x[name] - x[base] >= 0.05 and x["r"] > 1.05]}')
        print(f'  legacy bin 的阵(整 bin 不走两遍式,离线近似):{sum(1 for x in recs if x["legacy"])};对账 cfd2 默认臂占比 = {[f"{x[base]*100:.1f}%" for x in recs if x["mat"]=="cfd2"]}(作业 18.4%)')
        top = sorted([x for x in recs if x[name] - x[base] >= 0.05], key=lambda x: (1 - x['r']) * (x[name] - x[base]), reverse=True)[:12]
        print(f"  收益贡献 top12(按 (1-r)·新放占比):")
        print(f"    {'mat':<20}{'r':>6}{'新放':>6}{'其中bin0-6':>11}{'bin7-9':>8}{'中位flop/HT':>11}  行所在 bin")
        for x in top:
            print(f"    {x['mat'][:19]:<20}{x['r']:>6.3f}{(x[name]-x[base])*100:>5.0f}%{(x[name+'_lo']-x[base+'_lo'])*100:>10.0f}%{(x[name+'_hi']-x[base+'_hi'])*100:>7.0f}%{x['medx']:>11.2f}  {x['bins']}")
    pk = [x for x in recs if x['mat'] == 'pkustk12']
    if pk:
        x = pk[0]; print(f"\npkustk12: 行所在 bin {x['bins']};各档已放占比 " + ', '.join(f"{n}={x[n]*100:.0f}%" for n in CFG))


if __name__ == '__main__':
    main()
