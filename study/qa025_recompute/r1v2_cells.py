#!/usr/bin/env python3
"""r1v2_cells.py —— 从 reference/r1v2/*.rt.gz 逐格复算合成 v2/v2.1 的行周期读数(只读,不跑项目程序)。
每个 (阵, bin) 一行:contested 行数、特征中位、R = Σc_两遍式 ÷ Σc_哈希(原始周期;归一 = × 哈希块数÷两遍式块数)、
现役门(FX 3.71 / FX2 1.31)在这一格取哪边、G_const / G(现役门) / G(全哈希)(r2_fit 口径:两次重复取平均后逐行取小作分母)、
以及去偏版(第 1 次重复按格选核、第 2 次计分,反过来再做,取平均)。
fits 两种:router_eval 的近似(cw ≤ BMW)和源码式(hh_bm2.cuh:32,模式 2:sv_off(cw) ≤ hh_smem_words(HT,BMW,0,0))。
用法:python3 -I r1v2_cells.py <repo_root> [out.csv]
"""
import os, sys, math, gzip, io, re, hashlib, statistics
import numpy as np
FLOAT = '--float' in sys.argv; sys.argv = [x for x in sys.argv if x != '--float']
def parse(buf):
    if FLOAT:      # router_eval.py / r2_fit.py 的读法:float64 读入,带 bit63 的周期被舍入到 2048 的倍数
        a = np.loadtxt(io.BytesIO(buf), dtype=np.float64, ndmin=2)
        r = a[:, 6].copy(); mk = r > 2**62; a[:, 6] = np.where(mk, r - 2**63, r); return a, mk
    u = np.loadtxt(io.BytesIO(buf), dtype=np.uint64, ndmin=2)      # 精确:整数读入,再掩 bit63
    mk = (u[:, 6] >> np.uint64(63)) > 0; u[:, 6] &= np.uint64((1 << 63) - 1)
    return u.astype(np.float64), mk
root = sys.argv[1]; outcsv = sys.argv[2] if len(sys.argv) > 2 else None
d = os.path.join(root, 'reference/r1v2')
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
NORM = {4: 14 / 16, 5: 6 / 8, 7: 3 / 4, 8: 2 / 2, 9: 1 / 2}
BUD = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}          # hh_smem_words(P,BM,0,0)
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
man = {}
for l in open(f'{d}/MANIFEST.raw', encoding='utf-8'):
    p = l.split()
    if len(p) >= 3: man[p[1]] = (p[0], int(re.sub(r'\D', '', p[2])))
bad = [0, 0, 0]; trunc = []
def load(m, arm, rep):
    p = f'{d}/{m}.{arm}.{rep}.rt.gz'
    if not os.path.exists(p): return None
    raw = gzip.open(p, 'rb').read(); bad[2] += 1
    if not raw.strip(): return None
    lines = raw.split(b'\n')
    good = [l for l in lines if len(l.split()) == 9]
    nbad = sum(1 for l in lines if l.strip() and len(l.split()) != 9)
    if nbad: trunc.append((f'{m}.{arm}.{rep}', nbad, len(good)))
    key = f'{m}.{arm}.{rep}.rt'
    if key in man:
        bad[0] += hashlib.sha256(raw).hexdigest()[:16] != man[key][0]; bad[1] += (len(good) + nbad) != man[key][1]
    return parse(b'\n'.join(good))
pooled = set(l.strip() for l in open(f'{d}/r1v2_mats.txt') if l.strip())
mats = sorted(set(f.split('.')[0] for f in os.listdir(d) if f.endswith('.rt.gz')))
rows = []; notes = []
for m in mats:
    L = [load(m, a, r) for a in ('off', 'm2') for r in (1, 2)]
    if any(x is None for x in L): notes.append(f'{m}: 缺件或空文件'); continue
    (o1, _), (o2, _), (m1, k1), (m2, k2) = L
    if not (len(o1) == len(o2) == len(m1) == len(m2)): notes.append(f'{m}: 行数不齐'); continue
    bk = o1[:, 8].astype(int); fl = o1[:, 2]; sp = o1[:, 4]; est = o1[:, 3]; al = o1[:, 1]
    cw = (sp.astype(np.int64) + 31) // 32
    hh = np.isin(bk, list(HT))
    binsall = {int(b): int((bk == b).sum()) for b in np.unique(bk) if (o1[bk == b, 2] > 0).any()}
    if hh.any() and o1[hh, 6].max() <= 0: notes.append(f'{m}: off 臂 HH 周期全零(dense 路径)'); continue
    leg = set()
    for b in HT:
        mb = bk == b
        if mb.any():
            g = fl[mb & (sp > BMW[b] * 32)].sum(); t = fl[mb].sum()
            if g > (64 << 20) or g * 100 > 5 * t: leg.add(b)
    ch1, ch2, cm1, cm2 = o1[:, 6], o2[:, 6], m1[:, 6], m2[:, 6]
    for b in HT:
        mb = bk == b
        if not mb.any(): continue
        fit_a = mb & (cw <= BMW[b]) & (sp > 0) & (b not in leg)
        svoff = (2 * cw + ((cw + 31) >> 5) + 2) & ~1
        fit_s = mb & (sp > 0) & (cw > 0) & (svoff <= BUD[b]) & (b not in leg)
        fid_a = int((fit_a ^ (k1 & mb)).sum()); fid_s = int((fit_s ^ (k1 & mb)).sum())
        c = mb & k1 & k2
        n = int(c.sum())
        rec = dict(mat=m, pooled=m in pooled, bin=b, rows=int(mb.sum()), n=n, leg=b in leg, fid_a=fid_a, fid_s=fid_s, binsall=binsall)
        if n >= 30:
            h1, h2, a1, a2 = ch1[c], ch2[c], cm1[c], cm2[c]
            h, a = (h1 + h2) / 2, (a1 + a2) / 2
            fxok = (fl[c] * 100 <= FX[b] * HT[b])
            best = np.minimum(h, a).sum()
            R = a.sum() / h.sum()
            # 去偏:按格选核(一次选、另一次计分)
            pick1 = a1.sum() < h1.sum(); pick2 = a2.sum() < h2.sum()
            cell_db = ((a2.sum() if pick1 else h2.sum()) / a2.sum() + (a1.sum() if pick2 else h1.sum()) / a1.sum()) / 2   # 格 oracle ÷ 常数
            gate_db = (np.where(fxok, a2, h2).sum() / a2.sum() + np.where(fxok, a1, h1).sum() / a1.sum()) / 2            # 现役门 ÷ 常数
            # 逐行取小在两个相同臂之间白拿多少
            null_h = h1.sum() / np.minimum(h1, h2).sum(); null_m = a1.sum() / np.minimum(a1, a2).sum()
            rowwin = float((a < h).mean())
            rec.update(R=R, Rn=R * NORM[b], R1=a1.sum() / h1.sum(), R2=a2.sum() / h2.sum(),
                       Gc=a.sum() / best, Gh=h.sum() / best, Gg=np.where(fxok, a, h).sum() / best,
                       cellmin=min(a.sum(), h.sum()) / best,
                       take=float(fxok.mean()), cell_db=cell_db, gate_db=gate_db, null_h=null_h, null_m=null_m, rowwin=rowwin,
                       flop=float(np.median(fl[c])), est=float(np.median(est[c])), cw=float(np.median(cw[c])), alen=float(np.median(al[c])),
                       fht=float(np.median(fl[c])) / HT[b], cvh=float(h.std() / h.mean()), cva=float(a.std() / a.mean()),
                       sh=float(h.sum()), sa=float(a.sum()), hmax=float(h.max()), amax=float(a.max()))
        rows.append(rec)
print(f'[trunc] 末行列数不是 9 的文件(文件, 坏行数, 好行数):{trunc}')
print(f'[manifest] .rt.gz 读到 {bad[2]} 个(MANIFEST {len(man)} 行);sha 不符 {bad[0]},行数不符 {bad[1]};阵 {len(mats)} 个;注:{notes}')
ok = [r for r in rows if r['n'] >= 30]
print(f"\n[cells] (阵, bin) 有 contested ≥30 行的 {len(ok)} 格;* = v2.1 池化 21 格名单内")
print(f"  {'mat':<13}{'bin':>3}{'rows':>6}{'n':>6}{'a_len':>6}{'flop':>9}{'est':>7}{'cw':>6}{'f/HT':>7}{'R':>7}{'R#1':>7}{'R#2':>7}{'R归一':>7}{'take':>5}"
      f"{'G_c':>7}{'G_门':>7}{'G_哈':>7}{'格min':>7}{'行赢%':>6}{'null_h':>7}{'null_m':>7}{'cv_h':>6}{'cv_m':>6}{'fid近':>6}{'fid源':>6}")
for r in ok:
    print(f"  {r['mat'][6:] + ('*' if r['pooled'] else ''):<13}{r['bin']:>3}{r['rows']:>6}{r['n']:>6}{r['alen']:>6.0f}{r['flop']:>9.0f}{r['est']:>7.0f}{r['cw']:>6.0f}{r['fht']:>7.2f}"
          f"{r['R']:>7.3f}{r['R1']:>7.3f}{r['R2']:>7.3f}{r['Rn']:>7.3f}{r['take']:>5.2f}{r['Gc']:>7.3f}{r['Gg']:>7.3f}{r['Gh']:>7.3f}{r['cellmin']:>7.3f}{r['rowwin']*100:>6.1f}"
          f"{r['null_h']:>7.3f}{r['null_m']:>7.3f}{r['cvh']:>6.2f}{r['cva']:>6.2f}{r['fid_a']:>6}{r['fid_s']:>6}")
print('\n[no-contested] HH bin 有行但 contested <30 的 (阵, bin):')
for r in rows:
    if r['n'] < 30 and r['rows'] >= 30:
        print(f"  {r['mat'][6:]:<10} bin{r['bin']} rows={r['rows']} contested={r['n']} legacy={r['leg']} fid近={r['fid_a']} fid源={r['fid_s']}")
print('\n[bins] 每阵各 bin 行数(flop>0 的行;13 = 不进 HH 的重桶):')
seen = set()
for r in rows:
    if r['mat'] in seen: continue
    seen.add(r['mat']); print(f"  {r['mat'][6:]:<10} {r['binsall']}")

def summ(tag, sel):
    if not sel: print(f'  {tag}: 无'); return
    print(f"  {tag}: {len(sel)} 格;G_const GM {gm([r['Gc'] for r in sel]):.4f}(范围 {min(r['Gc'] for r in sel):.2f}–{max(r['Gc'] for r in sel):.2f});"
          f"G(现役门) GM {gm([r['Gg'] for r in sel]):.4f}(最大 {max(r['Gg'] for r in sel):.3f});G(全哈希) GM {gm([r['Gh'] for r in sel]):.4f};"
          f"每格取较小的整格核 GM {gm([r['cellmin'] for r in sel]):.4f};两遍式输(R>1)的格 {sum(r['R'] > 1 for r in sel)},归一口径下输的格 {sum(r['Rn'] > 1 for r in sel)};"
          f"现役门与格 oracle 选边相同的格 {sum((r['take'] > 0.5) == (r['R'] < 1) for r in sel)}/{len(sel)}(归一口径 {sum((r['take'] > 0.5) == (r['Rn'] < 1) for r in sel)}/{len(sel)})")
print('\n[summary] r2_fit 口径(两次重复平均,逐行取小作分母)')
summ('全部 contested 格', ok)
summ('池化 21 格名单内', [r for r in ok if r['pooled']])
summ('池化名单内且 bin7–9', [r for r in ok if r['pooled'] and r['bin'] >= 7])
summ('池化名单内且 bin7–9 且 n≥4096', [r for r in ok if r['pooled'] and r['bin'] >= 7 and r['n'] >= 4096])
summ('全部 bin7–9', [r for r in ok if r['bin'] >= 7])
summ('全部 bin4–5', [r for r in ok if r['bin'] < 7])
print(f"  fid 合计:近似式 {sum(r['fid_a'] for r in rows)},源码式 {sum(r['fid_s'] for r in rows)};近似式非零的格 {[(r['mat'][6:], r['bin'], r['fid_a'], r['fid_s']) for r in rows if r['fid_a'] or r['fid_s']]}")
if outcsv:
    keys = ['mat', 'pooled', 'bin', 'rows', 'n', 'alen', 'flop', 'est', 'cw', 'fht', 'R', 'R1', 'R2', 'Rn', 'take', 'Gc', 'Gg', 'Gh', 'cellmin', 'rowwin', 'cell_db', 'gate_db', 'null_h', 'null_m', 'cvh', 'cva', 'sh', 'sa', 'hmax', 'amax', 'fid_a', 'fid_s']
    with open(outcsv, 'w') as f:
        f.write(','.join(keys) + '\n')
        for r in ok: f.write(','.join(str(r[k]) if not isinstance(r[k], float) else f'{r[k]:.6g}' for k in keys) + '\n')
