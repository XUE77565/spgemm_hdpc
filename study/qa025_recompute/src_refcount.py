#!/usr/bin/env python3
"""src_refcount.py -- 审码(src_review_2026-12-08.md)用的只读文本统计,不运行任何项目程序。

1) src/structural_params.cuh 里定义的每个名字,在 src/ include/ tools/ 里(去掉注释后)被引用几次;
2) src/spgemm_kernel_hash.cu 里的 __global__ 核有没有发射点(name<...><<<),宏有没有第二处引用。

用法(仓库根):python3 -I study/qa025_recompute/src_refcount.py [--repo .]
应得(main@5dc32de,src/ 自 415cb61 起未变):
  结构常数 0 引用(自身之外)10 个:DIM2_DENSE_BINS DSTRUCT_BYTES_PER_COL HYB_VAL_POOL_MAX MHSAMP_MIN_ROWS
    MHSAMP_SAMPLES MRG3_K_BUCKETS OCC_GATE_COEFF TARGET_LOAD_FACTOR dense_cols_max estimator_expand
  无发射点的核 5 个:count_flop_range_tiny_kernel est_fill_kernel hash_row_bcnt_kernel elig_span_kernel bin_alen_stat_kernel
  只有定义的宏 5 个:INT_SENTINEL EST_EXPAND STREAMLINE_NNZ SUBW_HT HYBRID_HT_MAX
"""
import argparse
import os
import re


def strip_comments(t):
    out = []
    i, n = 0, len(t)
    while i < n:
        if t.startswith('//', i):
            j = t.find('\n', i)
            i = n if j < 0 else j
        elif t.startswith('/*', i):
            j = t.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append(''.join('\n' if c == '\n' else ' ' for c in t[i:j]))
            i = j
        else:
            out.append(t[i])
            i += 1
    return ''.join(out)


def load(repo, dirs):
    files = {}
    for d in dirs:
        for root, _, fs in os.walk(os.path.join(repo, d)):
            for f in fs:
                if f.endswith(('.cu', '.cuh', '.h', '.cpp', '.hpp', '.c')):
                    p = os.path.join(root, f)
                    with open(p, encoding='utf-8', errors='replace') as fh:
                        files[os.path.relpath(p, repo)] = strip_comments(fh.read())
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    a = ap.parse_args()
    files = load(a.repo, ('src', 'include', 'tools'))

    sp = files['src/structural_params.cuh']
    names = sorted(set(m.group(1) for m in re.finditer(
        r'^\s*(?:SP_HD\s+)?(?:constexpr|struct|#define)\s+(?:[A-Za-z_ ]+?\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(|=|\[|\{)', sp, re.M)))
    print('== structural_params.cuh:自身之外 0 引用的名字(self=本文件内出现次数,含定义)')
    for nm in names:
        pat = re.compile(r'\b' + re.escape(nm) + r'\b')
        self_c = len(pat.findall(sp))
        other = sum(len(pat.findall(t)) for p, t in files.items() if p != 'src/structural_params.cuh')
        if other == 0 and self_c == 1:
            print(f'  {nm}')
    print('== structural_params.cuh:只被本文件内别的定义引用(self>1,外部 0)')
    for nm in names:
        pat = re.compile(r'\b' + re.escape(nm) + r'\b')
        self_c = len(pat.findall(sp))
        other = sum(len(pat.findall(t)) for p, t in files.items() if p != 'src/structural_params.cuh')
        if other == 0 and self_c > 1:
            print(f'  {nm} (self={self_c})')

    K = files['src/spgemm_kernel_hash.cu']
    src_only = {p: t for p, t in files.items() if p.startswith('src/')}
    print('== spgemm_kernel_hash.cu:没有发射点的 __global__ 核(行号是去注释后的同一行号)')
    for i, l in enumerate(K.split('\n'), 1):
        m = re.match(r'\s*(?:static\s+)?__global__\s+void\s+(?:__launch_bounds__\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)\s*\(', l) \
            or re.match(r'\s*__global__\s+__launch_bounds__\(.*\)\s*void\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(', l)
        if not m:
            continue
        nm = m.group(1)
        launches = len(re.findall(r'\b' + re.escape(nm) + r'\s*(?:<[^;{}]*?>)?\s*<<<', K))
        if launches == 0:
            print(f'  K:{i} {nm}')
    print('== spgemm_kernel_hash.cu:只有定义、src/ 里没有第二处引用的宏')
    for i, l in enumerate(K.split('\n'), 1):
        m = re.match(r'\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)', l)
        if not m:
            continue
        nm = m.group(1)
        tot = sum(len(re.findall(r'\b' + re.escape(nm) + r'\b', t)) for t in src_only.values())
        if tot <= 1:
            print(f'  K:{i} {nm}')


if __name__ == '__main__':
    main()
