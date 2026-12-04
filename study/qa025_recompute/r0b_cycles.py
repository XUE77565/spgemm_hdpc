#!/usr/bin/env python3
"""r0b_cycles.py —— 从 reference/r0b/*.rt 复算行周期口径的各个数(只读文本,不跑项目程序)。
.rt 列:row a_len flop est span ovf 周期 c_nnz bkid;两遍式行的周期带 bit63(掩掉,同 router_eval.py)。
门复刻(HT/BMW/FX/legacy)照抄 tools/costmodel/router_eval.py@6e7b44a,不另写。
输出:
 [G]    复现 router_eval 的 G(现役)/G(常数);并排给三个对照:
        G_null = Σc_off1 ÷ Σmin(c_off1,c_off2)(两个相同臂之间"逐行取小"的白拿量 = G 的噪声地板);
        G_split = 用第 1 次重复选核、第 2 次重复计分(去偏);G_cont = 只在 contested 行上算。
 [pred] 行周期对"无门 ÷ 现役""无门 ÷ off""现役 ÷ off"的预测(raw 与 norm 两种单位;HH 行,另给全行)。
用法:python3 -I r0b_cycles.py [repo_root](默认 ../..)
"""
import os, sys, math
import numpy as np
root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
d = os.path.join(root, 'reference/r0b')
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
NORM = {4: 14 / 16, 5: 6 / 8, 7: 3 / 4, 8: 2 / 2, 9: 1 / 2}     # 哈希块数 ÷ 两遍式块数(qa-025 N 行)

def load(p):
    a = np.loadtxt(p, dtype=np.float64, ndmin=2)
    r = a[:, 6].copy(); mk = r > 2**62
    a[:, 6] = np.where(mk, r - 2**63, r)
    return a, mk

gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
mats = [l.strip() for l in open(os.path.join(d, 'mats.txt')) if l.strip()]
rows = []
for m in mats:
    ps = [f'{d}/{m}.{a}.{r}.rt' for a in ('off', 'm2') for r in (1, 2)]
    if not all(os.path.exists(p) and os.path.getsize(p) > 0 for p in ps):
        print(f'{m}: .rt 缺或空,跳过'); continue
    (o1, _), (o2, _), (m1, k1), (m2, k2) = [load(p) for p in ps]
    bk = o1[:, 8].astype(int); fl = o1[:, 2]; sp = o1[:, 4]
    hh = np.isin(bk, list(HT))
    cw = (sp.astype(np.int64) + 31) // 32
    leg = set()
    for b in HT:
        mb = bk == b
        if mb.any():
            g = fl[mb & (sp > BMW[b] * 32)].sum(); t = fl[mb].sum()
            if g > (64 << 20) or g * 100 > 5 * t: leg.add(b)
    fits = np.zeros(len(o1), bool); fx_ok = np.zeros(len(o1), bool); nf = np.ones(len(o1))
    for b in HT:
        mb = bk == b
        fits |= mb & (cw <= BMW[b]) & (sp > 0) & (b not in leg)
        fx_ok |= mb & (fl * 100 <= FX[b] * HT[b])
        nf[mb] = NORM[b]
    take = fits & fx_ok & hh
    cont = k1 & k2 & hh                           # 两次重复都真走了两遍式的行
    ch1, ch2, cm1, cm2 = o1[:, 6], o2[:, 6], m1[:, 6], m2[:, 6]
    S = lambda x, msk=hh: float(x[msk].sum())
    # --- [G] ---
    G = S(np.where(take, cm1, ch1)) / S(np.minimum(ch1, cm1))
    Gc = S(cm1) / S(np.minimum(ch1, cm1))
    Gnull = S(ch1) / S(np.minimum(ch1, ch2))
    pick1 = cm1 < ch1                              # 第 1 次重复的逐行赢家
    ora2 = np.where(pick1, cm2, ch2)               # 用第 2 次重复计分
    Gs = S(np.where(take, cm2, ch2)) / S(ora2)
    Gcs = S(cm2) / S(ora2)
    Gk = S(np.where(take, cm1, ch1), cont) / S(np.minimum(ch1, cm1), cont) if cont.any() else float('nan')
    Gks = S(np.where(take, cm2, ch2), cont) / S(np.where(pick1, cm2, ch2), cont) if cont.any() else float('nan')
    Gcks = S(cm2, cont) / S(np.where(pick1, cm2, ch2), cont) if cont.any() else float('nan')
    aa = float(np.median(np.abs(ch2 - ch1)[hh] / np.maximum(ch1[hh], 1)))
    aa_sum_h = abs(math.log(S(ch1) / S(ch2)))                 # 同口径带宽:HH 行周期和,同臂两次
    aa_sum_m = abs(math.log(S(cm1, cont) / S(cm2, cont))) if cont.any() else 0.0
    # --- [pred] 两次重复取平均 ---
    ch, cm = (ch1 + ch2) / 2, (cm1 + cm2) / 2
    cmn = np.where(cont, cm * nf, cm)              # norm:只有真走两遍式的行换算
    cur, curn = np.where(take, cm, ch), np.where(take, cmn, ch)
    al = np.ones(len(o1), bool)
    rows.append(dict(mat=m, n=len(o1), n_hh=int(hh.sum()), n_cont=int(cont.sum()), n_take=int(take.sum()),
                     bins=' '.join(f'{b}:{int((bk == b).sum())}' for b in HT if (bk == b).any()), leg=sorted(leg),
                     G=G, Gc=Gc, Gnull=Gnull, aa_sum_h=aa_sum_h, aa_sum_m=aa_sum_m, Gs=Gs, Gcs=Gcs, Gk=Gk, Gks=Gks, Gcks=Gcks, aa=aa,
                     hcyc=S(ch) / S(ch, al),
                     ng_def_raw=S(cm) / S(cur), ng_def_norm=S(cmn) / S(curn),
                     ng_off_raw=S(cm) / S(ch), ng_off_norm=S(cmn) / S(ch),
                     def_off_raw=S(cur) / S(ch), def_off_norm=S(curn) / S(ch),
                     ng_off_raw_all=S(cm, al) / S(ch, al), ng_def_raw_all=S(cm, al) / S(cur, al),
                     ng_off_norm_all=S(cmn, al) / S(ch, al), ng_def_norm_all=S(cmn, al) / S(curn, al)))

print(f"\n[G] {'mat':<12}{'n_hh':>7}{'n_cont':>7}{'take':>7}{'G':>8}{'G_const':>8}{'G_null':>8}{'G_split':>8}{'Gc_split':>9}{'G_cont':>8}{'Gk_spl':>8}{'Gck_spl':>8}{'A/A':>7}  bins / legacy")
for r in rows:
    print(f"    {r['mat']:<12}{r['n_hh']:>7}{r['n_cont']:>7}{r['n_take']:>7}{r['G']:>8.4f}{r['Gc']:>8.4f}{r['Gnull']:>8.4f}{r['Gs']:>8.4f}{r['Gcs']:>9.4f}{r['Gk']:>8.4f}{r['Gks']:>8.4f}{r['Gcks']:>8.4f}{r['aa']:>7.3f}  {r['bins']} / {r['leg']}")
for k, lab in (('G', 'G(现役)'), ('Gc', 'G(常数)'), ('Gnull', 'G_null(off1 对 off2)'), ('Gs', 'G_split(现役)'), ('Gcs', 'G_split(常数)')):
    print(f'    GM {lab} = {gm([r[k] for r in rows]):.4f}')
import statistics as _st
print(f"    A/A:逐行相对差中位(只算 HH 行;router_eval 的 b 对全部行取,报的是 0.029)跨阵中位 = {_st.median(r['aa'] for r in rows):.4f};"
      f"HH 行周期和的 |ln(第1次÷第2次)|:哈希 中位 {_st.median(r['aa_sum_h'] for r in rows):.4f} 最大 {max(r['aa_sum_h'] for r in rows):.4f},"
      f"两遍式 中位 {_st.median(r['aa_sum_m'] for r in rows):.4f} 最大 {max(r['aa_sum_m'] for r in rows):.4f}")
ok = [r for r in rows if r['n_cont'] > 0]
print(f"    contested 行上(n={len(ok)} 阵):GM G_cont(现役)={gm([r['Gk'] for r in ok]):.4f}  去偏 现役={gm([r['Gks'] for r in ok]):.4f}  去偏 常数={gm([r['Gcks'] for r in ok]):.4f}")
print(f"\n[pred] {'mat':<12}{'h_cyc':>6} | 无门÷现役 raw/norm | 无门÷off raw/norm | 现役÷off raw/norm | 全行:无门÷off raw/norm  无门÷现役 raw/norm")
for r in rows:
    print(f"       {r['mat']:<12}{r['hcyc']:>6.2f} | {r['ng_def_raw']:.3f} {r['ng_def_norm']:.3f} | {r['ng_off_raw']:.3f} {r['ng_off_norm']:.3f} | {r['def_off_raw']:.3f} {r['def_off_norm']:.3f} | {r['ng_off_raw_all']:.3f} {r['ng_off_norm_all']:.3f}  {r['ng_def_raw_all']:.3f} {r['ng_def_norm_all']:.3f}")
for k in ('ng_def_raw', 'ng_def_norm', 'ng_off_raw', 'ng_off_norm', 'def_off_raw', 'def_off_norm', 'ng_off_raw_all', 'ng_off_norm_all', 'ng_def_raw_all', 'ng_def_norm_all'):
    print(f'       GM {k} = {gm([r[k] for r in rows]):.4f}')
