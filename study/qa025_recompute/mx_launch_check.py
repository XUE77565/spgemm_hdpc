#!/usr/bin/env python3
"""mx_launch_check.py -- MX 四阵:事后式对新发射(nsys)的核对。只读,标准库。
输入:reference/mx/*.{1,2}.rt.gz(逐行周期,两次重复)、compare/batch437/mx_launches.csv(nsys 单流逐发射时长,d512947)、
      compare/batch437/mx_predict.csv(31b6c3a 的预测表)。
 1. 由 rep1 的 .rt 重算 T̂,对 mx_predict.csv。
 2. 发射归 bin(核名 + 块宽 + grid == 行数),12 个热轮(两进程各弃首轮)的中位。
 3. ln(T̂ ÷ 时长):按核、按深度(grid ÷ 槽数);尾项在 T̂ 里占多少;κ = 0 / 0.5 / 1 与 SM 数 132 并排。
 4. 每 bin 的 nogate ÷ off、def ÷ off:实测对预测;"按门劈"搬别的臂的周期时的预测。
 5. 同行同核:MX4 bin8 过门组 nogate ÷ def(两次重复),哈希侧 off ÷ def。
 6. A/A:各 (阵, 臂, bin, 核) 组 Σ周期 rep1 ÷ rep2;各发射簇 进程 1 ÷ 进程 2 的时长中位。
用法:python3 -I mx_launch_check.py <repo>
"""
import sys, gzip, csv, math, collections, statistics as st
repo = sys.argv[1]; MASK = (1 << 63) - 1
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
MATS = ('MX1_b4b8', 'MX2_b7b9', 'MX3_b5b8', 'MX4_split'); ARMS = ('off', 'def', 'nogate')
LEG = {('MX4_split', 5), ('MX4_split', 7)}
def load(m, a, r):
    out = []
    with gzip.open(f'{repo}/reference/mx/synv3_{m}.{a}.{r}.rt.gz', 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6]); out.append((int(q[8]), c >> 63, c & MASK))
    return out
RT = {(m, a, r): load(m, a, r) for m in MATS for a in ARMS for r in (1, 2)}
def groups(rows):
    g = collections.defaultdict(lambda: [0, 0, 0])      # 行数(含零周期), Σc, max c
    for bk, k, c in rows:
        if bk not in BH: continue
        x = g[(bk, 'bm2' if k else 'hash')]; x[0] += 1; x[1] += c; x[2] = max(x[2], c)
    return g
G = {k: groups(v) for k, v in RT.items()}
def that(n, sc, mx, B, kap=KAP, nsm=NSM):
    if n <= nsm * B: return T0 + mx / F0 / 1e3
    return T0 + (sc / (nsm * B) + kap * mx) / F0 / 1e3

# ---- 1. 预测表 ----
pred = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_predict.csv'))}
dmax = 0; nchk = 0
for (m, a, b, k), r in pred.items():
    n, sc, mx = G[(m, a, 1)][(b, k)]
    assert n == int(r['grid']) and sc == int(r['Sc']) and mx == int(r['MXc']), (m, a, b, k)
    if r['That_post_norm_us']:
        Bo = BM[b] if k == 'bm2' else BH[b]
        dmax = max(dmax, abs(that(n, sc, mx, Bo) - float(r['That_post_norm_us'])), abs(that(n, sc, mx, BH[b]) - float(r['That_post_raw_us']))); nchk += 1
print(f'== 1. mx_predict.csv {len(pred)} 行:grid / Σc / max c 与 rep1 的 .rt 全同;T̂(归一、原始){nchk} 行,最大差 {dmax:.2f} µs')

# ---- 2. 发射簇 ----
L = list(csv.DictReader(open(f'{repo}/compare/batch437/mx_launches.csv')))
print(f'== 2. mx_launches.csv {len(L)} 条;流 {sorted(set(r["stream"] for r in L))}')
P = collections.defaultdict(list)
for r in L: P[(r['mat'].replace('synv3_', ''), r['arm'], int(r['cyc']))].append(r)
C = collections.defaultdict(lambda: {1: [], 2: []})
ovl = 0
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns']))
    ovl += sum(int(v[i]['start_ns']) + int(v[i]['dur_ns']) > int(v[i + 1]['start_ns']) for i in range(len(v) - 1))
    assert len(v) % 7 == 0, (m, a, c, len(v)); n = len(v) // 7
    names = [[r['name'] for r in v[rd * n:(rd + 1) * n]] for rd in range(7)]
    assert all(x == names[0] for x in names), (m, a, c)
    for rd in range(1, 7):
        seen = collections.Counter()
        for r in v[rd * n:(rd + 1) * n]:
            if r['name'] not in ('hash_heavy_kernel', 'hash_bm2_kernel'): continue
            k0 = (m, a, 'bm2' if r['name'] == 'hash_bm2_kernel' else 'hash', int(r['grid']), int(r['block']))
            C[k0 + (seen[k0],)][c].append(int(r['dur_ns'])); seen[k0] += 1
print(f'   进程 {len(P)} 个,每个的发射数都整除 7、各轮核序列相同;相邻发射重叠 {ovl} 处;HH 簇 {len(C)}')
ROWS = []
for (m, a, k, grid, blk, j), d in sorted(C.items()):
    cand = [b for b in BW2BINS[blk] if (b, k) in G[(m, a, 1)] and G[(m, a, 1)][(b, k)][0] == grid and G[(m, a, 2)][(b, k)][0] == grid]
    assert len(cand) == 1 and len(d[1]) == 6 and len(d[2]) == 6, (m, a, k, grid, blk, cand)
    b = cand[0]; ds = sorted(d[1] + d[2]); med = st.median(ds) / 1e3
    n, sc, mx = G[(m, a, 1)][(b, k)]; n2, sc2, mx2 = G[(m, a, 2)][(b, k)]
    Bo = BM[b] if k == 'bm2' else BH[b]
    ROWS.append(dict(mat=m, arm=a, kern=k, bin=b, grid=grid, dur=med, spread=(ds[-1] - ds[0]) / st.median(ds), p12=st.median(d[1]) / st.median(d[2]),
                     n=n, sc=sc, mx=mx, sc2=sc2, mx2=mx2, B=Bo, depth=grid / (NSM * Bo), leg=(m, b) in LEG))
print(f'   唯一归到 (bin, 核) 且两进程各 6 个热轮的 {len(ROWS)}(其中 legacy 形态 {sum(r["leg"] for r in ROWS)} 个,不出预测)')

# ---- 3. ln(T̂ ÷ 时长) ----
X = [r for r in ROWS if not r['leg']]
for r in X:
    r['T'] = that(r['n'], r['sc'], r['mx'], r['B']); r['ln'] = math.log(r['T'] / r['dur'])
    r['tail'] = 0.0 if r['depth'] <= 1 else KAP * r['mx'] / (r['sc'] / (NSM * r['B']) + KAP * r['mx'])
print('\n== 3. 事后式(各臂 rep1 的周期,归一)对 12 个热轮中位;深度 = grid ÷ (114·B);尾项占比 = 0.5·maxc ÷ [Σc/槽 + 0.5·maxc]')
print('   阵         臂     核   bin   grid  深度   时长µs  spread    T̂µs     ln   尾项占比')
for r in sorted(X, key=lambda r: (r['kern'], r['bin'], r['mat'], r['arm'])):
    print(f"   {r['mat']:10s} {r['arm']:6s} {r['kern']:4s} {r['bin']:3d} {r['grid']:6d} {r['depth']:5.1f} {r['dur']:8.1f}  {r['spread'] * 100:4.1f}%  {r['T']:8.1f} {r['ln']:+.3f}   {r['tail'] * 100:4.1f}%")
def rd(lab, xs):
    if not xs: print(f'   {lab}: 0 个'); return
    v = [r['ln'] for r in xs]
    print(f"   {lab}: n={len(v)},ln 中位 {st.median(v):+.3f},|ln| 中位 {st.median(map(abs, v)):.3f},最大 {max(map(abs, v)):.3f},超 0.10 的 {sum(abs(x) > 0.1 for x in v)} 个;尾项占比 {min(r['tail'] for r in xs) * 100:.1f}%-{max(r['tail'] for r in xs) * 100:.1f}%")
for k in ('hash', 'bm2'):
    rd(f'{k} 全部', [r for r in X if r['kern'] == k]); rd(f'{k} 深度 >= 2', [r for r in X if r['kern'] == k and r['depth'] >= 2])
    rd(f'{k} 深度 1-2', [r for r in X if r['kern'] == k and 1 < r['depth'] < 2]); rd(f'{k} 深度 <= 1', [r for r in X if r['kern'] == k and r['depth'] <= 1])
big = [r for r in X if r['depth'] >= 2]
print(f"   深度 >= 2 的 {len(big)} 个发射的深度:{sorted(round(r['depth'], 1) for r in big)}")
print('   同一批深度 >= 2 的发射,换常数后的 |ln| 中位(哈希 / 两遍式):')
for lab, kw in (('κ = 0(只有吞吐项)', dict(kap=0)), ('κ = 0.5', dict()), ('κ = 1', dict(kap=1)), ('SM 数 132,κ = 0.5', dict(nsm=132))):
    o = []
    for k in ('hash', 'bm2'):
        v = [abs(math.log(that(r['n'], r['sc'], r['mx'], r['B'], **kw) / r['dur'])) for r in big if r['kern'] == k]; o.append(f'{st.median(v):.3f}(最大 {max(v):.3f})')
    print(f'     {lab}: ' + ' / '.join(o))
print('   两遍式用哈希的块数(原始单位),深度 >= 2、bin != 8 的发射的 ln:' + ', '.join(f"{r['mat']}/b{r['bin']} {math.log(that(r['n'], r['sc'], r['mx'], BH[r['bin']]) / r['dur']):+.3f}" for r in big if r['kern'] == 'bm2' and r['bin'] != 8))
# 用 rep2 的周期(与 nsys 同窗采)算 T̂
v2 = [abs(math.log(that(r['n'], r['sc2'], r['mx2'], r['B']) / r['dur'])) for r in big]
print(f'   用 rep2 的周期算 T̂(深度 >= 2 的 {len(big)} 个):|ln| 中位 {st.median(v2):.3f},最大 {max(v2):.3f}')
print('   12 轮 (max−min)÷中位 > 5% 且 >= 50 µs 的发射,T̂ 用 rep1 / rep2 的周期:' + '; '.join(
    f"{r['mat']}/{r['arm']}/{r['kern']}/b{r['bin']} spread {r['spread'] * 100:.1f}%,ln {r['ln']:+.3f} / {math.log(that(r['n'], r['sc2'], r['mx2'], r['B']) / r['dur']):+.3f},Σc 两次重复 ln 差 {math.log(r['sc'] / r['sc2']):+.3f}"
    for r in X if r['spread'] > 0.05 and r['dur'] >= 50))
sk = sorted(r['mx'] / (r['sc'] / r['n']) for r in big)
print(f'   max c ÷ 平均 c(深度 >= 2 的 {len(big)} 个):中位 {st.median(sk):.2f},范围 {sk[0]:.2f}-{sk[-1]:.2f}')

# ---- 4. 每 bin 的比 ----
print('\n== 4. 每 bin:该 bin 各 HH 发射之和;nogate ÷ off、def ÷ off,实测(12 轮中位之和)对预测(T̂ 之和)')
tot = collections.defaultdict(lambda: [0.0, 0.0])
for r in X: tot[(r['mat'], r['bin'], r['arm'])][0] += r['dur']; tot[(r['mat'], r['bin'], r['arm'])][1] += r['T']
lnb = []
for (m, b) in sorted(set((m, b) for m, b, a in tot)):
    o, d, g = (tot.get((m, b, a)) for a in ARMS)
    if not (o and d and g): continue
    l = math.log((g[1] / o[1]) / (g[0] / o[0])); big_ = min(r['depth'] for r in X if r['mat'] == m and r['bin'] == b and r['arm'] in ('off', 'nogate')) >= 2
    if big_: lnb.append((m, b, l))
    print(f"   {m:10s} bin{b}: nogate÷off 实测 {g[0] / o[0]:.3f} 预测 {g[1] / o[1]:.3f} ln {l:+.3f};def÷off 实测 {d[0] / o[0]:.3f} 预测 {d[1] / o[1]:.3f} ln {math.log((d[1] / o[1]) / (d[0] / o[0])):+.3f}{'' if big_ else '   (小发射)'}")
print(f"   两侧深度 >= 2 的 {len(lnb)} 个 bin:ln 中位 {st.median(l for *_, l in lnb):+.3f},|ln| 中位 {st.median(abs(l) for *_, l in lnb):.3f},最大 {max(abs(l) for *_, l in lnb):.3f};去掉 bin8 的 {sum(b != 8 for _, b, _ in lnb)} 个:|ln| 中位 {st.median(abs(l) for _, b, l in lnb if b != 8):.3f},最大 {max(abs(l) for _, b, l in lnb if b != 8):.3f}")
# MX4 按门劈:搬别的臂的周期
m = 'MX4_split'
O, D, N = RT[(m, 'off', 1)], RT[(m, 'def', 1)], RT[(m, 'nogate', 1)]
pas = [i for i, d in enumerate(D) if d[0] == 8 and d[1]]; rej = [i for i, d in enumerate(D) if d[0] == 8 and not d[1]]
t_own = that(len(pas), sum(D[i][2] for i in pas), max(D[i][2] for i in pas), 2) + that(len(rej), sum(D[i][2] for i in rej), max(D[i][2] for i in rej), 2)
t_x = that(len(pas), sum(N[i][2] for i in pas), max(N[i][2] for i in pas), 2) + that(len(rej), sum(O[i][2] for i in rej), max(O[i][2] for i in rej), 2)
o8 = tot[(m, 8, 'off')]; d8 = tot[(m, 8, 'def')]; g8 = tot[(m, 8, 'nogate')]
print(f'   MX4 bin8 按门劈 ÷ 全哈希:实测 {d8[0] / o8[0]:.3f};预测(def 臂自己的周期){t_own / o8[1]:.3f};预测(两遍式那组搬 nogate 臂的周期、哈希那组搬 off 臂的){t_x / o8[1]:.3f}')
print(f'   MX4 bin8 按门劈 ÷ 全两遍式:实测 {d8[0] / g8[0]:.3f},预测 {d8[1] / g8[1]:.3f}')

# ---- 5. 同行同核 ----
print('\n== 5. 同行同核(MX4 bin8):过门组两遍式 Σ周期 nogate ÷ def;不过门组哈希 Σ周期 off ÷ def')
for ra, rb in ((1, 1), (2, 2), (1, 2), (2, 1)):
    Ng, Dd, Oo = RT[(m, 'nogate', ra)], RT[(m, 'def', rb)], RT[(m, 'off', ra)]
    print(f"   nogate/off 取 rep{ra}、def 取 rep{rb}:过门 {len(pas)} 行 {sum(Ng[i][2] for i in pas) / sum(Dd[i][2] for i in pas):.3f};不过门 {len(rej)} 行 {sum(Oo[i][2] for i in rej) / sum(Dd[i][2] for i in rej):.3f}")
for rep in (1, 2):
    Ng, Dd = RT[(m, 'nogate', rep)], RT[(m, 'def', rep)]; k = len(pas) // 10
    print(f'   rep{rep} 按行号十等分:' + ' '.join(f'{sum(Ng[i][2] for i in pas[j*k:(j+1)*k]) / sum(Dd[i][2] for i in pas[j*k:(j+1)*k]):.3f}' for j in range(10)))
# 发射时长一侧:nogate 臂两遍式发射里这 8218 行的份额无法单独读;用整发射对照
for mm, bb in (('MX1_b4b8', 8), ('MX3_b5b8', 8)):
    Dd, Ng = RT[(mm, 'def', 1)], RT[(mm, 'nogate', 1)]; D2, N2 = RT[(mm, 'def', 2)], RT[(mm, 'nogate', 2)]
    ix = [i for i, d in enumerate(Dd) if d[0] == bb and d[1]]
    print(f'   {mm} bin{bb} 过门 {len(ix)} 行:rep1 {sum(Ng[i][2] for i in ix) / sum(Dd[i][2] for i in ix):.3f},rep2 {sum(N2[i][2] for i in ix) / sum(D2[i][2] for i in ix):.3f}')

# ---- 6. A/A ----
print('\n== 6. A/A')
aa = []
for mm in MATS:
    for a in ARMS:
        for key, (n, sc, mx) in G[(mm, a, 1)].items():
            sc2 = G[(mm, a, 2)][key][1]
            if sc and sc2: aa.append((abs(math.log(sc / sc2)), mm, a, key, n))
aa.sort()
print(f'   Σ周期 rep1 ÷ rep2,各 (阵, 臂, bin, 核) 组 {len(aa)} 个:|ln| 中位 {st.median(x[0] for x in aa):.4f},最大 {aa[-1][0]:.4f}({aa[-1][1:]});行数 >= 1000 的 {sum(x[4] >= 1000 for x in aa)} 组:中位 {st.median(x[0] for x in aa if x[4] >= 1000):.4f},最大 {max(x[0] for x in aa if x[4] >= 1000):.4f}')
pp = sorted(abs(math.log(r['p12'])) for r in ROWS)
print(f'   发射时长 进程 1 ÷ 进程 2(各 6 个热轮的中位),{len(pp)} 簇:|ln| 中位 {st.median(pp):.4f},最大 {pp[-1]:.4f};>= 50 µs 的簇里 12 轮 (max−min)÷中位 > 5% 的:'
      + ', '.join(f"{r['mat']}/{r['arm']}/{r['kern']}/b{r['bin']} {r['spread'] * 100:.1f}%" for r in ROWS if r['dur'] >= 50 and r['spread'] > 0.05))
