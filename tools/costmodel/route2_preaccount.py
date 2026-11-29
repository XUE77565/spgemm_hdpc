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


def main():
    SH = shadow(); recs = []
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
        ht = np.array([HT[b] for b in bk[hh]], float); x = flop[hh].astype(float) / ht; F = flop[hh].astype(float); tot = F.sum()
        adm = lambda fx: F[x <= fx / 100].sum() / tot
        recs.append(dict(mat=m, r=SH[m]['r'], t=SH[m]['t_off'], a131=adm(131), a400=adm(400), a500=adm(500),
                         medx=float(np.median(x)), nrows=int(hh.sum())))
    print(f'有影子比且有 HH 行的阵:{len(recs)};含空带 (1.31,10] 行的阵:{sum(1 for r in recs if r["a500"] > r["a131"])}')
    cand = sorted([r for r in recs if r['a500'] - r['a131'] >= 0.20], key=lambda r: r['r'])
    print(f'FX=500 新放进 ≥20% 乘积的阵:{len(cand)}(r<0.97 赢 {sum(r["r"] < 0.97 for r in cand)} / 平 {sum(0.97 <= r["r"] <= 1.05 for r in cand)} / 输 {sum(r["r"] > 1.05 for r in cand)})')
    print(f"{'mat':<22}{'r_obs':>7}{'已放131':>8}{'新放400':>8}{'新放500':>8}{'中位flop/HT':>11}{'t_off':>8}")
    for r in cand[:12] + cand[-6:]:
        print(f"{r['mat'][:21]:<22}{r['r']:>7.3f}{r['a131']*100:>7.0f}%{(r['a400']-r['a131'])*100:>7.0f}%{(r['a500']-r['a131'])*100:>7.0f}%{r['medx']:>11.2f}{r['t']:>8.2f}")
    for fx, k in ((400, 'a400'), (500, 'a500')):
        new = np.array([r[k] - r['a131'] for r in recs]); r = np.array([x['r'] for x in recs])
        R = np.clip(1 - (1 - r) * new, 0.05, None)
        aff = new >= 0.05
        print(f'\nFX={fx}: 预测 GM 乘子(全 {len(R)} 阵)= {np.exp(np.mean(np.log(R))):.4f};受影响(新放≥5%){aff.sum()} 阵,其中赢 {((r < 0.97) & aff).sum()} 输 {((r > 1.05) & aff).sum()};'
              f'输的:{[(x["mat"], round(x["r"], 3), f"{(x[k]-x["a131"])*100:.0f}%") for x in recs if x[k] - x["a131"] >= 0.05 and x["r"] > 1.05]}')


if __name__ == '__main__':
    main()
