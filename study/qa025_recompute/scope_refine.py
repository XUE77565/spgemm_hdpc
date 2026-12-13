#!/usr/bin/env python3
"""scope_refine.py —— 把答二十四的"墙钟减传输"按"输入在设备上 → 输出在设备上"重切一遍(零 GPU,库内件)。
答二十四的 wall_scope.py 用的是 整次调用墙钟 − h2d − d2h。它把"回传之前给输出在宿主上分配缓冲"的时间也算了进去
(输出超过宿主池 8 GB 的阵,这一项是几秒),这一段属于回传,不属于管线。这里按 dbg 时间戳重切:
  扫描   = start 到 [adapt] 行(分发器在宿主上扫行指针)
  输入段 = [adapt] 行到 h2d 相位报出(输入缓冲分配 + 上传)          → 圈外
  管线   = h2d 报出到 d2h 之前最后一个相位报出(各相位 + 相位之间)
  输出段 = 最后一个计算相位报出到 d2h 报出(宿主缓冲分配 + 回传)    → 圈外
  释放   = d2h 报出到 done
口径 A(不含释放)= 扫描 + 管线;口径 B(含释放)= 扫描 + 管线 + 释放。
限定:10-15 的件;DBG 件(每个相位边界剖析器同步一次、打一行),所以两种口径都是上界;
"输出段"里若夹着工作缓冲的释放,也被划到了圈外,这一处偏向我方。
用法:python3 scope_refine.py <repo>
"""
import csv, glob, json, os, re, sys, math
repo = sys.argv[1]
TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$'); PROF = re.compile(r'\[(\w+)-prof\]\s+(\S+)\s+([\d.]+) ms')
def parse(path):
    L = open(path, errors='replace').read().splitlines(); si = di = None
    for i, l in enumerate(L):
        if 'T4f adaptive self_product: start' in l: si = i
        if 'T4f adaptive self_product: done' in l: di = i
    if si is None or di is None or di < si: return None
    t0 = float(TS.match(L[si]).group(1)); t1 = float(TS.match(L[di]).group(1))
    ta = None; segs = []   # 每次管线尝试(回退时有两次):(h2d 报出时刻, 最后计算相位报出时刻, d2h 报出时刻)
    th = tl = None; T = h = d = 0.0; nph = 0
    for l in L[si:di + 1]:
        m = TS.match(l)
        if not m: continue
        t = float(m.group(1)); s = m.group(2)
        if '[adapt]' in s and ta is None: ta = t
        p = PROF.search(s)
        if not p: continue
        v = float(p.group(3)); nm = p.group(2)
        if nm == 'TOTAL(GPU)': T += v; continue
        nph += 1
        if nm == 'h2d': h += v; th = t; tl = t
        elif nm == 'd2h':
            d += v
            if th is not None: segs.append((th, tl, t))
        else: tl = t
    if T <= 0 or ta is None or not segs: return None
    pipe = sum(b - a for a, b, c in segs); outseg = sum(c - b for a, b, c in segs)
    return dict(co=T - h - d, wn=t1 - t0 - h - d, scan=ta - t0, pipe=pipe, free=t1 - segs[-1][2], outseg=outseg - d, nph=nph)
def fl(x):
    try: return float(x)
    except Exception: return None
OC = {}
for p in glob.glob(f'{repo}/compare/batch437/ocn_stats/*.json'):
    try: j = json.load(open(p))
    except Exception: continue
    if j.get('total_time'): OC[os.path.basename(p)[:-5]] = float(j['total_time'])
L337 = set(r['mat'] for r in csv.DictReader(open(f'{repo}/compare/l0_337/b_337.csv')))
R = {}
for p in sorted(glob.glob(f'{repo}/compare/batch437/prof/*__ADPT.log')):
    m = os.path.basename(p)[:-len('__ADPT.log')]; x = parse(p)
    if x and m in OC: R[m] = x
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)); med = lambda xs: sorted(xs)[len(xs) // 2]
print(f'{len(R)} 阵')
def row(tag, s):
    if not s: return
    A = lambda m: R[m]['scan'] + R[m]['pipe']; B = lambda m: A(m) + R[m]['free']
    A8 = lambda m: max(A(m) - 0.008 * R[m]['nph'], R[m]['co'])     # 每个相位边界扣 8 µs 的剖析器开销(1138_bus 时间线上的读数)
    print(f'  {tag:<18} n={len(s):>3} | 现行(相位和) {gm([R[m]["co"]/OC[m] for m in s]):.3f} 赢 {sum(1 for m in s if R[m]["co"] < OC[m]):>3}'
          f' | 口径 A {gm([A(m)/OC[m] for m in s]):.3f} 赢 {sum(1 for m in s if A(m) < OC[m]):>3}'
          f' | A 再扣剖析器 {gm([A8(m)/OC[m] for m in s]):.3f} 赢 {sum(1 for m in s if A8(m) < OC[m]):>3}'
          f' | 口径 B {gm([B(m)/OC[m] for m in s]):.3f}'
          f' | 答二十四的墙钟减传输 {gm([R[m]["wn"]/OC[m] for m in s]):.3f}'
          f' | A÷相位和 中位 {med([A(m)/R[m]["co"] for m in s]):.2f} | 输出段(不含 d2h)中位 {1000*med([R[m]["outseg"] for m in s]):.0f} µs,最大 {max(R[m]["outseg"] for m in s):.0f} ms')
ms = sorted(R)
row('全部', ms); row('337 清单', [m for m in ms if m in L337]); row('其余(first100)', [m for m in ms if m not in L337])
for lo, hi in ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9)):
    row(f'ocn {lo}–{hi if hi < 1e8 else "∞"} ms', [m for m in ms if lo <= OC[m] < hi])
big = [m for m in ms if R[m]['outseg'] > 100]
print(f'输出段(不含 d2h)超过 100 ms 的 {len(big)} 阵:', ', '.join(f'{m}({R[m]["outseg"]/1000:.1f}s)' for m in sorted(big, key=lambda m: -R[m]['outseg'])))
