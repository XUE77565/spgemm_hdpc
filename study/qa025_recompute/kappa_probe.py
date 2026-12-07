#!/usr/bin/env python3
"""kappa_probe.py -- 库里已有的深度 1-4 的 HH 发射(N1 的 107 个 + MX 的 36 个):由时长解出的尾项系数
κ = [(时长 - T_launch)·f - Σc/(114·B)] ÷ max c,并排"整波"读法 (ceil(深度) - 深度) ÷ (max c ÷ 平均 c)。
B 逐发射由 SMEM 算。只读 compare/batch437/{n1_judge_clusters,mx_predict,mx_launches}.csv。
用法:python3 -I kappa_probe.py <repo>
"""
import sys, csv, math, collections, statistics as st
repo = sys.argv[1]; NSM, F0, T0, R, SM = 114, 1.77, 1.8, 1024, 233472
rows = []
for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_judge_clusters.csv')):
    g, sc, mx, B, dur = int(r['grid']), float(r['Sc']), float(r['MXc']), int(float(r['B_l'])), float(r['dur'])
    rows.append((f"{r['mat']}/{r['arm']}/{r['kern']}/b{r['bin']}", r['kern'], g, sc, mx, B, dur, r['ok1'] == 'True'))
KN = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}; BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
mp = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_predict.csv'))}
P = collections.defaultdict(list)
for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_launches.csv')): P[(r['mat'].replace('synv3_', ''), r['arm'], int(r['cyc']))].append(r)
D = collections.defaultdict(list)
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
    for r in v[n:]:
        if r['name'] in KN: D[(m, a, KN[r['name']], int(r['grid']), int(r['block']))].append(r)
for (m, a, k, g, blk), v in D.items():
    if len(v) != 12: continue
    b = [b for b in BW2BINS[blk] if (m, a, b, k) in mp and int(mp[(m, a, b, k)]['grid']) == g][0]; p = mp[(m, a, b, k)]
    sd = int(v[0]['smem_static']) + int(v[0]['smem_dynamic']); B = min(2048 // blk, SM // (sd + R)); d = sorted(int(x['dur_ns']) / 1e3 for x in v)
    rows.append((f"{m}/{a}/{k}/b{b}", k, g, float(p['Sc']), float(p['MXc']), B, st.median(d), (d[-1] - d[0]) / st.median(d) <= 0.05 and st.median(d) >= 50))
out = []
for id_, k, g, sc, mx, B, dur, ok in rows:
    dep = g / (NSM * B)
    if not (1 < dep <= 4): continue
    skew = mx / (sc / g); kap = ((dur - T0) * F0 * 1e3 - sc / (NSM * B)) / mx; wave = (math.ceil(dep) - dep) / skew
    out.append((dep, id_, skew, kap, wave, ok, dur, (dur - T0) * F0 * 1e3 / (sc / g)))
for dep, id_, skew, kap, wave, ok, dur, tm in sorted(out):
    print(f"  深度 {dep:4.2f} 偏斜 {skew:4.1f} {id_:34s} 时长 {dur:7.1f} µs = {tm:4.2f} × 平均 c;κ 解出 {kap:+.2f},整波读法 {wave:.2f} {'自检1过' if ok else ''}")
lo = [x for x in out if x[2] < 2]
ks = sorted(x[3] for x in lo)
print(f"深度 1-4 的 {len(out)} 个;其中 max c ÷ 平均 c < 2 的 {len(lo)} 个:κ 解出 {ks[0]:.2f}-{ks[-1]:.2f},中位 {st.median(ks):.2f};κ − 整波读法 的中位 {st.median(x[3] - x[4] for x in lo):+.2f}")
near = [x for x in lo if math.ceil(x[0]) - x[0] < 0.1]
print(f"  其中离整数倍槽数不到 0.1 的 {len(near)} 个:κ 解出 中位 {st.median(x[3] for x in near):.2f},整波读法 中位 {st.median(x[4] for x in near):.2f}")
