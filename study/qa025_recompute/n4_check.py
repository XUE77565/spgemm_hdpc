#!/usr/bin/env python3
"""n4_check.py —— 答(八):N4 表(9d4f66e)的核对 + 事后式 T̂ 在同一张表上的选边(只读库内 csv)。
用法:python3 -I n4_check.py <repo_root>
时长:n1_launches.csv / mx_launches.csv 里 2 进程×6 热轮的中位(自己归簇);归 bin 用预测表的 grid。
T̂:n1_judge_clusters.csv 的 That(事后式,逐发射块数)、mx_predict.csv 的 That_post_norm_us。
"""
import csv, collections, math, statistics as st, sys
root = sys.argv[1]; D = f'{root}/compare/batch437'
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}

def meas(launches, grids):
    P = collections.defaultdict(list)
    for r in csv.DictReader(open(f'{D}/{launches}')):
        P[(r['mat'].replace('synv3_', ''), r['arm'], r['cyc'])].append(r)
    C = collections.defaultdict(list)
    for (m, a, c), v in P.items():
        v.sort(key=lambda r: int(r['start_ns'])); n = len(v) // 7
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] in KNAME:
                    k = (m, a, KNAME[r['name']], int(r['grid']), int(r['block']))
                    C[k + (seen[k],)].append(int(r['dur_ns']) / 1e3); seen[k] += 1
    out = {}
    for (m, a, k, g, blk, j), ds in C.items():
        if len(ds) != 12: continue
        cand = [b for b in BW2BINS.get(blk, ()) if grids.get((m, a, b, k)) == g]
        if len(cand) == 1: out[(m, a, cand[0], k)] = st.median(ds)
    return out

g1, t1, gr = {}, {}, {}
for r in csv.DictReader(open(f'{D}/n1_predict_launch.csv')):
    g1[(r['mat'], r['arm'], int(r['bin']), r['kern'])] = int(r['grid'])
for r in csv.DictReader(open(f'{D}/n1_judge_clusters.csv')):
    t1[(r['mat'], r['arm'], int(r['bin']), r['kern'])] = float(r['That']); gr[(r['mat'], r['arm'], int(r['bin']), r['kern'])] = (int(r['grid']), int(r['B_own']))
gm, tm = {}, {}
for r in csv.DictReader(open(f'{D}/mx_predict.csv')):
    k = (r['mat'].replace('synv3_', ''), r['arm'], int(r['bin']), r['kern']); gm[k] = int(r['grid'])
    if r['That_post_norm_us']: tm[k] = float(r['That_post_norm_us'])
    gr[k] = (int(r['grid']), int(r['B_own']) if r['B_own'] else 0)
M = {**meas('n1_launches.csv', g1), **meas('mx_launches.csv', gm)}; T = {**t1, **tm}

ref = {(r['mat'], int(r['bin'])): r for r in csv.DictReader(open(f'{D}/n4_table.csv'))}
rows = []
for (m, a, b, k) in sorted(M):
    if a != 'off' or k != 'hash': continue
    ho, gn = M.get((m, 'off', b, 'hash')), M.get((m, 'nogate', b, 'bm2'))
    if not ho or not gn: continue
    dh, db = M.get((m, 'def', b, 'hash'), 0), M.get((m, 'def', b, 'bm2'), 0)
    th, tn = T.get((m, 'off', b, 'hash')), T.get((m, 'nogate', b, 'bm2'))
    tdh = T.get((m, 'def', b, 'hash'), 0) if dh else 0; tdb = T.get((m, 'def', b, 'bm2'), 0) if db else 0
    rows.append(dict(m=m, b=b, ho=ho, gn=gn, sp=dh + db, th=th, tn=tn, tsp=(tdh + tdb) if (not dh or tdh) and (not db or tdb) else None,
                     legs=(gr.get((m, 'def', b, 'hash'), (0, 0))[0] if dh else 0, gr.get((m, 'def', b, 'bm2'), (0, 0))[0] if db else 0),
                     slots=114 * gr[(m, 'off', b, 'hash')][1]))
def win(h, n, s): return min((h, '全哈希'), (n, '全两遍式'), (s, '按门劈'))[1]
cnt = collections.Counter(win(r['ho'], r['gn'], r['sp']) for r in rows)
dif = sum(1 for r in rows if (r['m'], r['b']) not in ref or abs(float(ref[(r['m'], r['b'])]['split_us']) - r['sp']) > 0.051
          or abs(float(ref[(r['m'], r['b'])]['hash_us']) - r['ho']) > 0.051 or abs(float(ref[(r['m'], r['b'])]['bm2_us']) - r['gn']) > 0.051)
print(f'[1] 重算 {len(rows)} 个 (阵,bin);胜出 {dict(cnt)};与 n4_table.csv 三列时长不同的 {dif} 行(表 {len(ref)} 行)')
slow = [r for r in rows if r['sp'] / r['gn'] >= 1.29 and not r['m'].startswith('MX')]
print(f'[2] 真阵里 门劈 ÷ 全两遍式 ≥ 1.29 的 {len(slow)} 格(实测 / T̂;hash 腿行数+bm2 腿行数;槽数=114×哈希块数):')
for r in slow:
    print(f"    {r['m']:<10} b{r['b']}: 实测 {r['sp']:.1f}÷{r['gn']:.1f}={r['sp']/r['gn']:.3f};T̂ {r['tsp']:.1f}÷{r['tn']:.1f}={r['tsp']/r['tn']:.3f};"
          f"门劈÷全哈希 实测 {r['sp']/r['ho']:.3f};腿 {r['legs'][0]}+{r['legs'][1]} 行,槽 {r['slots']}")
ok = [r for r in rows if r['tsp'] and r['th'] and r['tn']]
agree = sum(win(r['ho'], r['gn'], r['sp']) == win(r['th'], r['tn'], r['tsp']) for r in ok)
print(f'[3] 三项 T̂ 齐的 {len(ok)} 格里,T̂ 选的胜者与实测相同 {agree} 格;不同的:')
for r in ok:
    w, wt = win(r['ho'], r['gn'], r['sp']), win(r['th'], r['tn'], r['tsp'])
    if w != wt:
        best = min(r['ho'], r['gn'], r['sp']); pick = {'全哈希': r['ho'], '全两遍式': r['gn'], '按门劈': r['sp']}[wt]
        print(f"    {r['m']:<10} b{r['b']}: 实测 {w},T̂ 选 {wt};照 T̂ 选的实测代价 ÷ 实测最优 = {pick/best:.3f}")
# 门劈比两个整边都慢
both = [r for r in rows if r['sp'] > max(r['ho'], r['gn']) * 1.005]
print(f'[4] 门劈比全哈希、全两遍式都慢(>0.5%)的 {len(both)} 格:' + ';'.join(f"{r['m']} b{r['b']}" for r in both))
# 逐阵合计(真阵):Σ 三臂
print('[5] 逐阵 Σ(表内 bin)µs:全哈希 / 全两遍式 / 门劈;门劈÷全两遍式')
S = collections.defaultdict(lambda: [0, 0, 0])
for r in rows:
    s = S[r['m']]; s[0] += r['ho']; s[1] += r['gn']; s[2] += r['sp']
for m, s in sorted(S.items()):
    print(f'    {m:<11} {s[0]:9.1f} {s[1]:9.1f} {s[2]:9.1f}  {s[2]/s[1]:.3f}')
real = [s for m, s in S.items() if not m.startswith(('MX', 'synv2'))]
print(f'    真阵 {len(real)} 个:门劈÷全两遍式 的 GM {math.exp(st.mean(math.log(s[2]/s[1]) for s in real)):.4f},中位 {st.median(s[2]/s[1] for s in real):.4f}')
