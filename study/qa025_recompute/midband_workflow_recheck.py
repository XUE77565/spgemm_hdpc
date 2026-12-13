#!/usr/bin/env python3
"""midband_workflow_recheck.py -- 核第二评审的"中带按 Ocean 的 workflow 分解"。只读库内件,不运行任何项目程序。
分解本身沿用第二十五批 midband_decomp.py 的做法(用 hub 里那份脚本的解析结果:夜 1 的我方相位、10-15 批 Ocean 的阶段份额、confirm23 的总时间),
这里只按 compare/batch437/ocn_stats/<阵>.json 的 decision.workflow 重新分组,并核三件事:
 (1) 各 workflow 的阶段差(逐阵 (我方−Ocean)÷Ocean total 的算术均值);
 (2) Ocean 的 epilogue ÷ "28 B/条目、1.5 TB/s 的搬运时间":中位、低于 1 的阵数、低于 0.1 的阵数;
 (3) 0.93–1.07 这道筛子筛掉的 30 阵是什么 workflow、GM 多少;落后的阵里只补齐正的输出差额能扳回几个。
用法: python3 midband_workflow_recheck.py <repo> <hub 里的 midband_decomp.py>
"""
import contextlib, io, json, math, runpy, sys, statistics as st, collections
repo, hubscript = sys.argv[1], sys.argv[2]
sys.argv = ['x', repo]
with contextlib.redirect_stdout(io.StringIO()):
    d = runpy.run_path(hubscript)
C23, mid, rows = d['C23'], d['mid'], d['rows']
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
J = lambda m: json.load(open(f'{repo}/compare/batch437/ocn_stats/{m}.json'))
band = {m for m, (a, b) in C23.items() if a and b and 3 <= b < 30}
keep = {m for m, a, o in mid}
print(f'confirm23 里 Ocean 3–30 ms 的阵 {len(band)},进分解的 {len(keep)},被筛掉的 {len(band - keep)}')
for tag, S in (('全部', band), ('进分解', keep), ('被筛掉', band - keep)):
    print(f'  {tag}: n={len(S)} GM(confirm23 我方÷Ocean) = {gm([C23[m][0] / C23[m][1] for m in S]):.4f}')
wf_out = collections.Counter()
for m in band - keep:
    try: wf_out[J(m)['decision']['workflow']] += 1
    except Exception: wf_out['无 json'] += 1
print(f'  被筛掉的阵的 workflow: {dict(wf_out)}')
print('\nworkflow\tn\tepilogue 非零项\t估计差\t累加差\t输出差\t胶水差\t总差\t(累加+输出)差\tepilogue÷搬运时间 中位\t<1 的阵\t<0.1 的阵')
tot_lt1 = tot_lt01 = 0
for k in (0, 1, 2, 'all'):
    L = [(m, a, o) for m, a, o in mid if k == 'all' or J(m)['decision']['workflow'] == k]
    if not L: continue
    nz = collections.Counter()
    for m, a, o in L:
        for kk, v in J(m)['timing']['epilogue'].items():
            if v > 0: nz[kk] += 1
    mean = lambda f: st.mean(f(a, o) for m, a, o in L)
    dv = {p: mean(lambda a, o, p=p: (a[p] - o[p]) / o['tot']) for p in ('est', 'acc', 'out', 'glue', 'tot')}
    ratios = [o['out'] / (J(m)['C']['nnz'] * 28 / 1.5e9) for m, a, o in L]     # o['out'] 是 ms;nnz×28 B ÷ 1.5e12 B/s = 秒 → ×1e3 = nnz×28/1.5e9 ms
    print(f'{k}\t{len(L)}\t{dict(nz)}\t{dv["est"]:+.3f}\t{dv["acc"]:+.3f}\t{dv["out"]:+.3f}\t{dv["glue"]:+.3f}\t{dv["tot"]:+.3f}\t{dv["acc"] + dv["out"]:+.3f}\t{st.median(ratios):.3f}\t{sum(x < 1 for x in ratios)}\t{sum(x < 0.1 for x in ratios)}')
lose = [(m, a, o) for m, a, o in mid if a['tot'] > o['tot']]
fix = sum(1 for m, a, o in lose if a['tot'] - max(a['out'] - o['out'], 0) <= o['tot'])
print(f'\n中带进分解的 {len(mid)} 阵里我方更慢的 {len(lose)} 阵;只补齐正的输出差额就不慢的 {fix} 阵')
full = gm([(a['tot'] - max(a['out'] - o['out'], 0)) / o['tot'] for m, a, o in mid]); half = gm([(a['tot'] - 0.5 * max(a['out'] - o['out'], 0)) / o['tot'] for m, a, o in mid])
print(f'GM(我方相位和÷Ocean total):现状 {gm([a["tot"] / o["tot"] for m, a, o in mid]):.4f};正的输出差额全补 {full:.4f};只补一半 {half:.4f}')
m = 'hangGlider_5'; j = J(m)
print(f'例 {m}: workflow {j["decision"]["workflow"]},C nnz {j["C"]["nnz"]},28 B/条目的搬运时间 {j["C"]["nnz"] * 28 / 1.5e9:.3f} ms;epilogue {j["timing"]["epilogue"]};numeric.dense {j["timing"]["numeric"]["dense"]:.3f} ms,symbolic.dense {j["timing"]["symbolic"]["dense"]:.3f} ms')
