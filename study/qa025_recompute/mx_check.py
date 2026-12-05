#!/usr/bin/env python3
"""mx_check.py -- reference/mx 的 12 件 .rt.gz(338d821)核对与发射级预测。只读,标准库。每臂只有一次采数。
 1. 每个 bin 里有哪几组行(靶行 flop 整组相同,重行各不相同)、三臂各走哪个核、Σ周期;[bm2-stat] 行。
 2. MX4 的 bin8:三种裁决(全哈希 off 臂 / 全两遍式 nogate 臂 / 按门劈 def 臂)的 Σ周期;过门那组行在 def 与 nogate 两臂的周期。
 3. 写在 nsys 之前的预测:每个 grid >= 2 倍槽数的 HH 发射的时长,T̂ = T0 + [Σc/(SM·B) + 0.5·maxc]/f,各臂用自己的周期;
    常数取自 n1_first_compare.py(SM 114、f 1.77 GHz、T0 1.8 µs、κ 0.5);归一 = 各核自己的每 SM 块数,原始 = 都用哈希的。
用法:python3 -I mx_check.py <repo>
"""
import sys, gzip, collections
repo = sys.argv[1]; MASK = (1 << 63) - 1
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5      # SM 数(H100 PCIe,待本机确认)、时钟 GHz、T_launch µs、尾项系数(n1_first_compare.py)
LEG = {'MX4_split': (5, 7)}                 # [bm2-stat] 里 leg=1 的 bin:legacy 形态的块数没有核对,不出预测
LAUNCH = []
def load(m, a):
    out = []
    with gzip.open(f'{repo}/reference/mx/synv3_{m}.{a}.1.rt.gz', 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6]); out.append((int(q[1]), int(q[2]), int(q[3]), int(q[4]), c >> 63, c & MASK, int(q[8])))
    return out
for m in ('MX1_b4b8', 'MX2_b7b9', 'MX3_b5b8', 'MX4_split'):
    O, D, G = (load(m, a) for a in ('off', 'def', 'nogate'))
    n = len(O); assert len(D) == n and len(G) == n
    freq = collections.Counter((o[6], o[0], o[1]) for o in O if o[6] in HT)
    def key(o): return (o[6], o[0], o[1] if freq[(o[6], o[0], o[1])] >= 1000 else -1)   # 靶行 flop 整组相同;重行的 flop 各不相同,记 -1
    S = collections.defaultdict(lambda: dict(n=0, fl=0, ho=0, hd=0, md=0, mg=0, td=0, tg=0, est=[], mxh=0, mxm=0))
    for o, d, g in zip(O, D, G):
        if o[6] not in HT: continue
        x = S[key(o)]; x['n'] += 1; x['fl'] += o[1]; x['ho'] += o[5]; x['est'].append(o[2])
        x['td'] += d[4]; x['tg'] += g[4]; x['mg'] += g[5] if g[4] else 0
        if d[4]: x['md'] += d[5]
        else: x['hd'] += d[5]
        x['mxh'] = max(x['mxh'], o[5]); x['mxm'] = max(x['mxm'], g[5] if g[4] else 0)
    print(f'\n=== {m}: {n} 行,非空行 {sum(o[0] > 0 for o in O)}')
    print('   bin a_len  组        行数  flop均值  f/HT  est中位  def走两遍式 nogate走两遍式  Σ哈希(off)/M  Σ两遍式(nogate)/M  两遍式÷哈希')
    for (b, al, fk), x in sorted(S.items()):
        if x['n'] < 20: continue
        es = sorted(x['est'])[x['n'] // 2]; fl = x['fl'] / x['n']
        r = f"{x['mg'] / x['ho']:.3f}" if x['tg'] == x['n'] and x['ho'] else '  -  '
        print(f"   {b:3d} {al:5d}  {'靶行' if fk >= 0 else '重行':4s} {x['n']:6d} {fl:9.0f} {fl / HT[b]:5.2f} {es:8d} {x['td']:10d} {x['tg']:12d}   {x['ho'] / 1e6:10.2f}   {x['mg'] / 1e6:12.2f}        {r}")
    small = collections.Counter()
    for (b, al, fk), x in S.items():
        if x['n'] < 20: small[b] += x['n']
    if small: print('   行数 <20 的组(按 bin 合计):', dict(small))
    seen = set()
    for a in ('def', 'nogate'):
        for line in open(f'{repo}/reference/mx/synv3_{m}.{a}.1.log', errors='replace'):
            if line.startswith('[bm2-stat]') and (a, line) not in seen:
                seen.add((a, line)); p = dict(kv.split('=') for kv in line.split()[1:])
                print(f"   [bm2-stat] {a:6s} bin={p['bin']} mode={p['mode']} leg={p['leg']} rows={p['rows']} taken_rows={p['taken_rows']} skip_rows={p['skip_rows']} smem_words={p['smem_words']}")
    # 逐发射的预测(各臂自己的周期):发射 = (bin, 核);只列 grid >= 2 倍槽数、非 legacy 形态的发射
    for arm, X in (('off', O), ('def', D), ('nogate', G)):
        L = collections.defaultdict(lambda: [0, 0, 0])
        for r in X:
            if r[6] in HT and r[5] > 0:
                x = L[(r[6], r[4])]; x[0] += 1; x[1] += r[5]; x[2] = max(x[2], r[5])
        for (b, isb), (n_, sc, mx) in sorted(L.items()):
            if b in LEG.get(m, ()): continue
            Bo = BM[b] if isb else BH[b]
            if n_ < 2 * NSM * Bo: continue
            t = lambda B: T0 + (sc / (NSM * B) + KAP * mx) / F0 / 1e3
            LAUNCH.append((m, arm, b, 'bm2' if isb else 'hash', n_, sc, mx, t(Bo), t(BH[b])))
    if m == 'MX4_split':
        b8 = {k: x for k, x in S.items() if k[0] == 8}
        allh = sum(x['ho'] for x in b8.values()); allm = sum(x['mg'] for x in b8.values())
        split_own = sum(x['md'] + x['hd'] for x in b8.values())                              # def 臂自己的周期
        split_x = sum((x['mg'] if x['td'] == x['n'] else x['ho']) for x in b8.values())      # 两遍式部分搬 nogate 臂的周期,哈希部分搬 off 臂的
        print(f'   MX4 bin8 的 Σ周期(M):全哈希(off 臂){allh / 1e6:.2f};全两遍式(nogate 臂){allm / 1e6:.2f};按门劈(def 臂){split_own / 1e6:.2f};按门劈(搬别的臂的周期){split_x / 1e6:.2f}')
        print(f'   Σ周期之比(bin8 两核块数相同):按门劈 ÷ 全哈希 = {split_own / allh:.4f}(搬别的臂的周期:{split_x / allh:.4f});全两遍式 ÷ 全哈希 = {allm / allh:.4f};按门劈 ÷ 全两遍式 = {split_own / allm:.4f}')
        for k, x in sorted(b8.items()):
            if x['td'] == x['n']: print(f"   过门的组 bin8 a_len {k[1]} {x['n']} 行:两遍式 Σ周期 def 臂 {x['md'] / 1e6:.2f} M,nogate 臂 {x['mg'] / 1e6:.2f} M,比 {x['mg'] / x['md']:.3f}")
            else: print(f"   不过门的组 bin8 a_len {k[1]} {x['n']} 行:哈希 Σ周期 def 臂 {x['hd'] / 1e6:.2f} M,off 臂 {x['ho'] / 1e6:.2f} M,比 {x['ho'] / x['hd']:.3f}")

print(f'\n=== 预测(写在 MX 的 nsys 之前;单次采数):T̂ = T0 + [Σc/(SM·B) + {KAP}·maxc]/f,SM = {NSM},f = {F0} GHz,T0 = {T0} µs;归一 = 各核自己的块数,原始 = 都用哈希的块数')
print('   阵          臂     bin 核     grid     Σc/M   maxc/k   T̂ 归一 µs   T̂ 原始 µs')
for m, arm, b, k, n_, sc, mx, tn, tr in LAUNCH:
    print(f'   {m:10s} {arm:6s} {b:3d} {k:4s} {n_:6d} {sc / 1e6:9.2f} {mx / 1e3:7.1f}   {tn:9.1f}   {tr:9.1f}')
print('   按 bin 合计的比(该 bin 上表所列发射的 T̂ 之和):')
print('   阵          bin   nogate÷off 归一  原始     def÷off 归一')
tot = collections.defaultdict(lambda: [0.0, 0.0])
for m, arm, b, k, n_, sc, mx, tn, tr in LAUNCH:
    tot[(m, b, arm)][0] += tn; tot[(m, b, arm)][1] += tr
for (m, b) in sorted(set((m, b) for m, b, a in tot)):
    o, d, g = tot.get((m, b, 'off')), tot.get((m, b, 'def')), tot.get((m, b, 'nogate'))
    if o and g: print(f'   {m:10s} {b:3d}      {g[0] / o[0]:.3f}       {g[1] / o[1]:.3f}        ' + (f'{d[0] / o[0]:.3f}' if d else '  -'))
