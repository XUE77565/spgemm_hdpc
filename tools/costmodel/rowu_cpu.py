#!/usr/bin/env python3
"""rowu_cpu.py —— 从 mtx 在 CPU 上精确算每行的 U(唯一列数)/maxbl/列重数结构(零 GPU)。

C = A·A,A = file ∪ file^T(去重对称化;与 DUMP_ROUTING 的 a_len/flop 逐行核对 4000/4000)。
每行 i:U_i = |∪_{k∈A_i} cols(A_k)|;maxbl_i = max_k L_k;Σm² = Σ_j m_ij²(同列重数平方和,
= 同槽 SMEM 原子并发度的代理量);max_m = max_j m_ij。
输出:<out>/<mat>.npz {U, maxbl, sum_m2, max_m}(int32/int64),与 /tmp/sigdump/<mat>.bin 的行序一致。
用法:nice -n 19 python3 -I tools/costmodel/rowu_cpu.py [out_dir] [mat ...]
      不给 mat 时扫 DUMP_ROUTING 目录,按 Σflop 升序(小的先出)。
"""
import os, sys, struct, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from symcsr import sym_csr  # noqa: E402

DATA = os.path.expanduser('~/spgemm-challenge/data')
DUMP = '/tmp/sigdump'
CHUNK = 40_000_000   # 每块最多乘积数(内存 ~1GB)


def find_mtx(mat):
    for sub in ('ocean/square', 'first100', 'flex142', 'train_disp', 'synth_disp'):
        p = f'{DATA}/{sub}/{mat}.mtx'
        if os.path.exists(p):
            return p
    return None


def row_stats(n, rp, ci, chunk=CHUNK):
    L = np.diff(rp).astype(np.int64)
    F = np.bincount(np.repeat(np.arange(n, dtype=np.int64), L), weights=L[ci], minlength=n).astype(np.int64)   # 每行乘积数
    U = np.zeros(n, np.int64); maxbl = np.zeros(n, np.int32)
    sum_m2 = np.zeros(n, np.int64); max_m = np.zeros(n, np.int32)
    cumF = np.concatenate([[0], np.cumsum(F)])
    i0 = 0
    while i0 < n:
        # 取一段行,使 Σflop ≤ chunk(至少一行)
        i1 = int(np.searchsorted(cumF, cumF[i0] + chunk, side='right') - 1)
        i1 = max(min(i1, n), i0 + 1)
        # A 侧条目扁平化
        a_rowid = np.repeat(np.arange(i0, i1, dtype=np.int64), L[i0:i1])
        a_cols = ci[rp[i0]:rp[i1]].astype(np.int64)
        if len(a_cols):
            np.maximum.at(maxbl, a_rowid, L[a_cols].astype(np.int32))
        Lk = L[a_cols]; total = int(Lk.sum())
        if total == 0:
            i0 = i1; continue
        starts = rp[a_cols]; csum = np.concatenate([[0], np.cumsum(Lk)[:-1]])
        off = np.arange(total, dtype=np.int64) - np.repeat(csum, Lk)
        prod_col = ci[np.repeat(starts, Lk) + off].astype(np.int64)
        prod_row = np.repeat(a_rowid, Lk)
        key = prod_row * n + prod_col
        key.sort()
        uk, cnt = np.unique(key, return_counts=True)
        urow = uk // n
        np.add.at(U, urow, 1)
        np.add.at(sum_m2, urow, cnt.astype(np.int64) ** 2)
        np.maximum.at(max_m, urow, cnt.astype(np.int32))
        i0 = i1
    return U, maxbl, sum_m2, max_m


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/sigdump_u'
    os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2:
        mats = sys.argv[2:]
    else:
        mats = []
        for fn in os.listdir(DUMP):
            if fn.endswith('.bin'):
                with open(f'{DUMP}/{fn}', 'rb') as f:
                    n, _ = struct.unpack('<ii', f.read(8)); f.seek(2 * 4 * n, 1)
                    mats.append((sum(struct.unpack(f'<{n}i', f.read(4 * n))), fn[:-4]))
        mats = [m for _, m in sorted(mats)]
    for mat in mats:
        t = time.time(); dst = f'{out}/{mat}.npz'
        if os.path.exists(dst):
            continue
        p = find_mtx(mat)
        if not p:
            print(f'{mat}: mtx not found', flush=True); continue
        try:
            with open(f'{DUMP}/{mat}.bin', 'rb') as f:
                N, _ = struct.unpack('<ii', f.read(8))
            n, rp, ci = sym_csr(p)
            if N != n:
                print(f'{mat}: SKIP dump A_rows={N} != mtx n={n}', flush=True); continue
            U, maxbl, sum_m2, max_m = row_stats(n, rp, ci)
        except Exception as e:   # 单阵失败不拖垮全库:记录后继续
            print(f'{mat}: FAIL {type(e).__name__}: {e} (mtx={p})', flush=True); continue
        # 核对:flop_i == Σ L[k]
        with open(f'{DUMP}/{mat}.bin', 'rb') as f:
            N, _ = struct.unpack('<ii', f.read(8)); arrs = [np.frombuffer(f.read(4 * N), dtype='<i4').copy() for _ in range(5)]
        L = np.diff(rp); flop = arrs[2]
        idx = np.linspace(0, n - 1, min(n, 500)).astype(int)
        fchk = np.array([L[ci[rp[i]:rp[i + 1]]].sum() for i in idx])
        ok = int((fchk == flop[idx]).sum())
        np.savez(dst, U=U.astype(np.int32), maxbl=maxbl, sum_m2=sum_m2.astype(np.int64), max_m=max_m)
        print(f'{mat}: n={n} ΣF={int(flop.sum())/1e6:.1f}M ΣU={U.sum()/1e6:.1f}M dup={flop.sum()/max(U.sum(),1):.2f} '
              f'flop核对={ok}/{len(idx)} {time.time()-t:.1f}s', flush=True)


if __name__ == '__main__':
    main()
