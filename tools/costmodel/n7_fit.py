#!/usr/bin/env python3
"""n7_fit.py —— qa-025 N7:行级成本模型拟合(从行特征算周期)。
答四规格:逐核逐 bin,特征 [1, flop, cw, est],非负最小二乘,留一族(LOO)。
验证:留族下 |ln(预测÷nsys 实测)| 中位 ≤ 0.15(用 v3.1 .rt 周期做代理,nsys 到后再并排)。
输入:/tmp/v31col/rt/*.rt(V_* 格,三臂)+ reference/n1/rt/*.rt.gz + reference/r1/*.rt.gz
输出:compare/batch437/n7_fit.csv(逐核逐 bin 系数)+ n7_fit_readings.txt
"""
import csv, glob, gzip, os, sys
import numpy as np

BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HTS = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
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


def features(row):
    """[1, flop, cw, est] — 答四特征集"""
    bk, alen, flop, est, span, is_bm2, cyc = row
    cw = (span + 31) // 32
    return [1.0, float(flop), float(cw), float(est)]


def nnls(A, y):
    from scipy.optimize import nnls as _nnls
    x, _ = _nnls(A, y)
    return x


def main():
    data = {}  # (bin, kern) -> list of (features, cycles, mat)
    # v3.1 数据(三轴铺开,主输入)
    for p in sorted(glob.glob('/tmp/v31col/rt/*.off.1.rt')):
        m = os.path.basename(p).rsplit('.', 3)[0]
        rows = load_rt(p)
        for r in rows:
            if r[0] not in BH or r[6] == 0:
                continue
            kern = 'bm2' if r[5] else 'hash'
            data.setdefault((r[0], kern), []).append((features(r), r[6], m))
    # r1 真阵数据(补充)
    for p in sorted(glob.glob('reference/r1/*.off.1.rt.gz')):
        m = os.path.basename(p).rsplit('.', 3)[0]
        try:
            rows = load_rt(p)
        except Exception:
            continue
        for r in rows:
            if r[0] not in BH or r[6] == 0:
                continue
            kern = 'bm2' if r[5] else 'hash'
            data.setdefault((r[0], kern), []).append((features(r), r[6], m))
    # nogate 臂(两遍式周期)
    for pat, label in [('/tmp/v31col/rt/*.nogate.1.rt', 'v31'), ('reference/r1/*.m2.1.rt.gz', 'r1')]:
        for p in sorted(glob.glob(pat)):
            m = os.path.basename(p).rsplit('.', 3)[0]
            try:
                rows = load_rt(p)
            except Exception:
                continue
            for r in rows:
                if r[0] not in BH or r[6] == 0 or not r[5]:
                    continue
                data.setdefault((r[0], 'bm2'), []).append((features(r), r[6], m))

    # 拟合
    results = []
    print(f'N7 行级模型:逐核逐 bin 非负最小二乘,特征 [1, flop, cw, est]')
    print(f'数据源:v3.1 三轴格 + r1 67 真阵;两臂(哈希=off,两遍式=nogate/m2)')
    for (b, kern) in sorted(data.keys()):
        pts = data[(b, kern)]
        if len(pts) < 20:
            continue
        A = np.array([p[0] for p in pts])
        y = np.array([p[1] for p in pts])
        # 全量拟合
        coef = nnls(A, y)
        pred = A @ coef
        resid = np.abs(np.log(np.maximum(pred, 1) / np.maximum(y, 1)))
        # 留一族(LOO by mat)
        mats = sorted(set(p[2] for p in pts))
        loo_errs = []
        for hold in mats:
            tr_idx = [i for i, p in enumerate(pts) if p[2] != hold]
            te_idx = [i for i, p in enumerate(pts) if p[2] == hold]
            if len(tr_idx) < 10 or len(te_idx) < 1:
                continue
            c = nnls(A[tr_idx], y[tr_idx])
            pr = np.maximum(A[te_idx] @ c, 1)
            loo_errs.extend(np.abs(np.log(pr / np.maximum(y[te_idx], 1))).tolist())
        loo_med = float(np.median(loo_errs)) if loo_errs else float('nan')
        results.append(dict(bin=b, kern=kern, n_rows=len(pts), n_mats=len(mats),
                            c0=round(float(coef[0]), 1), c_flop=round(float(coef[1]), 6),
                            c_cw=round(float(coef[2]), 4), c_est=round(float(coef[3]), 6),
                            in_sample_med=round(float(np.median(resid)), 4),
                            loo_med=round(loo_med, 4)))
        flag = '✓' if loo_med <= 0.15 else ('△' if loo_med <= 0.30 else '✗')
        print(f'  bin{b} {kern:4s} n={len(pts):>5} mats={len(mats):>3} '
              f'LOO|ln|中位={loo_med:.4f} {flag}  '
              f'coef=[{coef[0]:.0f}, {coef[1]:.2e}, {coef[2]:.2e}, {coef[3]:.2e}]')
    with open('compare/batch437/n7_fit.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    print(f'\n{len(results)} 个(核,bin)系数 → compare/batch437/n7_fit.csv')
    print(f'线:LOO |ln| 中位 ≤ 0.15(过)/ ≤ 0.30(观察)/ > 0.30(判死)')


if __name__ == '__main__':
    main()
