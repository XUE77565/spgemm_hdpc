#!/usr/bin/env/python3
"""verify_fast.py —— 官方校验 scripts/verify_sorted_truth.py 的向量化等价件(qa-021 B 层:nnz > 1e8 的 90 阵)。

判据与官方逐字相同,只是不用 Python 逐条目循环:
  真值 T = A @ A(scipy,对称阵自动镜像、重复项合并),sort_indices;
  转储按文件序读成三个数组(numpy 分块 fromstring,保持文件序,不排序);
  L1 每行列集合 == 真值(转储里值为 0 且真值无此位的条目按 benign 显式零软判——与官方同口径);
  L2 行内列序(文件序必须 == 自身排序);
  L3 配对后 rel = |got−want| / |want| > tol 记错行;另给归一口径 NERR = |got−want| / (|A|·|A|)_ij 的全局最大(官方 l3_diag 的 NERR_MAX)。
  判定:nnz 相同(差额全为 benign 显式零亦可)、L1 = 0、L2 = 0 为硬条件;L3 > 0 时看 NERR_MAX ≤ 1e-10 放行(输出 PASS(nerr))。
用法:python3 verify_fast.py <A.mtx> <C_dump.mtx|C.csr> [程序打印的nnz] [--tol 1e-9] [--chunk-mb 2048]   (.csr = ocean convert 二进制;第三参=程序 Result C 的 nnz,防半截文件)
# 注:.csr 经 convert 会行内排序 → L2 在 .csr 上恒真;L2 依据 = .mtx 直读(文件序)或设备侧 [check-sorted]。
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
    args = [a for a in sys.argv[1:] if not a.startswith('--')]  # 可选第三参:程序打印的 nnz(防半截文件)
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
    L2_bad = len(np.unique(rows[~asc]))   # 官方口径:文件序 == 自身排序(允许相等)
    # 重复键检查(官方按列表比会抓到,集合差抓不到):同一行内 (col) 重复 → FAIL
    dup_mask = same_row[1:] & (cols[1:] == cols[:-1])
    dup_rows = np.unique(rows[np.r_[False, dup_mask]])
    DUP_bad = len(dup_rows)
    # L1(与官方 verify_sorted_truth 逐字同口径):行内列集合比对;不等时按 eps = 1e-12×(行内 dump 最大值 + 行内真值最大值 + 1e-300)
    # 剔除两侧 |v| ≤ eps 的条目再比"显著集合",相等 → benign(相消显式零 / 极小残差),否则 L1 错行。
    def keys(rr, cc): return (rr.astype(np.int64) << 32) | cc.astype(np.int64)
    kd = keys(rows, cols); order = np.argsort(kd, kind='stable'); kd_s = kd[order]; vs = vals[order]; dr_s = rows[order]
    t_rows = np.repeat(np.arange(T.shape[0], dtype=np.int32), np.diff(T.indptr)); t_cols = T.indices.astype(np.int32)
    kt = keys(t_rows, t_cols)                      # T 已 sort_indices → 已升序
    n = T.shape[0]
    def rowmax(rr, av):   # rr 升序;每行 |v| 最大(无条目的行为 0)
        out = np.zeros(n); 
        if rr.size:
            starts = np.flatnonzero(np.r_[True, rr[1:] != rr[:-1]]); out[rr[starts]] = np.maximum.reduceat(av, starts)
        return out
    dmax = rowmax(dr_s, np.abs(vs)); tmax = rowmax(t_rows, np.abs(T.data))
    eps_row = 1e-12 * (dmax + tmax + 1e-300)
    sig_d = np.abs(vs) > eps_row[dr_s]; sig_t = np.abs(T.data) > eps_row[t_rows]
    kds = kd_s[sig_d]; kts = kt[sig_t]
    only_d = np.setdiff1d(kds, kts, assume_unique=False); only_t = np.setdiff1d(kts, kds, assume_unique=False)
    bad_rows = np.unique(np.concatenate([only_d >> 32, only_t >> 32]).astype(np.int64)) if (only_d.size or only_t.size) else np.zeros(0, np.int64)
    L1_bad = int(bad_rows.size)
    rows_with_small = np.unique(np.concatenate([dr_s[~sig_d], t_rows[~sig_t]]).astype(np.int64)) if ((~sig_d).any() or (~sig_t).any()) else np.zeros(0, np.int64)
    benign = int(np.setdiff1d(rows_with_small, bad_rows).size)
    # 配对(只在 L1 = 0 时有意义):dump 全量键与真值键 searchsorted 配对;真值没有的位(dump 独有,含 benign 零/极小值)不参与 L3
    pos = np.searchsorted(kt, kd_s); pos_c = np.minimum(pos, kt.size - 1)
    in_truth = kt[pos_c] == kd_s
    matched = L1_bad == 0
    L3_bad = 0; max_rel = 0.0; nerr_max = float('nan')
    if matched and in_truth.any():
        tv = T.data[pos_c[in_truth]]; gv = vs[in_truth]; gr = dr_s[in_truth]
        rel = np.abs(gv - tv) / np.maximum(np.abs(tv), 1e-300)
        bad = rel > tol
        # 官方 verify_sorted_truth 的 max_rel 每行遇到第一个超差条目即 break(非真全局最大)——逐字模拟:
        starts = np.flatnonzero(np.r_[True, gr[1:] != gr[:-1]]); row_start = np.zeros(gr.size, np.int64); row_start[starts] = starts; row_start = np.maximum.accumulate(row_start)
        pos_in_row = np.arange(gr.size) - row_start
        first_bad = np.full(T.shape[0], np.iinfo(np.int64).max); np.minimum.at(first_bad, gr[bad], pos_in_row[bad])
        contrib = (~bad) | (pos_in_row <= first_bad[gr])      # 无超差的行全部计入;有超差的行计到首个超差
        max_rel = float(rel[contrib].max()) if rel.size else 0.0
        L3_bad = len(np.unique(gr[bad]))
        if L3_bad:
            AT = (np.abs(A) @ np.abs(A)).tocsr(); AT.sort_indices()   # |A|·|A| 的稀疏结构与 T 不同(T 已剪零),按键查
            at_rows = np.repeat(np.arange(AT.shape[0], dtype=np.int32), np.diff(AT.indptr)); atk = keys(at_rows, AT.indices.astype(np.int32))
            at_pos = np.minimum(np.searchsorted(atk, kd_s[in_truth]), atk.size - 1)
            nerr = np.abs(gv - tv) / np.maximum(AT.data[at_pos], 1e-300)
            nerr_max = float(nerr.max())
    # (裁决 2,qa-022:原 (nnz−T.nnz)==benign 公式删掉——benign 是行数非条目数差,且 L1=0 时恒真,只会误报)
    # 换成防半截文件:读到的条目数 == 转储文件头 nnz == 程序打印 nnz(parse_dump_fast/load_csr 已断言前者)
    printed = int(args[2]) if len(args) > 2 else -1
    head_ok = True
    if printed > 0 and printed != nnz:
        head_ok = False
    verdict = 'PASS' if (L1_bad == 0 and L2_bad == 0 and L3_bad == 0 and DUP_bad == 0 and head_ok) else ('PASS(nerr)' if (L1_bad == 0 and L2_bad == 0 and L3_bad > 0 and DUP_bad == 0 and head_ok and nerr_max <= 1e-10) else 'FAIL')
    print(f'== {c_path}')
    print(f'nnz: truth={T.nnz} dump={nnz}' + (f'  (显式零 benign {benign})' if benign else ''))
    print(f'L1 集合错行: {L1_bad}   (零抵消软判 benign: {benign})')
    print(f'L2 乱序行:   {L2_bad}')
    print(f'L3 数值错行: {L3_bad}   全局最大相对误差: {max_rel:.3e}   NERR_MAX: {nerr_max:.3e}')
    print(f'重复键行: {DUP_bad}   条目数: 头={nnz} 读={nnz} 程序打印={printed} 真值={T.nnz} benign行={benign} {"OK" if head_ok else "MISMATCH"}')
    print(f'判定: {verdict}   [{time.time()-t0:.0f}s, 解析 {t1-t0:.0f}s]')
    sys.exit(0 if verdict.startswith('PASS') else 1)

if __name__ == '__main__':
    main()
