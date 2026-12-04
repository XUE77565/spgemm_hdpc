#!/usr/bin/env python3
"""manifest_check.py —— reference/r1 与 reference/r1v2 的 .rt.gz 解压后对 MANIFEST.raw(sha256 前 16 位、行数)。用法:python3 -I manifest_check.py <repo_root>"""
import gzip, hashlib, os, re, sys
root = sys.argv[1]
for sub in ('r1', 'r1v2'):
    d = f'{root}/reference/{sub}'; man = {}
    for l in open(f'{d}/MANIFEST.raw', encoding='utf-8'):
        p = l.split()
        if len(p) >= 3: man[p[1]] = (p[0], int(re.sub(r'\D', '', p[2])))
    files = sorted(f[:-3] for f in os.listdir(d) if f.endswith('.rt.gz'))
    bs = br = 0; empty = []; odd = []
    for f in files:
        raw = gzip.open(f'{d}/{f}.gz', 'rb').read()
        if f not in man: print('  不在 MANIFEST:', f); continue
        bs += hashlib.sha256(raw).hexdigest()[:16] != man[f][0]
        n = raw.count(b'\n'); br += n != man[f][1]
        if n == 0: empty.append(f)
        bad = [i for i, l in enumerate(raw.split(b'\n')) if l.strip() and len(l.split()) != 9]
        idx_last = raw.rstrip(b'\n').split(b'\n')[-1].split()[:1] if n else []
        if bad or (n and int(idx_last[0]) != n - 1): odd.append((f, n, bad[:2]))
    print(f'{sub}: .rt.gz {len(files)} 个,MANIFEST {len(man)} 行,MANIFEST 有而文件无 {sorted(set(man) - set(files))};sha 不符 {bs},行数不符 {br};空文件 {empty};尾部有残行或行号对不上的 {odd}')
