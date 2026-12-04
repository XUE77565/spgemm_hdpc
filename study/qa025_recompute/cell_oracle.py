#!/usr/bin/env python3
"""cell_oracle.py —— contested 行上,"按特征格选核"的上限有多少(行周期口径,去偏)。只读 reference/r0b/*.rt。
格 = (bin, flop/HT 半倍频程, cw 倍频程),跨阵合并。用第 1 次重复的格内周期和选核,用第 2 次重复计分(再反过来,取平均)。
对照:常数(全走两遍式)、现役门(FX 帽)、逐行 argmin(同样一次选一次计分)。同时核对 fid(离线 fits∧¬legacy 对 m2 臂 bit63)。
用法:python3 -I cell_oracle.py [repo_root](默认 ../..)
"""
import os, sys, math
import numpy as np
root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
d = os.path.join(root, 'reference/r0b')
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
def load(p):
    a = np.loadtxt(p, dtype=np.float64, ndmin=2)
    r = a[:, 6].copy(); mk = r > 2**62
    a[:, 6] = np.where(mk, r - 2**63, r)
    return a, mk
mats = [l.strip() for l in open(f'{d}/mats.txt') if l.strip()]
R = []; fid_tot = 0
for m in mats:
    ps = [f'{d}/{m}.{a}.{r}.rt' for a in ('off', 'm2') for r in (1, 2)]
    if not all(os.path.exists(p) and os.path.getsize(p) > 0 for p in ps): continue
    (o1, _), (o2, _), (m1, k1), (m2, k2) = [load(p) for p in ps]
    bk = o1[:, 8].astype(int); fl = o1[:, 2]; sp = o1[:, 4]; hh = np.isin(bk, list(HT))
    cw = (sp.astype(np.int64) + 31) // 32
    leg = set()
    for b in HT:
        mb = bk == b
        if mb.any():
            g = fl[mb & (sp > BMW[b] * 32)].sum(); t = fl[mb].sum()
            if g > (64 << 20) or g * 100 > 5 * t: leg.add(b)
    fits = np.zeros(len(o1), bool); fx_ok = np.zeros(len(o1), bool); ht = np.ones(len(o1))
    for b in HT:
        mb = bk == b
        fits |= mb & (cw <= BMW[b]) & (sp > 0) & (b not in leg)
        fx_ok |= mb & (fl * 100 <= FX[b] * HT[b]); ht[mb] = HT[b]
    fid1, fid2 = int(((fits & hh) ^ (k1 & hh)).sum()), int(((fits & hh) ^ (k2 & hh)).sum())
    fid_tot += fid1 + fid2
    c = k1 & k2 & hh
    print(f'{m:<12} contested={int(c.sum()):>6}  fid(rep1,rep2)=({fid1},{fid2})  moved(FX 帽挡下)={int((c & ~fx_ok).sum())}')
    cell = np.stack([bk[c], np.floor(2 * np.log2(fl[c] / ht[c])), np.floor(np.log2(np.maximum(cw[c], 1)))], axis=1).astype(int)
    R.append(dict(mat=m, cell=cell, h1=o1[c, 6], h2=o2[c, 6], m1=m1[c, 6], m2=m2[c, 6], take=fx_ok[c]))
print(f'fid 合计 = {fid_tot}')
cells = np.vstack([r['cell'] for r in R]); cat = lambda k: np.concatenate([r[k] for r in R])
h1, h2, a1, a2, take = cat('h1'), cat('h2'), cat('m1'), cat('m2'), cat('take')
keys, inv = np.unique(cells, axis=0, return_inverse=True); inv = inv.ravel()
def score(sel_h, sel_m, sc_h, sc_m):
    ch = np.bincount(inv, sel_h, len(keys)); cm = np.bincount(inv, sel_m, len(keys))
    pick_cell = (cm < ch)[inv]                       # 格选两遍式?
    pick_row = sel_m < sel_h
    tot = lambda pick: float(np.where(pick, sc_m, sc_h).sum())
    return dict(const=tot(np.ones(len(inv), bool)), gate=tot(take), cell=tot(pick_cell), row=tot(pick_row), hash=tot(np.zeros(len(inv), bool)),
                ncell_h=int((cm >= ch).sum()), rows_h=int((~pick_cell).sum()))
A, B = score(h1, a1, h2, a2), score(h2, a2, h1, a1)
print(f'\ncontested 行 {len(inv)},格 {len(keys)} 个;格 oracle 判哈希的格:{A["ncell_h"]} / {B["ncell_h"]},含行 {A["rows_h"]} / {B["rows_h"]}')
for k, lab in (('gate', '现役门(FX 帽)'), ('cell', '格 oracle'), ('row', '逐行 argmin'), ('hash', '全走哈希')):
    r = [x[k] / x['const'] for x in (A, B)]
    print(f'  Σ周期 {lab:<14} ÷ 常数(全两遍式) = {r[0]:.4f} / {r[1]:.4f}(两个方向),平均 {sum(r)/2:.4f}')
