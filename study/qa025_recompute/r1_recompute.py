#!/usr/bin/env python3
"""r1_recompute.py —— 从 reference/r1/*.rt.gz 复算 R1 的 G / G_const / b / fid(只读,不跑项目程序)。
.rt 列:row a_len flop est span ovf 周期 c_nnz bkid;两遍式行的周期带 bit63。
门复刻(HT/BMW/FX/legacy)照抄 tools/costmodel/router_eval.py。逐阵流式读,读完即丢。
输出:
 [manifest] 文件数、缺件、sha256 前 16 位与行数对 MANIFEST.raw
 [dense]    off 臂 HH 行周期全零的阵,对 dense13.txt
 [G]        router_eval 口径的 G(现役)/G(常数)/b/fid;并排 G_null、去偏(一次选一次计分)
 [cell]     contested 行上:现役门 / 格级 oracle / 逐行 argmin / 全哈希 ÷ 常数(去偏,两方向平均)
 [m1]       m1 臂对 m2 臂(两臂都真走两遍式的行)
 [hot]      逐阵 R(全收,模式 2)对 syn_c1 G2(WARMUP_N=1 的热轮;results:syn_c1/out/g2_cal.txt,作参数 2 传入)
用法:python3 -I r1_recompute.py <repo_root> [g2_cal.txt] [--float]
  --float = 照 router_eval.py 用 float64 读入(带 bit63 的两遍式周期被舍入到 2048 的倍数);默认整数精确读入。
"""
import os, sys, math, gzip, hashlib, io, re, statistics
import numpy as np
FLOAT = '--float' in sys.argv
argv = [x for x in sys.argv if x != '--float']
root = argv[1]
g2txt = argv[2] if len(argv) > 2 else None
d = os.path.join(root, 'reference/r1')
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))

man = {}
for l in open(f'{d}/MANIFEST.raw', encoding='utf-8'):
    p = l.split()
    if len(p) >= 3: man[p[1]] = (p[0], int(re.sub(r'\D', '', p[2])))

bad_sha = bad_rows = nfile = 0
def load(m, arm, rep):
    global bad_sha, bad_rows, nfile
    p = f'{d}/{m}.{arm}.{rep}.rt.gz'
    if not os.path.exists(p): return None
    raw = gzip.open(p, 'rb').read(); nfile += 1
    key = f'{m}.{arm}.{rep}.rt'
    if FLOAT:      # router_eval.py 的读法:float64 读入,带 bit63 的周期被舍入到 2048 的倍数
        a = np.loadtxt(io.BytesIO(raw), dtype=np.float64, ndmin=2)
        r = a[:, 6].copy(); mk = r > 2**62
        a[:, 6] = np.where(mk, r - 2**63, r)
    else:          # 精确:整数读入,再掩 bit63
        u = np.loadtxt(io.BytesIO(raw), dtype=np.uint64, ndmin=2)
        mk = (u[:, 6] >> np.uint64(63)) > 0
        u[:, 6] &= np.uint64((1 << 63) - 1)
        a = u.astype(np.float64)
    if key in man:
        if hashlib.sha256(raw).hexdigest()[:16] != man[key][0]: bad_sha += 1
        if len(a) != man[key][1]: bad_rows += 1
    else:
        print(f'  [manifest] {key} 不在 MANIFEST')
    return a, mk

mats = [l.strip() for l in open(f'{d}/r1_mats.txt') if l.strip()]
dense13 = set(l.strip() for l in open(f'{d}/dense13.txt') if l.strip())
rows = []; dense_found = []; small = []; missing = []; cellR = []; m1rows = []; perR = {}
for m in mats:
    L = {(a, r): load(m, a, r) for a in ('off', 'm2', 'm1') for r in (1, 2)}
    miss = [f'{a}.{r}' for (a, r), v in L.items() if v is None]
    if miss: missing.append((m, miss))
    if any(L[(a, r)] is None for a in ('off', 'm2') for r in (1, 2)): continue
    (o1, _), (o2, _), (m1, k1), (m2, k2) = L[('off', 1)], L[('off', 2)], L[('m2', 1)], L[('m2', 2)]
    if not (len(o1) == len(o2) == len(m1) == len(m2)): print(f'{m}: 行数不齐'); continue
    bk = o1[:, 8].astype(int); fl = o1[:, 2]; sp = o1[:, 4]; hh = np.isin(bk, list(HT))
    if hh.sum() < 50: small.append((m, int(hh.sum()))); continue
    if o1[:, 6][hh].max() <= 0: dense_found.append(m); continue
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
    take = fits & fx_ok & hh
    ch1, ch2, cm1, cm2 = o1[:, 6], o2[:, 6], m1[:, 6], m2[:, 6]
    S = lambda x, msk=hh: float(x[msk].sum())
    fid1 = int(((fits & hh) ^ (k1 & hh)).sum()); fid2 = int(((fits & hh) ^ (k2 & hh)).sum())
    cont = k1 & k2 & hh
    G = S(np.where(take, cm1, ch1)) / S(np.minimum(ch1, cm1))
    Gc = S(cm1) / S(np.minimum(ch1, cm1))
    Gnull = S(ch1) / S(np.minimum(ch1, ch2))
    pick1 = cm1 < ch1; pick2 = cm2 < ch2
    Gs = (S(np.where(take, cm2, ch2)) / S(np.where(pick1, cm2, ch2)) + S(np.where(take, cm1, ch1)) / S(np.where(pick2, cm1, ch1))) / 2
    Gcs = (S(cm2) / S(np.where(pick1, cm2, ch2)) + S(cm1) / S(np.where(pick2, cm1, ch1))) / 2
    aa = float(np.median(np.abs(ch2 - ch1) / np.maximum(ch1, 1)))            # router_eval 的 b:全部行
    aa_hh = float(np.median(np.abs(ch2 - ch1)[hh] / np.maximum(ch1[hh], 1)))
    aa_sum_h = abs(math.log(S(ch1) / S(ch2)))
    aa_sum_m = abs(math.log(S(cm1, cont) / S(cm2, cont))) if cont.any() else 0.0
    moved = int((cont & ~fx_ok).sum())
    # R(全收,模式 2):(Σ走两遍式行 tk + Σ其余 HH 行 th) ÷ Σ全部 HH 行 th;两次重复各算
    Rall = [S(np.where(k, cm, ch)) / S(ch) for k, cm, ch in ((k1, cm1, ch1), (k2, cm2, ch2))]
    perR[m] = (Rall, int(hh.sum()), int(cont.sum()))
    rows.append(dict(mat=m, n_hh=int(hh.sum()), n_cont=int(cont.sum()), n_take=int((take & cont).sum()), moved=moved,
                     G=G, Gc=Gc, Gnull=Gnull, Gs=Gs, Gcs=Gcs, aa=aa, aa_hh=aa_hh, aa_sum_h=aa_sum_h, aa_sum_m=aa_sum_m,
                     fid=fid1 + fid2, leg=sorted(leg),
                     bins=' '.join(f'{b}:{int((cont & (bk == b)).sum())}' for b in HT if (cont & (bk == b)).any())))
    c = cont
    if c.any():
        cell = np.stack([bk[c], np.floor(2 * np.log2(fl[c] / ht[c])), np.floor(np.log2(np.maximum(cw[c], 1)))], axis=1).astype(int)
        cellR.append(dict(mat=m, cell=cell, h1=ch1[c], h2=ch2[c], m1=cm1[c], m2=cm2[c], take=fx_ok[c], bk=bk[c]))
    if L[('m1', 1)] is not None and L[('m1', 2)] is not None:
        (a1, j1), (a2, j2) = L[('m1', 1)], L[('m1', 2)]
        both = cont & j1 & j2
        if both.sum() >= 30:
            m1rows.append((m, int(both.sum()), (a1[both, 6].sum() + a2[both, 6].sum()) / (cm1[both].sum() + cm2[both].sum()),
                           int(((j1 & hh) ^ (k1 & hh)).sum())))
    del L

print(f"[读法] {'float64(router_eval 同款,两遍式周期舍入到 2048 的倍数)' if FLOAT else '整数精确'}")
print(f'[manifest] 名单 {len(mats)} 阵;读到 .rt.gz {nfile} 个(MANIFEST {len(man)} 行);sha 不符 {bad_sha},行数不符 {bad_rows};缺件 {missing}')
print(f'[dense] off 臂 HH 周期全零:{len(dense_found)} 阵;与 dense13.txt 相同:{set(dense_found) == dense13};差集 {set(dense_found) ^ dense13}')
print(f'[small] HH 行 <50 跳过:{small}')
print(f'\n[G] 入账 {len(rows)} 阵')
print(f"    {'mat':<15}{'n_hh':>7}{'n_cont':>7}{'moved':>6}{'G':>8}{'G_const':>8}{'G_null':>8}{'G_spl':>8}{'Gc_spl':>8}{'A/A':>7}{'fid':>4}  contested bins / legacy")
for r in rows:
    print(f"    {r['mat']:<15}{r['n_hh']:>7}{r['n_cont']:>7}{r['moved']:>6}{r['G']:>8.4f}{r['Gc']:>8.4f}{r['Gnull']:>8.4f}{r['Gs']:>8.4f}{r['Gcs']:>8.4f}{r['aa']:>7.3f}{r['fid']:>4}  {r['bins']} / {r['leg']}")
for k, lab in (('G', 'G(现役)'), ('Gc', 'G(常数)'), ('Gnull', 'G_null(off1 对 off2)'), ('Gs', 'G_split(现役,两方向平均)'), ('Gcs', 'G_split(常数,两方向平均)')):
    print(f'    GM {lab} = {gm([r[k] for r in rows]):.4f}')
print(f"    b(router_eval 口径:逐行相对差中位,全部行)跨阵中位 = {statistics.median(r['aa'] for r in rows):.4f};只算 HH 行 = {statistics.median(r['aa_hh'] for r in rows):.4f}")
print(f"    同口径带宽 |ln(ΣHH 第1次 ÷ 第2次)|:哈希 中位 {statistics.median(r['aa_sum_h'] for r in rows):.4f} 最大 {max(r['aa_sum_h'] for r in rows):.4f};"
      f"两遍式 中位 {statistics.median(r['aa_sum_m'] for r in rows):.4f} 最大 {max(r['aa_sum_m'] for r in rows):.4f}")
print(f"    fid 合计 = {sum(r['fid'] for r in rows)}(非零阵:{[(r['mat'], r['fid']) for r in rows if r['fid']]});legacy 阵:{[(r['mat'], r['leg']) for r in rows if r['leg']]}")
print(f"    G(现役)≠G(常数) 的阵(FX 帽挡下 contested 行 >0):{[(r['mat'], r['moved']) for r in rows if r['moved']]}")
nc = sum(r['n_cont'] for r in rows); bt = {}
for x in cellR:
    for b in HT: bt[b] = bt.get(b, 0) + int((x['bk'] == b).sum())
print(f"    contested 行合计 {nc};按 bin:{bt}")

# [cell] 去偏的格级 oracle
cells = np.vstack([r['cell'] for r in cellR]); cat = lambda k: np.concatenate([r[k] for r in cellR])
h1, h2, a1, a2, take = cat('h1'), cat('h2'), cat('m1'), cat('m2'), cat('take')
keys, inv = np.unique(cells, axis=0, return_inverse=True); inv = inv.ravel()
def score(sel_h, sel_m, sc_h, sc_m):
    ch = np.bincount(inv, sel_h, len(keys)); cm = np.bincount(inv, sel_m, len(keys))
    pick_cell = (cm < ch)[inv]; pick_row = sel_m < sel_h
    tot = lambda pick: float(np.where(pick, sc_m, sc_h).sum())
    return dict(const=tot(np.ones(len(inv), bool)), gate=tot(take), cell=tot(pick_cell), row=tot(pick_row), hash=tot(np.zeros(len(inv), bool)),
                ncell_h=int((cm >= ch).sum()), rows_h=int((~pick_cell).sum()))
A, B = score(h1, a1, h2, a2), score(h2, a2, h1, a1)
print(f'\n[cell] contested 行 {len(inv)},格 {len(keys)} 个;格 oracle 判哈希的格:{A["ncell_h"]} / {B["ncell_h"]},含行 {A["rows_h"]} / {B["rows_h"]}')
for k, lab in (('gate', '现役门(FX 帽)'), ('cell', '格 oracle'), ('row', '逐行 argmin'), ('hash', '全走哈希')):
    r = [x[k] / x['const'] for x in (A, B)]
    print(f'    Σ周期 {lab:<14} ÷ 常数(全两遍式) = {r[0]:.4f} / {r[1]:.4f},平均 {sum(r)/2:.4f}')
print(f'    两个相同臂之间逐行取小(contested 行,哈希 off1 对 off2)÷ off1 = {float(np.minimum(h1, h2).sum() / h1.sum()):.4f};两遍式 m2.1 对 m2.2 = {float(np.minimum(a1, a2).sum() / a1.sum()):.4f}')

if m1rows:
    print(f'\n[m1] 两个值区模式都真走两遍式的行,Σc_m1 ÷ Σc_m2:{len(m1rows)} 阵,GM {gm([x[2] for x in m1rows]):.4f},范围 {min(x[2] for x in m1rows):.3f}–{max(x[2] for x in m1rows):.3f};m1 与 m2 的 bit63 分歧行合计 {sum(x[3] for x in m1rows)}')

if g2txt and os.path.exists(g2txt):
    hot = {}
    sec = 0
    for l in open(g2txt, encoding='utf-8'):
        if l.startswith('====='): sec += 1
        p = l.split()
        if sec == 1 and len(p) >= 5 and p[0] in perR and re.fullmatch(r'\d+', p[1]) and re.fullmatch(r'[\d.]+', p[3]):
            hot.setdefault(p[0], (int(p[1]), int(p[2]), float(p[3])))
    cmp_ = []
    for m, (hhn, eln, Rh) in hot.items():
        Rc, n_hh, n_cont = perR[m]
        if n_cont < 200: continue
        cmp_.append((m, n_hh, hhn, n_cont, eln, Rc[0], Rc[1], Rh))
    print(f'\n[hot] 逐阵 R(全收,模式 2):R1(WARMUP_N=0,两次重复)对 syn_c1 G2(WARMUP_N=1);两边都有且合格行 ≥200 的 {len(cmp_)} 阵')
    print(f"    {'mat':<15}{'HH(R1)':>8}{'HH(G2)':>8}{'合格(R1)':>9}{'合格(G2)':>9}{'R1#1':>8}{'R1#2':>8}{'G2':>8}{'ln(R1均÷G2)':>13}")
    lr = []
    for m, a, b, c, e, r1, r2, rh in sorted(cmp_):
        x = math.log((r1 + r2) / 2 / rh); lr.append(x)
        print(f'    {m:<15}{a:>8}{b:>8}{c:>9}{e:>9}{r1:>8.4f}{r2:>8.4f}{rh:>8.4f}{x:>13.4f}')
    print(f'    ln(R1 ÷ G2):中位 {statistics.median(lr):+.4f},|ln| 中位 {statistics.median(abs(x) for x in lr):.4f},最大 {max(abs(x) for x in lr):.4f};R1 两次重复之间 |ln| 中位 {statistics.median(abs(math.log(c[5] / c[6])) for c in cmp_):.4f}')
