#!/usr/bin/env python3
"""legacy_b.py -- legacy 形态的哈希发射(hcircuit 的 bin4/5/7,MX4 的 bin5/7):每 SM 块数取 B 表(14/6/3)还是取
min(线程帽, floor(233472 ÷ (static+dynamic+1024))) = 16/7/4 时,事后式对实测时长的 ln。只读 n1_judge_clusters.csv、mx_predict.csv、mx_launches.csv。
用法:python3 -I legacy_b.py <repo>
"""
import sys, csv, math, collections, statistics as st
repo = sys.argv[1]; NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
def post(n, sc, mx, B): return T0 + (mx if n <= NSM * B else sc / (NSM * B) + KAP * mx) / F0 / 1e3
ALT = {4: 16, 5: 7, 7: 4}
cl = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_judge_clusters.csv')))
print('== hcircuit(n1_judge_clusters.csv;B_smem 列:bin4 是 21 → 每块 11024 B)')
new = {}
for r in cl:
    if r['mat'] != 'hcircuit' or r['kern'] != 'hash' or int(r['bin']) not in ALT: continue
    b, n, sc, mx, dur = int(r['bin']), int(r['grid']), float(r['Sc']), float(r['MXc']), float(r['dur'])
    t0, t1 = post(n, sc, mx, int(r['B_own'])), post(n, sc, mx, ALT[b]); new[(r['mat'], r['arm'], b)] = math.log(t1 / dur)
    kap = lambda B: ((dur - T0) * F0 * 1e3 - sc / (NSM * B)) / mx
    print(f"   {r['arm']:6s} bin{b} grid {n:5d} 时长 {dur:7.1f} µs spread {float(r['spread']) * 100:4.1f}% maxc÷均值 {mx / (sc / n):.1f}:B={r['B_own']} ln {math.log(t0 / dur):+.3f}(κ 解出 {kap(int(r['B_own'])):.2f});B={ALT[b]} ln {math.log(t1 / dur):+.3f}(κ {kap(ALT[b]):.2f})")
for lab, sel in (('哈希 深度 >= 2(按 B 表的 24 个)', lambda r: r['kern'] == 'hash' and int(r['grid']) >= 2 * NSM * int(r['B_own'])), ('全部 107', lambda r: True)):
    xs = [r for r in cl if sel(r)]
    v0 = [float(r['ln_post']) for r in xs]; v1 = [new.get((r['mat'], r['arm'], int(r['bin'])), float(r['ln_post'])) if r['kern'] == 'hash' else float(r['ln_post']) for r in xs]
    f = lambda v: f"|ln| 中位 {st.median(map(abs, v)):.3f},超 0.10 的 {sum(abs(x) > 0.1 for x in v)} 个"
    print(f'   {lab}: B 表 {f(v0)};hcircuit 改 16/7/4 后 {f(v1)}')
print('== MX4 的 legacy 腿(mx_predict.csv 的 leg=1;mx_launches.csv 的 12 个热轮中位)')
pred = [r for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_predict.csv')) if r['leg'] == '1']
P = collections.defaultdict(list)
for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_launches.csv')): P[(r['mat'], r['arm'], int(r['cyc']))].append(r)
D = collections.defaultdict(list)
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
    for r in v[n:]:
        if r['name'] == 'hash_heavy_kernel': D[(m.replace('synv3_', ''), a, int(r['grid']), int(r['block']))].append(int(r['dur_ns']) / 1e3)
for r in pred:
    b, n, sc, mx = int(r['bin']), int(r['grid']), int(r['Sc']), int(r['MXc'])
    d = D[(r['mat'], r['arm'], n, {5: 256, 7: 512}[b])]; dur = st.median(d)
    print(f"   {r['arm']:6s} bin{b} grid {n:4d}({len(d)} 轮)时长 {dur:6.1f} µs:B={r['B_own']} ln {math.log(post(n, sc, mx, int(r['B_own'])) / dur):+.3f};B={ALT[b]} ln {math.log(post(n, sc, mx, ALT[b]) / dur):+.3f}")
