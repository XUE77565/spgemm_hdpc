#!/usr/bin/env python3
"""batch437_merge3_recheck.py -- 核第二评审的"10-15 批采集器漏扣 merge3 传输"。只读库内的 log 与 csv,不运行任何项目程序。
读 compare/batch437/prof/<阵>__ADPT.log 的计时轮(最后一个 "T4f adaptive self_product: start" 到 "done"):
  T = 该轮各 "-prof] TOTAL(GPU)" 之和,h / d = 该轮各 "-prof] h2d"、"-prof] d2h" 之和(不分前缀),路径 = 出现过的前缀。
对 compare/batch437/batch_437.csv 的 ADPT 列:它等于 T − h − d(扣了传输)还是等于 T(没扣)。
再看 prevconf 与 mrg3_labels 两份 B 方的表在 merge3 阵上是哪一种。用法: python3 batch437_merge3_recheck.py <repo>
"""
import csv, glob, os, re, sys, math, collections
repo = sys.argv[1]
TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$'); PROF = re.compile(r'\[(\w+)-prof\]\s+(\S+)\s+([\d.]+) ms')
def parse(path):
    L = open(path, errors='replace').read().splitlines(); si = di = None
    for i, l in enumerate(L):
        if 'T4f adaptive self_product: start' in l: si = i
        if 'T4f adaptive self_product: done' in l: di = i
    if si is None or di is None or di < si: return None
    T = h = d = 0.0; pre = set()
    for l in L[si:di + 1]:
        p = PROF.search(l)
        if not p: continue
        pre.add(p.group(1)); v = float(p.group(3))
        if p.group(2) == 'TOTAL(GPU)': T += v
        elif p.group(2) == 'h2d': h += v
        elif p.group(2) == 'd2h': d += v
    return dict(T=T, h=h, d=d, path='+'.join(sorted(pre))) if T > 0 else None
def fl(x):
    try: return float(x)
    except Exception: return None
B = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    v = fl(r['ms'])
    if v: B[r['mat']][r['arm']] = v
R = {}
for p in sorted(glob.glob(f'{repo}/compare/batch437/prof/*__ADPT.log')):
    x = parse(p)
    if x: R[os.path.basename(p)[:-len('__ADPT.log')]] = x
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
print(f'有计时轮的 ADPT log: {len(R)}')
c = collections.Counter()
for m, x in R.items():
    if 'ADPT' not in B[m]: c[(x['path'], 'csv 无读数')] += 1; continue
    a = B[m]['ADPT']; ded = abs(a - (x['T'] - x['h'] - x['d'])) < 0.0006; raw = abs(a - x['T']) < 0.0006
    c[(x['path'], 'csv = T−h−d' if ded and not raw else 'csv = T(没扣)' if raw and not ded else '两者都对上' if ded else '都对不上')] += 1
for k, v in sorted(c.items()): print(f'  路径 {k[0]:<10} {k[1]:<14} {v}')
pairs = [m for m in R if 'ADPT' in B[m] and 'OCN' in B[m]]
m3 = [m for m in pairs if R[m]['path'] == 'mrg3']
co = lambda m: R[m]['T'] - R[m]['h'] - R[m]['d']
print(f'\n有 OCN 配对的 {len(pairs)} 阵(其中走 merge3 的 {len(m3)}):')
print(f'  直接用 csv 的 ADPT 列 ÷ OCN:GM {gm([B[m]["ADPT"] / B[m]["OCN"] for m in pairs]):.6f},赢 {sum(1 for m in pairs if B[m]["ADPT"] < B[m]["OCN"])}')
print(f'  用 log 的 T−h−d ÷ OCN:      GM {gm([co(m) / B[m]["OCN"] for m in pairs]):.6f},赢 {sum(1 for m in pairs if co(m) < B[m]["OCN"])}')
print(f'  merge3 子组:csv {gm([B[m]["ADPT"] / B[m]["OCN"] for m in m3]):.6f} → 扣传输后 {gm([co(m) / B[m]["OCN"] for m in m3]):.6f};哈希子组两种算法相同:{gm([co(m) / B[m]["OCN"] for m in pairs if m not in m3]):.6f}')
print(f'  merge3 阵上 (h+d) ÷ T 的中位: {sorted((R[m]["h"] + R[m]["d"]) / R[m]["T"] for m in m3)[len(m3) // 2]:.3f}')
for m in ('1138_bus', 'bcsstk21'):
    x = R[m]; print(f'  例 {m}: csv ADPT {B[m]["ADPT"]:.3f} | log T={x["T"]:.3f} h2d={x["h"]:.3f} d2h={x["d"]:.3f} → {co(m):.3f} | OCN {B[m]["OCN"]:.3f}')
# B 方另外两份表在 merge3 阵上是哪一种
P = {r['mat']: float(r['c23_us']) / 1000 for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
ML = {r['mat']: fl(r['ms']) for r in csv.DictReader(open(f'{repo}/compare/batch437/mrg3_labels.csv'))}
C23 = {r['mat']: fl(r['adpt_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
for tag, D in (('prevconf 的 c23 臂(12-12)', P), ('confirm23 我方一栏(12-01)', C23), ('mrg3_labels(10-15)', ML)):
    s = [m for m in m3 if D.get(m)]
    if s: print(f'  {tag}: merge3 阵 {len(s)} 个,÷ (10-15 的 T−h−d) 的 GM {gm([D[m] / co(m) for m in s]):.3f},÷ (10-15 的 T) 的 GM {gm([D[m] / R[m]["T"] for m in s]):.3f}')
