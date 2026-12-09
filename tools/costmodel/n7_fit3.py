#!/usr/bin/env python3
"""n7_fit3.py —— qa-025 N7 第三版:对数空间幂律 + 发射组成特征。
诊断依据(n7_fit2 失败分析):
  1. 重尾:全局线性拟合被少数大发射绑架(乘子 A_L p10/p50/p90=0.31/0.60/0.97)
     → 最小二乘在对数空间做,乘性误差对称化
  2. 同 flop 档内发射行数放大每行成本(小 n 4.4 周期/flop,大 n 12.1)
     → 发射特征入式:ln(n_L)(连续,非阈值,不违宪)
  3. est 同档内无差别 → 保留但预期系数小
模型:ln(c) = b0 + b1·ln(1+flop) + b2·ln(cw) + b3·ln(1+est) + b4·ln(n_L) [+ b5·ln(n_L)·ln(1+flop)]
预测:c = exp(...)(中位无偏);喂 Σc 给 T̂ 时用 smearing 系数(各格残差均值 e^{r})校正回均值
验证:留一族(阵)LOO |ln| 中位;对照 v1 线性版(n7_fit.csv)与 v2 两级版
"""
import csv, glob, gzip, os
import numpy as np

BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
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


def lf(row, nL):
    """对数特征行: [1, ln(1+flop), ln(cw), ln(1+est), ln(n_L)]"""
    bk, alen, flop, est, span, is_bm2, cyc = row
    return [1.0, np.log1p(flop), np.log((span + 31) // 32), np.log1p(est), np.log(nL)]


def main():
    launches = {}
    def add(rows, mat):
        buf = {}
        for r in rows:
            if r[0] not in BH or r[6] == 0:
                continue
            kern = 'bm2' if r[5] else 'hash'
            buf.setdefault((r[0], kern), []).append(r)
        for k, rs in buf.items():
            L = launches.setdefault((mat, k[0], k[1]), dict(mat=mat, bin=k[0], kern=k[1], rows=rs))

    for p in sorted(glob.glob('/tmp/v31col/rt/*.off.1.rt')):
        add(load_rt(p), os.path.basename(p).rsplit('.', 3)[0] + '.off')
    for p in sorted(glob.glob('/tmp/v31col/rt/*.nogate.1.rt')):
        add(load_rt(p), os.path.basename(p).rsplit('.', 3)[0] + '.ng')
    for p in sorted(glob.glob('reference/r1/*.off.1.rt.gz')):
        try:
            add(load_rt(p), os.path.basename(p).rsplit('.', 3)[0] + '.off')
        except Exception:
            pass
    for p in sorted(glob.glob('reference/r1/*.m2.1.rt.gz')):
        try:
            add(load_rt(p), os.path.basename(p).rsplit('.', 3)[0] + '.m2')
        except Exception:
            pass

    bycell = {}
    for L in launches.values():
        bycell.setdefault((L['bin'], L['kern']), []).append(L)
        # 向量化缓存:一次构建 [ln(1+flop), ln(cw), ln(1+est), ln(n_L)] 与 ln(cyc)
        F = np.array([[r[2], (r[4] + 31) // 32, r[3]] for r in L['rows']], float)
        L['F'] = F
        L['lny'] = np.log(np.array([r[6] for r in L['rows']], float))
        L['nL'] = max(len(L['rows']), 1)

    v1_ref = {}  # v1 基线(从 n7_fit.csv 读)
    with open('compare/batch437/n7_fit.csv') as f:
        for r in csv.DictReader(f):
            v1_ref[(int(r['bin']), r['kern'])] = float(r['loo_med'])

    results = []
    print('N7 v3:对数空间幂律 + 发射特征 ln(n_L);LOO 留一族')
    print(f'{"格":<10}{"发射":>4}{"阵":>4}  {"v1线性":>7}{"v3对数":>7}  {"系数 b1..b5":<46}')
    for (b, kern) in sorted(bycell):
        Ls = bycell[(b, kern)]
        mats = sorted(set(L['mat'] for L in Ls))
        if len(mats) < 5:
            continue
        # 行级矩阵一次性拼好 + 阵标签,LOO 只做布尔掩码
        mat_id = {m: i for i, m in enumerate(mats)}
        Xparts, yparts, mparts = [], [], []
        for L in Ls:
            n = len(L['lny'])
            Xparts.append(np.column_stack([np.ones(n), np.log1p(L['F'][:, 0]), np.log(L['F'][:, 1]),
                                           np.log1p(L['F'][:, 2]), np.full(n, np.log(L['nL']))]))
            yparts.append(L['lny']); mparts.append(np.full(n, mat_id[L['mat']], dtype=np.int32))
        Xa = np.vstack(Xparts); ya = np.concatenate(yparts); ma = np.concatenate(mparts)
        coef = np.linalg.lstsq(Xa, ya, rcond=None)[0]
        smearing = float(np.mean(np.exp(ya - Xa @ coef)))  # 均值校正
        loo = []
        for hold in range(len(mats)):
            tr = ma != hold
            te = ma == hold
            if tr.sum() < 100 or not te.any():
                continue
            c = np.linalg.lstsq(Xa[tr], ya[tr], rcond=None)[0]
            loo.extend(np.abs(Xa[te] @ c - ya[te]).tolist())
        loo_med = float(np.median(loo))
        v1 = v1_ref.get((b, kern), float('nan'))
        flag = '✓' if loo_med <= 0.15 else ('△' if loo_med <= 0.30 else '✗')
        better = '<' if loo_med < v1 else ''
        results.append(dict(bin=b, kern=kern, n_launch=len(Ls), n_mats=len(mats),
                            v1_loo=round(v1, 4), v3_loo=round(loo_med, 4),
                            b_flop=round(float(coef[1]), 3), b_cw=round(float(coef[2]), 3),
                            b_est=round(float(coef[3]), 3), b_nL=round(float(coef[4]), 3),
                            b0=round(float(coef[0]), 2), smearing=round(smearing, 3)))
        print(f'bin{b} {kern:4s} {len(Ls):>4} {len(mats):>4}  {v1:>7.3f}{better}{loo_med:>7.3f} {flag}  '
              f'b=[{coef[0]:.1f}, flop {coef[1]:+.2f}, cw {coef[2]:+.2f}, est {coef[3]:+.2f}, nL {coef[4]:+.2f}]')
    with open('compare/batch437/n7_fit3.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader(); w.writerows(results)
    n_pass = sum(1 for r in results if r['v3_loo'] <= 0.15)
    print(f'\n{len(results)} 格 → n7_fit3.csv;过线(≤0.15)={n_pass}/{len(results)}(v1 是 9/10)')
    print('b_nL = 发射大小弹性:每多 1% 行,行成本约 b_nL%(同伴效应强度)')


if __name__ == '__main__':
    main()
