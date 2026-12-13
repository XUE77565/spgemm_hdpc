#!/usr/bin/env python3
"""output_roof.py —— 输出阶段(我方 compact+sort、Ocean 的 epilogue)离带宽屋顶多远(零 GPU,库内件)。
输入:compare/batch437/hmerge_n1_phase_permat.csv(夜 1,c23 臂 compact+sort 的 µs)、reference/confirm23.csv、
      compare/batch437/ocn_stats/<阵>.json(C 的 nnz;Ocean 的 epilogue 份额)。
屋顶:把输出的每个条目从暂存区搬到终态,读 16 B(8 B 键 + 8 B 值)、写 12 B(4 B 列号 + 8 B 值),共 28 B;
带宽取 1.5 TB/s(答二十三由 est_scan 的斜率折算的数,不是量出来的)。屋顶时间 = nnz(C) × 28 B ÷ 1.5 TB/s。
这是一条下界:不含排序、不含行指针、不含发射开销。只看倍数的量级,以及我方与 Ocean 谁离它更远。
用法:python3 output_roof.py <repo>
"""
import csv, json, sys, os, math
repo = sys.argv[1]
BW = 1.5e12; BYTES = 28.0
P = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')):
    P.setdefault(r['mat'], {})[r['phase']] = float(r['base_us']) / 1000.0
def fl(x):
    try: return float(x)
    except Exception: return None
C23 = {r['mat']: (fl(r['adpt_ms']), fl(r['ocn_ms'])) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
def leaves(o):
    if isinstance(o, dict):
        for v in o.values(): yield from leaves(v)
    elif isinstance(o, (int, float)): yield float(o)
med = lambda xs: sorted(xs)[len(xs) // 2]
q = lambda xs, p: sorted(xs)[int(len(xs) * p)]
rows = []
for m, ph in P.items():
    p = f'{repo}/compare/batch437/ocn_stats/{m}.json'
    if not os.path.exists(p) or m not in C23 or not C23[m][0] or not C23[m][1]: continue
    j = json.load(open(p))
    if not j.get('timing') or not j.get('total_time'): continue
    co = sum(v for k, v in ph.items() if k not in ('h2d', 'd2h'))
    if not (0.93 <= co / C23[m][0] <= 1.07): continue
    cn = float(j['C']['nnz'])
    roof = cn * BYTES / BW * 1000.0            # ms
    ours = ph.get('compact+sort', 0.0)
    ep = sum(leaves(j['timing'].get('epilogue', {}))) * C23[m][1] / float(j['total_time'])
    if roof <= 0 or ours <= 0 or ep <= 0: continue
    rows.append((m, C23[m][1], cn, roof, ours, ep, co))
print(f'相位齐全且两边输出阶段都有读数的阵:{len(rows)}')
def rep(tag, sel):
    if len(sel) < 5: return
    a = [r[4] / r[3] for r in sel]; b = [r[5] / r[3] for r in sel]; c = [r[4] / r[5] for r in sel]
    print(f'  {tag:<16} n={len(sel):>3} | 我方 compact+sort ÷ 屋顶:中位 {med(a):.1f}(一成位 {q(a, .1):.1f},九成位 {q(a, .9):.1f})'
          f' | Ocean epilogue ÷ 屋顶:中位 {med(b):.1f}({q(b, .1):.1f},{q(b, .9):.1f})'
          f' | 我方 ÷ Ocean:中位 {med(c):.2f},我方更慢 {sum(1 for x in c if x > 1)} 阵'
          f' | 若我方输出阶段降到 Ocean 的水平,带内 GM 从 {math.exp(sum(math.log(r[6]/r[1]) for r in sel)/len(sel)):.3f} 变成 {math.exp(sum(math.log((r[6]-max(r[4]-r[5],0))/r[1]) for r in sel)/len(sel)):.3f}')
rep('全部', rows)
for lo, hi in ((1, 3), (3, 10), (10, 30), (3, 30), (30, 1e9)):
    rep(f'Ocean {lo}–{hi if hi < 1e8 else "∞"} ms', [r for r in rows if lo <= r[1] < hi])
# nnz(C) 分档看倍数是否随规模收敛到屋顶
print('按 nnz(C) 分档(我方 compact+sort ÷ 屋顶 的中位 / Ocean ÷ 屋顶 的中位 / 阵数):')
for lo, hi in ((0, 1e6), (1e6, 3e6), (3e6, 1e7), (1e7, 3e7), (3e7, 1e8), (1e8, 1e12)):
    s = [r for r in rows if lo <= r[2] < hi]
    if len(s) >= 3: print(f'   nnz(C) {lo:.0e}–{hi:.0e}: {med([r[4]/r[3] for r in s]):6.1f} / {med([r[5]/r[3] for r in s]):6.1f} / {len(s)}')
