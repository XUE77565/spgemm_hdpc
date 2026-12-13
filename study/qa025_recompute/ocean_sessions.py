#!/usr/bin/env python3
"""ocean_sessions.py —— 库内各场的 Ocean 逐阵读数互相比:Ocean 的轮数从 10+10 被改成 1+1(B 报:2026-11-30 15:39)之后,它的读数往哪边动、动多少(零 GPU)。
输入:compare/batch437/batch_437.csv 的 OCN 臂(10-15 批,10+10)、reference/confirm20_1127.csv、confirm21_1128.csv、
      confirm22_1130.csv、confirm23.csv、confirm24_replication.csv(各自的 Ocean 列与我方列)。
出:每场 Ocean ÷ 10-15 批 Ocean 的 GM(全集、按 10-15 的 Ocean 耗时分带);相邻两场的 Ocean 之比;同样的比法对我方一栏做一遍当对照(我方的件每场不同,只看量级)。
用法:python3 ocean_sessions.py <repo>
"""
import csv, sys, math, os
repo = sys.argv[1]
def fl(x):
    try:
        v = float(x); return v if v > 0 else None
    except Exception: return None
base = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    if r['arm'] == 'OCN' and fl(r['ms']): base[r['mat']] = fl(r['ms'])
S = {}
for nm in ('confirm20_1127', 'confirm21_1128', 'confirm22_1130', 'confirm23', 'confirm24_replication'):
    p = f'{repo}/reference/{nm}.csv'
    if not os.path.exists(p): continue
    rows = list(csv.DictReader(open(p)))
    cols = rows[0].keys()
    oc = [c for c in cols if 'ocn' in c.lower()]; ad = [c for c in cols if 'adpt' in c.lower()]
    S[nm] = ({r['mat']: fl(r[oc[0]]) for r in rows if oc and fl(r[oc[0]])}, {r['mat']: fl(r[ad[0]]) for r in rows if ad and fl(r[ad[0]])}, oc, ad)
    print(f'{nm}: 列 {list(cols)};Ocean 有效 {len(S[nm][0])},我方有效 {len(S[nm][1])}')
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
def se(xs):
    if len(xs) < 2: return float('nan')
    L = [math.log(x) for x in xs]; m = sum(L) / len(L)
    return math.sqrt(sum((v - m) ** 2 for v in L) / (len(L) - 1) / len(L))
bands = ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 1e9))
print('\n各场 Ocean ÷ 10-15 批 Ocean(GM;括号里是 ln 的标准误):')
print('  场                      全集(n)           ' + '  '.join(f'{lo}–{hi if hi < 1e8 else "∞"}ms' for lo, hi in bands))
for nm, (oc, ad, _, _) in S.items():
    com = [m for m in oc if m in base]
    line = f'  {nm:<22} {gm([oc[m]/base[m] for m in com]):.4f}({se([oc[m]/base[m] for m in com]):.4f}) n={len(com)}  '
    for lo, hi in bands:
        s = [m for m in com if lo <= base[m] < hi]
        line += f' {gm([oc[m]/base[m] for m in s]):.3f}({len(s)})'
    print(line)
names = list(S)
print('\n相邻两场之比(后 ÷ 前;共同有效的阵):Ocean 的 GM | 我方的 GM | 分数(我方÷Ocean)前 → 后')
for a, b in zip(names, names[1:]):
    oa, aa = S[a][0], S[a][1]; ob, ab = S[b][0], S[b][1]
    com = [m for m in oa if m in ob and m in aa and m in ab]
    small = [m for m in com if oa[m] < 1.0]; big = [m for m in com if oa[m] >= 1.0]
    for tag, s in (('全集', com), ('Ocean<1ms', small), ('Ocean≥1ms', big)):
        print(f'  {a} → {b} {tag:<10} n={len(s):>3}  Ocean {gm([ob[m]/oa[m] for m in s]):.4f}({se([ob[m]/oa[m] for m in s]):.4f}) | 我方 {gm([ab[m]/aa[m] for m in s]):.4f} | {gm([aa[m]/oa[m] for m in s]):.4f} → {gm([ab[m]/ob[m] for m in s]):.4f}')
