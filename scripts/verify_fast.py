#!/usr/bin/env/python3
"""verify_fast.py —— 官方校验 scripts/verify_sorted_truth.py 的向量化等价件(qa-021 B 层:nnz > 1e8 的 90 阵)。

判据与官方逐字相同,只是不用 Python 逐条目循环:
  真值 T = A @ A(scipy,对称阵自动镜像、重复项合并),sort_indices;
  转储按文件序读成三个数组(numpy 分块 fromstring,保持文件序,不排序);
  L1 每行列集合 == 真值(转储里值为 0 且真值无此位的条目按 benign 显式零软判——与官方同口径);
  L2 行内列序(文件序必须 == 自身排序);
  L3 配对后 rel = |got−want| / |want| > tol 记错行;另给归一口径 NERR = |got−want| / (|A|·|A|)_ij 的全局最大(官方 l3_diag 的 NERR_MAX)。
  判定:nnz 相同(差额全为 benign 显式零亦可)、L1 = 0、L2 = 0 为硬条件;L3 > 0 时看 NERR_MAX ≤ 1e-10 放行(输出 PASS(nerr))。
用法:python3 verify_fast.py <A.mtx> <C_dump.mtx|C.csr> [--tol 1e-9] [--chunk-mb 2048]   (.csr = ocean convert 的二进制,秒级读)
内存:三个数组 + T,1.7e9 条目约 60-80GB;先看 free -g。
"""
import sys, os, re, time, numpy as np, scipy.io, scipy.sparse as sp

def parse_dump_fast(path, chunk_mb=2048):
    """文件序读 (row, col, val);分块 np.fromstring,跨块行边界拼接。"""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        banner = f.readline(); line = f.readline()
        while line.startswith(b'%'):
            line = f.readline()
        r, c, nnz = map(int, line.split()[:3])
        rows = np.empty(nnz, np.int32); cols = np.empty(nnz, np.int32); vals = np.empty(nnz, np.float64)
        pos = 0; carry = b''
        chunk = chunk_mb << 20
        while True:
            buf = f.read(chunk)
            if not buf:
                break
            buf = carry + buf
            cut = buf.rfind(b'\n')
            if cut < 0:
                carry = buf; continue
            piece, carry = buf[:cut + 1], buf[cut + 1:]
            a = np.fromstring(piece.decode('ascii'), dtype=np.float64, sep=' ')
            if a.size % 3:
                a = a[: a.size - a.size % 3]
            a = a.reshape(-1, 3)
            k = a.shape[0]
            rows[pos:pos + k] = a[:, 0].astype(np.int32) - 1
            cols[pos:pos + k] = a[:, 1].astype(np.int32) - 1
            vals[pos:pos + k] = a[:, 2]
            pos += k
        if carry.strip():
            a = np.fromstring(carry.decode('ascii'), dtype=np.float64, sep=' '); a = a[: a.size - a.size % 3].reshape(-1, 3)
            k = a.shape[0]; rows[pos:pos + k] = a[:, 0].astype(np.int32) - 1; cols[pos:pos + k] = a[:, 1].astype(np.int32) - 1; vals[pos:pos + k] = a[:, 2]; pos += k
    assert pos == nnz, f'解析条目 {pos} != 头 {nnz}'
    return r, c, nnz, rows, cols, vals

def load_csr(path):
    """ocean convert 的二进制 CSR:80B 头(u64×8 @16)+ 16B state + data(f64 nnz) + col_ids(u32 nnz, 0-based) + row_offsets(u32 rows+1)。"""
    import struct
    with open(path, 'rb') as f:
        b = f.read(80); ts, cd, ix, fo, osz, rows, cols, nnz = struct.unpack_from('<8Q', b, 16)
        assert b[:9] == b'Hi\x01Compsd' and ts == 8, 'not an ocean CSR(double)'
        f.seek(80 + 16)
        data = np.fromfile(f, dtype=np.float64, count=nnz); cid = np.fromfile(f, dtype=np.uint32, count=nnz); roff = np.fromfile(f, dtype=np.uint32, count=rows + 1)
    rws = np.repeat(np.arange(rows, dtype=np.int32), np.diff(roff.astype(np.int64)))
    return int(rows), int(cols), int(nnz), rws, cid.astype(np.int32), data

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    tol = 1e-9; chunk_mb = 2048
    for a in sys.argv[1:]:
        if a.startswith('--tol='): tol = float(a.split('=')[1])
        if a.startswith('--tol'): tol = float(sys.argv[sys.argv.index(a) + 1])
        if a.startswith('--chunk-mb='): chunk_mb = int(a.split('=')[1])
    a_path, c_path = args[0], args[1]
    t0 = time.time()
    A = scipy.io.mmread(a_path).tocsr().astype(np.float64)
    T = (A @ A).tocsr(); T.sort_indices()
    r, c, nnz, rows, cols, vals = load_csr(c_path) if c_path.endswith('.csr') else parse_dump_fast(c_path, chunk_mb)
    t1 = time.time()
    # L2:行内列序
    same_row = np.empty(nnz, bool); same_row[0] = False; same_row[1:] = rows[1:] == rows[:-1]
    asc = np.empty(nnz, bool); asc[0] = True; asc[1:] = ~same_row[1:] | (cols[1:] >= cols[:-1])   # 官方口径:文件序 == 自身排序(允许相等)
    L2_bad = len(np.unique(rows[~asc]))
    # 显式零软判:转储里值为 0 的条目先剔出再比集合(官方同口径)
    zero = vals == 0.0
    # 真值序列
    t_rows = np.repeat(np.arange(T.shape[0], dtype=np.int32), np.diff(T.indptr))
    t_cols = T.indices.astype(np.int32)
    # L1:按 (row,col) 序列逐元素比(两边都按行、列升序)
    nz_rows, nz_cols, nz_vals = rows[~zero], cols[~zero], vals[~zero]
    L1_bad = 0; benign = int(zero.sum())
    if nz_rows.shape == t_rows.shape and np.array_equal(nz_rows, t_rows) and np.array_equal(nz_cols, t_cols):
        matched = True
    else:
        matched = False
        # 定位集合错的行:用每行的列集合对比(按行分桶,向量化:用 searchsorted 比较排序后的 (row,col) 键)
        def keys(rr, cc): return (rr.astype(np.int64) << 32) | cc.astype(np.int64)
        kdz = keys(nz_rows, nz_cols); kdz.sort()
        ktt = keys(t_rows, t_cols)          # T 已 sort_indices → 已升序
        only_d = np.setdiff1d(kdz, ktt, assume_unique=True); only_t = np.setdiff1d(ktt, kdz, assume_unique=True)
        bad_rows = np.unique(np.concatenate([only_d >> 32, only_t >> 32]))
        L1_bad = len(bad_rows)
    # L3:配对后的相对误差(只在序列完全对齐时有意义)
    L3_bad = 0; max_rel = 0.0; nerr_max = float('nan')
    if matched:
        denom = np.maximum(np.abs(T.data), 1e-300)
        rel = np.abs(nz_vals - T.data) / denom
        bad = rel > tol
        max_rel = float(rel.max()) if rel.size else 0.0
        L3_bad = len(np.unique(t_rows[bad]))
        if L3_bad:
            AT = (np.abs(A) @ np.abs(A)).tocsr(); AT.sort_indices()
            nden = np.maximum(AT.data, 1e-300)
            nerr = np.abs(nz_vals - T.data) / nden
            nerr_max = float(nerr.max())
    verdict = 'PASS' if (L1_bad == 0 and L2_bad == 0 and L3_bad == 0) else ('PASS(nerr)' if (L1_bad == 0 and L2_bad == 0 and L3_bad > 0 and nerr_max <= 1e-10) else 'FAIL')
    print(f'== {c_path}')
    print(f'nnz: truth={T.nnz} dump={nnz}' + (f'  (显式零 benign {benign})' if benign else ''))
    print(f'L1 集合错行: {L1_bad}   (零抵消软判 benign: {benign})')
    print(f'L2 乱序行:   {L2_bad}')
    print(f'L3 数值错行: {L3_bad}   全局最大相对误差: {max_rel:.3e}   NERR_MAX: {nerr_max:.3e}')
    print(f'判定: {verdict}   [{time.time()-t0:.0f}s, 解析 {t1-t0:.0f}s]')
    sys.exit(0 if verdict.startswith('PASS') else 1)

if __name__ == '__main__':
    main()
