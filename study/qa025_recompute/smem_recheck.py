#!/usr/bin/env python3
"""smem_recheck.py -- 76471cb 的核对:由库内 csv 的 SMEM 三列逐发射算每 SM 块数,重出 N1 / MX 的读数。只读,标准库。
输入:compare/batch437/{n1_launches,mx_launches,n1_predict_launch,mx_predict}.csv、reference/n1/rt/*.rt.gz。
 1. n1:107 个 HH 簇(12 热轮)的 static+dynamic、executed;B = min(2048 ÷ 块宽, floor(233472 ÷ (s+d+R)));
    与 B 表不同的簇;B × (s+d+R) > executed 的簇;簇内 SMEM 是否恒定。
 2. n1:T̂ 由 .rt 重算(两次重复平均),按逐发射 B:(a) 分深度、超线名单、(b) 13 对 / 6 对、(c)。
 3. mx:36 个 HH 簇同样算 B;与 mx_predict 的 B_own 不同的;legacy 腿用 SMEM 的 B 出 ln;深度 >= 2 的读数。
用法:python3 -I smem_recheck.py <repo>
"""
import sys, os, gzip, csv, glob, math, collections, statistics as st
repo = sys.argv[1]; MASK = (1 << 63) - 1
NSM, F0, T0, KAP, R, SM = 114, 1.77, 1.8, 0.5, 1024, 233472
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KN = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
med = lambda v: st.median(list(v))
def post(n, sc, mx, B): return T0 + (mx if n <= NSM * B else sc / (NSM * B) + KAP * mx) / F0 / 1e3
def clusters(path, strip=''):
    P = collections.defaultdict(list)
    for r in csv.DictReader(open(path)): P[(r['mat'].replace(strip, ''), r['arm'], int(r['cyc']))].append(r)
    C = collections.defaultdict(list)
    for (m, a, c), v in P.items():
        v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
        assert len(v) % 7 == 0
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] not in KN: continue
                k0 = (m, a, KN[r['name']], int(r['grid']), int(r['block']))
                C[k0 + (seen[k0],)].append(r); seen[k0] += 1
    return C
def smem(rows):
    sd = sorted(set(int(r['smem_static']) + int(r['smem_dynamic']) for r in rows)); ex = sorted(set(int(r['smem_exec']) for r in rows))
    return sd, ex

# ================= n1 =================
def load(path):
    g = collections.defaultdict(lambda: [0, 0, 0])
    with gzip.open(path, 'rt') as f:
        for line in f:
            p = line.split()
            if len(p) < 9: continue
            c = int(p[6]); bk = int(p[8])
            if bk not in BH: continue
            x = g[(bk, 'bm2' if c >> 63 else 'hash')]; c &= MASK; x[0] += 1; x[1] += c; x[2] = max(x[2], c)
    return g
mats = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob(f'{repo}/reference/n1/rt/*.off.1.rt.gz')))
G = {(m, a, r): load(f'{repo}/reference/n1/rt/{m}.{a}.{r}.rt.gz') for m in mats for a in ('off', 'def', 'nogate') for r in (1, 2)}
pred = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_predict_launch.csv'))}
C = clusters(f'{repo}/compare/batch437/n1_launches.csv')
Rw = []; nonconst = 0; dem = collections.defaultdict(collections.Counter)
for (m, a, k, grid, blk, j), rows in sorted(C.items()):
    cand = [b for b in BW2BINS[blk] if (m, a, b, k) in pred and int(pred[(m, a, b, k)]['grid']) == grid]
    assert len(cand) == 1 and len(rows) == 12, (m, a, k, grid, blk, len(rows))
    b = cand[0]; sd, ex = smem(rows); nonconst += (len(sd) > 1 or len(ex) > 1)
    g1, g2 = G[(m, a, 1)][(b, k)], G[(m, a, 2)][(b, k)]; sc, mx = (g1[1] + g2[1]) / 2, (g1[2] + g2[2]) / 2
    Bt = BM[b] if k == 'bm2' else BH[b]; Bl = min(2048 // blk, SM // (sd[0] + R)); B0 = min(2048 // blk, SM // sd[0])
    ds = sorted(int(r['dur_ns']) for r in rows); dm = st.median(ds); dur = dm / 1e3; spread = (ds[-1] - ds[0]) / dm
    dem[(k, b)][(sd[0], ex[0], Bl, B0, Bt)] += 1
    Rw.append(dict(mat=m, arm=a, kern=k, bin=b, grid=grid, blk=blk, dur=dur, spread=spread, ok1=spread <= 0.05 and dur >= 50, sc=sc, mx=mx,
                   sd=sd[0], ex=ex[0], Bt=Bt, Bl=Bl, B0=B0, T=post(grid, sc, mx, Bl), Tt=post(grid, sc, mx, Bt),
                   depth=grid / (NSM * Bl), thr=mx < sc / (NSM * Bl)))
print(f'== 1. n1:HH 簇 {len(Rw)};簇内 SMEM 三列不恒定的 {nonconst} 个')
for (k, b), c in sorted(dem.items()):
    print(f'   {k:4s} bin{b}:' + ';'.join(f' s+d {sd} B / executed {ex} B → B(R=1024) {bl},B(R=0) {b0},表 {bt} × {n}' for (sd, ex, bl, b0, bt), n in sorted(c.items())))
diff = [r for r in Rw if r['Bl'] != r['Bt']]
print(f"   与表不同的 {len(diff)} 个:" + '; '.join(f"{r['mat']}.{r['arm']} {r['kern']} b{r['bin']} {r['sd']}→{r['Bl']}(表 {r['Bt']})" for r in diff))
print(f"   R=0 时与表不同的 {sum(r['B0'] != r['Bt'] for r in Rw)} 个;B × (s+d+R) > executed 的 {sum(r['Bl'] * (r['sd'] + R) > r['ex'] for r in Rw)} 个")
print(f'   设备属性自洽:sharedMemPerBlockOptin 232448 + R 1024 = {232448 + 1024}(每 SM {SM})')
print('\n== 2. n1 读数(逐发射 B;括号里是 B 表口径)')
al = lambda xs, key: med(abs(math.log(r[key] / r['dur'])) for r in xs)
for k in ('hash', 'bm2'):
    for lab, sel in (('深度 >= 2', lambda r: r['depth'] >= 2), ('深度 1-2', lambda r: 1 < r['depth'] < 2)):
        xs = [r for r in Rw if r['kern'] == k and sel(r)]; ok = [r for r in xs if r['ok1']]
        print(f"   {k:4s} {lab}: n={len(xs)} {al(xs, 'T'):.3f}({al(xs, 'Tt'):.3f});自检 1 过 {len(ok)} 个" + (f" {al(ok, 'T'):.3f}" if ok else ''))
v = [(math.log(r['T'] / r['dur']), r) for r in Rw]; vt = [math.log(r['Tt'] / r['dur']) for r in Rw]
over = sorted([x for x in v if abs(x[0]) > 0.1], key=lambda x: -abs(x[0]))
print(f"   全部 {len(Rw)}:ln 中位 {med(x[0] for x in v):+.3f},|ln| 中位 {med(abs(x[0]) for x in v):.3f},超 0.10 的 {len(over)} 个(B 表口径 {sum(abs(x) > 0.1 for x in vt)} 个)")
for x, r in over:
    print(f"     {r['mat']}/{r['arm']}/{r['kern']}/b{r['bin']} grid {r['grid']} 深度 {r['depth']:.1f} ln {x:+.3f}(B 表 {math.log(r['Tt'] / r['dur']):+.3f}) spread {r['spread'] * 100:.1f}% maxc÷均值 {r['mx'] / (r['sc'] / r['grid']):.1f}")
sm = [r for r in Rw if r['depth'] < 1 and r['grid'] > 8]
print(f"   (c) grid > 8 且 < 槽数的 {len(sm)} 个:{al(sm, 'T'):.3f}")
idx = {(r['mat'], r['arm'], r['kern'], r['bin']): r for r in Rw}; pairs = []
for (m, a, k, b), r in sorted(idx.items()):
    if a != 'nogate' or k != 'bm2': continue
    h = idx.get((m, 'off', 'hash', b))
    if not h or h['grid'] != r['grid']: continue
    pairs.append(dict(mat=m, bin=b, big=r['depth'] >= 2, thr=r['thr'] and h['thr'], ok1=r['ok1'] and h['ok1'], lp=math.log(r['T'] / h['T'] / (r['dur'] / h['dur']))))
base = [p for p in pairs if p['big'] and p['bin'] != 8 and p['thr']]; sub = [p for p in base if p['ok1']]
print(f"   (b) 同 grid 对 {len(pairs)};判定对象 {len(base)} 对 |ln| 中位 {med(abs(p['lp']) for p in base):.3f}(ln 中位 {med(p['lp'] for p in base):+.3f},最大 {max(abs(p['lp']) for p in base):.3f})")
print(f"       其中两侧自检 1 过 {len(sub)} 对 |ln| 中位 {med(abs(p['lp']) for p in sub):.3f}(最大 {max(abs(p['lp']) for p in sub):.3f}):" + ', '.join(f"{p['mat']}/b{p['bin']} {p['lp']:+.3f}" for p in sub))
print(f"       判定对象里含 hcircuit 的对:{sum(p['mat'] == 'hcircuit' for p in base)}")

# ================= mx =================
print('\n== 3. mx')
mp = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{repo}/compare/batch437/mx_predict.csv'))}
C = clusters(f'{repo}/compare/batch437/mx_launches.csv', 'synv3_')
M = []; nonconst = 0
for (m, a, k, grid, blk, j), rows in sorted(C.items()):
    cand = [b for b in BW2BINS[blk] if (m, a, b, k) in mp and int(mp[(m, a, b, k)]['grid']) == grid]
    assert len(cand) == 1 and len(rows) == 12, (m, a, k, grid, blk, len(rows))
    b = cand[0]; p = mp[(m, a, b, k)]; sd, ex = smem(rows); nonconst += (len(sd) > 1 or len(ex) > 1)
    Bl = min(2048 // blk, SM // (sd[0] + R)); ds = sorted(int(r['dur_ns']) for r in rows); dm = st.median(ds)
    sc, mx = int(p['Sc']), int(p['MXc'])
    M.append(dict(mat=m, arm=a, kern=k, bin=b, grid=grid, leg=p['leg'], sd=sd[0], ex=ex[0], Bl=Bl, Bo=int(p['B_own']), dur=dm / 1e3, spread=(ds[-1] - ds[0]) / dm,
                  T=post(grid, sc, mx, Bl), To=post(grid, sc, mx, int(p['B_own'])), depth=grid / (NSM * Bl)))
print(f"   HH 簇 {len(M)};簇内 SMEM 不恒定 {nonconst};B × (s+d+R) > executed 的 {sum(r['Bl'] * (r['sd'] + R) > r['ex'] for r in M)} 个")
d = [r for r in M if r['Bl'] != r['Bo']]
print(f"   SMEM 的 B 与 mx_predict 的 B_own 不同的 {len(d)} 个(其中 leg=1 的 {sum(r['leg'] == '1' for r in d)}):")
for r in sorted(M, key=lambda r: (r['bin'], r['arm'])):
    if r['leg'] == '1':
        print(f"     {r['mat']}.{r['arm']} {r['kern']} b{r['bin']} grid {r['grid']}:s+d {r['sd']} B → B {r['Bl']}(表 {r['Bo']});时长 {r['dur']:.1f} µs,spread {r['spread'] * 100:.1f}%,ln {math.log(r['T'] / r['dur']):+.3f}(表 {math.log(r['To'] / r['dur']):+.3f})")
nl = [r for r in M if r['leg'] != '1']
print(f"   非 legacy 的 {len(nl)} 个里 B 与表不同的 {sum(r['Bl'] != r['Bo'] for r in nl)} 个;s+d 的取值:" + ', '.join(f"{k} b{b}: {sorted(set(r['sd'] for r in nl if r['kern'] == k and r['bin'] == b))}" for k, b in sorted(set((r['kern'], r['bin']) for r in nl))))
for k in ('hash', 'bm2'):
    xs = [r for r in nl if r['kern'] == k and r['depth'] >= 2]
    print(f"   {k:4s} 深度 >= 2:n={len(xs)} |ln| 中位 {med(abs(math.log(r['T'] / r['dur'])) for r in xs):.3f},最大 {max(abs(math.log(r['T'] / r['dur'])) for r in xs):.3f}")
