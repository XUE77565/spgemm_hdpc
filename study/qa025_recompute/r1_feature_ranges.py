#!/usr/bin/env python3
"""r1_feature_ranges.py -- 真实训练池(reference/r1 的 off.1 件,非 dense 阵)HH 行的特征范围,按 bin。
用来对照 v3 规则网格取到的水平(a_len、est 在桶内的位置、span 相对位图预算、flop/est)。只读,流式。
用法:python3 -I r1_feature_ranges.py <repo>
"""
import sys, gzip, glob, os, math, collections
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
EDGE = {4: (172, 341), 5: (342, 683), 7: (1366, 2731), 8: (2732, 8192), 9: (8193, 16384)}
def q(v, p):
    v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))]
repo = sys.argv[1]
D = collections.defaultdict(lambda: collections.defaultdict(list)); nm = collections.defaultdict(set)
for p in sorted(glob.glob(f'{repo}/reference/r1/*.off.1.rt.gz')):
    m = os.path.basename(p)[:-len('.off.1.rt.gz')]
    with gzip.open(p, 'rt') as f:
        for ln in f:
            a = ln.split()
            if len(a) != 9: continue
            al, fl, e, sp, cyc, bk = int(a[1]), int(a[2]), int(a[3]), int(a[4]), int(a[6]), int(a[8])
            if bk not in BMW or cyc == 0 or e <= 0: continue
            lo, hi = EDGE[bk]
            d = D[bk]
            d['al'].append(al); d['dup'].append(fl / e); d['spf'].append(sp / (BMW[bk] * 32))
            d['pos'].append((math.log(e) - math.log(lo)) / (math.log(hi) - math.log(lo)))
            nm[bk].add(m)
print('bin  行数  阵数 | a_len p10/p50/p90 | flop/est p10/p50/p90 | span÷(BMW*32) p10/p50/p90 | est 在桶内的对数位置 p10/p50/p90')
for b in sorted(D):
    d = D[b]; n = len(d['al'])
    f = lambda k, fmt: '/'.join(fmt % q(d[k], p) for p in (.1, .5, .9))
    print(f'{b:3d} {n:6d} {len(nm[b]):4d} | {f("al", "%d")} | {f("dup", "%.2f")} | {f("spf", "%.3f")} | {f("pos", "%.2f")}')
    print(f'      a_len<=32 的行占 {sum(x <= 32 for x in d["al"]) / n * 100:.1f}%; span<=1/8 预算的行占 {sum(x <= 0.125 for x in d["spf"]) / n * 100:.1f}%; flop/est<1.5 的行占 {sum(x < 1.5 for x in d["dup"]) / n * 100:.1f}%')
