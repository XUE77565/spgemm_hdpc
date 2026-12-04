#!/usr/bin/env python3
"""gen_synthv3.py —— qa-025 N6 规则网格(答(二)泄漏裁定 + 用户采纳;答(三)提前生成)。

坐标只出自源码常数,不取任何 428 特征:
  bin ∈ {4,5,7,8,9};est_t = bin 的 est 桶几何中点(桶边界=定谳边界的确定性分桶);
  dup = flop/est_t ∈ {1.5, 4, 16, 64}(答二规格);flop = est_t × dup;
  span = BMW[bin]×32 × {1/8, 1/2, 0.98}(相对位图预算;答二规格);
  a_len = WARP_SIZE×{1,4,16,64} = {32,128,512,2048}(对数等距,源码常数基);
  P(列池) = est_t/1.8(使 est=min(1.8P, flop)=est_t;dup 全档统一式);
  L(重行长) = flop/a_len,有效格条件 4 ≤ L ≤ P(否则跳过——高 dup 需长 a_len)。
答(三)加两样:
  ① bin7-9 的 flop/HT ∈ {1,1.5,2,3,5,8} 加密(HT=bm2_ht_for_bin;flop=HT×r,坐标出自 FX2=1.31 邻域);
  ② 成对格:同靶行,每对只换一样——(i) 同 bin 有无另一批重行;(ii) 重行列取不取自列池。
规模轴:每 bin 两格,靶行数 {512, 32768}(跨 132×B 槽数);种子:每格 2 个。
混合阵:3 阵(两 bin 格拼接)+ 1 阵(现役门把同 bin 劈开:flop 梯跨 FX 帽)。
输出:data/synth_v3/<tag>.mtx + .feat.csv + cells.csv(格表,供外部模型审)。用法同 v2.1。
"""
import os
import numpy as np
import scipy.sparse as sp
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "data" / "synth_v3"
SEED = 20261205
EST_EDGES = {4: (172, 341), 5: (342, 683), 7: (1366, 2731), 8: (2732, 8191), 9: (8193, 16374)}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
HTS = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
ALEN = [32, 128, 512, 2048]


def build(Lp, L, w, naggr=8192, pool=0, seed=0, hv_extra=None, hv_pool=True):
    """v2.1 同构;hv_extra=[(Lh,nh)] 追加另一批重行(成对格 (i));hv_pool=False 时该批不取列池。"""
    rng = np.random.default_rng(seed)
    h = max(2 * Lp, 1024)
    parts, cursor = [], 0
    def mk_rows(lens, cols_pool):
        nonlocal cursor
        idx = []
        pos = None
        if cols_pool and pool > 0:
            pos = np.sort(rng.choice(w, size=min(pool, w), replace=False))
        for m in lens:
            if pos is not None:
                idx.append(pos[rng.choice(len(pos), size=int(m), replace=False)])
            else:
                idx.append(rng.choice(w, size=int(m), replace=False))
        n_r = len(lens)
        indptr = np.concatenate([[0], np.cumsum(lens)]).astype(np.int32)
        return sp.csr_matrix((rng.uniform(.5, 1.5, int(indptr[-1])),
                              np.concatenate(idx).astype(np.int32), indptr), shape=(n_r, w))
    lens_main = np.full(h, L, dtype=np.int64)
    A_main = mk_rows(lens_main, True)
    parts.append((A_main, cursor)); cursor += A_main.shape[0]
    if hv_extra:
        for Lh, nh in hv_extra:
            A_x = mk_rows(np.full(nh, Lh, dtype=np.int64), hv_pool)
            parts.append((A_x, cursor)); cursor += A_x.shape[0]
    naggr_eff = naggr
    ai = np.empty((naggr_eff, Lp), dtype=np.int32)
    for c0 in range(0, naggr_eff, 256):
        k = min(256, naggr_eff - c0)
        ai[c0:c0 + k] = np.argpartition(rng.random((k, h)), Lp, axis=1)[:, :Lp]
    n = max(w, cursor + naggr_eff)
    blocks = []
    for A_p, off in parts:
        blocks.append(A_p)
    A_top = sp.vstack(blocks, format='csr') if len(blocks) > 1 else blocks[0]
    aggr = sp.csr_matrix((rng.uniform(.5, 1.5, naggr_eff * Lp), ai.ravel(),
                          np.arange(0, naggr_eff * Lp + 1, Lp, dtype=np.int64)), shape=(naggr_eff, w))
    A_full = sp.vstack([A_top, aggr], format='csr')
    A_full.resize(n, n) if A_full.shape[0] < n else None
    if A_full.shape[0] < n:
        A_full = sp.vstack([A_full, sp.csr_matrix((n - A_full.shape[0], n))], format='csr')
    A_full.sort_indices()
    return A_full, np.stack([np.full(naggr_eff, Lp)], axis=1)


def save_mtx(A, path):
    n, nnz = A.shape[0], A.nnz
    coo = A.tocoo(); order = np.argsort(coo.row, kind='stable')
    rows, cols, vals = coo.row[order], coo.col[order], coo.data[order]
    with open(path, 'w') as f:
        f.write("%%MatrixMarket matrix coordinate real general\n")
        f.write(f"% synthv3 rule grid\n{n} {n} {nnz}\n")
        buf = []
        for i in range(nnz):
            buf.append(f"{rows[i]+1} {cols[i]+1} {vals[i]:.6g}")
            if len(buf) >= 200000:
                f.write("\n".join(buf) + "\n"); buf = []
        if buf: f.write("\n".join(buf) + "\n")
    return n, nnz


def cells():
    C = []
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]
        est_t = int(round((lo * hi) ** 0.5))
        for dup in (1.5, 4, 16, 64):
            for sr, tag_s in ((0.5, 'h'), (0.98, 'e')):
                flop = int(est_t * dup)
                w = int(BMW[b] * 32 * sr)
                P = int(est_t / 1.8)
                for al in ALEN:
                    L = flop // al
                    if 4 <= L <= P:
                        C.append((f"R_b{b}d{dup:g}{tag_s}a{al}", al, L, w, dict(pool=P)))
                        break               # 每格取一个有效 a_len(小者优先)
    # bin7-9 flop/HT 加密(答三 ①)
    for b in (7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        for r in (1, 1.5, 2, 3, 5, 8):
            flop = int(HTS[b] * r)
            w = int(BMW[b] * 32 * 0.5)
            for al in ALEN:
                L = flop // al
                if 4 <= L <= P:
                    C.append((f"Q_b{b}r{r:g}", al, L, w, dict(pool=P)))
                    break
    # 成对格(答三 ②):基格 = bin8 dup16 half
    lo, hi = EST_EDGES[8]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t // 1.8 * 1.8 / 1.8) or int(est_t / 1.8)
    P = int(est_t / 1.8)
    flop = int(est_t * 16); w = int(BMW[8] * 32 * 0.5)
    al = 512; L = flop // al
    C += [(f"P0_b8", al, L, w, dict(pool=P)),
          ("P1_b8", al, L, w, dict(pool=P, hv_extra=[(L * 4, 4096)])),          # 同 bin 另一批重行
          ("P2_b8", al, L, w, dict(pool=P, hv_extra=[(L * 4, 4096)], hv_pool=False))]  # 那批不取列池
    # 规模轴:每 bin 两格,靶行 512 / 32768
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        flop = int(est_t * 16); w = int(BMW[b] * 32 * 0.5)
        for al in ALEN:
            L = flop // al
            if 4 <= L <= P:
                for nr, tagn in ((512, 's'), (32768, 'l')):
                    C.append((f"S_b{b}{tagn}", al, L, w, dict(pool=P, naggr=nr)))
                break
    return C


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tbl = []
    for i, (tag, Lp, L, w, kw) in enumerate(cells(), 1):
        path = OUT / f"synv3_{tag}.mtx"
        if not (path.exists() and path.stat().st_size > 0):
            for seed in (0, 1):   # 每格 2 种子(答二 N6.3)
                A, feat = build(Lp, L, w, seed=SEED + i * 10 + seed, **kw)
                if A.nnz > 25_000_000:
                    print(f'[{i}] {tag} seed{seed} nnz={A.nnz} 超限,跳'); continue
                suff = '' if seed == 0 else f'.s{seed}'
                n, nnz = save_mtx(A, str(path).replace('.mtx', f'{suff}.mtx'))
        tbl.append((tag, Lp, L, w, kw.get('pool', 0), kw.get('naggr', 8192),
                    str(kw.get('hv_extra', '')), kw.get('hv_pool', True)))
    with open(OUT / 'cells.csv', 'w') as f:
        f.write('tag,a_len,L,span,pool,naggr,hv_extra,hv_pool\n')
        for r in tbl: f.write(','.join(map(str, r)) + '\n')
    print(f'{len(tbl)} 格 × 2 种子 → {OUT}')


if __name__ == '__main__':
    main()
