#!/usr/bin/env python3
"""phase_api_sites.py —— 只读源码文本(不编译、不运行项目程序)。
把 hash_product 里的 dev_alloc / thrust / 同步拷贝 / 流同步 / cudaFuncSetAttribute 调用点
按"落在哪个 prof("相位", [&]{...}) 的花括号区间里"分类;不在任何区间里的记 OUTSIDE。
用途:compute-only = TOTAL(GPU) − h2d − d2h 只含 prof 区间,区间外的 cudaMalloc 不进分数。
用法:python3 phase_api_sites.py <repo>
"""
import re, sys
from collections import Counter, defaultdict

path = sys.argv[1] + '/src/spgemm_kernel_hash.cu'
src = open(path, encoding='utf-8', errors='replace').read().split('\n')

def strip(line):
    """去掉 // 注释、字符串与字符字面量(花括号计数用)。"""
    out, i, n = [], 0, len(line)
    while i < n:
        c = line[i]
        if c == '/' and i + 1 < n and line[i + 1] == '/': break
        if c == '/' and i + 1 < n and line[i + 1] == '*':
            j = line.find('*/', i + 2)
            if j < 0: break
            i = j + 2; continue
        if c == '"':
            i += 1
            while i < n and line[i] != '"':
                i += 2 if line[i] == '\\' else 1
            i += 1; continue
        if c == "'":
            j = line.find("'", i + 1)
            if 0 < j - i <= 3: i = j + 1; continue
        out.append(c); i += 1
    return ''.join(out)

# hash_product 的范围
start = next(i for i, l in enumerate(src) if l.startswith('static void hash_product('))
end = next(i for i, l in enumerate(src) if l.startswith('void spgemm_self_product_hash('))
PROF = re.compile(r'\bprof\("([^"]+)"')
regions = []   # (name, first_line, last_line) 1-based
stack = []     # (name, depth_at_open, line)
depth = 0
for i in range(start, end):
    raw = src[i]; s = strip(raw)
    m = PROF.search(raw)
    opened_here = None
    if m and not raw.lstrip().startswith('//'):
        opened_here = (m.group(1), depth, i + 1)
    for ch in s:
        if ch == '{':
            depth += 1
            if opened_here and (not stack or stack[-1] is not opened_here) and opened_here not in stack:
                stack.append(opened_here)
        elif ch == '}':
            depth -= 1
            if stack and depth == stack[-1][1]:
                nm, _, l0 = stack.pop()
                regions.append((nm, l0, i + 1))
                if opened_here and opened_here[0] == nm and opened_here[2] == l0: opened_here = None
def phase_of(ln):
    best = None
    for nm, a, b in regions:
        if a <= ln <= b and (best is None or a >= best[1]): best = (nm, a, b)
    return best[0] if best else 'OUTSIDE'

KINDS = [('dev_alloc', re.compile(r'\bdev_alloc\(')),
         ('cudaMalloc', re.compile(r'\bcudaMalloc\(')),
         ('thrust', re.compile(r'\bthrust::(reduce|inclusive_scan|exclusive_scan|sort|gather|sequence|max_element|min_element)\b')),
         ('cub_scan', re.compile(r'cub::DeviceScan::InclusiveSum\(s_')),
         ('memcpy_sync', re.compile(r'\bcudaMemcpy\(')),
         ('stream_sync', re.compile(r'\bcuda(Stream|Device)Synchronize\(')),
         ('set_attr', re.compile(r'\bcudaFuncSetAttribute\('))]
rows = []
for i in range(start, end):
    raw = src[i]
    if raw.lstrip().startswith('//'): continue
    code = raw.split('//')[0]
    for k, rx in KINDS:
        for _ in rx.finditer(code):
            rows.append((i + 1, k, phase_of(i + 1)))

print(f'hash_product: K:{start+1}–K:{end}; prof 区间 {len(regions)} 个')
for nm, a, b in sorted(regions, key=lambda r: r[1]):
    print(f'  {nm:14s} K:{a}–{b}')
tab = defaultdict(Counter)
for ln, k, ph in rows: tab[k][ph] += 1
print('\n各类调用点数(全部分支的源码位置,不是某一阵实际走到的次数):')
for k, _ in KINDS:
    c = tab[k]
    inside = sum(v for p, v in c.items() if p != 'OUTSIDE')
    print(f'  {k:12s} 区间外 {c["OUTSIDE"]:3d} | 区间内 {inside:3d}  {dict((p, v) for p, v in sorted(c.items()) if p != "OUTSIDE")}')
print('\ndev_alloc 逐点:')
for ln, k, ph in rows:
    if k in ('dev_alloc', 'cudaMalloc'):
        print(f'  K:{ln:5d} {ph:14s} {src[ln-1].strip()[:110]}')

DEFAULT_OUT = ('dA', 'd_flop', 'd_maxbl', 'dB16', 'd_off', 'd_est', 'd_span_lo', 'd_span_len', 'd_mh', 'd_row_nnz', 'd_overflow',
               'd_ovf_rows', 'd_ovf_cnt', 'd_row_ovf', 'd_bkid', 'd_cnt', 'd_offb', 'd_pos', 'd_sort', 'd_tmp_key', 'd_tmp_val',
               'd_fus_unsort', 'd_fus_list', 'd_fus_cnt', 'dC_rp', 'd_eoff', 'd_marg', 'dC')
hit = []
for ln, k, ph in rows:
    if k != 'dev_alloc' or ph != 'OUTSIDE': continue
    m = re.search(r'(\w+)\s*=\s*(?:decltype\(\w+\)\()?\(?[\w\s\*]*\)?\s*\(?dev_alloc', src[ln-1])
    if m and m.group(1) in DEFAULT_OUT: hit.append((m.group(1), ln))
print('\n默认路径(非 att、走 MinHash、哈希梯、无 dense/heavy/重试;HASH_BI=1、OCEAN_C=0)上落在 prof 区间外的 dev_alloc:')
print('  %d 处:' % len(hit) + ' '.join('%s@K:%d' % h for h in hit))
print('  名单里没匹配到的:', [n for n in DEFAULT_OUT if n not in [h[0] for h in hit]])
