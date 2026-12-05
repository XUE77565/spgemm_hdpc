#!/usr/bin/env python3
"""mx_samerow.py -- 同一批行、同一个核,在 def 臂(与少数行同发射)和 nogate 臂(与整 bin 同发射)里的周期之比。
只读 reference/mx/*.rt.gz 与 reference/n1/rt/*.rt.gz,标准库。用法:python3 -I mx_samerow.py <repo>
"""
import sys, gzip, glob, os, math, collections, statistics as st
repo = sys.argv[1]; MASK = (1 << 63) - 1
def load(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6]); out.append((int(q[1]), int(q[2]), c >> 63, c & MASK, int(q[8])))
    return out
def qs(v):
    v = sorted(v); n = len(v); return ' / '.join(f'{v[int(q * (n - 1))]:.3f}' for q in (0.05, 0.25, 0.5, 0.75, 0.95))
print('== reference/mx:def 与 nogate 两臂都走两遍式的行(同行同核,发射里的同伴不同)')
for m in ('MX1_b4b8', 'MX3_b5b8', 'MX4_split'):
    O, D, G = (load(f'{repo}/reference/mx/synv3_{m}.{a}.1.rt.gz') for a in ('off', 'def', 'nogate'))
    by = collections.defaultdict(list)
    for i, (o, d, g) in enumerate(zip(O, D, G)):
        if o[4] in (4, 5, 7, 8, 9) and d[2] and g[2] and d[3] and g[3]: by[o[4]].append(i)
    for b, idx in sorted(by.items()):
        if len(idx) < 20: continue
        sd = sum(D[i][3] for i in idx); sg = sum(G[i][3] for i in idx)
        nd = sum(1 for r in D if r[4] == b and r[2]); ng = sum(1 for r in G if r[4] == b and r[2])
        print(f'   {m} bin{b}: {len(idx)} 行;两遍式发射行数 def {nd} / nogate {ng};Σ周期 nogate ÷ def = {sg / sd:.3f}(ln {math.log(sg / sd):+.3f});逐行比的 p5/p25/p50/p75/p95 = {qs([G[i][3] / D[i][3] for i in idx])}')
        # 按行号十等分看是不是只在两组交界处
        idx.sort(); k = len(idx) // 10
        print('      按行号十等分的 Σ比:', ' '.join(f'{sum(G[i][3] for i in idx[j*k:(j+1)*k]) / sum(D[i][3] for i in idx[j*k:(j+1)*k]):.3f}' for j in range(10)))
    # 哈希侧:def 臂走哈希的行,对 off 臂(同核,同伴不同)
    by = collections.defaultdict(list)
    for i, (o, d) in enumerate(zip(O, D)):
        if o[4] in (4, 5, 7, 8, 9) and not d[2] and d[3] and o[3]: by[o[4]].append(i)
    for b, idx in sorted(by.items()):
        if len(idx) < 20: continue
        no = sum(1 for r in O if r[4] == b and r[3]); nd = sum(1 for r in D if r[4] == b and r[3] and not r[2])
        so = sum(O[i][3] for i in idx); sd = sum(D[i][3] for i in idx)
        print(f'   {m} bin{b} 哈希: {len(idx)} 行;哈希发射行数 off {no} / def {nd};Σ周期 off ÷ def = {so / sd:.3f}')
print('\n== reference/n1/rt:def 与 nogate 两臂都走两遍式的行,按 (阵, bin);只列两臂发射行数不同的')
for p in sorted(glob.glob(f'{repo}/reference/n1/rt/*.off.1.rt.gz')):
    m = os.path.basename(p).split('.')[0]
    D1, D2, G1, G2 = (load(f'{repo}/reference/n1/rt/{m}.{a}.{r}.rt.gz') for a, r in (('def', 1), ('def', 2), ('nogate', 1), ('nogate', 2)))
    by = collections.defaultdict(list)
    for i, (d1, d2, g1, g2) in enumerate(zip(D1, D2, G1, G2)):
        if d1[4] in (4, 5, 7, 8, 9) and d1[2] and d2[2] and g1[2] and g2[2]: by[d1[4]].append(i)
    for b, idx in sorted(by.items()):
        nd = sum(1 for r in D1 if r[4] == b and r[2]); ng = sum(1 for r in G1 if r[4] == b and r[2])
        if nd == ng or len(idx) < 20: continue
        sd = sum(D1[i][3] + D2[i][3] for i in idx); sg = sum(G1[i][3] + G2[i][3] for i in idx)
        rep = math.log(sum(D1[i][3] for i in idx) / sum(D2[i][3] for i in idx))
        print(f'   {m} bin{b}: {len(idx)} 行;两遍式发射行数 def {nd} / nogate {ng};Σ周期 nogate ÷ def = {sg / sd:.3f}(ln {math.log(sg / sd):+.3f});def 两次重复的 ln 差 {rep:+.4f}')
