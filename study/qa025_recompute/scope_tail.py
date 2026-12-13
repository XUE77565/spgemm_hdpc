#!/usr/bin/env python3
"""scope_tail.py —— 10-15 批的 log 里,整次调用的墙钟减传输 ÷ 相位和(下称"外溢倍数")的分布与长尾,以及相位之外的时间落在调用的哪一段(零 GPU,库内件)。
输入:compare/batch437/prof/<阵>__ADPT.log、compare/batch437/batch_437.csv(OCN 臂)、compare/batch437/features.csv。
把计时轮按 dbg 时间戳切成四段:① start 到分发器的 [adapt] 行(宿主扫描);② [adapt] 到 h2d 相位报出(输入缓冲分配 + 上传);
③ h2d 报出到 d2h 相位报出(计算 + 相位之间 + 回传);④ d2h 报出到 done(释放)。
相位之外 = 墙钟 − 各相位之和;其中 ① 与 ④ 整段在相位之外,② 里扣掉 h2d、③ 里扣掉其余相位。
用途:给"整条管线口径"的首测写事前预测时,知道长尾是哪一段、哪些阵。DBG 件,含剖析器开销,是上界。
用法:python3 scope_tail.py <repo>
"""
import csv, glob, os, re, sys, math
repo = sys.argv[1]
TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$'); PROF = re.compile(r'\[(\w+)-prof\]\s+(\S+)\s+([\d.]+) ms')
def parse(path):
    L = open(path, errors='replace').read().splitlines(); si = di = None
    for i, l in enumerate(L):
        if 'T4f adaptive self_product: start' in l: si = i
        if 'T4f adaptive self_product: done' in l: di = i
    if si is None or di is None or di < si: return None
    t0 = float(TS.match(L[si]).group(1)); t1 = float(TS.match(L[di]).group(1))
    T = h = d = 0.0; ta = th = td = None; nfall = 0
    for l in L[si:di + 1]:
        m = TS.match(l)
        if not m: continue
        t = float(m.group(1)); s = m.group(2)
        if '[adapt]' in s and ta is None: ta = t
        if 'fallback' in s: nfall += 1
        p = PROF.search(s)
        if not p: continue
        v = float(p.group(3))
        if p.group(2) == 'TOTAL(GPU)': T += v
        elif p.group(2) == 'h2d':
            h += v
            if th is None: th = t
        elif p.group(2) == 'd2h': d += v; td = t
    if T <= 0 or ta is None or th is None or td is None: return None
    return dict(W=t1 - t0, T=T, h=h, d=d, scan=ta - t0, pre=max(th - ta - h, 0.0), mid=max(td - th - (T - h), 0.0), post=t1 - td, fall=nfall)
def fl(x):
    try: return float(x)
    except Exception: return None
OC = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    if r['arm'] == 'OCN' and fl(r['ms']): OC[r['mat']] = fl(r['ms'])
F = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
R = {}
for p in sorted(glob.glob(f'{repo}/compare/batch437/prof/*__ADPT.log')):
    m = os.path.basename(p)[:-len('__ADPT.log')]; x = parse(p)
    if x and m in OC and m in F: R[m] = x
med = lambda xs: sorted(xs)[len(xs) // 2]; q = lambda xs, p: sorted(xs)[min(int(len(xs) * p), len(xs) - 1)]
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
print(f'{len(R)} 阵')
print('带(Ocean 耗时)| n | 外溢倍数 一成位/中位/九成位/最大 | 相位之外 µs 中位:宿主扫描 / 上传之前 / 相位之间 / 释放 | 有回退的阵')
for lo, hi in ((0, 0.3), (0.3, 1), (1, 3), (3, 10), (10, 30), (30, 100), (100, 1e9)):
    s = [m for m in R if lo <= OC[m] < hi]
    if not s: continue
    X = [(R[m]['W'] - R[m]['h'] - R[m]['d']) / (R[m]['T'] - R[m]['h'] - R[m]['d']) for m in s]
    print(f'  {lo}–{hi if hi < 1e8 else "∞"} ms | {len(s):>3} | {q(X, .1):.2f} / {med(X):.2f} / {q(X, .9):.2f} / {max(X):.1f} | '
          f'{1000*med([R[m]["scan"] for m in s]):.0f} / {1000*med([R[m]["pre"] for m in s]):.0f} / {1000*med([R[m]["mid"] for m in s]):.0f} / {1000*med([R[m]["post"] for m in s]):.0f} | {sum(1 for m in s if R[m]["fall"])}')
print('外溢倍数最大的 12 阵:阵 / 倍数 / 相位和 ms / 相位之外 ms(扫描、上传前、相位间、释放)/ Ocean ms / 行数 / 回退')
top = sorted(R, key=lambda m: -(R[m]['W'] - R[m]['h'] - R[m]['d']) / (R[m]['T'] - R[m]['h'] - R[m]['d']))[:12]
for m in top:
    x = R[m]; co = x['T'] - x['h'] - x['d']
    print(f'   {m:<22} {(x["W"]-x["h"]-x["d"])/co:6.1f}  {co:9.3f}  {x["scan"]:8.3f} {x["pre"]:8.3f} {x["mid"]:8.3f} {x["post"]:9.3f}  {OC[m]:9.3f}  n={F[m]["n"]:>9}  {x["fall"]}')
# 30–100 ms 带的 GM 为什么是 3.9:去掉倍数 > 5 的阵再算
s = [m for m in R if 30 <= OC[m] < 100]
rat = lambda m: (R[m]['W'] - R[m]['h'] - R[m]['d']) / OC[m]
print(f'Ocean 30–100 ms:n={len(s)},墙钟减传输÷Ocean 的 GM {gm([rat(m) for m in s]):.3f};外溢倍数 > 5 的 {sum(1 for m in s if (R[m]["W"]-R[m]["h"]-R[m]["d"])/(R[m]["T"]-R[m]["h"]-R[m]["d"]) > 5)} 阵;去掉它们 GM {gm([rat(m) for m in s if (R[m]["W"]-R[m]["h"]-R[m]["d"])/(R[m]["T"]-R[m]["h"]-R[m]["d"]) <= 5]):.3f}')
# 四段在全集里各占相位之外时间的份额(逐阵份额的中位)
out = lambda m: R[m]['scan'] + R[m]['pre'] + R[m]['mid'] + R[m]['post']
for nm, k in (('宿主扫描', 'scan'), ('上传之前', 'pre'), ('相位之间', 'mid'), ('释放', 'post')):
    print(f'  {nm} 占相位之外时间的份额:全集中位 {med([R[m][k]/out(m) for m in R if out(m) > 0]):.2f};行数 ≥ 100 万的阵中位 {med([R[m][k]/out(m) for m in R if out(m) > 0 and int(F[m]["n"]) >= 1000000]):.2f};n < 5000 的阵中位 {med([R[m][k]/out(m) for m in R if out(m) > 0 and int(F[m]["n"]) < 5000]):.2f}')
