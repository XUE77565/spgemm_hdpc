#!/usr/bin/env python3
"""env_defaults.py -- src/ 里每个 getenv 读点:文件:行、变量名、同一行里写的默认值(取不到就留空)。只读源码文本。
末尾汇总:每个文件的读点数、不同变量数;同一个变量在多处读且默认值写法不同的,单列出来。
用法: python3 env_defaults.py <repo>
"""
import re, sys, os, collections
repo = sys.argv[1]
rows = []
for f in ['src/spgemm_kernel_hash.cu', 'src/spgemm_merge.cu', 'src/spgemm_adaptive.cu', 'src/main.cu', 'src/mempool.cu', 'src/scope2.h']:
    for i, l in enumerate(open(os.path.join(repo, f), encoding='utf-8', errors='replace'), 1):
        code = l.split('//')[0]
        for m in re.finditer(r'getenv\("([A-Za-z0-9_]+)"\)', code):
            md = re.findall(r':\s*([^;:?]+?)\s*;', code[m.end():])
            rows.append((f, i, m.group(1), md[-1].strip(') ') if md else ''))
for f, i, n, d in rows: print(f'{f}:{i}\t{n}\t{d}')
print()
by = collections.Counter(r[0] for r in rows)
for f in by: print(f'{f}: 读点 {by[f]} 个, 不同变量 {len(set(r[2] for r in rows if r[0] == f))} 个')
dd = collections.defaultdict(set)
for f, i, n, d in rows:
    if d: dd[n].add((d, f'{os.path.basename(f)}:{i}'))
print('\n同一变量、多处读、默认值写法不同:')
for n, s in sorted(dd.items()):
    if len({x[0] for x in s}) > 1: print(f'  {n}: ' + '; '.join(f'{b} 默认 {a}' for a, b in sorted(s, key=lambda x: x[1])))
