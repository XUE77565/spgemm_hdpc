#!/usr/bin/env python3
"""samefeat_rows.py —— 特征相同的行在两个阵里的周期:synv2_W13 与 synv2_W12p 的 bin8,a_len≈26 的那批行。只读 reference/r1v2。
整数精确读入。用法:python3 -I samefeat_rows.py <repo_root>"""
import gzip, io, sys
import numpy as np
root = sys.argv[1]; d = root + '/reference/r1v2'
def load(m, arm, rep):
    raw = gzip.open(f'{d}/{m}.{arm}.{rep}.rt.gz', 'rb').read()
    good = [l for l in raw.split(b'\n') if len(l.split()) == 9]
    u = np.loadtxt(io.BytesIO(b'\n'.join(good)), dtype=np.uint64, ndmin=2)
    mk = (u[:, 6] >> np.uint64(63)) > 0; u[:, 6] &= np.uint64((1 << 63) - 1)
    return u.astype(np.float64), mk
for m in ('synv2_W13', 'synv2_W12p'):
    (o1, _), (o2, _), (m1, k1), (m2, k2) = [load(m, a, r) for a in ('off', 'm2') for r in (1, 2)]
    b8 = o1[:, 8] == 8; c = b8 & k1 & k2; f = o1[:, 2] / 8192
    print(f'{m}: bin8 行 {int(b8.sum())},contested {int(c.sum())};bin8 里 flop 中位 {np.median(o1[b8, 2]):.0f},最大 {o1[b8, 2].max():.0f}')
    for lo, hi in ((0, 1.31), (1.31, 2), (2, 3), (5, 8)):
        s = c & (f > lo) & (f <= hi)
        if s.sum() < 20: continue
        fl = o1[s, 2].sum()
        print(f'   f/HT ({lo},{hi}]: 行 {int(s.sum()):>5} | a_len {np.median(o1[s, 1]):.0f} flop {np.median(o1[s, 2]):.0f} est {np.median(o1[s, 3]):.0f} span {np.median(o1[s, 4]):.0f} c_nnz {np.median(o1[s, 7]):.0f}'
              f' | R 两次重复 {m1[s, 6].sum() / o1[s, 6].sum():.3f} / {m2[s, 6].sum() / o2[s, 6].sum():.3f}'
              f' | 每乘积周期 哈希 {(o1[s, 6].sum() + o2[s, 6].sum()) / 2 / fl:.1f} 两遍式 {(m1[s, 6].sum() + m2[s, 6].sum()) / 2 / fl:.1f}')
