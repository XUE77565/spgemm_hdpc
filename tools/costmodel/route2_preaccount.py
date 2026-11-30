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


def admitted_mask(bk, x, cfg):
    """cfg: [(bins set, fx)];行进门当 flop/HT ≤ 该行所属 bin 组的 fx/100。"""
    ok = np.zeros(len(bk), bool)
    for bins, fx in cfg:
        ok |= np.isin(bk, list(bins)) & (x <= fx / 100)
    return ok


def main():
    SH = shadow(); recs = []
    LOW = set(range(0, 7)); HIGH = {7, 8, 9}
    CFG = {'131 全 bin(现默认)': [(LOW | HIGH, 131)],
           '① FX=371(bin0-6)+FX2=131(bin7-9)': [(LOW, 371), (HIGH, 131)],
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
        flop, bk = a[2], a[3]; hh = (bk >= 0) & (bk <= 9)
        if not hh.any():
            continue
        bkh = bk[hh]; ht = np.array([HT[b] for b in bkh], float); x = flop[hh].astype(float) / ht; F = flop[hh].astype(float); tot = F.sum()
        b_lo = np.isin(bkh, list(LOW)); b_hi = ~b_lo
        rec = dict(mat=m, r=SH[m]['r'], t=SH[m]['t_off'], medx=float(np.median(x)), nrows=int(hh.sum()), frac_lo=F[b_lo].sum() / tot)
        for name, cfg in CFG.items():
            ok = admitted_mask(bkh, x, cfg); rec[name] = F[ok].sum() / tot; rec[name + '_lo'] = F[ok & b_lo].sum() / tot; rec[name + '_hi'] = F[ok & b_hi].sum() / tot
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
