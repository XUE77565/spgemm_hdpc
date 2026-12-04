#!/usr/bin/env python3
"""r0f_gated.py —— R0-f 重出(答三 N0 补):两侧套矩阵级 dense 门,行数与 flop 口径并排。
dense 门 = 源码式(K:6396):A_cols ≤ 14966 ∧ Σest/(rows·cols) ≥ 0.15(校准:dense13 13/13 抓回)。
用法:python3 -I tools/costmodel/r0f_gated.py <dump_dir> <out_csv>
"""
import os, struct, sys, collections
import numpy as np

HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
DENSE_MAX_N = (int)(190 * 1024 / 13)
DENSE_MIN_FRAC = 0.15

def legacy(bk, fl, sp):
    leg = set()
    for b in HT:
        m = bk == b
        if not m.any(): continue
        g = fl[m & (sp > BMW[b] * 32)].sum(); t = fl[m].sum()
        if g > 64 * 2**20 or g * 100 > 5 * t: leg.add(b)
    return leg

def main():
    D, out = sys.argv[1], sys.argv[2]
    rows = []
    agg = collections.Counter()
    for fn in sorted(os.listdir(D)):
        if not fn.endswith('.bin'): continue
        with open(f'{D}/{fn}', 'rb') as f:
            n, _ = struct.unpack('<ii', f.read(8))
            est, span, flop, bk, al = [np.frombuffer(f.read(4 * n), dtype='<i4').copy() for _ in range(5)]
        # 答四补全:dense_win_mode(n≤200000 同 15%)+ bin9 压制(H69 路由开且有 bin9 行则不进 dense;
        # dump 侧近似:h_cnt[bk==9]>0 即视为 bin9 行存在——H69 默认开,故有 bin9 行的阵一律非 dense)
        est_den = est.astype(np.int64).sum() / (np.int64(n) * n)
        has_b9 = bool((bk == 9).any())
        dense = (not has_b9) and (
            (n <= DENSE_MAX_N or n <= 200000) and est_den >= DENSE_MIN_FRAC)
        hh = np.isin(bk, list(HT))
        leg = legacy(bk, flop.astype(np.int64), span.astype(np.int64))
        cw = (span.astype(np.int64) + 31) // 32
        fits = np.zeros(len(bk), bool)
        for b in HT: fits |= (bk == b) & (cw <= BMW[b]) & (span > 0)
        con = hh & fits & ~np.isin(bk, list(leg))
        F = flop.astype(np.int64)
        rows.append((fn[:-4], dense, n, int(hh.sum()), int(con.sum()) if not dense else 0,
                     int(F[hh].sum()), int(F[con].sum())))
        if not dense:
            agg['kept'] += 1; agg['hh_r'] += int(hh.sum()); agg['con_r'] += int(con.sum())
            agg['hh_f'] += int(F[hh].sum()); agg['con_f'] += int(F[con].sum())
        else: agg['dense'] += 1
    with open(out, 'w') as f:
        f.write('mat,dense,n,hh_rows,con_rows,hh_flop,con_flop\n')
        for r in rows: f.write(','.join(map(str, r)) + '\n')
    print(f'{D}: dense 阵 {agg["dense"]};套门后 {agg["kept"]} 阵')
    print(f'  行数口径: 可竞争 {agg["con_r"]} / HH {agg["hh_r"]} = {agg["con_r"]/max(agg["hh_r"],1)*100:.1f}%')
    print(f'  flop 口径: 可竞争 {agg["con_f"]} / HH {agg["hh_f"]} = {agg["con_f"]/max(agg["hh_f"],1)*100:.1f}%')

if __name__ == '__main__':
    main()
