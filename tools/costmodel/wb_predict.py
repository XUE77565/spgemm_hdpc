#!/usr/bin/env python3
"""wb_predict.py —— 白盒成本模型 v1:从行签名预测 cm2(两遍式)/off(哈希) 的时间比,在影子 428 上验证。

链:逐 bin ΣF/ΣU/Σa_len/rows·HT →
    inst_hh  = 206·tbl + 34.6·F + 637·U + 1270·alen      (warp-inst,/32 单位;K3 10 点 LOO 1.9%)
    inst_bm2 = 28.8·F + 557·U + 1530·alen                (LOO 8.1%)
    D_SM     = inst / P_I,  P_I = 4.97e11 warp-inst/peak-SM·s(30 launch 实测 4.85-5.07)
    D_L2_hh  = 5.65e-8·F + 1.51e-6·U   (ms;LOO 5.2%)      D_L2_bm2 = 2.29e-7·F + 1.13e-6·U (LOO 4.6%)
    T_arm    = κ·max(D_SM, D_L2),  κ≈1.58 两臂同(算比值时抵消)
    R_pred   = (T_off实测 − T_hh + T_bm2)/T_off实测    (非 HH 相位用影子 off 臂实测锚定)
标签:影子无门 cm2/off 中位比 r:<0.97 赢家,>1.05 输家,其间中性。
用法:python3 -I tools/costmodel/wb_predict.py [min_rows_filter]
"""
import os, sys, csv, struct, collections, statistics
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_prep import DUMP, UDIR, NT, HT, load_dump
BM2_BINS = {4, 5, 7, 8, 9}   # HH_BM2_BINS 默认 0x3b0;bin6 默认走 hash_spa(HASH_H69=2 才进 HH),不受 cm2 影响(11-30 修:原 0-9 过宽)

SHADOW = os.path.expanduser('~/exp-runs/prof_p1/p1/shadow.csv')
P_I = 4.97e11
C_HH = dict(tbl=206, F=34.6, U=637, alen=1270)
C_BM = dict(F=28.8, U=557, alen=1530)
L_HH = dict(F=5.65e-8, U=1.51e-6)
L_BM = dict(F=2.29e-7, U=1.13e-6)
KAPPA = 1.58


def shadow():
    d = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in csv.DictReader(open(SHADOW)):
        try:
            d[r['mat']][r['arm']].append(float(r['co']))
        except ValueError:
            pass
    out = {}
    for m, arms in d.items():
        if 'off' in arms and 'cm2' in arms and arms['off'] and arms['cm2']:
            out[m] = dict(r=statistics.median(arms['cm2']) / statistics.median(arms['off']),
                          t_off=statistics.median(arms['off']), t_cm2=statistics.median(arms['cm2']))
    return out


def predict(mat, bm2_rows=None):
    """返回 dict(T_hh, T_bm2, D_SM/D_L2 各臂, 以及逐 bin 明细)。bm2_rows: 可选 bool 数组标记走两遍式的行。"""
    d = load_dump(mat)
    bk = d['bkid']; F = d['flop'].astype(np.int64); U = d['U']; al = d['a_len'].astype(np.int64)
    T_hh = T_bm2 = 0.0; det = []
    for b in sorted(set(bk.tolist())):
        if b not in BM2_BINS:
            continue
        idx = np.nonzero(bk == b)[0]
        if bm2_rows is not None:
            idx_bm = idx[bm2_rows[idx]]
        else:
            idx_bm = idx
        def demand(i, arm):
            f = dict(tbl=len(i) * HT[b] / 32, F=F[i].sum() / 32, U=U[i].sum() / 32, alen=al[i].sum() / 32)
            inst = (sum(C_HH[k] * f[k] for k in C_HH) if arm == 'hh' else sum(C_BM[k] * f[k] for k in C_BM))
            dsm = inst / P_I * 1e3
            dl2 = (sum(L_HH[k] * f[k] for k in L_HH) if arm == 'hh' else sum(L_BM[k] * f[k] for k in L_BM))
            return dsm, dl2
        sm_h, l2_h = demand(idx, 'hh'); sm_b, l2_b = demand(idx_bm, 'bm2')
        if len(idx_bm) < len(idx):   # 未走两遍式的行仍由哈希处理
            sm_r, l2_r = demand(np.setdiff1d(idx, idx_bm), 'hh'); sm_b += sm_r; l2_b += l2_r
        T_hh += KAPPA * max(sm_h, l2_h); T_bm2 += KAPPA * max(sm_b, l2_b)
        det.append(dict(bin=b, rows=len(idx), rows_bm=len(idx_bm), F=int(F[idx].sum()), U=int(U[idx].sum()),
                        D_SM_hh=sm_h, D_L2_hh=l2_h, D_SM_bm=sm_b, D_L2_bm=l2_b))
    return dict(T_hh=T_hh, T_bm2=T_bm2, det=det)


def spearman(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return np.corrcoef(ra, rb)[0, 1]


def main():
    sh = shadow(); recs = []
    for fn in sorted(os.listdir(UDIR)):
        if not fn.endswith('.npz'):
            continue
        m = fn[:-4]
        if m not in sh or not os.path.exists(f'{DUMP}/{m}.bin'):
            continue
        p = predict(m)
        if p['T_hh'] <= 0:
            continue
        s = sh[m]
        R = (s['t_off'] - p['T_hh'] + p['T_bm2']) / s['t_off']
        Rk = p['T_bm2'] / p['T_hh']   # 纯 HH 段之比(κ 抵消)
        # ★ L2 翻转判据:bm2 翻成 L2 主导(且 hh 原本 SM 主导)→ 预测输
        det = p['det']
        flip = sum(max(x['D_L2_bm'], x['D_SM_bm']) for x in det if x['D_L2_bm'] > x['D_SM_bm']) / max(p['T_bm2'] / KAPPA, 1e-12)
        recs.append(dict(mat=m, r=s['r'], R=R, Rk=Rk, frac_hh=p['T_hh'] / s['t_off'], flip=flip))
    ev(recs)


def ev(recs, label=''):
    if not recs:
        print('无数据'); return
    r = np.array([x['r'] for x in recs]); R = np.array([x['R'] for x in recs])
    win = r < 0.97; lose = r > 1.05; dec = win | lose
    pw = R < 0.97; pl = R > 1.05
    print(f"\n=== {label} 影子验证(n={len(recs)}:赢 {win.sum()} / 中性 {(~dec).sum()} / 输 {lose.sum()}) ===")
    print(f"  Spearman ρ(log R_pred, log r_obs) = {spearman(np.log(R), np.log(r)):.3f}   Pearson(log) = {np.corrcoef(np.log(R), np.log(r))[0,1]:.3f}")
    print(f"  方向一致(R<1 vs r<1): {(np.sign(np.log(R)) == np.sign(np.log(r))).mean()*100:.1f}%")
    tri = (((pw == win) & (pl == lose)) | ((~pw & ~pl) & ~dec)).mean() * 100
    print(f"  三分类一致(阈值 0.97/1.05): {tri:.1f}%")
    print(f"  赢家召回: 预测赢→实测赢 {np.mean(r[pw] < 0.97)*100 if pw.any() else 0:.0f}%(n={pw.sum()})   输家召回: 预测输→实测输 {np.mean(r[pl] > 1.05)*100 if pl.any() else 0:.0f}%(n={pl.sum()})   预测平→实测平 {np.mean((r[~pw & ~pl] >= 0.97) & (r[~pw & ~pl] <= 1.05))*100 if (~pw & ~pl).any() else 0:.0f}%(n={(~pw & ~pl).sum()})")
    # 几何均值误差
    Rc = np.clip(R, 0.05, None)   # R≤0 = T_hh 预测超实测总时间(小行人口外推失效),截到 0.05 只为算 GM
    print(f"  R≤0(预测失效)阵数: {(R <= 0).sum()}/{len(R)}")
    print(f"  GM 实测={np.exp(np.mean(np.log(r))):.4f}  GM 预测={np.exp(np.mean(np.log(Rc))):.4f}(截断)  比值 log 误差中位={np.median(np.abs(np.log(Rc/r))):.3f}")
    # ★ 判据:翻转比例 > 0.5 → 输
    flip_pred = np.array([x['flip'] > 0.5 for x in recs])
    print(f"  ★L2 翻转判据(bm2 主体翻成 L2 主导 → 输): 对实测输家一致 {np.mean(r[flip_pred & lose] > 1.05)*100 if (flip_pred & lose).any() else 0:.0f}%  翻转阵 n={flip_pred.sum()} 中实测输 {lose[flip_pred].sum()} 平 {(~dec)[flip_pred].sum()} 赢 {win[flip_pred].sum()};未翻转阵 n={(~flip_pred).sum()} 中实测赢 {win[~flip_pred].sum()} 平 {(~dec)[~flip_pred].sum()} 输 {lose[~flip_pred].sum()}")
    return recs


if __name__ == '__main__':
    main()
