#!/usr/bin/env python3
"""score_join.py —— 预演 confirm 四臂(库内 prevconf_permat.csv)跨场 join 库内的 Ocean 读数,看分数量级与构成(零 GPU)。
Ocean 的库内读数只有两份:reference/confirm23.csv 的 ocn_ms(认证协议:同卡先后,吵日)、
compare/batch437/batch_437.csv 的 OCN 臂(10-15 批)。夜 1 的 Ocean(B 用来算 0.7712/0.7393/0.7111 的那份)不在库。
所以这里的数都是跨场 join,只用来看构成,不是分数。
用法:python3 score_join.py <repo>
"""
import csv, sys, math
repo = sys.argv[1]
P = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
def fl(x):
    try: return float(x)
    except Exception: return None
C23 = {r['mat']: (fl(r['adpt_ms']), fl(r['ocn_ms'])) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
OCN15 = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    if r['arm'] == 'OCN' and fl(r['ms']): OCN15[r['mat']] = fl(r['ms'])
L337 = set()
try:
    for r in csv.DictReader(open(f'{repo}/compare/l0_337/b_337.csv')): L337.add(r.get('mat') or r.get('name') or list(r.values())[0])
except Exception as e:
    print('l0_337 读不到:', e)
def gm(xs): return math.exp(sum(xs)/len(xs)) if xs else float('nan')
com = [m for m in P if m in C23 and C23[m][0] and C23[m][1]]
print(f'prevconf ∩ confirm23(两边有效):{len(com)} 阵')
# 同一个件(fc0923aa)两场:prevconf 的 c23 臂 ÷ confirm23 的 adpt
x = [math.log(float(P[m]['c23_us'])/1000/C23[m][0]) for m in com]
print(f'同件两场 GM(prevconf c23 ÷ confirm23 adpt) = {gm(x):.4f}(安静夜单任务 对 吵日)')
for tag, sel in (('全部', com), ('<1 ms(confirm23 adpt)', [m for m in com if C23[m][0] < 1]), ('≥1 ms', [m for m in com if C23[m][0] >= 1])):
    x = [math.log(float(P[m]['c23_us'])/1000/C23[m][0]) for m in sel]
    print(f'   {tag:<24} n={len(sel):>3} {gm(x):.4f}')
print('confirm23 自己:GM(adpt÷ocn) =', f'{gm([math.log(C23[m][0]/C23[m][1]) for m in com]):.4f}', f'(n={len(com)})')
print('跨场 join(prevconf 的臂 ÷ confirm23 的 Ocean):')
for arm in ('c23_us', 'head_us', 'm3_us'):
    x = [math.log(float(P[m][arm])/1000/C23[m][1]) for m in com]
    print(f'   {arm:<8} {gm(x):.4f}')
def split(tag, sel):
    if not sel: return
    a = gm([math.log(C23[m][0]/C23[m][1]) for m in sel])
    b = gm([math.log(float(P[m]['c23_us'])/1000/C23[m][1]) for m in sel])
    c = gm([math.log(float(P[m]['m3_us'])/1000/C23[m][1]) for m in sel])
    w = sum(1 for m in sel if float(P[m]['m3_us'])/1000 < C23[m][1])
    tot = sum(math.log(float(P[m]['m3_us'])/1000/C23[m][1]) for m in sel) / len(com)
    print(f'   {tag:<26} n={len(sel):>3}  confirm23 {a:.3f}  c23臂 {b:.3f}  m3臂 {c:.3f}  m3 赢 {w:>3} ({100*w/len(sel):.0f}%)  对全集 ln GM 的贡献 {tot:+.4f}')
print('按 Ocean 时长分带(confirm23 的 ocn_ms):')
bands = ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9))
for lo, hi in bands:
    split(f'ocn {lo}–{hi if hi < 1e8 else "∞"} ms', [m for m in com if lo <= C23[m][1] < hi])
split('全部', com)
if L337:
    split('337 清单', [m for m in com if m in L337]); split('其余(first100)', [m for m in com if m not in L337])
com2 = [m for m in P if m in OCN15]
print(f'跨场 join(prevconf 的臂 ÷ 10-15 批的 OCN 臂),n={len(com2)}:', ' '.join(f'{arm} {gm([math.log(float(P[m][arm])/1000/OCN15[m]) for m in com2]):.4f}' for arm in ('c23_us', 'head_us', 'm3_us')))
