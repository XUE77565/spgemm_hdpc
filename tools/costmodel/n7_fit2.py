#!/usr/bin/env python3
"""n7_fit2.py —— qa-025 N7 第二版:两级模型(行内禀成本 × 发射放大系数)。
动机:bin7 bm2 LOO 0.480 判死,且 in-sample 也 0.451 —— 不是过拟合,是特征缺维。
     同伴效应:同行周期随发射组成变(±27%),发射级变化被截距吸收(c0=44559 异常)。
结构:
  级1(内禀): c_base = NNLS([1, flop, cw, est])  —— 与 v1 相同,但只在"未饱和"发射上定标
              (grid ≤ 114×B,无带宽争用,行周期=内禀值)
  级2(放大): A_L = Σc_obs / Σc_base(每发射一个乘子)
              ln A_L ~ OLS([1, s, f_hat])  其中 s=max(0,ln(grid/(114×B))), f_hat=ln(1+Σflop/1e6)
  预测: ĉ_i = base_i × A(L)
验证:留一族(阵)LOO,|ln(预测÷实测)| 中位;对照 v1 基线(n7_fit.csv)。
诊断:每(bin,kern)打印发射间乘子 A_L 的分散度(若大→同伴效应实锤)。
输入:/tmp/v31col/rt/*.rt(V_* 格)+ reference/r1/*.rt.gz + reference/r1/*.m2.1.rt.gz
输出:compare/batch437/n7_fit2.csv + stdout 报告
"""
import csv, glob, gzip, os
import numpy as np

BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
NSM = 114
MASK = (1 << 63) - 1


def load_rt(path):
    rows = []
    opener = gzip.open if path.endswith('.gz') else open
    with opener(path, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            rows.append((int(q[8]), int(q[1]), int(q[2]), int(q[3]), int(q[4]), c >> 63, c & MASK))
    return rows


def feats(row):
    bk, alen, flop, est, span, is_bm2, cyc = row
    return [1.0, float(flop), float((span + 31) // 32), float(est)]


def nnls(A, y):
    from scipy.optimize import nnls as _nnls
    x, _ = _nnls(A, y)
    return x


def main():
    # ---- 读数据,按发射分组:(file, bin, kern) -> launch ----
    launches = {}  # lkey -> dict(mat, bin, kern, feats[], cyc[])
    def add(rows, mat, lkey_extra=''):
        for r in rows:
            if r[0] not in BH or r[6] == 0:
                continue
            kern = 'bm2' if r[5] else 'hash'
            k = (mat + lkey_extra, r[0], kern)
            L = launches.setdefault(k, dict(mat=mat, bin=r[0], kern=kern, X=[], y=[]))
            L['X'].append(feats(r))
            L['y'].append(r[6])

    for p in sorted(glob.glob('/tmp/v31col/rt/*.off.1.rt')):
        m = os.path.basename(p).rsplit('.', 3)[0]
        add(load_rt(p), m, '.off')
    for p in sorted(glob.glob('/tmp/v31col/rt/*.nogate.1.rt')):
        m = os.path.basename(p).rsplit('.', 3)[0]
        add(load_rt(p), m, '.ng')
    for p in sorted(glob.glob('reference/r1/*.off.1.rt.gz')):
        m = os.path.basename(p).rsplit('.', 3)[0]
        try:
            add(load_rt(p), m, '.off')
        except Exception:
            pass
    for p in sorted(glob.glob('reference/r1/*.m2.1.rt.gz')):
        m = os.path.basename(p).rsplit('.', 3)[0]
        try:
            add(load_rt(p), m, '.m2')
        except Exception:
            pass

    # ---- 组装 ----
    bycell = {}  # (bin,kern) -> list of launches
    for k, L in launches.items():
        L['X'] = np.array(L['X']); L['y'] = np.array(L['y'], float)
        L['n'] = len(L['y'])
        bycell.setdefault((L['bin'], L['kern']), []).append(L)
    print(f'发射数: {len(launches)},(核,bin)格: {len(bycell)}')

    results = []
    for (b, kern) in sorted(bycell):
        Ls = bycell[(b, kern)]
        if len(Ls) < 8:
            continue
        B = BM[b] if kern == 'bm2' else BH[b]
        sat = NSM * B
        # --- 诊断:v1 全局拟合下的发射间乘子分散 ---
        Xall = np.vstack([L['X'] for L in Ls]); yall = np.concatenate([L['y'] for L in Ls])
        coef1_all = nnls(Xall, yall)
        for L in Ls:
            L['base_all'] = np.maximum(L['X'] @ coef1_all, 1.0)
            L['A_obs'] = max(L['y'].sum() / L['base_all'].sum(), 1e-6)
            L['s'] = max(0.0, np.log(max(L['n'], 1) / sat))
            L['fh'] = np.log1p((L['X'][:, 1] * 0 + (L['y'] * 0)).sum() + L['X'][:, 1].sum() / 1e6)  # ln(1+Σflop/1e6)
        As = np.array([L['A_obs'] for L in Ls])
        # --- LOO by mat ---
        mats = sorted(set(L['mat'] for L in Ls))
        loo = []
        for hold in mats:
            tr = [L for L in Ls if L['mat'] != hold]
            te = [L for L in Ls if L['mat'] == hold]
            if len(tr) < 4 or not te:
                continue
            # 级1:未饱和发射定标;不够则退回全部
            base_tr = [L for L in tr if L['n'] <= sat]
            fit1 = base_tr if len(base_tr) >= 3 else tr
            c1 = nnls(np.vstack([L['X'] for L in fit1]), np.concatenate([L['y'] for L in fit1]))
            rows2X, rows2y = [], []
            for L in fit1:
                bp = np.maximum(L['X'] @ c1, 1.0)
                A = max(L['y'].sum() / bp.sum(), 1e-6)
                rows2X.append([1.0, L['s'], L['fh']]); rows2y.append(np.log(A))
            # OLS(两级:含饱和项;若全未饱和则退化为常数乘子)
            X2 = np.array(rows2X)
            rank = np.linalg.matrix_rank(X2)
            coef2, *_ = np.linalg.lstsq(X2[:, :rank], np.array(rows2y), rcond=None)
            for L in te:
                bp = np.maximum(L['X'] @ c1, 1.0)
                z = np.array([1.0, L['s'], L['fh']])[:rank] @ coef2
                pred = bp * np.exp(np.clip(z, -2, 2))
                loo.extend(np.abs(np.log(np.maximum(pred, 1) / np.maximum(L['y'], 1))).tolist())
        loo_med = float(np.median(loo)) if loo else float('nan')
        # v1 基线对照(同数据单级)
        v1 = nnls(Xall, yall)
        v1_pred = np.maximum(Xall @ v1, 1)
        v1_med = float(np.median(np.abs(np.log(v1_pred / np.maximum(yall, 1)))))
        results.append(dict(bin=b, kern=kern, n_launch=len(Ls), n_rows=len(yall), n_mats=len(mats),
                            A_p50=round(float(np.median(As)), 3), A_p10=round(float(np.percentile(As, 10)), 3),
                            A_p90=round(float(np.percentile(As, 90)), 3),
                            v1_insample=round(v1_med, 4), two_loo=round(loo_med, 4)))
        flag = '✓' if loo_med <= 0.15 else ('△' if loo_med <= 0.30 else '✗')
        print(f'  bin{b} {kern:4s} 发射={len(Ls):>3} 阵={len(mats):>3} '
              f'A_L p10/p50/p90={np.percentile(As,10):.2f}/{np.median(As):.2f}/{np.percentile(As,90):.2f}  '
              f'v1单级={v1_med:.3f} → 两级LOO={loo_med:.3f} {flag}')
    with open('compare/batch437/n7_fit2.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader(); w.writerows(results)
    print(f'\n{len(results)} 格 → compare/batch437/n7_fit2.csv')
    print('线:LOO ≤0.15 过 / ≤0.30 观察 / >0.30 判死;A_L 分散大=同伴效应实锤')


if __name__ == '__main__':
    main()
