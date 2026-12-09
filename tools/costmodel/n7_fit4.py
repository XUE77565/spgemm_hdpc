#!/usr/bin/env python3
"""n7_fit4.py —— qa-025 N7 第四版:逐格嵌套选择(线性 NNLS vs 对数幂律)。
依据:n7_fit3 证明对数幂律救活 bin7 bm2(0.480→0.173)但伤其余格(线性格 v1 更好);
     b_nL≈0 说明发射大小特征贡献小,主力是对数形态压重尾。
方法:留一族(阵)LOO 内嵌套——每折用训练集自身的拟合优度选形态,再用选中形态预测留出阵。
     选择在折内、不碰测试阵,是训练期模型选择,不是路由阈值(宪法合规)。
形态:A=线性 NNLS [1,flop,cw,est];B=对数幂律 [1,ln(1+flop),ln(cw),ln(1+est)](nL 略,弹性~0)
输出:compare/batch437/n7_fit4.csv(含每格形态选择次数、LOO、选中形态系数)
"""
import csv, glob, gzip, os
import numpy as np

BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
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


def nnls(A, y):
    from scipy.optimize import nnls as _nnls
    x, _ = _nnls(A, y)
    return x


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
            launches.setdefault((mat, k[0], k[1]), dict(mat=mat, bin=k[0], kern=k[1], rows=rs))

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

    def forms(Ls):
        """返回每形态的设计矩阵、目标、预测函数。行序与 Ls 展开一致。"""
        fl = np.concatenate([np.array([r[2] for r in L['rows']], float) for L in Ls])
        cw = np.concatenate([np.array([(r[4] + 31) // 32 for r in L['rows']], float) for L in Ls])
        es = np.concatenate([np.array([r[3] for r in L['rows']], float) for L in Ls])
        y = np.concatenate([np.array([r[6] for r in L['rows']], float) for L in Ls])
        n = len(y)
        XA = np.column_stack([np.ones(n), fl, cw, es])            # 线性
        XB = np.column_stack([np.ones(n), np.log1p(fl), np.log(cw), np.log1p(es)])  # 对数幂律
        return XA, XB, y

    v1_ref = {}
    with open('compare/batch437/n7_fit.csv') as f:
        for r in csv.DictReader(f):
            v1_ref[(int(r['bin']), r['kern'])] = float(r['loo_med'])

    results = []
    print('N7 v4:逐格嵌套选择(折内选形态,不碰测试阵)')
    print(f'{"格":<12}{"阵":>4}   {"v1线性":>7}{"v3对数":>7}{"v4选择":>7}  形态票数 A/B   选中形态系数')
    for (b, kern) in sorted(bycell):
        Ls = bycell[(b, kern)]
        mats = sorted(set(L['mat'] for L in Ls))
        if len(mats) < 5:
            continue
        mat_id = {m: i for i, m in enumerate(mats)}
        XA, XB, y = forms(Ls)
        ma = np.concatenate([np.full(len(L['rows']), mat_id[L['mat']], dtype=np.int32) for L in Ls])
        lny = np.log(y)
        # 全量参考系数(选中形态的展示系数)
        pickA = pickB = 0
        loo = []
        for hold in range(len(mats)):
            tr = ma != hold; te = ma == hold
            if tr.sum() < 100 or not te.any():
                continue
            # 折内形态选择:训练集自身 |ln| 残差中位
            cA = nnls(XA[tr], y[tr])
            eA = np.median(np.abs(np.log(np.maximum(XA[tr] @ cA, 1) / y[tr])))
            cB = np.linalg.lstsq(XB[tr], lny[tr], rcond=None)[0]
            eB = np.median(np.abs(XB[tr] @ cB - lny[tr]))
            if eA <= eB:
                pickA += 1
                pred = np.maximum(XA[te] @ cA, 1)
                loo.extend(np.abs(np.log(pred / y[te])).tolist())
            else:
                pickB += 1
                pred = np.exp(XB[te] @ cB)
                loo.extend(np.abs(np.log(pred / y[te])).tolist())
        loo_med = float(np.median(loo))
        v1 = v1_ref.get((b, kern), float('nan'))
        # 选中形态的全量系数(展示用)
        if pickA >= pickB:
            coef = nnls(XA, y); form = 'lin'; desc = f'[1, {coef[1]:.1f}, {coef[2]:.1f}, {coef[3]:.1f}]'
        else:
            coef = np.linalg.lstsq(XB, lny, rcond=None)[0]; form = 'log'
            desc = f'b=[{coef[0]:.1f}, lnF {coef[1]:+.2f}, lnC {coef[2]:+.2f}, lnE {coef[3]:+.2f}]'
        flag = '✓' if loo_med <= 0.15 else ('△' if loo_med <= 0.30 else '✗')
        results.append(dict(bin=b, kern=kern, n_mats=len(mats), form=form,
                            v1_loo=round(v1, 4), v4_loo=round(loo_med, 4),
                            pick_lin=pickA, pick_log=pickB,
                            # 系数落盘(路由器消费):lin=[1,flop,cw,est];log=ln 空间 b0..b3 + smearing 均值校正
                            c0=round(float(coef[0]), 4), c1=round(float(coef[1]), 6),
                            c2=round(float(coef[2]), 6), c3=round(float(coef[3]), 6),
                            smearing=(round(float(np.mean(np.exp(lny - XB @ coef))), 4) if form == 'log' else 1.0)))
        print(f'bin{b} {kern:4s} {len(mats):>4}   {v1:>7.3f}{"" :<1}{loo_med:>7.3f} {flag}  '
              f'A={pickA:>2} B={pickB:>2}   {form}: {desc}')
    with open('compare/batch437/n7_fit4.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader(); w.writerows(results)
    n_pass = sum(1 for r in results if r['v4_loo'] <= 0.15)
    n_obs = sum(1 for r in results if r['v4_loo'] <= 0.30) - n_pass
    print(f'\n{len(results)} 格 → n7_fit4.csv;过线={n_pass},观察={n_obs},判死={len(results)-n_pass-n_obs}')
    print('(v1:过 9/判死 1;v3:过 4/观察 6/判死 0)')


if __name__ == '__main__':
    main()
