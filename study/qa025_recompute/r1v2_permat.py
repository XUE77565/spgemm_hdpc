#!/usr/bin/env python3
"""r1v2_permat.py —— 池化 21 格名单,逐阵(r2_fit 口径:contested 行、两次重复平均)的 G_const / G(现役门) / G(全哈希) /
G(每 bin 整体取较小者);再照 r2_fit.py 的做法(逐 bin 最小二乘 [1,flop,a_len,cw],留一阵)算 G_model。只读 reference/r1v2。
用法:python3 -I r1v2_permat.py <repo_root>"""
import os, sys, math, gzip, io
import numpy as np
FLOAT = '--float' in sys.argv; sys.argv = [x for x in sys.argv if x != '--float']
def parse(buf):
    if FLOAT:      # router_eval.py / r2_fit.py 的读法:float64 读入,带 bit63 的周期被舍入到 2048 的倍数
        a = np.loadtxt(io.BytesIO(buf), dtype=np.float64, ndmin=2)
        r = a[:, 6].copy(); mk = r > 2**62; a[:, 6] = np.where(mk, r - 2**63, r); return a, mk
    u = np.loadtxt(io.BytesIO(buf), dtype=np.uint64, ndmin=2)      # 精确:整数读入,再掩 bit63
    mk = (u[:, 6] >> np.uint64(63)) > 0; u[:, 6] &= np.uint64((1 << 63) - 1)
    return u.astype(np.float64), mk
root = sys.argv[1]; d = os.path.join(root, 'reference/r1v2')
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}; BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}; NORM = {4: 14 / 16, 5: 6 / 8, 7: 3 / 4, 8: 1.0, 9: 0.5}
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
def load(m, arm, rep):
    raw = gzip.open(f'{d}/{m}.{arm}.{rep}.rt.gz', 'rb').read()
    good = [l for l in raw.split(b'\n') if len(l.split()) == 9]
    if not good: return None
    return parse(b'\n'.join(good))
mats = [l.strip() for l in open(f'{d}/r1v2_mats.txt') if l.strip()]
D = {}
for m in mats:
    L = [load(m, a, r) for a in ('off', 'm2') for r in (1, 2)]
    if any(x is None for x in L) or len({len(x[0]) for x in L}) != 1: print(m, '缺/不齐'); continue
    (o1, _), (o2, _), (m1, k1), (m2, k2) = L
    bk = o1[:, 8].astype(int); hh = np.isin(bk, list(HT)); c = k1 & k2 & hh
    if c.sum() < 30: print(f'{m}: contested {int(c.sum())} <30,不入'); continue
    fl = o1[c, 2]; al = o1[c, 1]; cw = ((o1[c, 4].astype(np.int64) + 31) // 32).astype(float); b = bk[c]
    D[m] = dict(b=b, fl=fl, al=al, cw=cw, h=(o1[c, 6] + o2[c, 6]) / 2, a=(m1[c, 6] + m2[c, 6]) / 2,
                h1=o1[c, 6], h2=o2[c, 6], a1=m1[c, 6], a2=m2[c, 6],
                fxok=np.array([fl[i] * 100 <= FX[b[i]] * HT[b[i]] for i in range(len(b))]),
                nf=np.array([NORM[x] for x in b]))
def X(t, rows, inter): 
    cols = [np.ones(rows.sum()), t['fl'][rows], t['al'][rows], t['cw'][rows]]
    if inter: cols.append(t['fl'][rows] / np.maximum(t['cw'][rows], 1))
    return np.stack(cols, axis=1)
def loo(inter):
    out = {}
    for m in D:
        t = D[m]; pick = np.zeros(len(t['b']), bool); ok = np.zeros(len(t['b']), bool)
        for bb in HT:
            rb = t['b'] == bb
            if not rb.any(): continue
            Xs, yh, ym = [], [], []
            for x in D:
                if x == m: continue
                r2 = D[x]['b'] == bb
                if r2.sum() < 10: continue
                Xs.append(X(D[x], r2, inter)); yh.append(D[x]['h'][r2]); ym.append(D[x]['a'][r2])
            if not Xs: continue
            A = np.vstack(Xs); bh, *_ = np.linalg.lstsq(A, np.concatenate(yh), rcond=None); bm, *_ = np.linalg.lstsq(A, np.concatenate(ym), rcond=None)
            Xm = X(t, rb, inter); pick[rb] = (Xm @ bm) < (Xm @ bh); ok[rb] = True
        if ok.sum() >= 10:
            out[m] = np.where(pick, t['a'], t['h'])[ok].sum() / np.minimum(t['a'], t['h'])[ok].sum()
    return out
L0, L1 = loo(False), loo(True)
print(f"{'mat':<12}{'n':>6} {'bins':<22}{'G_const':>8}{'G_门':>8}{'G_哈希':>8}{'G_bin取小':>10}{'G_门(归一)':>10}{'LOO':>8}{'LOO+交互':>9}")
R = []
for m, t in D.items():
    best = np.minimum(t['a'], t['h']).sum()
    Gc = t['a'].sum() / best; Gg = np.where(t['fxok'], t['a'], t['h']).sum() / best; Gh = t['h'].sum() / best
    Gb = sum(min(t['a'][t['b'] == bb].sum(), t['h'][t['b'] == bb].sum()) for bb in HT) / best
    an = t['a'] * t['nf']; bestn = sum(min(an[t['b'] == bb].sum(), t['h'][t['b'] == bb].sum()) for bb in HT)   # 归一口径:分母用每 bin 整体取小(不逐行)
    Ggn = np.where(t['fxok'], an, t['h']).sum() / bestn; Gcn = an.sum() / bestn
    R.append(dict(m=m, Gc=Gc, Gg=Gg, Gh=Gh, Gb=Gb, Ggn=Ggn, Gcn=Gcn, L0=L0.get(m, float('nan')), L1=L1.get(m, float('nan'))))
    bins = ' '.join(f'{bb}:{int((t["b"] == bb).sum())}' for bb in HT if (t['b'] == bb).any())
    print(f"{m[6:]:<12}{len(t['b']):>6} {bins:<22}{Gc:>8.4f}{Gg:>8.4f}{Gh:>8.4f}{Gb:>10.4f}{Ggn:>10.4f}{R[-1]['L0']:>8.4f}{R[-1]['L1']:>9.4f}")
print(f"\n{len(R)} 阵 GM:G_const {gm([r['Gc'] for r in R]):.4f}(范围 {min(r['Gc'] for r in R):.2f}–{max(r['Gc'] for r in R):.2f});G(现役门) {gm([r['Gg'] for r in R]):.4f}(最大 {max(r['Gg'] for r in R):.4f});"
      f"G(全哈希) {gm([r['Gh'] for r in R]):.4f};G(每 bin 整体取小) {gm([r['Gb'] for r in R]):.4f}")
print(f"照 r2_fit 留一阵:G_model {gm([r['L0'] for r in R if r['L0'] == r['L0']]):.4f}(范围 {min(r['L0'] for r in R if r['L0']==r['L0']):.2f}–{max(r['L0'] for r in R if r['L0']==r['L0']):.2f},{sum(r['L0']==r['L0'] for r in R)} 阵);加 flop/cw 项 {gm([r['L1'] for r in R if r['L1'] == r['L1']]):.4f}")
print(f"模型好过现役门的阵(差 >0.5%):{[r['m'][6:] for r in R if r['L0'] < r['Gg'] - 0.005]};现役门好过模型的阵:{[(r['m'][6:], round(r['L0'], 3), round(r['Gg'], 3)) for r in R if r['L0'] > r['Gg'] + 0.005]}")
print(f"归一口径(两遍式周期 × 哈希块数÷两遍式块数;分母 = 每 bin 整体取小):常数 GM {gm([r['Gcn'] for r in R]):.4f},现役门 GM {gm([r['Ggn'] for r in R]):.4f}(最大 {max(r['Ggn'] for r in R):.3f});现役门 >1.02 的阵 {[(r['m'][6:], round(r['Ggn'], 3)) for r in R if r['Ggn'] > 1.02]}")
