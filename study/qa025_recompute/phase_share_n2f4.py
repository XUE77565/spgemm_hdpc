#!/usr/bin/env python3
"""phase_share_n2f4.py —— 各相位占 compute-only 的份额(库内 reference/n2f4/<阵>.def.p{1,2}.log,fc0923aa,H 批之前)。
用途:夜 1 相位表给的是逐相位的比值;比值要乘份额才是对 compute-only 的贡献。
compute-only = 一轮里各相位之和 − h2d − d2h;每阵取热轮(每进程第 1 轮除外)的中位;再按带取阵间中位。
用法:python3 phase_share_n2f4.py <repo>
"""
import glob, os, re, sys, statistics as st, collections
repo = sys.argv[1]
pat = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
PH = ('count_flop', 'mh_construct', 'mh_merge', 'est_scan', 'binning', 'accumulate', 'retry', 'cnnz_scan', 'compact+sort')
per = {}
for f in sorted(glob.glob(f'{repo}/reference/n2f4/*.def.p1.log')):
    m = os.path.basename(f).split('.def.')[0]
    hot = []
    for ps in ('p1', 'p2'):
        g = f'{repo}/reference/n2f4/{m}.def.{ps}.log'
        if not os.path.exists(g): continue
        rounds, cur = [], {}
        for line in open(g, errors='ignore'):
            mm = pat.search(line)
            if not mm: continue
            if mm.group(1).startswith('TOTAL'): rounds.append(cur); cur = {}
            else: cur[mm.group(1)] = cur.get(mm.group(1), 0) + float(mm.group(2)) * 1e3
        hot += [r for i, r in enumerate(rounds) if i > 0 and r]
    if not hot: continue
    co = [sum(v for k, v in r.items() if k not in ('h2d', 'd2h')) for r in hot]
    per[m] = dict(co=st.median(co), **{p: st.median(r.get(p, 0.0) for r in hot) for p in PH},
                  **{'s_' + p: st.median(r.get(p, 0.0) / c for r, c in zip(hot, co)) for p in PH})
print(f'{len(per)} 阵(def 臂,两进程热轮)')
for nm, sel in (('compute-only < 1 ms', lambda v: v['co'] < 1000), ('compute-only ≥ 1 ms', lambda v: v['co'] >= 1000), ('全部', lambda v: True)):
    S = [v for v in per.values() if sel(v)]
    if not S: continue
    print(f'== {nm}: {len(S)} 阵,compute-only 中位 {st.median(v["co"] for v in S):.0f} µs')
    for p in PH:
        print(f'   {p:13s} 时长中位 {st.median(v[p] for v in S):7.1f} µs   份额中位 {100*st.median(v["s_"+p] for v in S):5.1f}%')
# 夜 1 的逐相位比值(B 自报,qa-027 五b)乘本表份额 = 对 compute-only 的贡献(算术,不是读数)
R = {'cnnz_scan': 1.7424, 'count_flop': 1.0284, 'est_scan': 0.9798, 'binning': 0.9946, 'compact+sort': 0.9937, 'accumulate': 1.0028}
for nm, sel in (('< 1 ms', lambda v: v['co'] < 1000), ('≥ 1 ms', lambda v: v['co'] >= 1000)):
    S = [v for v in per.values() if sel(v)]
    if not S: continue
    tot = 0.0; parts = []
    for p, r in R.items():
        c = st.median(v['s_' + p] for v in S) * (r - 1); tot += c; parts.append(f'{p} {100*c:+.2f}%')
    print(f'{nm}: ' + ', '.join(parts) + f'  → 合计 {100*tot:+.2f}%(不含 retry、minhash)')
