#!/usr/bin/env python3
"""n1_first_compare.py -- N1 首批对照的复算(只读库内数据,标准库)。
输入:reference/n1/rt/*.rt.gz(相位 A:单流热轮逐行周期,725a63f)
      compare/batch437/n1_launches.csv(相位 B:nsys 单流逐发射时长,97079b9)
      compare/batch437/n1_predict.csv(c3cc1ec 的预测表)
各节:
 1. 由 .rt.gz 照 n1_predict.py 的式子和它的 B 表重算预测表,对 csv。
 2. 发射归 bin:核名 + 块宽(128/256/512/1024 -> bin4/5/6-7/8-9)+ grid == .rt 里该 (bin, 核) 的行数。
 3. 小发射读时钟:grid <= 8 的 HH 发射,时长 = T0 + maxc / f 的最小二乘。这一步不用 SM 数。
 4. SM 数:132(K:6357 的常数,答一起沿用)对 114(USAGE.md:174 的 H100 PCIe)。f、T0 固定为第 3 节的读数,
    看各发射的实测周期数 (时长 − T0)·f 是否落在调度的上下界内:下界 max(Σc/槽, maxc),上界 Σc/槽 + maxc。
 5. 逐发射表(SM 数取命令行第 2 个参数,默认 114):预测周期数、隐含时钟、κ = [(时长 − T0)·f − Σc/槽] ÷ maxc。
 6. 两遍式 ÷ 哈希(同阵同 bin、grid 相同)的预测比对实测比,原始与归一并排。
 7. 判据 (a)(c) 的读数。
每 SM 块数(ncu 的 launch__occupancy_limit,见 ncu_launch.py 的 [occ]):哈希 14/6/3/2/1(bin4/5/7/8/9),两遍式 16/8/4/2/2
(线程帽;SMEM 需求小时成立,表里的"SMEM字"是该发射合格行需求的上界)。
原始 = 两核都用哈希的块数;归一 = 各核用自己的块数。
用法:python3 -I n1_first_compare.py <repo> [SM 数,默认 114]
"""
import sys, os, gzip, csv, glob, math, collections, statistics as st
repo = sys.argv[1]
NSM = int(sys.argv[2]) if len(sys.argv) > 2 else 114
BH = {4: 14, 5: 6, 6: 3, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 6: 4, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
HHB = (4, 5, 6, 7, 8, 9)
B_PRED = {4: 14, 5: 14, 7: 6, 8: 3, 9: 2}          # n1_predict.py@c3cc1ec 的 B_HASH(它的 SM 数是 132)
MASK = (1 << 63) - 1
STABLE = {'af23560', 'crystm02', 'memplus', 'synv2_N2', 'synv2_N3', 'synv2_N5'}

def need_words(span):                               # hh_bm2_sv_off(cw),模式 2
    cw = (span + 31) >> 5
    return (2 * cw + ((cw + 31) >> 5) + 2) & ~1

def load(path):
    out = []
    with gzip.open(path, 'rt') as f:
        for line in f:
            p = line.split()
            if len(p) < 9: continue
            c = int(p[6]); out.append((int(p[8]), c >> 63, c & MASK, int(p[4])))
    return out

mats = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob(f'{repo}/reference/n1/rt/*.off.1.rt.gz')))
RT = {(m, a, r): load(f'{repo}/reference/n1/rt/{m}.{a}.{r}.rt.gz') for m in mats for a in ('off', 'def', 'nogate') for r in (1, 2)}

# ---------- 1. 重算预测表 ----------
print('== 1. 照 n1_predict.py 的式子与 B 表(SM 数 132),由 reference/n1/rt 重算预测表,对 compare/batch437/n1_predict.csv')
pred_csv = {(r['mat'], int(r['bin'])): r for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_predict.csv'))}
mine = {}; fixed = {}
for m in mats:
    o1, o2, n1, n2 = (RT[(m, a, r)] for a, r in (('off', 1), ('off', 2), ('nogate', 1), ('nogate', 2)))
    if not (len(o1) == len(o2) == len(n1) == len(n2)): continue
    for b in B_PRED:
        ch, cm = [], []
        for x1, x2, y1, y2 in zip(o1, o2, n1, n2):
            if x1[0] != b or not (y1[1] and y2[1]): continue
            h = (x1[2] + x2[2]) / 2; t = (y1[2] + y2[2]) / 2
            if h > 0 and t > 0: ch.append(h); cm.append(t)
        if len(ch) < 20: continue
        R = lambda nsm, bh, bm: max(sum(cm) / (nsm * bm), max(cm)) / max(sum(ch) / (nsm * bh), max(ch))
        mine[(m, b)] = (len(ch), R(132, B_PRED[b], B_PRED[b]), sum(cm) / sum(ch))
        fixed[(m, b)] = R(132, BH[b], BH[b])
dmax = max(max(abs(mine[k][1] - float(pred_csv[k]['ratio_launch'])), abs(mine[k][2] - float(pred_csv[k]['ratio_sum']))) for k in mine)
print(f'   csv {len(pred_csv)} 行,重算 {len(mine)} 行,键相同 {set(mine) == set(pred_csv)},ratio_launch / ratio_sum 最大差 {dmax:.2e}')
print(f"   csv 的中位:发射比 {st.median(float(r['ratio_launch']) for r in pred_csv.values()):.3f},Σ比 {st.median(float(r['ratio_sum']) for r in pred_csv.values()):.3f}")
print('   B 表改成哈希 14/6/3/2/1 后会变的行(SM 数仍 132):' + ', '.join(f'{m}/bin{b} {mine[(m, b)][1]:.3f}->{fixed[(m, b)]:.3f}' for (m, b) in sorted(mine) if abs(mine[(m, b)][1] - fixed[(m, b)]) > 5e-4))

# ---------- 2. 行组与发射 ----------
def groups(rows):
    g = collections.defaultdict(lambda: [0, 0, 0, 0, 0])   # n, Σc, max c, max need, n(cyc==0)
    for bk, k, c, sp in rows:
        if bk not in HHB: continue
        x = g[(bk, k)]
        if c == 0: x[4] += 1; continue
        x[0] += 1; x[1] += c; x[2] = max(x[2], c); x[3] = max(x[3], need_words(sp))
    return g
G = {k: groups(v) for k, v in RT.items()}
L = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')))
P = collections.defaultdict(list)
for r in L: P[(r['mat'], r['arm'], int(r['cyc']))].append(r)
C = collections.defaultdict(list)                    # (mat, arm, name, grid, block, 同形态序号) -> 热轮时长
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
    for rd in range(1, 7):
        seen = collections.Counter()
        for r in v[rd * n:(rd + 1) * n]:
            if r['name'] not in ('hash_heavy_kernel', 'hash_bm2_kernel'): continue
            k0 = (m, a, r['name'], int(r['grid']), int(r['block']))
            C[k0 + (seen[k0],)].append(int(r['dur_ns'])); seen[k0] += 1
ROWS = []; unmatched = []
for (m, a, name, grid, blk, j), d in sorted(C.items()):
    isb = 1 if name == 'hash_bm2_kernel' else 0
    cand = []
    for b in BW2BINS[blk]:
        g1, g2 = G[(m, a, 1)].get((b, isb)), G[(m, a, 2)].get((b, isb))
        if g1 and g2 and g1[0] + g1[4] == grid and g2[0] + g2[4] == grid: cand.append(b)
    if len(cand) != 1 or len(d) != 12:
        unmatched.append((m, a, name, grid, blk, j, cand, len(d))); continue
    b = cand[0]; g1, g2 = G[(m, a, 1)][(b, isb)], G[(m, a, 2)][(b, isb)]
    ds = sorted(d); med = st.median(ds)
    ROWS.append(dict(mat=m, arm=a, kern='bm2' if isb else 'hash', bin=b, grid=grid, dur=med / 1e3, spread=(ds[-1] - ds[0]) / med,
                     S=(g1[1] + g2[1]) / 2, MX=(g1[2] + g2[2]) / 2, need=max(g1[3], g2[3]), Bown=BM[b] if isb else BH[b], Bh=BH[b]))
print(f'\n== 2. HH 发射簇 {len(C)},归到唯一 (bin, 核) 且有 12 个热轮的 {len(ROWS)},没归上的 {len(unmatched)}')
for u in unmatched: print('   没归上:', u)
print(f"   两遍式发射的 SMEM 需求上界(字):最大 {max(r['need'] for r in ROWS if r['kern'] == 'bm2')}(8 KB = 2048 字以内时块数由线程帽定;超过的发射:"
      + ', '.join(f"{r['mat']}/bin{r['bin']}/grid {r['grid']}" for r in ROWS if r['kern'] == 'bm2' and r['need'] > 2048 and r['arm'] == 'nogate') + ')')

# ---------- 3. 小发射读时钟(不用 SM 数) ----------
def fit(xs):
    x = [r['MX'] / 1e3 for r in xs]; y = [r['dur'] for r in xs]; n = len(x); mx, my = sum(x) / n, sum(y) / n
    k = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x); t0 = my - k * mx
    rms = math.sqrt(sum((b - t0 - k * a) ** 2 for a, b in zip(x, y)) / n)
    return 1 / k, t0, rms, min(x), max(x), n
print('\n== 3. 小发射:时长(µs)= T0 + maxc / f 的最小二乘,每个发射一点')
for lab, sel in (('grid <= 8', lambda r: r['grid'] <= 8), ('grid <= 8,哈希', lambda r: r['grid'] <= 8 and r['kern'] == 'hash'),
                 ('grid <= 8,两遍式', lambda r: r['grid'] <= 8 and r['kern'] == 'bm2'), ('grid <= 57·B(半满以内,按 114 个 SM)', lambda r: r['grid'] <= 57 * r['Bown'])):
    f, t0, rms, lo, hi, n = fit([r for r in ROWS if sel(r)])
    print(f'   {lab}: n={n}, maxc {lo:.0f}-{hi:.0f} 千周期, f = {f:.3f} GHz, T0 = {t0:.1f} µs, 残差 RMS {rms:.1f} µs')
F0, T0, *_ = fit([r for r in ROWS if r['grid'] <= 8])
F0, T0 = round(F0, 3), round(T0, 1)
print(f'   以下固定 f = {F0} GHz、T0 = {T0} µs')
for r in ROWS: r['mc'] = (r['dur'] - T0) * F0 * 1e3                 # 实测周期数

# ---------- 4. SM 数 ----------
def lohi(r, nsm): return max(r['S'] / (nsm * r['Bown']), r['MX']), r['S'] / (nsm * r['Bown']) + r['MX']
def cnt(xs, nsm, eps=0.03):
    lo = sum(r['mc'] < lohi(r, nsm)[0] * (1 - eps) for r in xs); hi = sum(r['mc'] > lohi(r, nsm)[1] * (1 + eps) for r in xs)
    return len(xs) - lo - hi, lo, hi
print('\n== 4. SM 数:实测周期数落在 [max(Σc/槽, maxc), Σc/槽 + maxc] 内的发射数(各放宽 3%)')
big132 = [r for r in ROWS if r['grid'] >= 2 * 132 * r['Bown']]
for lab, xs in (('全部 HH 发射', ROWS), ('grid >= 2x132xB', big132), ('grid >= 2x132xB 且自检 1 过线', [r for r in big132 if r['spread'] <= 0.05])):
    print(f'   {lab}(n={len(xs)}):' + ';'.join(f' SM={n}: 界内 {cnt(xs, n)[0]} / 低于下界 {cnt(xs, n)[1]} / 高于上界 {cnt(xs, n)[2]}' for n in (132, 120, 114, 108)))
print('   深发射(grid >= 10x132xB)解出的有效 SM 数 = Σc / (B·[实测周期数 − κ·maxc]),κ = 0 / 0.5 / 1:')
ne = []
for r in ROWS:
    if r['grid'] < 10 * 132 * r['Bown']: continue
    v = [r['S'] / (r['Bown'] * (r['mc'] - k * r['MX'])) for k in (0, 0.5, 1)]; ne.append(v)
    print(f"     {r['mat']:10s} {r['arm']:6s} {r['kern']:4s} bin{r['bin']} grid {r['grid']:5d}: {v[0]:.1f} / {v[1]:.1f} / {v[2]:.1f}")
print(f'     中位:{st.median(v[0] for v in ne):.1f} / {st.median(v[1] for v in ne):.1f} / {st.median(v[2] for v in ne):.1f}')
print('   grid 在 114·B 与 132·B 之间的发射(132 个 SM 时全部并发,时长应 ≈ T0 + maxc/f);对照:grid 在 0.7-1.0 倍 114·B')
for r in ROWS:
    if 0.7 * 114 * r['Bown'] <= r['grid'] <= 132 * r['Bown']:
        t = T0 + r['MX'] / F0 / 1e3
        print(f"     {r['mat']:10s} {r['arm']:6s} {r['kern']:4s} bin{r['bin']} grid {r['grid']:5d}(114·B = {114 * r['Bown']},132·B = {132 * r['Bown']}): 时长 {r['dur']:.1f} µs,T0 + maxc/f = {t:.1f} µs,比 {r['dur'] / t:.3f}{'  <- 对照' if r['grid'] <= 114 * r['Bown'] else ''}")

# ---------- 5. 逐发射表 ----------
for r in ROWS:
    r['slots'] = NSM * r['Bown']; r['depth'] = r['grid'] / r['slots']
    r['size'] = 'big' if r['depth'] >= 2 else ('small' if r['depth'] < 1 else 'mid')
    r['Traw'] = max(r['S'] / (NSM * r['Bh']), r['MX']); r['Tnorm'] = max(r['S'] / r['slots'], r['MX'])
    r['f_raw'] = r['Traw'] / r['dur'] / 1e3; r['f_norm'] = r['Tnorm'] / r['dur'] / 1e3
    r['kappa'] = (r['mc'] - r['S'] / r['slots']) / r['MX']
print(f'\n== 5. 逐发射表(SM 数 {NSM};隐含时钟 = max(Σc/槽, maxc) ÷ 时长;κ = [(时长 − T0)·f − Σc/槽] ÷ maxc,f = {F0})')
def show(title, sel):
    xs = [r for r in ROWS if sel(r)]
    print(f'   -- {title}: {len(xs)} 个')
    print('      阵             臂     核   bin   grid  深度  时长µs (max-min)/med   Σc/M  maxc/k SMEM字  隐含时钟 原始  归一     κ')
    for r in sorted(xs, key=lambda r: (r['kern'], r['bin'], r['mat'], r['arm'])):
        print(f"      {r['mat']:14s} {r['arm']:6s} {r['kern']:4s} {r['bin']:3d} {r['grid']:6d} {r['depth']:5.1f} {r['dur']:7.1f}   {r['spread'] * 100:5.1f}%{'*' if r['spread'] > 0.05 else ' '}     "
              f"{r['S'] / 1e6:7.2f} {r['MX'] / 1e3:6.1f} {r['need'] if r['kern'] == 'bm2' else 0:6d}       {r['f_raw']:6.3f} {r['f_norm']:6.3f}  {r['kappa']:5.2f}")
    return xs
HA = show('哈希大发射(grid >= 2 倍槽数;判据 (a) 的对象)', lambda r: r['kern'] == 'hash' and r['size'] == 'big')
BA = show('两遍式大发射(判据 (b) 的对象;bin8 两核块数相同)', lambda r: r['kern'] == 'bm2' and r['size'] == 'big')
SA = show('小发射(grid < 槽数;判据 (c) 的对象)', lambda r: r['size'] == 'small')
HA_clean = [r for r in HA if r['spread'] <= 0.05]; HA_st = [r for r in HA if r['mat'] in STABLE]
def kq(lab, xs):
    v = sorted(r['kappa'] for r in xs)
    print(f'   κ,{lab}(n={len(v)}): 中位 {st.median(v):.2f},范围 {v[0]:.2f}-{v[-1]:.2f}')
kq('哈希大发射', HA); kq('哈希大发射,自检 1 过线', HA_clean); kq('两遍式大发射', BA); kq('两遍式大发射,自检 1 过线', [r for r in BA if r['spread'] <= 0.05])
print('   哈希大发射的隐含时钟按深度分档(自检 1 过线的):')
for lo, hi in ((2, 3.5), (3.5, 8), (8, 999)):
    xs = [r for r in HA_clean if lo <= r['depth'] < hi and r['MX'] < r['S'] / r['slots']]
    if xs: print(f"     深度 {lo}-{hi}: n={len(xs)}, {min(r['f_raw'] for r in xs):.3f}-{max(r['f_raw'] for r in xs):.3f} GHz;  " + ', '.join(f"{r['mat']}/b{r['bin']}" for r in xs))

# ---------- 6. 两遍式 ÷ 哈希 ----------
print(f'\n== 6. 两遍式发射(nogate 臂)÷ 哈希发射(off 臂),同阵同 bin、grid 相同(SM 数 {NSM});ln(预测比 ÷ 实测比)')
print('   阵             bin   grid  规模   实测比   预测比 原始  归一   ln 原始   ln 归一   预测表(c3cc1ec)    自检1')
idx = {(r['mat'], r['arm'], r['kern'], r['bin']): r for r in ROWS}
pairs = []
for (m, a, k, b), r in sorted(idx.items()):
    if a != 'nogate' or k != 'bm2': continue
    h = idx.get((m, 'off', 'hash', b))
    if not h or h['grid'] != r['grid']: continue
    meas = r['dur'] / h['dur']; praw = r['Traw'] / h['Traw']; pnorm = r['Tnorm'] / h['Tnorm']
    pc = pred_csv.get((m, b)); ok = r['spread'] <= 0.05 and h['spread'] <= 0.05
    thr = r['MX'] < r['S'] / r['slots'] and h['MX'] < h['S'] / h['slots']          # 两侧都由吞吐项定
    pairs.append(dict(mat=m, bin=b, size=r['size'], lraw=math.log(praw / meas), lnorm=math.log(pnorm / meas), ok=ok, thr=thr, meas=meas))
    print(f"   {m:14s} {b:3d} {r['grid']:6d}  {r['size']:5s}  {meas:6.3f}   {praw:6.3f} {pnorm:6.3f}   {math.log(praw / meas):+.3f}   {math.log(pnorm / meas):+.3f}    "
          + (f"{float(pc['ratio_launch']):.3f} ({math.log(float(pc['ratio_launch']) / meas):+.3f})" if pc else '   -          ') + f"    {'过' if ok else '超线'}{'' if thr else '  (max 项起作用)'}")
def psum(lab, xs):
    if not xs: print(f'   {lab}: 0 对'); return
    a = [p['lraw'] for p in xs]; n = [p['lnorm'] for p in xs]
    print(f"   {lab}: {len(xs)} 对;原始 ln 中位 {st.median(a):+.3f}、|ln| 中位 {st.median(map(abs, a)):.3f}、正号 {sum(x > 0 for x in a)}/{len(a)};"
          f"归一 ln 中位 {st.median(n):+.3f}、|ln| 中位 {st.median(map(abs, n)):.3f}、最大 {max(map(abs, n)):.3f}、正号 {sum(x > 0 for x in n)}/{len(n)}")
big = [p for p in pairs if p['size'] == 'big']
psum('big(含 bin8)', big); psum('big,去掉 bin8', [p for p in big if p['bin'] != 8])
psum('big,去掉 bin8,两侧都由吞吐项定', [p for p in big if p['bin'] != 8 and p['thr']])
psum('big,去掉 bin8,两侧自检 1 都过', [p for p in big if p['bin'] != 8 and p['ok']])
psum('big,去掉 bin8,稳定名单', [p for p in big if p['bin'] != 8 and p['mat'] in STABLE])
for b in (4, 5, 7, 8): psum(f'big bin{b}', [p for p in big if p['bin'] == b])
print('   答二、答三事先写下的归一预测对实测:' + '; '.join(f"{m}/bin{b} {pv:.3f} 对 {next(p['meas'] for p in pairs if p['mat'] == m and p['bin'] == b):.3f}"
      for m, b, pv in (('synv2_N2', 4, 0.783), ('synv2_N3', 7, 0.519), ('synv2_N5', 8, 0.534), ('af23560', 4, 0.614))))

# ---------- 7. 判据 (a)(c) ----------
print(f'\n== 7. 判据的读数(SM 数 {NSM},f = {F0} GHz,T0 = {T0} µs)')
def a_read(xs, kap=None):                           # kap=None: 原式 max(Σc/槽, maxc);否则 Σc/槽 + kap·maxc;都加 T0
    return st.median(abs(math.log((T0 + (r['Traw'] if kap is None else r['S'] / (NSM * r['Bh']) + kap * r['MX']) / F0 / 1e3) / r['dur'])) for r in xs)
print(f'   (a) 原式 T0 + max(Σc/槽, maxc)/f 的 |ln| 中位:全部 {len(HA)} 个 {a_read(HA):.3f};自检 1 过线 {len(HA_clean)} 个 {a_read(HA_clean):.3f};稳定名单 {len(HA_st)} 个 {a_read(HA_st):.3f}')
for kap in (0.5, 1.0):
    print(f'   事后描述(不是判据)T0 + [Σc/槽 + {kap}·maxc]/f:全部 {a_read(HA, kap):.3f};过线 {a_read(HA_clean, kap):.3f};稳定 {a_read(HA_st, kap):.3f}')
rest = [r for r in SA if r['grid'] > 8]
print(f"   (c) grid > 8 的小发射 {len(rest)} 个,|ln((T0 + maxc/f) ÷ 时长)| 中位 {st.median(abs(math.log((T0 + r['MX'] / F0 / 1e3) / r['dur'])) for r in rest):.3f}")
for f in (1.10,):
    print(f"   f 取 {f} GHz(k3 历史值)时:(a) 原式 过线 {st.median(abs(math.log((T0 + r['Traw'] / f / 1e3) / r['dur'])) for r in HA_clean):.3f} / 稳定 {st.median(abs(math.log((T0 + r['Traw'] / f / 1e3) / r['dur'])) for r in HA_st):.3f};"
          f"(c) {st.median(abs(math.log((T0 + r['MX'] / f / 1e3) / r['dur'])) for r in rest):.3f}")
# (b) 的原定义(绝对时长):两遍式大发射(去 bin8),原始 / 归一
def b_read(xs, unit, kap=None):
    def t(r):
        sl = NSM * (r['Bh'] if unit == 'raw' else r['Bown'])
        return T0 + (max(r['S'] / sl, r['MX']) if kap is None else r['S'] / sl + kap * r['MX']) / F0 / 1e3
    return st.median(abs(math.log(t(r) / r['dur'])) for r in xs)
BB = [r for r in BA if r['bin'] != 8]; BB_clean = [r for r in BB if r['spread'] <= 0.05]
print(f'   (b) 两遍式大发射(去 bin8){len(BB)} 个 / 自检 1 过线 {len(BB_clean)} 个,绝对时长的 |ln| 中位:原式 原始 {b_read(BB, "raw"):.3f} / {b_read(BB_clean, "raw"):.3f},归一 {b_read(BB, "norm"):.3f} / {b_read(BB_clean, "norm"):.3f}')
print(f'       事后式(κ = 0.5):原始 {b_read(BB, "raw", 0.5):.3f} / {b_read(BB_clean, "raw", 0.5):.3f},归一 {b_read(BB, "norm", 0.5):.3f} / {b_read(BB_clean, "norm", 0.5):.3f}')
# 比值在事后式下
def tk(r, unit, kap=0.5): return T0 + (r['S'] / (NSM * (r['Bh'] if unit == 'raw' else r['Bown'])) + kap * r['MX']) / F0 / 1e3
v = collections.defaultdict(list)
for (m, a, k, b), r in sorted(idx.items()):
    if a != 'nogate' or k != 'bm2' or r['size'] != 'big' or b == 8: continue
    h = idx.get((m, 'off', 'hash', b))
    if not h or h['grid'] != r['grid']: continue
    meas = r['dur'] / h['dur']
    v['all'].append(math.log(tk(r, 'norm') / tk(h, 'norm') / meas)); v[b].append(v['all'][-1]); v['raw'].append(math.log(tk(r, 'raw') / tk(h, 'raw') / meas))
print(f"   比值在事后式(κ = 0.5)下,big 去 bin8 的 {len(v['all'])} 对:归一 ln 中位 {st.median(v['all']):+.3f}、|ln| 中位 {st.median(map(abs, v['all'])):.3f}、最大 {max(map(abs, v['all'])):.3f};原始 |ln| 中位 {st.median(map(abs, v['raw'])):.3f};"
      + ';'.join(f' bin{b} 归一 |ln| 中位 {st.median(map(abs, v[b])):.3f}(最大 {max(map(abs, v[b])):.3f})' for b in (4, 5, 7) if v[b]))
# 原始单位下,两遍式大发射(去 bin8)的实测周期数低于吞吐下界 Σc/(SM·B哈希) 的个数(放宽 3%)
lowraw = [r for r in BB if r['mc'] < r['S'] / (NSM * r['Bh']) * 0.97]
print(f"   原始单位下,两遍式大发射(去 bin8){len(BB)} 个里实测周期数低于 Σc/(SM·B哈希) 的 {len(lowraw)} 个(归一单位下低于 Σc/(SM·B两遍式) 的 {sum(r['mc'] < r['S'] / r['slots'] * 0.97 for r in BB)} 个);"
      f"实测 ÷ 下界(原始)的范围 {min(r['mc'] / (r['S'] / (NSM * r['Bh'])) for r in BB):.3f}-{max(r['mc'] / (r['S'] / (NSM * r['Bh'])) for r in BB):.3f}")
deep = [r for r in BB if r['depth'] >= 8]
print('   其中深度 >= 8 的:' + ', '.join(f"{r['mat']}/b{r['bin']}/{r['arm']} {r['mc'] / (r['S'] / (NSM * r['Bh'])):.3f}" for r in deep))
# 事后式用到全部发射:grid <= 槽数时 T0 + maxc/f;否则 T0 + [Σc/槽 + 0.5·maxc]/f(各核自己的块数)
def tpost(r): return T0 + (r['MX'] if r['grid'] <= r['slots'] else r['S'] / r['slots'] + 0.5 * r['MX']) / F0 / 1e3
print('   事后式(小发射 T0 + maxc/f;其余 T0 + [Σc/槽 + 0.5·maxc]/f,归一)在各档上的 ln(预测 ÷ 实测):')
for lab, sel in (('grid <= 槽数', lambda r: r['size'] == 'small'), ('1-2 倍槽数', lambda r: r['size'] == 'mid'), ('2-8 倍', lambda r: 2 <= r['depth'] < 8), ('>= 8 倍', lambda r: r['depth'] >= 8), ('全部', lambda r: True)):
    v = sorted(math.log(tpost(r) / r['dur']) for r in ROWS if sel(r))
    if v: print(f'     {lab}: n={len(v)}, 中位 {st.median(v):+.3f}, |ln| 中位 {st.median(map(abs, v)):.3f}, 范围 {v[0]:+.3f} 到 {v[-1]:+.3f}, |ln| > 0.10 的 {sum(abs(x) > 0.10 for x in v)} 个')
print('     |ln| > 0.10 的发射:' + ', '.join(f"{r['mat']}/b{r['bin']}/{r['arm']}/{r['kern']}/grid {r['grid']} {math.log(tpost(r) / r['dur']):+.3f}" for r in ROWS if abs(math.log(tpost(r) / r['dur'])) > 0.10))
