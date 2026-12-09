#!/usr/bin/env python3
"""sig_spread.py —— 论文 §2.3 数据槽:357 阵行级异质性(阵内 vs 阵间,三轴)。
主张:阵内行特征跨度与阵间跨度同量级 → 矩阵级路由天花板低。
输出:compare/batch437/sig_spread.csv(逐阵 P50/P99/跨度)+ 打印论文用汇总数。
"""
import glob, os, struct
import numpy as np

def load_bin(p):
    with open(p, 'rb') as f:
        rows, nbin = struct.unpack('<ii', f.read(8))
        arrs = []
        for _ in range(5):
            b = f.read(rows * 4)
            if len(b) < rows * 4:
                return None
            arrs.append(np.frombuffer(b, dtype=np.int32))
    return dict(est=arrs[0], span=arrs[1], flop=arrs[2], bkid=arrs[3], a_len=arrs[4])

rows = []
for p in sorted(glob.glob('/tmp/sigdump/*.bin')):
    d = load_bin(p)
    if d is None:
        continue
    m = os.path.basename(p)[:-4]
    fl = d['flop'].astype(np.int64); es = d['est'].astype(np.int64); sp = d['span'].astype(np.int64)
    fl = fl[fl > 0]; es = es[es > 0]; sp = sp[sp > 0]     # 空行剔除(不参与选核)
    if len(fl) < 100:
        continue
    def spread(a):
        p50 = np.percentile(a, 50); p99 = np.percentile(a, 99); p10 = np.percentile(a, 10)
        return p50, p99, (p99 + 1) / (max(p10, 1) + 1)   # +1 防零
    f50, f99, fr = spread(fl); e50, e99, er = spread(es); s50, s99, sr = spread(sp)
    # 混合人口:同阵内 flop 跨重/轻行分界(取 1e3 与 1e5)
    mixed = (fl.min() < 1e3) and (np.percentile(fl, 99) > 1e5)
    rows.append(dict(mat=m, n=len(fl),
                     f50=f50, f99=f99, f_spread=fr, e50=e50, e99=e99, e_spread=er,
                     s50=s50, s99=s99, s_spread=sr, mixed=int(mixed)))

import csv
with open('compare/batch437/sig_spread.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

fs = np.array([r['f_spread'] for r in rows]); es_ = np.array([r['e_spread'] for r in rows])
ss = np.array([r['s_spread'] for r in rows]); mx = sum(r['mixed'] for r in rows)
fmed = np.array([r['f50'] for r in rows])
print(f'{len(rows)} 阵(签名库,非空行 ≥100)')
print(f'阵内跨度 P99/P10:flop 中位 {np.median(fs):.0f}× / est 中位 {np.median(es_):.0f}× / span 中位 {np.median(ss):.0f}×')
print(f'阵内跨度 ≥10× 的阵占比:flop {np.mean(fs>=10):.0%} / est {np.mean(es_>=10):.0%} / span {np.mean(ss>=10):.0%}')
print(f'阵内跨度 ≥100×:flop {np.mean(fs>=100):.0%} / est {np.mean(es_>=100):.0%} / span {np.mean(ss>=100):.0%}')
print(f'混合人口(同阵内 flop 跨 1e3-1e5 分界):{mx}/{len(rows)} = {mx/len(rows):.0%}')
print(f'阵间对照:各阵 P50(flop) 的 P99/P10 = {(np.percentile(fmed,99)+1)/(np.percentile(fmed,10)+1):.0f}×')
