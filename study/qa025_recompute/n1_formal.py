#!/usr/bin/env python3
"""n1_formal.py -- N1 的 107 个 HH 发射:判定读数的复算与三问的口径对照。只读,标准库。
输入:reference/n1/rt/*.rt.gz、compare/batch437/n1_launches.csv、compare/batch437/n1_predict_launch.csv、n1_judge_clusters.csv。
 1. 由 .rt 重算逐发射预测表(Σc、max c、grid、T̂),对 n1_predict_launch.csv。
 2. (a)(c) 的读数(事后式与原式)。
 3. (b):三种预测比(事后式含 T0 / 事后式去 T0 / max 形)× 四个子集;自检 1 的两种写法 × 两个底集。
 4. SMEM:n1_judge_clusters.csv 的 B_smem = floor(233472 ÷ (static+dynamic)) 反推每块需求,
    每 SM 块数 = min(2048 ÷ 块宽, floor(233472 ÷ (需求 + R))),R = 0 / 1024,对 B 表。
用法:python3 -I n1_formal.py <repo>
"""
import sys, os, gzip, csv, glob, math, collections, statistics as st
repo = sys.argv[1]; MASK = (1 << 63) - 1
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (7,), 1024: (8, 9)}; BIN2BW = {4: 128, 5: 256, 7: 512, 8: 1024, 9: 1024}
def load(path):
    out = []
    with gzip.open(path, 'rt') as f:
        for line in f:
            p = line.split()
            if len(p) < 9: continue
            c = int(p[6]); out.append((int(p[8]), c >> 63, c & MASK))
    return out
mats = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob(f'{repo}/reference/n1/rt/*.off.1.rt.gz')))
def groups(rows):
    g = collections.defaultdict(lambda: [0, 0, 0])
    for bk, k, c in rows:
        if bk not in BH: continue
        x = g[(bk, 'bm2' if k else 'hash')]; x[0] += 1; x[1] += c; x[2] = max(x[2], c)
    return g
G = {(m, a, r): groups(load(f'{repo}/reference/n1/rt/{m}.{a}.{r}.rt.gz')) for m in mats for a in ('off', 'def', 'nogate') for r in (1, 2)}
def post(n, sc, mx, B, t0=T0): return t0 + (mx if n <= NSM * B else sc / (NSM * B) + KAP * mx) / F0 / 1e3
def orig(n, sc, mx, B): return T0 + max(sc / (NSM * B), mx) / F0 / 1e3
# ---- 1 ----
pred = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_predict_launch.csv'))}
dm = 0
for (m, a, b, k), r in pred.items():
    g1, g2 = G[(m, a, 1)][(b, k)], G[(m, a, 2)][(b, k)]
    sc, mx = (g1[1] + g2[1]) / 2, (g1[2] + g2[2]) / 2; B = BM[b] if k == 'bm2' else BH[b]
    assert g1[0] == g2[0] == int(r['grid']), (m, a, b, k)
    dm = max(dm, abs(post(g1[0], sc, mx, B) - float(r['That_post_norm_us'])), abs(orig(g1[0], sc, mx, B) - float(r['That_orig_norm_us'])))
print(f'== 1. n1_predict_launch.csv {len(pred)} 行由 84 件 .rt 复现(两次重复的平均):grid 全同,T̂ 事后式 / 原式最大差 {dm:.3f} µs')
# ---- 簇 ----
P = collections.defaultdict(list)
for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')): P[(r['mat'], r['arm'], int(r['cyc']))].append(r)
C = collections.defaultdict(list)
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
    for rd in range(1, 7):
        seen = collections.Counter()
        for r in v[rd * n:(rd + 1) * n]:
            if r['name'] not in ('hash_heavy_kernel', 'hash_bm2_kernel'): continue
            k0 = (m, a, 'bm2' if r['name'] == 'hash_bm2_kernel' else 'hash', int(r['grid']), int(r['block']))
            C[k0 + (seen[k0],)].append(int(r['dur_ns'])); seen[k0] += 1
R = []
for (m, a, k, grid, blk, j), d in sorted(C.items()):
    cand = [b for b in BW2BINS[blk] if (m, a, b, k) in pred and int(pred[(m, a, b, k)]['grid']) == grid]
    assert len(cand) == 1 and len(d) == 12
    b = cand[0]; g1, g2 = G[(m, a, 1)][(b, k)], G[(m, a, 2)][(b, k)]; ds = sorted(d); med = st.median(ds)
    B = BM[b] if k == 'bm2' else BH[b]; sc, mx = (g1[1] + g2[1]) / 2, (g1[2] + g2[2]) / 2
    R.append(dict(mat=m, arm=a, kern=k, bin=b, grid=grid, dur=med / 1e3, spread=(ds[-1] - ds[0]) / med, sc=sc, mx=mx, B=B, depth=grid / (NSM * B),
                  T=post(grid, sc, mx, B), T0less=post(grid, sc, mx, B, 0.0), To=orig(grid, sc, mx, B), thr=mx < sc / (NSM * B), skew=mx / (sc / grid)))
print(f'   HH 簇 {len(C)},唯一归上 {len(R)}')
med = lambda v: st.median(list(v))
# ---- 2 ----
print('\n== 2. (a)(c):|ln(T̂ ÷ 时长)| 中位,事后式 / 原式')
for k in ('hash', 'bm2'):
    for lab, sel in (('深度 >= 2', lambda r: r['depth'] >= 2), ('深度 1-2', lambda r: 1 < r['depth'] < 2)):
        xs = [r for r in R if r['kern'] == k and sel(r)]
        ok = [r for r in xs if r['spread'] <= 0.05 and r['dur'] >= 50]
        print(f"   {k:4s} {lab}: n={len(xs)},事后式 {med(abs(math.log(r['T'] / r['dur'])) for r in xs):.3f}(最大 {max(abs(math.log(r['T'] / r['dur'])) for r in xs):.3f}),原式 {med(abs(math.log(r['To'] / r['dur'])) for r in xs):.3f};自检 1 过 {len(ok)} 个"
              + (f" {med(abs(math.log(r['T'] / r['dur'])) for r in ok):.3f}" if ok else ''))
v = [math.log(r['T'] / r['dur']) for r in R]
print(f'   全部 {len(R)}:ln 中位 {med(v):+.3f},|ln| 中位 {med(map(abs, v)):.3f},超 0.10 的 {sum(abs(x) > 0.1 for x in v)} 个')
sm = [r for r in R if r['depth'] < 1 and r['grid'] > 8]
print(f"   (c) grid > 8 且 < 槽数的 {len(sm)} 个:{med(abs(math.log(r['T'] / r['dur'])) for r in sm):.3f}")
big = [r for r in R if r['depth'] >= 2]
print(f"   max c ÷ 平均 c(深度 >= 2 的 {len(big)} 个):中位 {med(r['skew'] for r in big):.2f},范围 {min(r['skew'] for r in big):.2f}-{max(r['skew'] for r in big):.2f}")
# ---- 3 ----
print('\n== 3. (b):两遍式(nogate)÷ 哈希(off),同阵同 bin、grid 相同;|ln(预测比 ÷ 实测比)|')
idx = {(r['mat'], r['arm'], r['kern'], r['bin']): r for r in R}
pairs = []
for (m, a, k, b), r in sorted(idx.items()):
    if a != 'nogate' or k != 'bm2': continue
    h = idx.get((m, 'off', 'hash', b))
    if not h or h['grid'] != r['grid']: continue
    meas = r['dur'] / h['dur']
    pairs.append(dict(mat=m, bin=b, big=r['depth'] >= 2, thr=r['thr'] and h['thr'], sp=r['spread'] <= 0.05 and h['spread'] <= 0.05,
                      sp50=r['spread'] <= 0.05 and h['spread'] <= 0.05 and r['dur'] >= 50 and h['dur'] >= 50, mn=min(r['dur'], h['dur']),
                      lp=math.log(r['T'] / h['T'] / meas), l0=math.log(r['T0less'] / h['T0less'] / meas),
                      lm=math.log(max(r['sc'] / (NSM * r['B']), r['mx']) / max(h['sc'] / (NSM * h['B']), h['mx']) / meas)))
def show(lab, xs):
    if not xs: print(f'   {lab}: 0 对'); return
    f = lambda key: f"{med(abs(p[key]) for p in xs):.3f}(ln 中位 {med(p[key] for p in xs):+.3f},最大 {max(abs(p[key]) for p in xs):.3f})"
    print(f"   {lab}: {len(xs)} 对;事后式含 T0 {f('lp')};事后式去 T0 {f('l0')};max 形 {f('lm')}")
base = [p for p in pairs if p['big'] and p['bin'] != 8 and p['thr']]
show('全部同 grid 对', pairs); show('深度 >= 2、去 bin8', [p for p in pairs if p['big'] and p['bin'] != 8]); show('深度 >= 2、去 bin8、两侧吞吐项定(判定对象)', base)
show('  判定对象 ∩ 两侧 spread <= 5%', [p for p in base if p['sp']]); show('  判定对象 ∩ 两侧 spread <= 5% 且 >= 50 µs', [p for p in base if p['sp50']])
show('全部同 grid 对 ∩ 两侧 spread <= 5% 且 >= 50 µs', [p for p in pairs if p['sp50']]); show('全部同 grid 对 ∩ 两侧 spread <= 5%', [p for p in pairs if p['sp']])
print(f"   判定对象里两侧时长的较小者:最小 {min(p['mn'] for p in base):.1f} µs;逐对(事后式含 T0):" + ', '.join(f"{p['mat']}/b{p['bin']} {p['lp']:+.3f}{'' if p['sp'] else '*'}" for p in base) + '   (* = 有一侧 spread > 5%)')
for b in (4, 5, 7): show(f'  判定对象 bin{b}', [p for p in base if p['bin'] == b])
# ---- 4 ----
print('\n== 4. SMEM:每块需求由 B_smem 反推;每 SM 块数 = min(2048 ÷ 块宽, floor(233472 ÷ (需求 + R)))')
cl = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_judge_clusters.csv')))
SD = {'hash': (11024, 14608, 29456, 33040, 49408, 57600, 115200, 228832), 'bm2': (1024, 2048, 3072, 4096, 5120, 7168, 8192, 24576)}
bad = collections.Counter(); tab = collections.defaultdict(collections.Counter); viol = []
for r in cl:
    k, b, bs, ex = r['kern'], int(r['bin']), int(r['B_smem']), float(r['smem_B'])
    cand = [s for s in SD[k] if 233472 // s == bs]
    tcap = 2048 // BIN2BW[b]
    for s in cand:
        b0, b1 = min(tcap, 233472 // s), min(tcap, 233472 // (s + 1024))
        tab[(k, b, int(r['B_own']))][(s, b0, b1, int(ex), len(cand))] += 1
        if b1 * (s + 1024) > ex: viol.append((r['mat'], r['arm'], k, b, s, b1, ex))
for (k, b, bo), c in sorted(tab.items()):
    print(f'   {k:4s} bin{b}(B 表 {bo},线程帽 {2048 // BIN2BW[b]}):' + ';'.join(f' 需求 {s} B{"(候选)" if nc > 1 else ""} → R=0: {b0},R=1024: {b1},executed {ex} B × {n}' for (s, b0, b1, ex, nc), n in sorted(c.items())))
print(f'   B(R=1024)× (需求 + 1024) > executed 的簇:{len(viol)}', viol[:6])
