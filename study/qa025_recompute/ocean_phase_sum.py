#!/usr/bin/env python3
"""ocean_phase_sum.py —— Ocean 的 total_time 里,它自己各相位之和占多少(零 GPU,库内件)。
输入:compare/batch437/ocn_stats/<阵>.json(10-15 批,Ocean 的 stats.json 原件)、
      compare/batch437/prof/<阵>__ADPT.log(我方同批的相位和)、compare/l0_337/b_337.csv。
Ocean 的 total_time 是一次迭代的墙钟;timing 下各项是它自己打的相位。两者之差 = Ocean 圈内、相位之外的时间。
我方的 compute-only 是相位和(不含相位之外)。所以"相位和对相位和"是另一种对称的比法,和"墙钟对墙钟"一起把现行口径夹在中间。
用法:python3 ocean_phase_sum.py <repo>
"""
import json, glob, os, re, sys, math, csv
repo = sys.argv[1]
def leaves(o):
    if isinstance(o, dict):
        for v in o.values(): yield from leaves(v)
    elif isinstance(o, (int, float)): yield float(o)
OC = {}
for p in glob.glob(f'{repo}/compare/batch437/ocn_stats/*.json'):
    try: j = json.load(open(p))
    except Exception: continue
    if 'timing' not in j or 'total_time' not in j: continue
    t = j['timing']
    mal = sum(float(t.get(k, {}).get('malloc', 0.0)) for k in t if isinstance(t.get(k), dict))
    OC[os.path.basename(p)[:-5]] = (float(j['total_time']), sum(leaves(t)), mal, float(t.get('analysis', {}).get('mem_cpy', 0.0)))
TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$'); PROF = re.compile(r'\[(\w+)-prof\]\s+(\S+)\s+([\d.]+) ms')
def ours(path):
    L = open(path, errors='replace').read().splitlines(); si = di = None
    for i, l in enumerate(L):
        if 'T4f adaptive self_product: start' in l: si = i
        if 'T4f adaptive self_product: done' in l: di = i
    if si is None or di is None: return None
    T = h = d = 0.0
    for l in L[si:di + 1]:
        p = PROF.search(l)
        if not p: continue
        v = float(p.group(3))
        if p.group(2) == 'TOTAL(GPU)': T += v
        elif p.group(2) == 'h2d': h += v
        elif p.group(2) == 'd2h': d += v
    t0 = float(TS.match(L[si]).group(1)); t1 = float(TS.match(L[di]).group(1))
    return (T - h - d, t1 - t0 - h - d) if T > 0 else None
L337 = set(r['mat'] for r in csv.DictReader(open(f'{repo}/compare/l0_337/b_337.csv')))
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
med = lambda xs: sorted(xs)[len(xs) // 2] if xs else float('nan')
M = {}
for m in OC:
    p = f'{repo}/compare/batch437/prof/{m}__ADPT.log'
    if os.path.exists(p):
        o = ours(p)
        if o and OC[m][0] > 0 and OC[m][1] > 0: M[m] = o
print(f'Ocean stats {len(OC)} 件;与我方 log 对得上的 {len(M)} 阵')
def row(tag, sel):
    if not sel: return
    tot = [OC[m][0] for m in sel]; ps = [OC[m][1] for m in sel]
    print(f'  {tag:<22} n={len(sel):>3} | Ocean 相位和÷total 中位 {med([a/b for a, b in zip(ps, tot)]):.3f}'
          f' | Ocean 相位之外中位 {1000*med([b-a for a, b in zip(ps, tot)]):.0f} µs'
          f' | Ocean 的 malloc 项÷total 中位 {med([OC[m][2]/OC[m][0] for m in sel]):.3f}'
          f' | 我方相位和÷Ocean total {gm([M[m][0]/OC[m][0] for m in sel]):.3f}'
          f' | 相位和÷相位和 {gm([M[m][0]/OC[m][1] for m in sel]):.3f}'
          f' | 我方墙钟减传输÷Ocean total {gm([M[m][1]/OC[m][0] for m in sel]):.3f}')
mats = sorted(M)
row('全部', mats); row('337 清单', [m for m in mats if m in L337]); row('其余(first100)', [m for m in mats if m not in L337])
for lo, hi in ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9)):
    row(f'ocn {lo}–{hi if hi < 1e8 else "∞"} ms', [m for m in mats if lo <= OC[m][0] < hi])
for ex in ('1138_bus', 'bcsstk12', '333SP'):
    if ex in M: print(f'例 {ex}: Ocean total {OC[ex][0]:.3f} 相位和 {OC[ex][1]:.3f} malloc {OC[ex][2]:.3f};我方相位和 {M[ex][0]:.3f} 墙钟减传输 {M[ex][1]:.3f}')
