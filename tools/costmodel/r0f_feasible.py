#!/usr/bin/env python3
"""r0f_feasible.py —— qa-025 R0-f:每行可行核集合分布(零 GPU,读 DUMP_ROUTING 签名)。

问题:行级路由的可选空间有多大?默认配置下 HH 行(bins 4/5/7/8/9)有 {hash_heavy, hash_bm2} 两核可选,
     其余行(bin0-3/6)单核(路由无事可做)。可行 bm2 = fits(cw≤BMW)∧¬legacy(bin 普查未翻)。
     bin6 默认走 hash_spa 且不在 HH_BM2_BINS=0x3b0 → 记为单核(注:两遍式核本身支持 bin6,HT=2719)。
口径:行数占比与 flop 占比分开报(flop 才对分数有感);legacy 判据 = router_eval 同式(保真已 11/11 实证)。
输出:逐阵 csv(rows/hh_flop%/contest_flop%/leg bins)+ stdout 汇总(训练账与 428 各一份)。
用法:python3 -I tools/costmodel/r0f_feasible.py <dump_dir> <out_csv>
"""
import os, struct, sys, collections
import numpy as np

HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}


def load(dump, m):
    with open(f'{dump}/{m}.bin', 'rb') as f:
        n, _ = struct.unpack('<ii', f.read(8))
        est, span, flop, bk, al = [np.frombuffer(f.read(4 * n), dtype='<i4').copy() for _ in range(5)]
    return est, span, flop, bk, al


def legacy_bins(bk, fl, sp):
    leg = set()
    for b in HT:
        m = bk == b
        if not m.any():
            continue
        g = fl[m & (sp > BMW[b] * 32)].sum()
        t = fl[m].sum()
        if g > (64 << 20) or g * 100 > 5 * t:
            leg.add(b)
    return leg


def main():
    dump, out = sys.argv[1], sys.argv[2]
    mats = sorted(f[:-4] for f in os.listdir(dump) if f.endswith('.bin'))
    rows = []
    agg = collections.Counter()
    for m in mats:
        try:
            est, sp, fl, bk, al = load(dump, m)
        except Exception:
            continue
        hh = np.isin(bk, list(HT))
        leg = legacy_bins(bk, fl.astype(np.int64), sp.astype(np.int64))
        cw = (sp.astype(np.int64) + 31) // 32
        fits = np.zeros(len(bk), bool)
        for b in HT:
            fits |= (bk == b) & (cw <= BMW[b]) & (sp > 0)
        contest = hh & fits & ~np.isin(bk, list(leg))
        F = fl.astype(np.int64)
        r = dict(mat=m, n=len(bk), hh_rows=int(hh.sum()),
                 hh_rowpct=round(hh.mean() * 100, 1),
                 hh_flop=int(F[hh].sum()), tot_flop=int(F.sum()),
                 hh_floppct=round(F[hh].sum() / max(F.sum(), 1) * 100, 1),
                 con_rows=int(contest.sum()),
                 con_flop=int(F[contest].sum()),
                 con_floppct_ofhh=round(F[contest].sum() / max(F[hh].sum(), 1) * 100, 1),
                 legbins='+'.join(map(str, sorted(leg))) or '-')
        for b in HT:
            r[f'b{b}_con'] = int((contest & (bk == b)).sum())
        rows.append(r)
        agg['tot'] += int(F.sum()); agg['hh'] += int(F[hh].sum()); agg['con'] += int(F[contest].sum())
        for b in HT:
            agg[f'b{b}'] += int(F[contest & (bk == b)].sum())
    keys = list(rows[0].keys())
    with open(out, 'w') as f:
        f.write(','.join(keys) + '\n')
        for r in rows:
            f.write(','.join(str(r[k]) for k in keys) + '\n')
    n = len(rows)
    hh_r = sum(r['hh_rows'] for r in rows); con_r = sum(r['con_rows'] for r in rows)
    print(f'{dump}: {n} 阵;HH 行 {hh_r},可竞争(两核可行)行 {con_r}({con_r/max(hh_r,1)*100:.1f}% of HH)')
    print(f'flop 口径:HH 占全阵 {agg["hh"]/max(agg["tot"],1)*100:.1f}%;可竞争占 HH {agg["con"]/max(agg["hh"],1)*100:.1f}%;占全阵 {agg["con"]/max(agg["tot"],1)*100:.1f}%')
    print('可竞争 flop 按 bin:' + ' '.join(f'b{b}={agg[f"b{b}"]/max(agg["con"],1)*100:.1f}%' for b in HT))
    mcon = sorted(rows, key=lambda r: -r['con_flop'])[:8]
    print('可竞争 flop top8 阵:' + ', '.join(f"{r['mat']}({r['con_flop']/1e6:.0f}M,{r['con_floppct_ofhh']:.0f}%HH)" for r in mcon))


if __name__ == '__main__':
    main()
