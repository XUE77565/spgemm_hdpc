#!/usr/bin/env python3
"""a_round_spread.py -- (a) 场我方 10 轮计时的逐轮离散,以及同阵 Ocean 20 次迭代的离散(读解包后的原始 log)。
用法: python3 -I a_round_spread.py <repo> <rawlogs 解包目录/s2a>"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_common import *
repo, raw = sys.argv[1], sys.argv[2]
lst, rows, D = load(repo, raw)
def ocn_iters(m):
    try: s = open(f'{raw}/{m}.ocn.log', errors='replace').read()
    except OSError: return []
    return [float(x) for x in re.findall(r'Iteration \d+ done\. Time: ([\d.]+) ms', s)]
print('我方 10 轮 max ÷ min > 1.25 的阵(单进程读数;小阵的逐轮在 r1 里):')
print(f'{"阵":18s} {"带":>6s} {"C_nnz":>10s} {"min":>9s} {"median":>9s} {"mean":>9s} {"max":>9s} {"max/min":>7s} {"mean/min":>8s} | Ocean 后 10 次 min / mean / max / max÷min | 我方÷Ocean:按 mean / 按 min')
flag = []
for r in rows:
    x = D[r['mat']]; v = x['rounds']
    if len(v) != 10: print('  轮数不是 10:', r['mat'], len(v)); continue
    it = ocn_iters(r['mat'])[-10:]
    if max(v) / min(v) > 1.25:
        flag.append(r['mat'])
        o = f'{min(it):.3f} / {sum(it)/len(it):.3f} / {max(it):.3f} / {max(it)/min(it):.2f}' if it else 'n/a'
        print(f'{r["mat"]:18s} {NAMES[x["cband"]]:>6s} {x["C_nnz"]:>10d} {min(v):9.3f} {med(v):9.3f} {sum(v)/10:9.3f} {max(v):9.3f} {max(v)/min(v):7.2f} {sum(v)/10/min(v):8.2f} | {o} | {sum(v)/10/x["ocn_ms"]:.3f} / {min(v)/x["ocn_ms"]:.3f}')
print(f'共 {len(flag)} 阵')
print('\n这些阵的逐轮值(ms):')
for m in flag:
    print(f'  {m:18s}', ' '.join(f'{v:.1f}' if v >= 10 else f'{v:.3f}' for v in D[m]['rounds']))
print('\nOcean 20 次迭代里后 10 次 max ÷ min > 1.25 的阵:')
for r in rows:
    it = ocn_iters(r['mat'])[-10:]
    if it and max(it) / min(it) > 1.25:
        print(f'  {r["mat"]:18s} {min(it):.3f} {max(it):.3f} {max(it)/min(it):.2f}')
# 各带:按 mean 与按 median / min 的 GM(只作诊断;登记的统计量是 mean)
print('\n诊断:各带 我方 ÷ Ocean 的 GM,我方分别取 10 轮 mean(登记的统计量)/ median / min;≥ 1 ms 的阵(小阵是 5 进程中位,不在此列)')
for b in range(7):
    s = [D[r['mat']] for r in rows if D[r['mat']]['cband'] == b and D[r['mat']]['our_mean'] >= 1.0 and len(D[r['mat']]['rounds']) == 10]
    if not s: continue
    print(f'  {NAMES[b]:>7s} n={len(s):2d} mean {gm([sum(x["rounds"])/10/x["ocn_ms"] for x in s]):.3f} | median {gm([med(x["rounds"])/x["ocn_ms"] for x in s]):.3f} | min {gm([min(x["rounds"])/x["ocn_ms"] for x in s]):.3f}')
