#!/usr/bin/env python3
"""wall_scope.py —— compute-only 与"整次调用的墙钟减传输"之间差多少;换成后者,对 Ocean 的比值变成多少(零 GPU,库内件)。
输入:compare/batch437/prof/<阵>__ADPT.log(10-15 批,DBG 构建,dbg 行带启动以来的毫秒时间戳)、
      compare/batch437/batch_437.csv(同批的 ADPT 与 OCN 两臂)、compare/batch437/features.csv、compare/l0_337/b_337.csv。
每个 log 取最后一轮(计时轮):"T4f adaptive self_product: start" 到 "…: done" 的时间差 = 整次调用的墙钟 W;
该轮里各 "-prof] TOTAL(GPU)" 之和 T、h2d 之和 h、d2h 之和 d。compute-only = T − h − d;墙钟减传输 = W − h − d。
Ocean 的 total_time 是它一次迭代的墙钟(CALIBRATION.md:9,传输在圈外,分配与分析在圈内)。
DBG 构建每行 dbg 要写一次无缓冲的 stderr:另报一列"每行扣 3 µs"的墙钟(3 µs 是放宽的估计,相邻两行 dbg 的间隔最小 1–2 µs)。
这些是 10-15 的件;之后的七把刀只动了相位之内,相位之外的活没动。只看量级与构成。
用法:python3 wall_scope.py <repo>
"""
import csv, glob, os, re, sys, math
repo = sys.argv[1]
TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$')
PROF = re.compile(r'\[(\w+)-prof\]\s+(\S+)\s+([\d.]+) ms')
def parse(path):
    L = open(path, errors='replace').read().splitlines()
    si = di = None
    for i, l in enumerate(L):
        if 'T4f adaptive self_product: start' in l: si = i
        if 'T4f adaptive self_product: done' in l: di = i
    if si is None or di is None or di < si: return None
    t0 = float(TS.match(L[si]).group(1)); t1 = float(TS.match(L[di]).group(1))
    T = h = d = 0.0; nline = 0; path_ = set(); t_adapt = None; ph = {}
    for l in L[si:di + 1]:
        m = TS.match(l)
        if not m: continue
        nline += 1
        if '[adapt]' in m.group(2) and t_adapt is None: t_adapt = float(m.group(1))
        p = PROF.search(m.group(2))
        if not p: continue
        path_.add(p.group(1))
        v = float(p.group(3))
        if p.group(2) == 'TOTAL(GPU)': T += v
        elif p.group(2) == 'h2d': h += v
        elif p.group(2) == 'd2h': d += v
        else: ph[p.group(2)] = ph.get(p.group(2), 0.0) + v
    if T <= 0: return None
    return dict(W=t1 - t0, T=T, h=h, d=d, n=nline, path='+'.join(sorted(path_)), disp=(t_adapt - t0) if t_adapt else 0.0)
def fl(x):
    try: return float(x)
    except Exception: return None
B = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    v = fl(r['ms'])
    if v: B.setdefault(r['mat'], {})[r['arm']] = v
F = {r['mat']: int(r['n']) for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
L337 = set(r['mat'] for r in csv.DictReader(open(f'{repo}/compare/l0_337/b_337.csv')))
R = {}
for p in sorted(glob.glob(f'{repo}/compare/batch437/prof/*__ADPT.log')):
    m = os.path.basename(p)[:-len('__ADPT.log')]
    x = parse(p)
    if x: R[m] = x
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
med = lambda xs: sorted(xs)[len(xs) // 2] if xs else float('nan')
mats = [m for m in R if m in B and 'OCN' in B[m] and 'ADPT' in B[m] and m in F]
print(f'有计时轮的 ADPT log {len(R)} 件;与 OCN、ADPT 读数和特征表都对得上的 {len(mats)} 阵')
# 自检:log 里的 compute-only 对 batch_437.csv 的 ADPT 列
chk = [(R[m]['T'] - R[m]['h'] - R[m]['d']) / B[m]['ADPT'] for m in mats]
print(f'自检:log 的 compute-only ÷ csv 的 ADPT,GM {gm(chk):.4f},最小 {min(chk):.3f},最大 {max(chk):.3f}')
def row(tag, sel):
    if not sel: return
    co = [R[m]['T'] - R[m]['h'] - R[m]['d'] for m in sel]
    wn = [R[m]['W'] - R[m]['h'] - R[m]['d'] for m in sel]
    wn3 = [max(R[m]['W'] - R[m]['h'] - R[m]['d'] - 0.003 * R[m]['n'], c) for m, c in zip(sel, co)]
    oc = [B[m]['OCN'] for m in sel]
    out = [w - c for w, c in zip(wn, co)]
    print(f'  {tag:<26} n={len(sel):>3} | compute-only÷Ocean {gm([a/b for a, b in zip(co, oc)]):.3f} 赢 {sum(1 for a, b in zip(co, oc) if a < b):>3}'
          f' | 墙钟减传输÷Ocean {gm([a/b for a, b in zip(wn, oc)]):.3f} 赢 {sum(1 for a, b in zip(wn, oc) if a < b):>3}'
          f' | 每行扣 3 µs {gm([a/b for a, b in zip(wn3, oc)]):.3f}'
          f' | 墙钟减传输÷compute-only 中位 {med([w/c for w, c in zip(wn, co)]):.2f}'
          f' | 相位之外的时间中位 {1000*med(out):.0f} µs')
print('全部与分组(Ocean = 同批 OCN 臂):')
row('全部', mats)
row('337 清单', [m for m in mats if m in L337]); row('其余(first100)', [m for m in mats if m not in L337])
row('走 merge3', [m for m in mats if R[m]['path'] == 'mrg3']); row('走哈希', [m for m in mats if 'hash' in R[m]['path']])
print('按 Ocean 耗时分带:')
for lo, hi in ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9)):
    row(f'ocn {lo}–{hi if hi < 1e8 else "∞"} ms', [m for m in mats if lo <= B[m]['OCN'] < hi])
# 分发器的宿主扫描(start 到 [adapt] 行)
big = sorted(((R[m]['disp'], m) for m in mats), reverse=True)[:8]
print('计时轮里 start 到 [adapt] 行(分发器在宿主上扫一遍行指针)最长的 8 阵:ms / 行数 / compute-only ms')
for dms, m in big:
    print(f'   {m:<22} {dms:7.3f}  n={F[m]:>9}  co={R[m]["T"] - R[m]["h"] - R[m]["d"]:8.3f}')
ds = [R[m]['disp'] / (R[m]['T'] - R[m]['h'] - R[m]['d']) for m in mats if F[m] >= 1000000]
print(f'行数 ≥ 100 万的 {len(ds)} 阵:这段扫描 ÷ compute-only 的中位 {med(ds):.3f},最大 {max(ds):.3f}')
# 几个例子的逐段时间线
for ex in ('1138_bus', 'bcsstk12', '333SP'):
    if ex in R:
        x = R[ex]; print(f'例 {ex}: W={x["W"]:.3f} T={x["T"]:.3f} h2d={x["h"]:.3f} d2h={x["d"]:.3f} → compute-only {x["T"]-x["h"]-x["d"]:.3f},墙钟减传输 {x["W"]-x["h"]-x["d"]:.3f};Ocean {B[ex]["OCN"]:.3f};dbg 行 {x["n"]};路径 {x["path"]}')
