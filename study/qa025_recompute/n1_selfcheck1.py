#!/usr/bin/env python3
"""n1_selfcheck1.py -- 从 compare/batch437/n1_launches.csv(97079b9)复算 N1 自检 1,并看抖动跟什么走。
每进程 7 轮(发射数整除 7,轮内核序列相同),弃第 1 轮;同一 (阵, 臂, 轮内序号) 的 2 进程 x 6 热轮 = 12 个时长为一簇。
自检 1:簇中位 >= 50 us 时 (max - min) / median <= 5%。
另算:四分位距 / 中位;按轮号的走势;时长对"前一个核结束到本核开始的空隙"的秩相关。
只读,标准库。用法:python3 -I n1_selfcheck1.py <repo>
"""
import sys, csv, collections, statistics as st, math
repo = sys.argv[1]
R = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')))
P = collections.defaultdict(list)
for r in R: P[(r['mat'], r['arm'], int(r['cyc']))].append(r)
streams = set(r['stream'] for r in R)
ov = 0
C = collections.defaultdict(list)     # (mat, arm, j) -> [(dur, gap, round, cyc, name, grid)]
badseq = 0
for (m, a, c), v in P.items():
    v.sort(key=lambda r: int(r['start_ns']))
    for x, y in zip(v, v[1:]):
        if int(x['start_ns']) + int(x['dur_ns']) > int(y['start_ns']): ov += 1
    assert len(v) % 7 == 0, (m, a, c, len(v))
    n = len(v) // 7
    seq0 = [(r['name'], r['grid'], r['block']) for r in v[:n]]
    for rd in range(7):
        seg = v[rd * n:(rd + 1) * n]
        if [(r['name'], r['grid'], r['block']) for r in seg] != seq0: badseq += 1
        if rd == 0: continue
        for j, r in enumerate(seg):
            prev = v[rd * n + j - 1]
            gap = int(r['start_ns']) - (int(prev['start_ns']) + int(prev['dur_ns']))
            C[(m, a, j)].append((int(r['dur_ns']), gap, rd, c, r['name'], int(r['grid'])))
print(f'{len(R)} 条, {len(P)} 进程, 流 id {sorted(streams)}, 相邻发射重叠 {ov} 处, 轮内核序列与首轮不同的轮 {badseq} 个')
SYN = lambda m: m.startswith('synv2_')
def rank(xs):
    o = sorted(range(len(xs)), key=lambda i: xs[i]); r = [0] * len(xs)
    for k, i in enumerate(o): r[i] = k
    return r
def spearman(x, y):
    rx, ry = rank(x), rank(y); n = len(x); mx = (n - 1) / 2
    sxx = sum((a - mx) ** 2 for a in rx); syy = sum((b - mx) ** 2 for b in ry)
    return sum((a - mx) * (b - mx) for a, b in zip(rx, ry)) / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else 0.0
def report(title, keep):
    cl = {k: v for k, v in C.items() if len(v) == 12 and st.median(d for d, *_ in v) >= 50000 and keep(v[0][4])}
    over = {k for k, v in cl.items() if (max(d for d, *_ in v) - min(d for d, *_ in v)) / st.median(d for d, *_ in v) > 0.05}
    print(f'\n== {title}: 簇 {len(cl)}, 超 5% 线 {len(over)} ({len(over) / max(len(cl), 1) * 100:.0f}%)')
    per = collections.defaultdict(list)
    for k, v in cl.items():
        d = sorted(x for x, *_ in v); med = st.median(d)
        per[k[0]].append(((d[-1] - d[0]) / med, (d[8] - d[3]) / med, k in over))
    print('   阵             簇  超线   (max-min)/med 中位   四分位距/med 中位')
    for m in sorted(per, key=lambda m: (SYN(m), m)):
        x = per[m]
        print(f'   {m:14s} {len(x):3d} {sum(o for *_, o in x):4d}   {st.median(a for a, *_ in x) * 100:6.1f}%            {st.median(b for _, b, _ in x) * 100:6.1f}%')
    for lab, sel in (('真阵', lambda m: not SYN(m)), ('N 族格', SYN)):
        ks = [k for k in cl if sel(k[0])]
        if not ks: continue
        # 轮号走势:每簇各轮时长 / 簇中位,按轮号取中位
        tr = collections.defaultdict(list); rho = []; rho_c = []
        for k in ks:
            v = cl[k]; med = st.median(d for d, *_ in v)
            for d, g, rd, c, *_ in v: tr[rd].append(d / med)
            rho.append(spearman([g for _, g, *_ in v], [d for d, *_ in v]))
            rho_c.append(st.median([d for d, _, _, c, *_ in v if c == 2]) / st.median([d for d, _, _, c, *_ in v if c == 1]))
        print(f'   {lab}: 簇 {len(ks)}; 各热轮(2..7)时长/簇中位 的中位: ' + ' '.join(f'{st.median(tr[r]):.3f}' for r in range(1, 7))
              + f'; 时长对前置空隙的秩相关 中位 {st.median(rho):+.2f}, >0.3 的簇占 {sum(r > 0.3 for r in rho) / len(rho) * 100:.0f}%'
              + f'; 进程 2 / 进程 1 的中位之比 中位 {st.median(rho_c):.4f}')
report('全部核', lambda n: True)
report('只看 hash_heavy / hash_bm2', lambda n: n in ('hash_heavy_kernel', 'hash_bm2_kernel'))
# HH 发射的规模
hh = [(k, v) for k, v in C.items() if v[0][4] in ('hash_heavy_kernel', 'hash_bm2_kernel') and len(v) == 12]
small = sum(st.median(d for d, *_ in v) < 50000 for k, v in hh)
print(f'\nHH 发射簇共 {len(hh)}, 其中中位 <50 us 的 {small} 个(不进自检 1)')
# (a)(b) 用得上的发射:grid >= 2 倍并发槽数。块宽 128/256/512/1024 对应 bin4/5/7/8-9;
# 槽数 哈希 132*{14,6,3,2},两遍式 132*{16,8,4,2}(bin9 的哈希是 132*1,这里按 bin8 的 264 从严算)。
SL = {'hash_heavy_kernel': {128: 1848, 256: 792, 512: 396, 1024: 264},
      'hash_bm2_kernel': {128: 2112, 256: 1056, 512: 528, 1024: 264}}
blk = {}
for r in R: blk[(r['mat'], r['arm'], r['name'], r['grid'])] = int(r['block'])
STABLE = {'af23560', 'crystm02', 'memplus', 'synv2_N2', 'synv2_N3', 'synv2_N5'}
cnt = collections.Counter()
for k, v in hh:
    name, grid = v[0][4], v[0][5]
    b = blk[(k[0], k[1], name, str(grid))]
    big = grid >= 2 * SL[name][b]
    d = sorted(x for x, *_ in v); med = st.median(d)
    okk = (d[-1] - d[0]) / med <= 0.05
    cnt[(name[5:-7], 'big' if big else 'small', 'stable_set' if k[0] in STABLE else 'recollect_set', 'pass' if (okk and med >= 50000) else ('lt50us' if med < 50000 else 'over'))] += 1
print('\nHH 发射簇按 (核, 规模, 名单, 自检 1) 计数:')
for k in sorted(cnt): print('  ', k, cnt[k])
big_stable = collections.defaultdict(list)
for k, v in hh:
    name, grid = v[0][4], v[0][5]
    if grid >= 2 * SL[name][blk[(k[0], k[1], name, str(grid))]] and k[0] in STABLE:
        big_stable[(name[5:-7], k[0])].append((k[1], grid, blk[(k[0], k[1], name, str(grid))]))
print('稳定名单里 grid >= 2 倍槽数的发射:')
for k in sorted(big_stable): print('  ', k, sorted(big_stable[k]))
