#!/usr/bin/env python3
"""r0b_exact_check.py —— (二) 的 r0b 数在"float64 读入"与"整数精确读入"两种读法下各是多少。只读 reference/r0b/*.rt。"""
import os, sys, math, io
import numpy as np
root = sys.argv[1]; d = root + '/reference/r0b'
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}; BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}; FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
def load(p, flt):
    if flt:
        a = np.loadtxt(p, dtype=np.float64, ndmin=2); r = a[:, 6].copy(); mk = r > 2**62; a[:, 6] = np.where(mk, r - 2**63, r); return a, mk
    u = np.loadtxt(p, dtype=np.uint64, ndmin=2); mk = (u[:, 6] >> np.uint64(63)) > 0; u[:, 6] &= np.uint64((1 << 63) - 1); return u.astype(np.float64), mk
mats = [m for m in (l.strip() for l in open(f'{d}/mats.txt')) if m and all(os.path.exists(f'{d}/{m}.{a}.{r}.rt') and os.path.getsize(f'{d}/{m}.{a}.{r}.rt') > 0 for a in ('off', 'm2') for r in (1, 2))]; print(len(mats), '阵')
for flt in (True, False):
    G, Gc, tot = [], [], dict(const=[0, 0], gate=[0, 0], row=[0, 0], hash=[0, 0]); n_c = 0
    for m in mats:
        (o1, _), (o2, _), (m1, k1), (m2, k2) = [load(f'{d}/{m}.{a}.{r}.rt', flt) for a in ('off', 'm2') for r in (1, 2)]
        bk = o1[:, 8].astype(int); fl = o1[:, 2]; sp = o1[:, 4]; hh = np.isin(bk, list(HT)); cw = (sp.astype(np.int64) + 31) // 32
        leg = set()
        for b in HT:
            mb = bk == b
            if mb.any():
                g = fl[mb & (sp > BMW[b] * 32)].sum(); t = fl[mb].sum()
                if g > (64 << 20) or g * 100 > 5 * t: leg.add(b)
        fits = np.zeros(len(o1), bool); fx = np.zeros(len(o1), bool)
        for b in HT:
            mb = bk == b; fits |= mb & (cw <= BMW[b]) & (sp > 0) & (b not in leg); fx |= mb & (fl * 100 <= FX[b] * HT[b])
        take = fits & fx & hh; ch1, ch2, cm1, cm2 = o1[:, 6], o2[:, 6], m1[:, 6], m2[:, 6]
        G.append(np.where(take, cm1, ch1)[hh].sum() / np.minimum(ch1, cm1)[hh].sum()); Gc.append(cm1[hh].sum() / np.minimum(ch1, cm1)[hh].sum())
        c = k1 & k2 & hh; n_c += int(c.sum())
        for i, (sh, sm, th, tm) in enumerate(((ch1, cm1, ch2, cm2), (ch2, cm2, ch1, cm1))):
            tot['const'][i] += tm[c].sum(); tot['gate'][i] += np.where(fx, tm, th)[c].sum(); tot['row'][i] += np.where(sm < sh, tm, th)[c].sum(); tot['hash'][i] += th[c].sum()
    r = {k: sum(v[i] / tot['const'][i] for i in (0, 1)) / 2 for k, v in tot.items()}
    print(f"{'float64 读入' if flt else '整数精确  '}: GM G(现役) {gm(G):.4f}  G(常数) {gm(Gc):.4f} | contested {n_c} 行,去偏 ÷ 常数:现役门 {r['gate']:.4f}  逐行 argmin {r['row']:.4f}  全哈希 {r['hash']:.4f}")
