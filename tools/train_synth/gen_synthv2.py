#!/usr/bin/env python3
"""gen_synthv2.py —— qa-025 R1 合成 v2:行级成本模型的特征空间网格矩阵(零 GPU 生成)。

背景(R0-f + 训练锚点实测,2026-12-04):
  训练账可竞争行 flop p50 ≤ 5.4K / span ≤ 17.8K / a_len ≤ 72;
  428 侧 b8(nd24k)flop 188K / span 65K / a_len 437,torso1 flop 1.8M / span 104K / a_len 2300——
  每轴差 40-300×。R2 的迁移验证必须把评测侧特征区补进训练池,否则模型 v2 在头肉区(b8=52% 可竞争
  flop)纯外推。**纪律注**:网格只按"bin 阶梯 + 训练锚点 + 轴范围"定义结构性覆盖;评测侧读数只用来
  证明"哪片区域需要覆盖",不用来拟合任何参数(待外部模型裁这个口径是否算泄漏)。

结构(两级,A=B,C=A·A):
  重行(heavy)h 条:各 L 个不同列,均匀撒在窗口 [0,w) —— 决定 B 侧行长 L 与列范围 w;
  聚合行(aggregator)naggr 条:各 L' 个不同列,全部指向重行 —— 这些是标定靶行:
    a_len = L',flop = L'×L(精确),span = 重行列的范围 ≈ w×(1−2/(L'·L+1))。
  其余行空;n = max(w, h+naggr)。矩阵级 skew 大 → dispatch 走 hash 路径(syn_c1 同验)。

网格(flop×span×a_len 三元组):
  N 训练复制 5 格;W 评测洞插值 16 格(沿对角+离对角);S 普查压力 3 格(span 压 65536/131072/262144
  门阈,验证 legacy 判据在合成件上的保真);O 热点碰撞 2 格(小重行池 → C 高重复率);V 规模轴 3 格。
  每格一矩阵(干净归因);σ 变体 2 格(重行长对数正态 → flop 方差)。
输出:data/synth_v2/<tag>.mtx + <tag>.feat.csv(聚合行 a_len/flop/span,生成侧精确值)+
  coverage.csv(格点 × 实测特征中位)+ stdout 汇总。确定性 seed。nnz ≤ 25M/阵。
用法:python3 -I tools/train_synth/gen_synthv2.py
"""
import os
import numpy as np
import scipy.sparse as sp
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "data" / "synth_v2"
SEED = 20261204
MAX_NNZ = 25_000_000
NAGGR = 8192


def build_matrix(Lp, L, w, naggr=NAGGR, h_min=0, sigma=0.0, seed=0, pool=0):
    """Lp=聚合行长(a_len),L=重行长(flop/a_len),w=窗口(span),pool=列池大小 P。
    P>0:重行列从固定 P 个池位(均匀撒 [0,w))抽 → 聚合行 distinct≈P,est≈min(1.8P, flop)
    (est 语义 2026-12-04 S2 定谳:mh_merge 出口 min(raw_E×1.8, flop);bin 按 est 分桶)。
    P=0:重行列直接均匀撒 [0,w)(近无重复,distinct≈min(flop,w))。"""
    rng = np.random.default_rng(seed)
    h = max(2 * Lp, h_min, 1024)
    n = max(w, h + naggr)
    # 重行:L 个不同列;σ>0 时行长对数正态(再各自取不同列)
    lens = np.full(h, L, dtype=np.int64)
    if sigma > 0:
        lens = np.maximum(np.round(np.exp(rng.normal(np.log(L), sigma, h))).astype(np.int64), 4)
        lens = np.minimum(lens, (pool if pool > 0 else w // 2))   # 行长不得超抽样域(池位/窗口)
    if pool > 0:
        pos = np.sort(rng.choice(w, size=min(pool, w), replace=False))
        hv_off = [pos[rng.choice(len(pos), size=int(m), replace=False)] for m in lens]
    else:
        hv_off = [rng.choice(w, size=int(m), replace=False) for m in lens]
    hv = np.concatenate(hv_off).astype(np.int32)
    hp = np.zeros(h + 1, dtype=np.int64)
    np.cumsum(lens, out=hp[1:])
    # 聚合行:每行 Lp 个不同重行下标(行内不重复,行间可重复)——分块 argpartition 均匀无放回采样
    ai = np.empty((naggr, Lp), dtype=np.int32)
    for c0 in range(0, naggr, 256):
        k = min(256, naggr - c0)
        ai[c0:c0 + k] = np.argpartition(rng.random((k, h)), Lp, axis=1)[:, :Lp]
    ap = np.arange(0, naggr * Lp + 1, Lp, dtype=np.int64)
    # 拼 CSR:重行块 + 聚合块(聚合行列值=重行下标,落在 [0,h))
    indptr = np.concatenate([hp, hp[-1] + ap[1:]]).astype(np.int32)
    if len(indptr) < n + 1:   # 尾部空行垫满
        indptr = np.concatenate([indptr, np.full(n + 1 - len(indptr), indptr[-1], dtype=np.int32)])
    indices = np.concatenate([hv, ai.ravel()])
    data = rng.uniform(0.5, 1.5, len(indices))
    A = sp.csr_matrix((data, indices, indptr), shape=(n, n))
    A.sort_indices()
    # 聚合行特征(生成侧真值):flop=Σ 所指重行长;span=所指重行列的范围
    lens_full = np.zeros(n, dtype=np.int64)
    lens_full[:h] = lens
    aggr_flop = lens_full[ai].sum(axis=1)
    hv_colmin = np.array([c.min() for c in hv_off])
    hv_colmax = np.array([c.max() for c in hv_off])
    aggr_span = hv_colmax[ai].max(axis=1) - hv_colmin[ai].min(axis=1) + 1
    return A, np.stack([np.full(naggr, Lp), aggr_flop, aggr_span], axis=1)


def save_mtx(A, path):
    n, nnz = A.shape[0], A.nnz
    coo = A.tocoo()
    order = np.argsort(coo.row, kind="stable")
    rows, cols, vals = coo.row[order], coo.col[order], coo.data[order]
    with open(path, "w") as f:
        f.write("%%MatrixMarket matrix coordinate real general\n")
        f.write(f"% synthv2 row-level costmodel grid\n{n} {n} {nnz}\n")
        buf = []
        for i in range(nnz):
            buf.append(f"{rows[i]+1} {cols[i]+1} {vals[i]:.6g}")
            if len(buf) >= 200000:
                f.write("\n".join(buf) + "\n"); buf = []
        if buf:
            f.write("\n".join(buf) + "\n")
    return n, nnz


# 格点:(tag, Lp=a_len, L=flop/a_len, w=span_target, kwargs)
def cells():
    C = []
    # N:训练区复制(锚:bin4/5/7/9 训练 p50)
    C += [("N1", 21, 33, 1217, {}), ("N2", 9, 26, 470, {}), ("N3", 38, 38, 11811, {}),
          ("N4", 28, 34, 4959, {}), ("N5", 72, 47, 17755, {})]
    # W:评测洞插值(flop × span 对角 + 离对角;a_len 从 21 到 2300)
    C += [("W1", 72, 278, 12000, {}), ("W2", 21, 238, 2600, {}), ("W3", 236, 318, 49000, {}),
          ("W4", 437, 434, 65000, {}), ("W5", 437, 434, 104000, {}), ("W6", 2300, 783, 104000, {}),
          ("W7", 2300, 783, 65000, {}), ("W8", 236, 852, 65000, {}), ("W9", 236, 2542, 104000, {}),
          ("W10", 72, 1042, 49000, {}), ("W11", 437, 1373, 104000, {}), ("W12", 21, 238, 49000, {}),
          ("W13", 2300, 26, 49000, {}), ("W14", 72, 69, 12000, {}), ("W15", 236, 212, 2600, {}),
          ("W16", 437, 22, 65000, {})]
    # S:普查压力(span 压 gated 阈:bin8→131072,bin9→262144;池化后同 est 落 bin8/9)
    C += [("S2p", 437, 434, 140000, {"pool": 2840}), ("S3c", 437, 434, 270000, {"pool": 3222})]
    # ── v2.2(2026-12-04 晚,(dup,cw) 平面补洞):LOO 失败角 = 真阵全在 (dup~1.2, cw≤600)、
    #    W 格在 (dup 37+, cw 2031),中间带无支撑 → 线性拟合外推爆炸(W13p 曾预测负周期)。
    #    M 系 = dup 梯 × cw 梯中间带 8 格。dup=flop/est(在线特征 flop,est,cw 都可算)。
    C += [("M1", 437, 434, 19200, {"pool": 2840}),     # dup37, cw600(窄 span 高 dup)
          ("M2", 64, 300, 32000, {"pool": 4000}),      # dup1.9, cw1000
          ("M3", 72, 180, 12000, {"pool": 1800}),      # dup4, cw375(补 W14p 邻域)
          ("M4", 230, 560, 65000, {"pool": 8000}),     # dup9, cw2031 宽
          ("M5", 437, 22, 65000, {"pool": 5000}),      # dup1.5, cw2031(W16p 独立复刻,噪声对照)
          ("M6", 437, 434, 32000, {"pool": 2840}),     # dup37, cw1000
          ("M7", 72, 300, 12000, {"pool": 8000}),      # dup1.5, cw375
          ("M8", 236, 250, 19200, {"pool": 6500})]     # dup5, cw600
    # ── v2.1(2026-12-04 S2 定谳后重设计):est=min(1.8×distinct, flop) 且 bin 按 est 分桶;
    #    高 flop 格必须池化(P=est_t/1.8)才落 bin4-9。宽行高 flop 格全重出。
    C += [("W4p", 437, 434, 65000, {"pool": 2840}),      # bin8 est~5.1K(nd24k 锚)
          ("W5p", 437, 434, 104000, {"pool": 3200}),     # bin8,torso 量级 span
          ("W6p", 2300, 783, 104000, {"pool": 3222}),    # bin8/9 边,torso1 锚(flop 1.8M)
          ("W7p", 2300, 783, 65000, {"pool": 3222}),     # 同上,窄 span
          ("W8p", 236, 852, 65000, {"pool": 4444}),      # bin8 上沿
          ("W9p", 236, 2542, 104000, {"pool": 6667}),    # bin9
          ("W10p", 72, 1042, 49000, {"pool": 2778}),     # bin8,细 a_len
          ("W11p", 437, 1373, 104000, {"pool": 6667}),   # bin9,flop 600K
          ("W12p", 2300, 26, 49000, {"pool": 3889}),     # bin8,大 a_len 低 flop/a_len
          ("W13p", 21, 238, 49000, {"pool": 2100}),      # bin8,细 a_len 宽 span
          ("W14p", 72, 278, 12000, {"pool": 1000}),      # bin7
          ("W15p", 236, 318, 49000, {"pool": 2778}),     # bin8
          ("W16p", 437, 22, 65000, {"pool": 5341}),      # bin9,低 flop
          ("W17p", 437, 434, 65000, {"pool": 1500}),     # P 梯:est~2.7K bin7
          ("W18p", 437, 434, 65000, {"pool": 4500}),     # P 梯:est~8.1K bin8 顶
          ("V1p", 437, 434, 65000, {"pool": 2840, "h_min": 2048}),
          ("V2p", 437, 434, 65000, {"pool": 2840, "h_min": 16384}),
          ("V3p", 437, 434, 65000, {"pool": 2840, "h_min": 65536}),
          ("X1p", 437, 434, 65000, {"pool": 2840, "sigma": 0.6}),
          ("X2p", 2300, 783, 104000, {"pool": 3222, "sigma": 1.0})]
    # O:热点碰撞(小重行池 → C 内高重复)
    C += [("O1", 236, 318, 49000, {"h_min": 512}), ("O2", 437, 434, 65000, {"h_min": 256})]
    # V:规模轴(同格不同 h → 占用/矩阵规模变化)
    C += [("V1", 437, 434, 65000, {"h_min": 2048}), ("V2", 437, 434, 65000, {"h_min": 16384}),
          ("V3", 437, 434, 65000, {"h_min": 65536})]
    # σ 变体:重行长方差 → 同格 flop 方差
    C += [("X1", 437, 434, 65000, {"sigma": 0.6}), ("X2", 2300, 783, 104000, {"sigma": 1.0})]
    return C


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cov = []
    for i, (tag, Lp, L, w, kw) in enumerate(cells(), 1):
        path = OUT / f"synv2_{tag}.mtx"
        if not (path.exists() and path.stat().st_size > 0):
            A, feat = build_matrix(Lp, L, w, seed=SEED + i, **kw)
            if A.nnz > MAX_NNZ:
                print(f"[{i}] {tag} nnz={A.nnz} 超限,跳过"); continue
            n, nnz = save_mtx(A, path)
            np.savetxt(OUT / f"synv2_{tag}.feat.csv", feat, fmt="%d,%d,%d",
                       header="a_len,flop,span", comments="")
        else:
            feat = np.loadtxt(OUT / f"synv2_{tag}.feat.csv", delimiter=",", skiprows=1, dtype=np.int64)
        med = np.median(feat, axis=0).astype(int)
        cov.append((tag, Lp, L, w, *med, kw.get("h_min", "-"), kw.get("sigma", 0)))
        print(f"[{i:>2}] synv2_{tag}: a_len→{med[0]} flop→{med[1]}(靶{Lp*L}) span→{med[2]}(靶{w})")
    with open(OUT / "coverage.csv", "w") as f:
        f.write("tag,a_len_t,L_t,span_t,a_len,flop,span,h_min,sigma\n")
        for c in cov:
            f.write(",".join(map(str, c)) + "\n")
    F = np.array([c[5] for c in cov]); S = np.array([c[6] for c in cov]); A = np.array([c[4] for c in cov])
    print(f"\n{len(cov)} 阵;flop 覆盖 [{F.min()}, {F.max()}] span [{S.min()}, {S.max()}] a_len [{A.min()}, {A.max()}]")


if __name__ == "__main__":
    main()
