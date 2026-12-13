#!/usr/bin/env python3
"""cut1_dead_refs.py -- 刀一 patch 的机械核对:patch 删掉的每个顶层名字(核、函数、宏),在"删剩下的代码"里还有没有引用。
只读文本:解析 patch 的 hunk 得到每个文件被删的行号,在工作树(应为 patch 的基 e8b7b85)里把这些行抹掉,
再在 src/ include/ tools/ test/ scripts/*.cu Makefile 的剩余行里(去掉注释)数名字的出现次数。应得:全部为 0。
用法: python3 cut1_dead_refs.py <repo> [patch ...]   (默认 dialog/qa-035-cut1.patch 与 dialog/qa-035-cut1-att-files.patch)
"""
import os, re, sys, subprocess, collections
repo = sys.argv[1]
patches = sys.argv[2:] or [os.path.join(repo, 'dialog/qa-035-cut1.patch'), os.path.join(repo, 'dialog/qa-035-cut1-att-files.patch')]
deleted = collections.defaultdict(set)      # file -> 被删的旧行号
deltext = collections.defaultdict(list)     # file -> 被删的行文本
for pf in patches:
    cur = None; old = 0
    for l in open(pf, encoding='utf-8', errors='replace').read().split('\n'):
        if l.startswith('diff --git '):
            cur = l.split(' b/', 1)[1]; continue
        if l.startswith('--- ') or l.startswith('+++ ') or cur is None: continue
        m = re.match(r'@@ -(\d+)(?:,\d+)? \+', l)
        if m: old = int(m.group(1)); continue
        if l.startswith('-'): deleted[cur].add(old); deltext[cur].append(l[1:]); old += 1
        elif l.startswith('+'): pass
        elif l.startswith('\\'): pass
        else: old += 1
def strip(txt):
    txt = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), txt, flags=re.S)
    return re.sub(r'//[^\n]*', '', txt)
# 被删文本里顶层定义的名字
names = collections.OrderedDict()
standalone = []
for f, ls in deltext.items():
    if not re.search(r'\.(cu|cuh|h)$', f): continue
    body = strip('\n'.join(ls)); depth = 0
    if re.search(r'^\s*int\s+main\s*\(', body, flags=re.M):      # 自带 main 的独立程序:它的局部名字别的编译单元引用不到,不查
        standalone.append(f); continue
    for l in body.split('\n'):
        d0 = depth; depth += l.count('{') - l.count('}')
        m = re.match(r'\s*#\s*define\s+([A-Za-z_]\w*)', l)
        if m: names.setdefault(m.group(1), f)
        if d0 == 0:
            for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', l):
                n = m.group(1)
                if n in ('if', 'for', 'while', 'switch', 'return', 'sizeof', '__launch_bounds__', '__align__', 'defined', 'decltype'): continue
                if re.search(r'\b(void|int|double|bool|static|inline|__device__|__global__|size_t|long)\b[^;=]*\b' + re.escape(n) + r'\s*\($', l[:m.end()]):
                    names.setdefault(n, f)
out = subprocess.run(['git', '-C', repo, 'ls-files', '--', 'src', 'include', 'tools', 'test', 'scripts', 'Makefile'], capture_output=True, text=True).stdout.split('\n')
files = [p for p in out if p and (re.search(r'\.(cu|cuh|h|hpp|cpp)$', p) or p == 'Makefile')]
rest = {}
for p in files:
    try: t = open(os.path.join(repo, p), encoding='utf-8', errors='replace').read()
    except Exception: continue
    ls = t.split('\n')
    if p in deleted: ls = [x for i, x in enumerate(ls, 1) if i not in deleted[p]]
    if ls: rest[p] = strip('\n'.join(ls))
print(f'patch 删行: ' + ', '.join(f'{f}={len(s)}' for f, s in sorted(deleted.items())))
print(f'自带 main 的独立程序(整文件删,名字不查): {standalone}')
print(f'被删文本里顶层定义的名字 {len(names)} 个;在剩余代码里的引用:')
bad = 0
for n, f in names.items():
    pat = re.compile(r'\b' + re.escape(n) + r'\b')
    hits = {q: len(pat.findall(t)) for q, t in rest.items()}
    hits = {q: c for q, c in hits.items() if c}
    # 剩余代码里自己另有定义的同名物不算(如 CHECK_CUDA 各文件各定义一份、scripts/mh_microbench.cu 自带的 est_fill_kernel)
    own = {q: c for q, c in hits.items() if re.search(r'(#\s*define\s+|\bvoid\s+|\bint\s+|\bdouble\s+)' + re.escape(n) + r'\b', rest[q])}
    ext = {q: c for q, c in hits.items() if q not in own}
    flag = '' if not ext else '   <-- 还有引用'
    if ext: bad += 1
    print(f'  {n:38s} 定义于 {f:36s} 剩余引用 {sum(ext.values())}' + (f'  (另有同名自带定义: {", ".join(sorted(own))})' if own else '') + flag + (('  ' + str(ext)) if ext else ''))
print('结论: ' + ('全部为 0' if bad == 0 else f'{bad} 个名字在剩余代码里还有引用'))
