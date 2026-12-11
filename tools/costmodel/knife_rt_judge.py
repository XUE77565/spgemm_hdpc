#!/usr/bin/env python3
"""knife_rt_judge.py v2 —— 发射线五刀配对计时判定(答二十 §四 全规)。
臂(每轮内四臂交错跑,抗漂移):base=4713e54 干净树(07f775555476b176) / knife=d9a6212(9675c9db59db35bd)
   / aa=knife 复跑(噪声底) / pf=knife+PIPEFUSE=1(env 臂)。
量:compute-only = TOTAL(GPU)−h2d−d2h(铁律),每阵每臂 6 轮中位。
有效性(不满足→整批只当预读数):
  E1 四臂交错 ✓(脚本结构);E2 A/A 干净:全体 |GM(aa÷knife)|≤0.5%,≥1ms 阵超±5% 的 ≤2%;
  E3 阴性对照:未碰相位(count_flop/mh_construct/mh_merge/retry/d2h)带内 GM(knife÷base)
     落在同相位 A/A 的两个标准误内。
过线(<1ms 带):mean(d)<0 ∧ |mean(d)|>|mean(a)|+2se(a) ∧ mean(d)+2se(d)<0;
     ≥1ms 带:GM(knife÷base)≤1.005;墙钟−传输 <1ms 带同向(GM<1);<1ms 阵不作单阵裁决。
按相位归刀:相位→刀映射 + 该动/不该动阵分组;① 按 c61 bin 数分组(census bins 行计)。
预测(外部模型算术):<1ms 带 GM 0.86 上下;>0.93 / <0.72 / 反向 → 停下解释。
"""
import glob, math, os, re, sys
from collections import defaultdict
import numpy as np

W = '/tmp/knife_rt'
PH_NEG = ('count_flop', 'mh_construct', 'mh_merge', 'retry', 'd2h')
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
H2D = re.compile(r'\[(?:hash|mrg3)-prof\] h2d\s+([\d.]+)')
D2H = re.compile(r'\[(?:hash|mrg3)-prof\] d2h\s+([\d.]+)')
T_RE = re.compile(r'^Time:\s+([\d.]+)', re.M)
BINS_RE = re.compile(r'\[hash\] bins: (.*)')
ADPT_RE = re.compile(r'\[adapt\].*→ (hash|merge3|dense|cuSPARSE)')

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

def nbins(path):
    s = open(path, errors='ignore').read()
    m = BINS_RE.findall(s)
    if not m: return 0
    return len([x for x in m[-1].split() if ':' in x and 1 <= int(x.split(':')[0]) <= 10])   # 经 c61 的梯上 bin(答二十一§六.4)

def dispatch(path):
    s = open(path, errors='ignore').read()
    m = ADPT_RE.findall(s)
    return m[-1] if m else '?'

med = lambda v: float(np.median(v)) if v else None
runs, walls, nbin_tab, disp_tab = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list)), {}, {}
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]
    parts = b.rsplit('.', 2)
    if len(parts) != 3: continue
    m, arm, r = parts
    if arm not in ('base', 'knife', 'aa', 'pf'): continue
    c = co(p)
    if c and c > 0:
        runs[m][arm].append(c)
        if arm == 'base':
            nbin_tab[m] = nbins(p)
            disp_tab[m] = dispatch(p)
    w = wall_net(p)
    if w and w > 0: walls[m][arm].append(w)

small = {m: d for m, d in runs.items() if med(d.get('base', [])) is not None and med(d['base']) < 1.0}
mid   = {m: d for m, d in runs.items() if med(d.get('base', [])) is not None and med(d['base']) >= 1.0}
print(f'# 电池:小阵带 {len(small)} / ≥1ms 带 {len(mid)};四臂逐轮交错;base=4713e54 knife=d9a6212')

def lr_tab(tab):
    out = {}
    for m, d in tab.items():
        if not (d.get('base') and d.get('knife')): continue
        out[m] = (math.log(med(d['knife']) / med(d['base'])),
                  math.log(med(d['knife']) / med(d['aa'])) if d.get('aa') else None)
    return out

def band_stats(name, tab):
    T = lr_tab(tab)
    if not T:
        print(f'== {name}: 无阵'); return None
    d = np.array([v[0] for v in T.values()]); a = np.array([v[1] for v in T.values() if v[1] is not None])
    n, na = len(d), len(a)
    sd = float(np.std(d, ddof=1)) if n > 1 else 0.0
    sa = float(np.std(a, ddof=1)) if na > 1 else 0.0
    sed, sea = sd / math.sqrt(n) if n > 1 else 0.0, sa / math.sqrt(na) if na > 1 else 0.0
    md, ma = float(np.mean(d)), float(np.mean(a)) if na else 0.0
    print(f'== {name}: n={n} GM(knife÷base)={math.exp(md):.4f} mean(d)={md:+.4f}±{sed:.4f} | mean(a)={ma:+.4f}±{sea:.4f}')
    return dict(n=n, gm=math.exp(md), md=md, sed=sed, ma=ma, sea=sea, T=T)

def verdict(small_st, mid_st, e2_ok=True, e3_ok=True):
    print('\n── 过线判定(答二十§四/二十一§六)──')
    if not (e2_ok and e3_ok):
        print('**判定:本批只当预读数(有效性 E2/E3 未全过,不出过线结论)**')
        return False
    ok = True
    if small_st:
        c1 = small_st['md'] < 0
        c2 = abs(small_st['md']) > abs(small_st['ma']) + 2 * small_st['sea']
        c3 = small_st['md'] + 2 * small_st['sed'] < 0
        print(f'<1ms: mean(d)<0 {c1} | 超 A/A 两倍标准误 {c2} | mean(d)+2se(d)<0 {c3} → GM={small_st["gm"]:.4f}(预测 0.86;>0.93/<0.72/反向须停下解释)')
        ok &= c1 and c2 and c3
    if mid_st:
        c4 = mid_st['gm'] <= 1.005
        print(f'≥1ms: GM≤1.005 {c4} → {mid_st["gm"]:.4f}')
        ok &= c4
        big = [(m, math.exp(v[0])) for m, v in mid_st['T'].items() if math.exp(v[0]) > 1.05]
        if big:
            print(f'  超 1.05 的阵({len(big)},须加量交错再判): {sorted(big, key=lambda x: -x[1])[:5]}')
    w_small = [math.log(med(walls[m]['knife']) / med(walls[m]['base'])) for m in small if walls.get(m, {}).get('base') and walls.get(m, {}).get('knife')]
    if w_small:
        wg = math.exp(float(np.mean(w_small)))
        print(f'墙钟−传输 <1ms 带 GM={wg:.4f}(同向<1 {"✓" if wg < 1 else "✗"})')
        ok &= wg < 1
    print(f'\n**判定:{"过线" if ok else "不过线(按归刀表处置)"}**')
    return ok

aa_all = [math.log(med(d['knife']) / med(d['aa'])) for d in list(small.values()) + list(mid.values()) if d.get('aa') and med(d['aa']) > 0]
e2_ok = True
if aa_all:
    g = math.exp(float(np.mean(aa_all)))
    n5 = sum(1 for m, d in mid.items() if d.get('aa') and med(d['aa']) > 0 and abs(math.log(med(d['knife']) / med(d['aa']))) > math.log(1.05))
    n5_gate = max(1, int(0.02 * len(mid)))
    e2_ok = abs(math.log(g)) <= math.log(1.005) and n5 <= n5_gate
    print(f'[E2 A/A] 全体 GM={g:.4f}(门 ±0.5%) | ≥1ms 超±5% 阵数={n5}(门 ≤{n5_gate}) → {"过✓" if e2_ok else "未过✗"}')

def phases(path):
    cur, out = {}, None
    for line in open(path, errors='ignore'):
        m = re.search(r'\[hash-prof\] (\S+)\s+([\d.]+) ms', line)
        if not m: continue
        k, v = m.group(1), float(m.group(2))
        if k.startswith('TOTAL'): out = cur; cur = {}
        else: cur[k] = cur.get(k, 0.0) + v
    return out or cur
ph_b, ph_k, ph_a = defaultdict(dict), defaultdict(dict), defaultdict(dict)
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]; parts = b.rsplit('.', 2)
    if len(parts) != 3: continue
    m, arm, r = parts
    if arm not in ('base', 'knife', 'aa'): continue
    for k, v in phases(p).items():
        tgt = {'base': ph_b, 'knife': ph_k, 'aa': ph_a}[arm]
        tgt[(m, k)].setdefault(arm if arm != 'base' else 'base', []).append(v * 1e3)

print('\n[E3 阴性对照] 未碰相位 GM(knife÷base) vs 同相位 A/A ±2se:')
e3_ok = True
for ph in PH_NEG:
    lrs, aas = [], []
    for key, d in ph_b.items():
        m, k = key
        if k != ph or not (d.get('base') and ph_k.get(key, {}).get('knife')): continue
        b = float(np.median(d['base'])); kk = float(np.median(ph_k[key]['knife']))
        if b > 5: lrs.append(math.log(kk / b))
        if ph_a.get(key, {}).get('aa'):
            a = float(np.median(ph_a[key]['aa']))
            if a > 5 and kk > 5: aas.append(math.log(kk / a))
    if not lrs: continue
    g = math.exp(float(np.mean(lrs)))
    sea = float(np.std(aas, ddof=1) / math.sqrt(len(aas))) if len(aas) > 1 else 0.0
    ma = float(np.mean(aas)) if aas else 0.0
    inband = abs(math.log(g) - ma) <= 2 * sea + 1e-9
    e3_ok &= inband
    print(f'  {ph:13s} GM={g:.4f} | A/A mean={ma:+.4f}±{sea:.4f} → {"带内✓" if inband else "出带✗(漂移)"}')

small_st = band_stats('<1ms 主战场', small)
mid_st = band_stats('≥1ms 护栏', mid)
verdict(small_st, mid_st, e2_ok, e3_ok)

# ── 分流分组(答二十一§六.3:merge3 组=整阵阴性对照;hash 组=真人口)──
h_small = {m: d for m, d in small.items() if disp_tab.get(m) == 'hash'}
m_small = {m: d for m, d in small.items() if disp_tab.get(m) == 'merge3'}
hs_st = band_stats('<1ms · hash 派发(真人口,预测 0.86,窗 0.72-0.93)', h_small)
band_stats('<1ms · merge3 派发(整阵阴性对照)', m_small)
if hs_st:
    p1 = 0.72 <= hs_st['gm'] <= 0.93
    exp_band = math.exp((len(h_small) / max(1, len(small))) * math.log(hs_st['gm']))
    print(f'  预测判词:hash 人口 GM {hs_st["gm"]:.4f} 在窗内 {"✓" if p1 else "✗"} | 按占比 {len(h_small)}/{len(small)} 换算整带预期 {exp_band:.4f}')

print('\n── 按相位归刀 ──')
KNIFE_OF = {'cnnz_scan': '①b(+④ rows>1024)', 'binning': '②', 'est_scan': '④(rows>1024)', 'accumulate': '①(c61)', 'compact+sort': '⑤'}
for ph, kf in KNIFE_OF.items():
    lrs, aas = [], []
    for key, d in ph_b.items():
        m, k = key
        if k != ph or not (d.get('base') and ph_k.get(key, {}).get('knife')): continue
        b = float(np.median(d['base'])); kk = float(np.median(ph_k[key]['knife']))
        if b <= 5: continue
        lrs.append((m, math.log(kk / b)))
        if ph_a.get(key, {}).get('aa'):
            a = float(np.median(ph_a[key]['aa']))
            if a > 5: aas.append(math.log(kk / a))
    if not lrs: continue
    xs = [x[1] for x in lrs]
    g = math.exp(float(np.mean(xs)))
    sea = float(np.std(aas, ddof=1) / math.sqrt(len(aas))) if len(aas) > 1 else 0.0
    ma = float(np.mean(aas)) if aas else 0.0
    tag = '记收益' if math.log(g) < ma - 2 * sea else ('不记(留刀)' if abs(math.log(g) - ma) <= 2 * sea else '回退候选(变慢)')
    print(f'  {ph:13s} [{kf}] n={len(xs)} GM={g:.4f} vs A/A {ma:+.4f}±{sea:.4f} → {tag}')
    lrs.sort(key=lambda x: x[1])
    print(f'    最快3:{[(m, round(math.exp(x), 3)) for m, x in lrs[:3]]} 最慢3:{[(m, round(math.exp(x), 3)) for m, x in lrs[-3:]]}')

band_stats('①组A:单 c61 bin', {m: d for m, d in runs.items() if nbin_tab.get(m) == 1})
g2 = band_stats('①组B:≥2 c61 bins', {m: d for m, d in runs.items() if (nbin_tab.get(m) or 0) >= 2})
if g2 and g2['gm'] >= 1.0:
    print('  ⚠ 组B(重叠组)未降——先出 4 流 nsys 表(答二十§一)')

pf = {m: d for m, d in runs.items() if d.get('pf') and d.get('knife')}
if pf:
    lrs = {m: math.log(med(d['pf']) / med(d['knife'])) for m, d in pf.items()}
    g_all = math.exp(float(np.mean(list(lrs.values()))))
    sub = [x for m, x in lrs.items() if med(pf[m]['knife']) < 1.0]
    g_s = math.exp(float(np.mean(sub))) if sub else float('nan')
    print(f'\n[pf 臂 PIPEFUSE=1 vs knife] 全体 GM={g_all:.4f} | <1ms 子集 GM={g_s:.4f}(翻默认须另:值级门+独立 commit)')

with open('/tmp/knife_rt/knife_rt_permat.csv', 'w') as f:
    f.write('mat,band,nbins,base_us,knife_us,aa_us,pf_us,ln_knife_base,ln_knife_aa,ln_wallnet_knife_base\n')
    for m, d in sorted(runs.items()):
        b = med(d.get('base', []))
        if b is None: continue
        k, a, p = med(d.get('knife', [])), med(d.get('aa', [])), med(d.get('pf', []))
        wb, wk = med(walls.get(m, {}).get('base', [])), med(walls.get(m, {}).get('knife', []))
        f.write(f'{m},{"small" if b < 1 else "mid"},{nbin_tab.get(m, 0)},{b*1e3:.1f},{(k or 0)*1e3:.1f},{(a or 0)*1e3:.1f},{(p or 0)*1e3:.1f},'
                f'{("%.4f" % math.log(k / b)) if k else ""},{("%.4f" % math.log(k / a)) if k and a else ""},{("%.4f" % math.log(wk / wb)) if wk and wb else ""}\n')
print('逐阵 csv → /tmp/knife_rt/knife_rt_permat.csv')
