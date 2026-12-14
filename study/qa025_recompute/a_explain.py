#!/usr/bin/env python3
"""a_explain.py -- (a) 场 124 阵:复算判词表;各带读数对登记预测的分解。只读库内文件与解包后的原始 log。
记号(逐阵,毫秒):
  our   = (a) 的 our_mean(主口径,release 件 5d26ecb3,10 轮均值;我方 < 1 ms 的阵是 5 个进程的中位)
  ocn   = (a) 的 ocn_ms(现役 Ocean 件,bench_detail,开着分段计时)
  o1015 = 名单里 10-15 批的 Ocean;o22 = reference/confirm22_1130.csv 的 Ocean(登记的底用的那一列)
  m3    = 预演夜 m3 臂的相位和(compare/batch437/prevconf/prevconf_permat.csv,DBG 件)
  co / A / Ap / B = 10-15 批 ADPT log 的相位和 / 圈 A / 圈 A 扣剖析器 / 圈 B(第二十六批 scope_refine.py 的切法)
  T_lo = m3 + (Ap − co);T_hi = T_lo + (B − A)   <- 答二十五的算法写成逐阵的绝对时间
恒等式(逐阵取对数再按带平均):our ÷ ocn = (T_lo ÷ o1015) × (our ÷ T_lo) ÷ (ocn ÷ o1015)。
用法: python3 -I a_explain.py <repo> <rawlogs 解包目录/s2a>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_common import *
repo, raw = sys.argv[1], sys.argv[2]
lst, rows, D = load(repo, raw)
X = [D[r['mat']] for r in rows]

print('== 一、复算判词表(对 Ocean)==')
def table(key, tag):
    strat = []
    print(f'-- 分组:{tag}')
    for b in range(7):
        ds = [x['d'] for x in X if x[key] == b]
        if not ds: print(f'   {NAMES[b]:>7s} 没有阵'); continue
        n, m, se = mse(ds); strat.append((POP[b], m, se, n))
        g = math.exp(m); lo, hi = PRED[b]
        print(f'   {NAMES[b]:>7s} n={n:3d} GM={g:.3f} ({math.exp(m-2*se):.3f},{math.exp(m+2*se):.3f}) 登记 {lo:.2f}-{hi:.2f} {"命中" if lo <= g <= hi else ("低于下沿 %.3f" % (lo - g) if g < lo else "高于上沿 %.3f" % (g - hi))}')
    N = sum(p for p, *_ in strat); wm = sum(p * m for p, m, *_ in strat) / N; wse = math.sqrt(sum(p * p * s * s for p, _, s, _ in strat)) / N
    print(f'   全集:{len(strat)} 个带都有阵 = {len(strat) == 7},人口 {N};加权 GM={math.exp(wm):.3f} ({math.exp(wm-2*wse):.3f},{math.exp(wm+2*wse):.3f});mean(d)={wm:+.4f} se={wse:.4f} mean−2se={wm-2*wse:+.4f}')
    return wm, wse
table('cband', '当场 Ocean 耗时的带(判法脚本现在的做法)')
table('sband', '名单的抽样带(分层估计该用的分组,答三十一一节)')
n, m, se = mse([x['d'] for x in X]); print(f'   不加权(124 阵直接平均):GM={math.exp(m):.3f} ({math.exp(m-2*se):.3f},{math.exp(m+2*se):.3f})')
mv = [(x['mat'], NAMES[x['sband']], NAMES[x['cband']], x['o1015'], x['ocn_ms']) for x in X if x['sband'] != x['cband']]
print(f'   抽样带与当场带不同的 {len(mv)} 阵:' + '; '.join(f'{a} {b}→{c} ({d:.3f}→{e:.3f})' for a, b, c, d, e in mv))

print('\n== 二、各带的分解(带 = 当场 Ocean 耗时;只用 m3、10-15 重切、o22 都有的阵)==')
print(f'{"带":>7s} {"n":>3s} {"用":>3s} | {"读数":>6s} | {"登记区间":>11s} | 同一算法用在抽到的阵上 {"":>4s} | 逐阵预测 T÷o1015 lo–hi | Ocean 漂移 ocn÷o1015 / ocn÷o22 | 我方 our÷T_lo / our÷T_hi | 相位之外(µs,中位):(a) our−m3 / 10-15 Ap−co / B−co | scan(µs,中位):(a) / 10-15')
for b in list(range(7)) + ['all']:
    S0 = [x for x in X if b == 'all' or x['cband'] == b]
    S = [x for x in S0 if x['m3'] and x['p'] and x['o22']]
    if not S: continue
    act = gm([x['our_mean'] / x['ocn_ms'] for x in S0])
    R_s = gm([x['m3'] / x['o22'] for x in S]); cur = gm([x['p']['co'] / x['o1015'] for x in S]); A_ = gm([x['p']['A'] / x['o1015'] for x in S])
    Ap = gm([x['p']['Ap'] / x['o1015'] for x in S]); B_ = gm([x['p']['B'] / x['o1015'] for x in S])
    lo_s = R_s + (Ap - cur); hi_s = lo_s + (B_ - A_)
    tlo = lambda x: x['m3'] + (x['p']['Ap'] - x['p']['co']); thi = lambda x: tlo(x) + (x['p']['B'] - x['p']['A'])
    plo = gm([tlo(x) / x['o1015'] for x in S]); phi = gm([thi(x) / x['o1015'] for x in S])
    dr = gm([x['ocn_ms'] / x['o1015'] for x in S]); dr22 = gm([x['ocn_ms'] / x['o22'] for x in S])
    flo = gm([x['our_mean'] / tlo(x) for x in S]); fhi = gm([x['our_mean'] / thi(x) for x in S])
    oop = med([1000 * (x['our_mean'] - x['m3']) for x in S]); o1 = med([1000 * (x['p']['Ap'] - x['p']['co']) for x in S]); o2 = med([1000 * (x['p']['B'] - x['p']['co']) for x in S])
    sc = med([1000 * x['our_scan'] for x in S]); sc0 = med([1000 * x['p']['scan'] for x in S])
    reg = '1.13-1.34' if b == 'all' else f'{PRED[b][0]:.2f}-{PRED[b][1]:.2f}'
    print(f'{"全部" if b == "all" else NAMES[b]:>7s} {len(S0):3d} {len(S):3d} | {act:6.3f} | {reg:>11s} | R={R_s:.3f} → {lo_s:.3f}–{hi_s:.3f} | {plo:.3f}–{phi:.3f} | {dr:.3f} / {dr22:.3f} | {flo:.3f} / {fhi:.3f} | {oop:8.0f} / {o1:8.0f} / {o2:8.0f} | {sc:6.0f} / {sc0:6.0f}')
print('  读法:our÷T_lo 在 1 与 (T_hi÷T_lo) 之间 = 我方一侧落在预测的上下沿之间;< 1 = 相位之外的开销比 10-15 的下沿还小;> T_hi÷T_lo = 比上沿还大。')

print('\n== 三、逐阵:各带里对读数贡献最大的阵(d = ln(our÷ocn);贡献 = d − 带均值)==')
for b in (2, 4, 5, 6):
    S0 = sorted([x for x in X if x['cband'] == b], key=lambda x: -x['d']); mbar = sum(x['d'] for x in S0) / len(S0)
    print(f'-- {NAMES[b]} 带,n={len(S0)},mean(d)={mbar:+.3f}')
    print(f'   {"阵":18s} {"n(万行)":>8s} {"C_nnz(M)":>9s} {"分发":>6s} {"our":>8s} {"m3":>8s} {"our−m3":>8s} {"T_lo":>8s} {"T_hi":>8s} {"scan":>6s} {"ocn":>8s} {"o1015":>8s} {"比值":>6s} {"m3÷ocn":>7s} {"wf":>2s}')
    for x in S0:
        p = x['p']; tl = (x['m3'] + p['Ap'] - p['co']) if (x['m3'] and p) else float('nan'); th = (tl + p['B'] - p['A']) if p else float('nan')
        wf = x['oj'].get('decision', {}).get('workflow', '?') if x['oj'] else '?'
        print(f'   {x["mat"]:18s} {x["n"]/1e4 if x["n"] else 0:8.1f} {x["C_nnz"]/1e6:9.2f} {x.get("disp","?"):>6s} {x["our_mean"]:8.3f} {x["m3"] or float("nan"):8.3f} {x["our_mean"]-(x["m3"] or float("nan")):8.3f} {tl:8.3f} {th:8.3f} {x["our_scan"]:6.3f} {x["ocn_ms"]:8.3f} {x["o1015"]:8.3f} {x["our_mean"]/x["ocn_ms"]:6.2f} {(x["m3"] or float("nan"))/x["ocn_ms"]:7.2f} {wf:>2}')
