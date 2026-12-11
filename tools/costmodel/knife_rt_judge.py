#!/usr/bin/env python3
"""knife_rt_judge.py —— 发射线五刀配对计时判定(compute-only 铁律,答十九 §4 判法)。
臂:base(HEAD 干净)/ knife(五刀+修复)/ aa(knife 复跑=噪声底);每臂每阵 R=6 轮取中位。
判:< 1 ms 带内带符号 GM(knife÷base)须超出 A/A 带内 GM 两个标准误;≥1 ms 阵 GM ≤ 1.005。
并排:整次调用墙钟减 h2d/d2h(盲区对照,两量同向才算)。
"""
import glob, math, os, re
from collections import defaultdict
import numpy as np

W = '/tmp/knife_rt'
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
H2D = re.compile(r'\[(?:hash|mrg3)-prof\] h2d\s+([\d.]+)')
D2H = re.compile(r'\[(?:hash|mrg3)-prof\] d2h\s+([\d.]+)')
T_RE = re.compile(r'^Time:\s+([\d.]+)', re.M)

def co(path):
    s = open(path, errors='ignore').read()
    t = TOT.findall(s)
    if not t: return None
    h = H2D.findall(s); d = D2H.findall(s)
    return float(t[-1]) - (float(h[-1]) if h else 0) - (float(d[-1]) if d else 0)

def wall_net(path):
    s = open(path, errors='ignore').read()
    mt = T_RE.findall(s); h = H2D.findall(s); d = D2H.findall(s)
    if not mt: return None
    return float(mt[-1]) - (float(h[-1]) if h else 0) - (float(d[-1]) if d else 0)

runs = defaultdict(lambda: defaultdict(list)); walls = defaultdict(lambda: defaultdict(list))
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]
    parts = b.rsplit('.', 2)          # mat.arm.rN
    if len(parts) != 3: continue
    m, arm, r = parts
    if arm not in ('base', 'knife', 'aa'): continue
    c = co(p)
    if c and c > 0: runs[m][arm].append(c)
    w = wall_net(p)
    if w and w > 0: walls[m][arm].append(w)

med = lambda v: float(np.median(v)) if v else None
small_lr, mid_lr = [], []
print(f'{len(runs)} 阵有读数')
for m, d in sorted(runs.items()):
    if not all(d.get(a) for a in ('base', 'knife')): continue
    b, k = med(d['base']), med(d['knife'])
    lr = math.log(k / b)
    (small_lr if b < 1.0 else mid_lr).append((m, b, lr))
    # aa 臂读数在下方 A/A 段统一处理
def band(name, xs):
    if not xs: print(f'{name}: 无阵'); return
    lrs = [x[2] for x in xs]
    gm = math.exp(float(np.mean(lrs)))
    se = float(np.std(lrs, ddof=1) / math.sqrt(len(lrs))) if len(lrs) > 1 else 0
    print(f'{name}: n={len(xs)} GM(knife÷base)={gm:.4f} ±2se={2*se:.4f}')
    xs.sort(key=lambda x: x[2])
    print(f'  最快3:{[(x[0], round(math.exp(x[2]),3)) for x in xs[:3]]}')
    print(f'  最慢3:{[(x[0], round(math.exp(x[2]),3)) for x in xs[-3:]]}')
    return gm, se
g_s = band('< 1 ms(主战场)', small_lr)
g_m = band('≥ 1 ms(护栏)', mid_lr)
# A/A 底(同带)
aa_small, aa_mid = [], []
for m, d in runs.items():
    if not (d.get('aa') and d.get('knife')): continue
    b = med(d['base'])
    if b is None: continue
    lr = math.log(med(d['knife']) / med(d['aa']))
    (aa_small if b < 1.0 else aa_mid).append(lr)
for nm, xs in (('<1ms A/A', aa_small), ('≥1ms A/A', aa_mid)):
    if xs:
        print(f'{nm}: GM={math.exp(float(np.mean(xs))):.4f} se={float(np.std(xs,ddof=1)/math.sqrt(len(xs))) if len(xs)>1 else 0:.4f} n={len(xs)}')
# 墙钟减传输(盲区对照)
ws, wm = [], []
for m, d in walls.items():
    if not all(d.get(a) for a in ('base','knife')): continue
    b, k = med(d['base']), med(d['knife'])
    (ws if b < 1.0 else wm).append(math.log(k/b))
for nm, xs in (('<1ms 墙钟-传输', ws), ('≥1ms 墙钟-传输', wm)):
    if xs: print(f'{nm}: GM={math.exp(float(np.mean(xs))):.4f} n={len(xs)}')

# ── 相位归因:四胶水相位 + accumulate 每臂中位(µs),验证各刀去处 ──
PH = ('count_flop', 'est_scan', 'binning', 'cnnz_scan', 'accumulate')
ph_acc = defaultdict(lambda: defaultdict(list))
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]
    parts = b.rsplit('.', 2)
    if len(parts) != 3: continue
    m, arm, r = parts
    if arm not in ('base', 'knife', 'pf'): continue
    s = open(p, errors='ignore').read()
    for ph in PH:
        for v in re.findall(r'\[hash-prof\] ' + ph + r'\s+([\d.]+) ms', s)[-1:]:
            ph_acc[(m, ph)][arm].append(float(v) * 1e3)
print('\n相位中位(µs, base→knife / base→pf):')
agg = defaultdict(lambda: defaultdict(list))
for (m, ph), d in ph_acc.items():
    for arm in ('base', 'knife', 'pf'):
        if d.get(arm): agg[ph][arm].append(float(np.median(d[arm])))
for ph in PH:
    a = agg[ph]
    if a.get('base') and a.get('knife'):
        line = f'  {ph:12s} base={float(np.median(a["base"])):7.1f} knife={float(np.median(a["knife"])):7.1f}'
        if a.get('pf'):
            line += f' pf={float(np.median(a["pf"])):7.1f}'
        print(line)
