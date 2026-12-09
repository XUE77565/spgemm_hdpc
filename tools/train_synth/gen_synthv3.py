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


def build(Lp, L, w, naggr=8192, pool=0, seed=0, hv_extra=None, hv_pool=True, pure_b=False):
    """v2.1 同构;hv_extra=[(Lh,nh)] 追加另一批重行(成对格 (i));hv_pool=False 时该批不取列池。
    pure_b=True(答四 §二 L701 / 答五 §四.4):重行纯 B 行——重行列号从非空行数之后起(指向空行),
    自身乘积为 0,不落 HH bin,只当 B 侧内容;靶行(聚合行)列仍指向重行,est/flop 不变。"""
    rng = np.random.default_rng(seed)
    h = max(2 * Lp, 1024)
    n_nz = h + (sum(nh for _, nh in hv_extra) if hv_extra else 0) + naggr   # 非空行总数
    W2 = w + n_nz if pure_b else w            # pure_b:列域右移 n_nz,重行落在空行区
    shift = n_nz if pure_b else 0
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
        cols = np.concatenate(idx).astype(np.int64) + shift
        return sp.csr_matrix((rng.uniform(.5, 1.5, int(indptr[-1])),
                              cols.astype(np.int32), indptr), shape=(n_r, W2))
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
    n = max(W2, cursor + naggr_eff)
    blocks = []
    for A_p, off in parts:
        blocks.append(A_p)
    A_top = sp.vstack(blocks, format='csr') if len(blocks) > 1 else blocks[0]
    aggr = sp.csr_matrix((rng.uniform(.5, 1.5, naggr_eff * Lp), ai.ravel(),
                          np.arange(0, naggr_eff * Lp + 1, Lp, dtype=np.int64)), shape=(naggr_eff, W2))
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
    # 规模轴:每 bin 两格,靶行 512 / 32768(旧 S_*,已采,重行旧语义,件不动)
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        flop = int(est_t * 16); w = int(BMW[b] * 32 * 0.5)
        for al in ALEN:
            L = flop // al
            if 4 <= L <= P:
                for nr, tagn in ((512, 's'), (32768, 'l')):
                    C.append((f"S_b{b}{tagn}", al, L, w, dict(pool=P, naggr=nr)))
                break
    # 规模格 v2(答五 §四.4 重生成,12-06 用户批):四档 {64,512,4096,32768} × 5 bin,
    # 重行纯 B 行(pure_b,答四 L701:列号从非空行数之后起);新 tag S2_* 与旧 S_* 并存。
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        flop = int(est_t * 16); w = int(BMW[b] * 32 * 0.5)
        for al in ALEN:
            L = flop // al
            if 4 <= L <= P:
                for nr in (64, 512, 4096, 32768):
                    C.append((f"S2_b{b}_{nr}", al, L, w, dict(pool=P, naggr=nr, pure_b=True)))
                break
    # 过渡区格(答六 §四补,12-07 用户批):靶行数 = 114×哈希块数×{1.25,1.5,2,3},落 1–2 倍槽数;
    # bin9 两遍式槽数是哈希两倍,再加 ×4、×6。同 S2 规格(pure_b),小件。
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        flop = int(est_t * 16); w = int(BMW[b] * 32 * 0.5)
        mult = [1.25, 1.5, 2, 3] + ([4, 6] if b == 9 else [])
        for al in ALEN:
            L = flop // al
            if 4 <= L <= P:
                for m_ in mult:
                    nr = int(round(114 * {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}[b] * m_))
                    C.append((f"T_b{b}_{nr}", al, L, w, dict(pool=P, naggr=nr, pure_b=True)))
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
                    str(kw.get('hv_extra', '')), kw.get('hv_pool', True), kw.get('pure_b', False)))
    with open(OUT / 'cells.csv', 'w') as f:
        f.write('tag,a_len,L,span,pool,naggr,hv_extra,hv_pool,pure_b\n')
        for r in tbl: f.write(','.join(map(str, r)) + '\n')
    print(f'{len(tbl)} 格 × 2 种子 → {OUT}')


if __name__ == '__main__':
    main()


# ── 混合阵(答三 N6.2):两 bin 格拼一阵 ×3 + 现役门劈同 bin 一阵 ──
def build_multi(cell_specs, seed=0):
    """cell_specs = [(Lp, L, w, pool, naggr)];各格独立建重行+聚合行,列偏移拼接(块对角)。"""
    rng = np.random.default_rng(seed)
    total_w = sum(c[2] for c in cell_specs)
    parts, agg_feats, col_off, row_off = [], [], 0, 0
    for Lp, L, w, pool, naggr in cell_specs:
        h = max(2 * Lp, 1024)
        pos = np.sort(rng.choice(w, size=min(pool, w), replace=False)) if pool > 0 else None
        lens = np.full(h, L, dtype=np.int64)
        idx = []
        for m in lens:
            src = pos[rng.choice(len(pos), size=int(m), replace=False)] if pos is not None \
                else rng.choice(w, size=int(m), replace=False)
            idx.append(src + col_off)
        hv = np.concatenate(idx).astype(np.int32)
        hp = np.concatenate([[0], np.cumsum(lens)]).astype(np.int32)
        ai = np.empty((naggr, Lp), dtype=np.int32)
        for c0 in range(0, naggr, 256):
            k = min(256, naggr - c0)
            ai[c0:c0 + k] = np.argpartition(rng.random((k, h)), Lp, axis=1)[:, :Lp]
        indptr = np.concatenate([hp, hp[-1] + np.arange(Lp, naggr * Lp + 1, Lp, dtype=np.int64)]).astype(np.int32)   # 答五 §五回执:从 Lp 起,聚合行满 8192(旧版首行空、8191;MX 阵不重生成,下次生效)
        indices = np.concatenate([hv, ai.ravel().astype(np.int32) + row_off])   # 修:行偏移(原指向第1格重行)
        parts.append(sp.csr_matrix((rng.uniform(.5, 1.5, len(indices)), indices, indptr), shape=(h + naggr, total_w)))
        agg_feats.append(np.full(naggr, Lp))
        col_off += w
        row_off += h + naggr
    n_r = sum(P_.shape[0] for P_ in parts); n = max(n_r, total_w)
    A = sp.vstack(parts, format='csr')
    if n > A.shape[0]:
        A = sp.vstack([A, sp.csr_matrix((n - A.shape[0], total_w))], format='csr')
    A.sort_indices()
    return A, np.concatenate(agg_feats)


def gen_mixed():
    EST = {b: int(round(lo * hi) ** .5) for b, (lo, hi) in EST_EDGES.items()}
    P = {b: int(EST[b] / 1.8) for b in EST}
    def cell(b, dup=16, sr=.5, naggr=8192):
        flop = int(EST[b] * dup); w = int(BMW[b] * 32 * sr); pool = P[b]
        for al in ALEN:
            L = flop // al
            if 4 <= L <= pool: return (al, L, w, pool, naggr)
        return None
    specs = {
        'MX1_b4b8': [cell(4), cell(8)],
        'MX2_b7b9': [cell(7), cell(9)],
        'MX3_b5b8': [cell(5, sr=.98), cell(8, dup=64)],
        # 门劈阵:同 bin8 两组同特征聚合行,flop 跨 FX2=1.31 帽(HT×0.9 过帽走两遍式 / HT×4.7 不过走哈希)
    }
    # MX4:bin8 两组不同 L 的重行 → 聚合行 flop = Lp×L 分别 ≈ HT×0.9 与 HT×4.7
    Lp = 512
    L_lo, L_hi = int(HTS[8] * 0.9 / Lp), int(HTS[8] * 4.7 / Lp)
    w8, pool8 = int(BMW[8] * 32 * .5), P[8]
    specs['MX4_split'] = [(Lp, L_lo, w8, pool8, 8192), (Lp, L_hi, w8, pool8, 8192)]
    out = []
    for tag, cs in specs.items():
        cs = [c for c in cs if c]
        A, feat = build_multi(cs, seed=SEED + 999)
        n, nnz = save_mtx(A, str(OUT / f'synv3_{tag}.mtx'))
        out.append((tag, nnz))
        print(f'{tag}: n={n} nnz={nnz}')
    return out


# ═══ v3.1 三轴铺开(答十五§六;独立函数,不改原 cells()) ═══
def cells_v31():
    """v3.1:est 三档(p=1/4,1/2,3/4)+ span 三档(1/8,1/2,0.98)+ 最大 a_len 档。
    与原 cells() 并存;主格 R 族扩为 est×dup×span×a_len_min/max;规模格 S2/T 不动。"""
    C = []
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]
        est_list = [int(round(lo * (hi / lo) ** pp)) for pp in (0.25, 0.5, 0.75)]
        for ei, est_t in enumerate(est_list):
            P = int(est_t / 1.8)
            for dup in (1.5, 4, 16, 64):
                flop = int(est_t * dup)
                for sr, tag_s in ((0.125, 'q'), (0.5, 'h'), (0.98, 'e')):
                    w = int(BMW[b] * 32 * sr)
                    # 最小有效 a_len
                    valid = [al for al in ALEN if 4 <= flop // al <= P]
                    if not valid:
                        continue
                    for al_tag, al in (('min', valid[0]), ('max', valid[-1])):
                        L = flop // al
                        if 4 <= L <= P:
                            C.append((f"V_b{b}e{ei}{tag_s}a{al}_{al}", al, L, w, dict(pool=P)))
    return C


def main_v31():
    OUT.mkdir(parents=True, exist_ok=True)
    tbl = []
    cs = cells_v31()
    print(f'v3.1 三轴格:{len(cs)} 格')
    for i, (tag, Lp, L, w, kw) in enumerate(cs, 1):
        path = OUT / f"synv3_{tag}.mtx"
        if not (path.exists() and path.stat().st_size > 0):
            for seed in (0, 1):
                A, feat = build(Lp, L, w, seed=SEED + 10000 + i * 10 + seed, **kw)
                if A.nnz > 25_000_000:
                    print(f'[{i}] {tag} seed{seed} nnz={A.nnz} 超限,跳'); continue
                suff = '' if seed == 0 else f'.s{seed}'
                n, nnz = save_mtx(A, str(path).replace('.mtx', f'{suff}.mtx'))
        tbl.append((tag, Lp, L, w, kw.get('pool', 0), 8192, '', True, True))
    with open(OUT / 'cells_v31.csv', 'w') as f:
        f.write('tag,a_len,L,span,pool,naggr,hv_extra,hv_pool,pure_b\n')
        for r in tbl:
            f.write(','.join(map(str, r)) + '\n')
    print(f'{len(tbl)} 格 × 2 种子 → {OUT}(cells_v31.csv)')
