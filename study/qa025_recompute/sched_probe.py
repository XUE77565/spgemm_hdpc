#!/usr/bin/env python3
"""sched_probe.py —— 答(八):把"尾项"换成贪心排程的完工时间,在库里已有的 N1(107 个)与 MX 发射上并排一次。
只读 compare/batch437/{n1_judge_clusters,mx_predict,mx_launches}.csv 与 reference/{n1/rt,mx}/*.rt.gz;不运行项目程序。
用法:python3 -I sched_probe.py <repo_root>
排程:114×B 个槽,块按次序进最早空出来的槽,每块占 c_i 周期;T̂_sched = T0 + 完工周期 ÷ f。没有自由参数。
块的次序库里没有(行表的划分用了原子加),这里取行号序,另取 8 次随机序看敏感度。
这些发射是写现式时用过的,只算复现;用途是看这个候选值不值得在新数据上比。
"""
import csv, gzip, heapq, math, random, statistics as st, sys, collections
root = sys.argv[1]; D = f'{root}/compare/batch437'
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
MASK = (1 << 63) - 1
KN = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}

def load(p):
    g = collections.defaultdict(list)
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6]); g[(int(q[8]), c >> 63)].append(c & MASK)
    return g

def makespan(cs, m):
    if len(cs) <= m: return max(cs) if cs else 0
    h = [0] * m; heapq.heapify(h); end = 0
    for c in cs:
        t = heapq.heappop(h) + c; heapq.heappush(h, t)
        if t > end: end = t
    return end

def formula(grid, sc, mx, B):
    if grid <= NSM * B: return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3

cache = {}
def rows_of(d, m, a, b, kern, grid):
    out = []
    for rep in (1, 2):
        p = f'{d}/{m}.{a}.{rep}.rt.gz'
        if p not in cache:
            try: cache[p] = load(p)
            except FileNotFoundError: cache[p] = None
        g = cache[p]
        if g is None: continue
        cs = g.get((b, 1 if kern == 'bm2' else 0), [])
        if kern == 'hash' and len(cs) != grid:      # 零周期行记在 flag 0 里,已含
            pass
        if len(cs) == grid: out.append(cs)
    return out

L = []
for r in csv.DictReader(open(f'{D}/n1_judge_clusters.csv')):
    L.append(('N1', r['mat'], r['arm'], int(r['bin']), r['kern'], int(r['grid']), int(float(r['B_l'])), float(r['dur']), f'{root}/reference/n1/rt', r['mat']))
# MX:时长自己归簇
mp = {(r['mat'], r['arm'], int(r['bin']), r['kern']): r for r in csv.DictReader(open(f'{D}/mx_predict.csv'))}
P = collections.defaultdict(list)
for r in csv.DictReader(open(f'{D}/mx_launches.csv')): P[(r['mat'].replace('synv3_', ''), r['arm'], r['cyc'])].append(r)
C = collections.defaultdict(list)
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
    for rd in range(1, 7):
        seen = collections.Counter()
        for r in v[rd * n:(rd + 1) * n]:
            if r['name'] in KN:
                k = (m, a, KN[r['name']], int(r['grid']), int(r['block'])); C[k + (seen[k],)].append(r); seen[k] += 1
for (m, a, k, g, blk, j), v in sorted(C.items()):
    cand = [b for b in BW2BINS[blk] if (m, a, b, k) in mp and int(mp[(m, a, b, k)]['grid']) == g]
    if len(cand) != 1 or len(v) != 12: continue
    sd = int(v[0]['smem_static']) + int(v[0]['smem_dynamic']); B = min(2048 // blk, 233472 // (sd + 1024))
    L.append(('MX', m, a, cand[0], k, g, B, st.median(int(x['dur_ns']) / 1e3 for x in v), f'{root}/reference/mx', 'synv3_' + m))

random.seed(1); R = []; nomatch = 0
for src, m, a, b, kern, grid, B, dur, d, fm in L:
    rs = rows_of(d, fm, a, b, kern, grid)
    if not rs: nomatch += 1; continue
    slots = NSM * B; f_, s_, s_rand = [], [], []
    for cs in rs:
        f_.append(formula(grid, sum(cs), max(cs), B)); s_.append(T0 + makespan(cs, slots) / F0 / 1e3)
        if grid > slots:
            for _ in range(8):
                x = cs[:]; random.shuffle(x); s_rand.append(T0 + makespan(x, slots) / F0 / 1e3)
    cs = rs[0]; mean = sum(cs) / max(1, sum(1 for c in cs if c))
    R.append(dict(src=src, id=f'{m}/{a}/{kern}/b{b}', kern=kern, depth=grid / slots, skew=max(cs) / mean, dur=dur,
                  lf=math.log(st.mean(f_) / dur), ls=math.log(st.mean(s_) / dur),
                  lr=math.log(st.mean(s_rand) / dur) if s_rand else math.log(st.mean(s_) / dur),
                  rsd=(max(s_rand) - min(s_rand)) / st.mean(s_rand) if s_rand else 0.0))
print(f'发射 {len(L)} 个,.rt 里按 (bin,核) 取行、行数等于 grid 的 {len(R)} 个(对不上的 {nomatch} 个)')
med = lambda v: st.median(list(v))
for src in ('N1', 'MX'):
    for kern in ('hash', 'bm2'):
        for lab, sel in (('≤1', lambda d: d <= 1), ('1–2', lambda d: 1 < d < 2), ('2–4', lambda d: 2 <= d < 4), ('≥4', lambda d: d >= 4)):
            xs = [r for r in R if r['src'] == src and r['kern'] == kern and sel(r['depth'])]
            if not xs: continue
            print(f"  {src} {kern:4s} 深度 {lab:<3}: n={len(xs):3d}  现式 ln 中位 {med(r['lf'] for r in xs):+.3f} |ln| {med(abs(r['lf']) for r in xs):.3f} 超线 {sum(abs(r['lf'])>0.1 for r in xs)}"
                  f"  | 排程(行号序) {med(r['ls'] for r in xs):+.3f} / {med(abs(r['ls']) for r in xs):.3f} / {sum(abs(r['ls'])>0.1 for r in xs)}"
                  f"  | 排程(随机序) {med(r['lr'] for r in xs):+.3f} / {med(abs(r['lr']) for r in xs):.3f} / {sum(abs(r['lr'])>0.1 for r in xs)};随机序间极差中位 {med(r['rsd'] for r in xs)*100:.1f}%")
tr = [r for r in R if 1 < r['depth'] < 4]
print(f"  深度 1–4 合计 {len(tr)} 个:现式 |ln| 中位 {med(abs(r['lf']) for r in tr):.3f} 超线 {sum(abs(r['lf'])>0.1 for r in tr)};排程(行号序) {med(abs(r['ls']) for r in tr):.3f} / {sum(abs(r['ls'])>0.1 for r in tr)};排程(随机序) {med(abs(r['lr']) for r in tr):.3f} / {sum(abs(r['lr'])>0.1 for r in tr)}")
print('  深度 1–4 逐发射(深度 偏斜 现式 行号序 随机序):')
for r in sorted(tr, key=lambda r: r['depth']):
    print(f"    {r['id']:<34} {r['depth']:5.2f} {r['skew']:6.1f}  {r['lf']:+.3f} {r['ls']:+.3f} {r['lr']:+.3f}")
