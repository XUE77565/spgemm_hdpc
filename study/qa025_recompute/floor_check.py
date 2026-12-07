#!/usr/bin/env python3
"""floor_check.py -- 事后式 T̂ = T0 + [Σc/(114·B) + 0.5·max c]/f 在 max c > 2·Σc/(114·B) 时低于硬下界 T0 + max c/f。
列出 N1 的 107 个与 MX 的 36 个 HH 簇里落在这种情形的发射,以及加下界 max(…, max c) 前后的读数。
B 逐发射由 SMEM 三列算。只读 compare/batch437/{n1_judge_clusters,mx_predict,mx_launches,n1_launches}.csv。
用法:python3 -I floor_check.py <repo>
"""
import sys, csv, math, collections, statistics as st
repo = sys.argv[1]; NSM, F0, T0, KAP, R, SM = 114, 1.77, 1.8, 0.5, 1024, 233472
KN = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
med = lambda v: st.median(list(v))
def both(n, sc, mx, B):
    if n <= NSM * B: t = mx; return T0 + t / F0 / 1e3, T0 + t / F0 / 1e3, False
    a = sc / (NSM * B) + KAP * mx
    return T0 + a / F0 / 1e3, T0 + max(a, mx) / F0 / 1e3, mx > a
def durs(path, strip=''):
    P = collections.defaultdict(list)
    for r in csv.DictReader(open(path)): P[(r['mat'].replace(strip, ''), r['arm'], int(r['cyc']))].append(r)
    D = collections.defaultdict(list)
    for (m, a, c), v in P.items():
        v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] not in KN: continue
                k0 = (m, a, KN[r['name']], int(r['grid']), int(r['block'])); D[k0 + (seen[k0],)].append(r); seen[k0] += 1
    return D
def report(lab, rows):
    print(f'== {lab}:{len(rows)} 簇;下界起作用(max c > Σc/槽 + 0.5·max c)的 {sum(r["act"] for r in rows)} 个')
    for r in rows:
        if r['act']:
            print(f"   {r['id']} grid {r['grid']} 深度 {r['depth']:.2f} 偏斜 {r['skew']:.1f} 时长 {r['dur']:.1f}(最小 {r['dmin']:.1f})µs spread {r['spread'] * 100:.1f}%:原 T̂ {r['T']:.1f} ln {math.log(r['T'] / r['dur']):+.3f};加下界 T̂ {r['Tf']:.1f} ln {math.log(r['Tf'] / r['dur']):+.3f}(对最小时长 {math.log(r['Tf'] / r['dmin']):+.3f})")
    for kern in ('hash', 'bm2'):
        for dl, sel in (('深度 >= 2', lambda r: r['depth'] >= 2), ('深度 1-2', lambda r: 1 < r['depth'] < 2)):
            xs = [r for r in rows if r['kern'] == kern and sel(r)]
            if xs: print(f"   {kern:4s} {dl}: n={len(xs)} |ln| 中位 原 {med(abs(math.log(r['T'] / r['dur'])) for r in xs):.3f} / 加下界 {med(abs(math.log(r['Tf'] / r['dur'])) for r in xs):.3f};最大 {max(abs(math.log(r['T'] / r['dur'])) for r in xs):.3f} / {max(abs(math.log(r['Tf'] / r['dur'])) for r in xs):.3f}")
    print(f"   全部:超 0.10 的 原 {sum(abs(math.log(r['T'] / r['dur'])) > 0.1 for r in rows)} 个 / 加下界 {sum(abs(math.log(r['Tf'] / r['dur'])) > 0.1 for r in rows)} 个")
# ---- n1 ----
D = durs(f'{repo}/compare/batch437/n1_launches.csv'); rows = []; used = collections.Counter()
for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_judge_clusters.csv')):
    g, sc, mx, B, blk = int(r['grid']), float(r['Sc']), float(r['MXc']), int(float(r['B_l'])), int(r['block'])
    k0 = (r['mat'], r['arm'], r['kern'], g, blk); cands = [k for k in D if k[:5] == k0]
    # 同 (核, grid, 块宽) 多簇时按 csv 的时长中位认领
    k = min(cands, key=lambda k: abs(st.median(int(x['dur_ns']) for x in D[k]) / 1e3 - float(r['dur'])))
    d = sorted(int(x['dur_ns']) / 1e3 for x in D[k]); assert len(d) == 12 and abs(st.median(d) - float(r['dur'])) < 0.01
    sd = int(D[k][0]['smem_static']) + int(D[k][0]['smem_dynamic']); assert B == min(2048 // blk, SM // (sd + R))
    T, Tf, act = both(g, sc, mx, B)
    rows.append(dict(id=f"{r['mat']}/{r['arm']}/{r['kern']}/b{r['bin']}", kern=r['kern'], grid=g, depth=g / (NSM * B), skew=mx / (sc / g), dur=st.median(d), dmin=d[0], spread=(d[-1] - d[0]) / st.median(d), T=T, Tf=Tf, act=act))
report('N1 的 107 个发射', rows)
# ---- mx ----
mp = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_predict.csv'))}
D = durs(f'{repo}/compare/batch437/mx_launches.csv', 'synv3_'); rows = []
for (m, a, k, g, blk, j), v in sorted(D.items()):
    b = [b for b in BW2BINS[blk] if (m, a, b, k) in mp and int(mp[(m, a, b, k)]['grid']) == g][0]; p = mp[(m, a, b, k)]
    sd = int(v[0]['smem_static']) + int(v[0]['smem_dynamic']); B = min(2048 // blk, SM // (sd + R)); sc, mx = int(p['Sc']), int(p['MXc'])
    d = sorted(int(x['dur_ns']) / 1e3 for x in v); T, Tf, act = both(g, sc, mx, B)
    rows.append(dict(id=f"{m}/{a}/{k}/b{b}", kern=k, grid=g, depth=g / (NSM * B), skew=mx / (sc / g) if sc else 0, dur=st.median(d), dmin=d[0], spread=(d[-1] - d[0]) / st.median(d), T=T, Tf=Tf, act=act))
report('MX 的 36 个发射(legacy 腿用 SMEM 的 B)', rows)
