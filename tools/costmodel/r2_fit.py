#!/usr/bin/env python3
"""r2_fit.py —— qa-025 R2:行级成本模型 v2 拟合与 LOO 迁移验证(论文最硬图的数据源)。

模型(白盒先行,qa-025 §三):每臂一个线性成本式,bin 分系数——
  c_k(row) ≈ α_{k,b} + β_{k,b}·flop + γ_{k,b}·a_len + δ_{k,b}·cw(span 词数)
  在线可用特征:flop/est/span/a_len/bkid 全部在路由决策点已知(d_flop 由 sizing pass 先行算出,
  FX 门自己就在用它);col7(C 行真 nnz)是事后量,禁止入模。
拟合行 = 可竞争行(HH ∧ 两遍式两重复都真实执行 bit63 ∧ off 臂同期在账):
  c_hash 取 off 两重复均值,c_bm2 取 m2 两重复均值(高位掩后)。
验证:LOO 按阵(留一阵出,用其余阵拟合,预测留出阵的 G_model);
  G_model = Σ c_模型所选 / Σ min(c_hash, c_bm2)(oracle);对照 G(现役门) 与 G(常数=全两遍式)。
用法:python3 -I tools/costmodel/r2_fit.py <rt_dir> [mats.txt]
输出:系数表(stdout)+ LOO 逐阵 G 表 + 汇总;csv 落 compare/batch437/r2_fit_<dir名>.csv。

R² 低的不慌(2026-12-04 r0b 定谳):bin7 R²=0.2/0.06 的根因 = 特征退化 + 碰撞运气——circuit_3 的
5680 个 bin7 行 flop∈[2307,2329]/span 全等 12082,但 rt 差 1.5×;实际列值决定的哈希碰撞链
不在计数特征里,这部分方差原理上不可解释。路由裁判是 G 不是 R²:该区 bm2 赢 ~2×,均值预测
足够选对边(circuit_3 LOO G=1.0002 实证)。

特征消融(2026-12-04 r0b):去 a_len → LOO G 1.0110→1.0109,方向命中不变——flop/cw 已携带全部
信息,在线判点(hh_census_part_kernel,无 A_rp)不需要为 a_len 改签名。⚠ 窄行区结论:宽行区
(a_len 2300 vs flop 1.8M)共线性可能破,R1V2 落齐后重跑消融再冻结特征集。
"""
import os, sys, glob, math
import numpy as np

HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}


def load_rt(path):
    d = np.loadtxt(path, dtype=np.uint64)   # 整数精确(答三:float64 舍 bit63 到 2048 倍)
    if d.ndim == 1:
        d = d.reshape(1, -1)
    r = d[:, 6].copy()
    mk = r > 2**62
    d[:, 6] = np.where(mk, r - np.uint64(2**63), r)
    return d.astype(np.float64), mk


def load_mat(rtdir, m):
    dirs = rtdir.split(',')
    def hit(a, r):
        for d in dirs:
            p = f'{d}/{m}.{a}.{r}.rt'
            if os.path.exists(p) and os.path.getsize(p) > 0:
                return p
        return None
    fs = [hit(a, r) for a in ('off', 'm2') for r in (1, 2)]
    if any(f is None for f in fs):
        return None
    o1, _ = load_rt(fs[0]); o2, _ = load_rt(fs[1]); m1, k1 = load_rt(fs[2]); m2_, k2 = load_rt(fs[3])
    if not (len(o1) == len(o2) == len(m1) == len(m2_)):
        return None
    d = o1[:, [1, 2, 4, 8]]                      # a_len, flop, span, bkid
    hh = np.isin(d[:, 3].astype(int), list(HT))
    both = k1 & k2 & hh                           # 两重复都真实走两遍式的可竞争行
    if both.sum() < 30:
        return None
    return dict(feat=d, hh=hh, contested=both,
                c_h=(o1[:, 6] + o2[:, 6]) / 2, c_m=(m1[:, 6] + m2_[:, 6]) / 2)


def design(feat, b, rows):
    """行集 rows 上 bin b 的设计矩阵 [1, flop, a_len, cw]。"""
    a = feat[rows]
    cw = (a[:, 2].astype(np.int64) + 31) // 32
    return np.stack([np.ones(len(a)), a[:, 1], a[:, 0], cw], axis=1)


def fit_arm(mats, arm):
    """返回 {bin: (beta, r2, n)};arm='h'|'m'。"""
    out = {}
    for b in sorted(HT):
        Xs, ys = [], []
        for mt in mats:
            rows = mt['contested'] & (mt['feat'][:, 3].astype(int) == b)
            if rows.sum() < 10:
                continue
            Xs.append(design(mt['feat'], b, rows))
            ys.append(mt['c_h'][rows] if arm == 'h' else mt['c_m'][rows])
        if not Xs:
            continue
        X, y = np.vstack(Xs), np.concatenate(ys)
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        pred = X @ beta
        ss = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        out[b] = (beta, ss, len(y))
    return out


def predict(fit, feat, b, rows):
    if b not in fit:
        return None
    return design(feat, b, rows) @ fit[b][0]


def main():
    rtdir = sys.argv[1] if len(sys.argv) > 1 else '/tmp/r0b'
    mf = sys.argv[2] if len(sys.argv) > 2 else '/tmp/r0b_mats.txt'
    mats = [l.strip() for l in open(mf) if l.strip()]
    data = {}
    for m in mats:
        d = load_mat(rtdir, m)
        if d:
            data[m] = d
    names = sorted(data)
    print(f'{rtdir}:{len(names)}/{len(mats)} 阵入账;可竞争行中位 {int(np.median([data[m]["contested"].sum() for m in names]))}')
    # 全量拟合系数表
    allm = [data[m] for m in names]
    for arm, tag in (('h', 'hash_heavy'), ('m', 'hash_bm2')):
        fit = fit_arm(allm, arm)
        print(f'\n== {tag} 系数(全量) ==')
        for b, (beta, ss, n) in fit.items():
            print(f' bin{b}: n={n:6d} 截距={beta[0]:9.1f} flop×{beta[1]:8.3f} a_len×{beta[2]:8.1f} cw×{beta[3]:8.1f} R²={ss:.3f}')
    # LOO 按阵
    rows = []
    for m in names:
        tr = [data[x] for x in names if x != m]
        if not tr:
            continue
        fh, fm = fit_arm(tr, 'h'), fit_arm(tr, 'm')
        mt = data[m]
        cs = mt['contested']
        G_mod = G_ora_n = None
        preds_h, preds_m = [], []
        for b in sorted(HT):
            rb = cs & (mt['feat'][:, 3].astype(int) == b)
            if rb.sum() < 1:
                preds_h.append((rb, None)); preds_m.append((rb, None)); continue
            preds_h.append((rb, predict(fh, mt['feat'], b, rb)))
            preds_m.append((rb, predict(fm, mt['feat'], b, rb)))
        ph = np.full(len(mt['feat']), np.nan); pm = np.full(len(mt['feat']), np.nan)
        for rb, p in preds_h:
            if p is not None: ph[rb] = p
        for rb, p in preds_m:
            if p is not None: pm[rb] = p
        ok = cs & ~np.isnan(ph) & ~np.isnan(pm)
        if ok.sum() < 10:
            print(f'{m}:留出阵无可预测行'); continue
        pick_m = pm < ph                                   # 模型选两遍式
        c_model = np.where(pick_m, mt['c_m'], mt['c_h'])[ok]
        c_best = np.minimum(mt['c_m'], mt['c_h'])[ok]
        G_mod = c_model.sum() / max(c_best.sum(), 1)
        sign = (pick_m == (mt['c_m'] < mt['c_h']))[ok].mean()   # 方向命中率
        rows.append(dict(mat=m, n=int(ok.sum()), G=G_mod, sign=sign,
                         G_const=mt['c_m'][ok].sum() / max(c_best.sum(), 1)))
    if rows:
        gm = lambda k: math.exp(sum(math.log(r[k]) for r in rows) / len(rows))
        print(f"\n== LOO(按阵)==")
        for r in rows:
            print(f" {r['mat']:<12} n={r['n']:>6} G_model={r['G']:.4f} G_const={r['G_const']:.4f} 方向命中={r['sign']*100:.1f}%")
        print(f'\nGM:G_model={gm("G"):.4f}  G_const={gm("G_const"):.4f}  方向命中中位={np.median([r["sign"] for r in rows])*100:.1f}%')
        out = f'compare/batch437/r2_fit_{os.path.basename(rtdir.rstrip("/"))}.csv'
        with open(out, 'w') as f:
            f.write('mat,n,G_model,G_const,sign\n')
            for r in rows:
                f.write(f"{r['mat']},{r['n']},{r['G']:.4f},{r['G_const']:.4f},{r['sign']:.3f}\n")
        print(f'→ {out}')


if __name__ == '__main__':
    main()
