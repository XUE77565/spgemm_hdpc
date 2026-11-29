#!/usr/bin/env python3
"""s 轴验证:真实 428 的 span/est 分布 × 影子赢家重切(study/71 v2 第一项)。

输入:DUMP_ROUTING 落盘的二进制(/tmp/sigdump/<mat>.bin:头 2×int32[A_rows,BIN_DITER]
+ 5×A_rows int32 [est, span_len, flop, bkid, a_len])+ 影子 cm2/off 逐阵比(prof_p1)。
用法:python3 -I tools/costmodel/saxis_verify.py
"""
import csv, math, os, struct, collections

DUMP = '/tmp/sigdump'
SHADOW = '/home/xueyizhou/exp-runs/prof_p1/p1/shadow.csv'

def load_bin(p):
    with open(p, 'rb') as f:
        hdr = f.read(8)
        rows, nbin = struct.unpack('<ii', hdr)
        arrs = []
        for _ in range(5):
            b = f.read(rows * 4)
            if len(b) < rows * 4:
                return None
            arrs.append(struct.unpack(f'<{rows}i', b))
    return rows, dict(est=arrs[0], span=arrs[1], flop=arrs[2], bkid=arrs[3], a_len=arrs[4])

def shadow_ratios():
    import statistics
    d = collections.defaultdict(list)
    for r in csv.DictReader(open(SHADOW)):
        try:
            d[(r['mat'], r['arm'])].append(float(r['co']))
        except ValueError:
            pass
    out = {}
    for m in set(x for x, a in d):
        o = d.get((m, 'off'), [])
        c = d.get((m, 'cm2'), [])
        if o and c:
            out[m] = statistics.median(c) / statistics.median(o)
    return out

if __name__ == '__main__':
    shadow = shadow_ratios()
    rows = []
    for fn in sorted(os.listdir(DUMP)):
        if not fn.endswith('.bin'):
            continue
        m = fn[:-4]
        got = load_bin(f'{DUMP}/{fn}')
        if not got or m not in shadow:
            continue
        n, a = got
        # HH 行(hash_heavy bin 人口的行)的 span/est;a_len 也是 s 轴相关(行长)
        hh = [i for i in range(n) if 0 <= a["bkid"][i] <= 9]   # bkid 0-9 = hash 梯;>=10 = dense/merge3 等非 HH 路由(11-30 修:原 >=0 过宽)
        if not hh:
            continue
        spreads = [a['span'][i] / max(a['est'][i], 1) for i in hh]
        spreads.sort()
        k = len(spreads)
        rows.append(dict(mat=m, n=n, hh=len(hh), ratio=shadow[m],
                         med_spread=spreads[k // 2],
                         p90_spread=spreads[int(k * 0.9)],
                         frac_hi=sum(1 for s in spreads if s >= 8) / k))
    print(f'有签名×有影子比的阵: {len(rows)}')
    # 按 cm2 比值分三组,看摊开度分布
    for tag, lo, hi in (('输家(r>1.05)', 1.05, 99), ('中性', 0.97, 1.05), ('赢家(r<0.97)', 0, 0.97)):
        grp = [r for r in rows if lo <= r['ratio'] < hi]
        if not grp:
            continue
        med = sorted(r['med_spread'] for r in grp)[len(grp) // 2]
        p90 = sorted(r['p90_spread'] for r in grp)[len(grp) // 2]
        hi_pop = sum(r['frac_hi'] for r in grp) / len(grp)
        print(f'{tag:<14} n={len(grp):3d}  中位阵med_spread={med:6.1f}  p90={p90:7.1f}  HH行span/est≥8占比={hi_pop*100:5.1f}%')
    # 未收割候选:高摊开 + 现在 cm2 仍输/平
    cand = sorted([r for r in rows if r['p90_spread'] >= 8 and r['ratio'] >= 1.0],
                  key=lambda r: -r['p90_spread'])
    print('\n高摊开(p90≥8)但 cm2 未赢(r≥1.0)的阵 top12:')
    for r in cand[:12]:
        print(f"  {r['mat']:<22} ratio={r['ratio']:.3f}  p90_spread={r['p90_spread']:.0f}  hh={r['hh']}")
    # 已赢阵的摊开画像(对照)
    won = sorted([r for r in rows if r['ratio'] < 0.9], key=lambda r: r['ratio'])
    print('\ncm2 大赢(r<0.9)阵 top8 的摊开画像:')
    for r in won[:8]:
        print(f"  {r['mat']:<22} ratio={r['ratio']:.3f}  med={r['med_spread']:.1f}  p90={r['p90_spread']:.0f}")
