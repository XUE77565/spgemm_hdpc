"""k2_battery_gaps.py -- 刀①件(开关不设、DBG)在 60 阵电池上的计时轮:同一次乘法里相邻两条 [hash-prof]/[mrg3-prof] 行之间的墙钟减后一相位的时长 = 相位间隔。
输入是入库的 compare/s2field/k1_gate2_logs.tar.gz 解包后的 knife1 目录。只读文本。用法:python3 -I k2_battery_gaps.py <knife1 目录>"""
import re, glob, sys, os, statistics as st
TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$'); PROF = re.compile(r'\[(hash|mrg3)-prof\]\s+(\S+)\s+([\d.]+) ms')
gaps = {}; tot = []
for f in sorted(glob.glob(os.path.join(sys.argv[1], '*.log'))):
    L = open(f, errors='replace').read().splitlines()
    si = [i for i, l in enumerate(L) if 'T4f adaptive self_product: start' in l]
    di = [i for i, l in enumerate(L) if 'T4f adaptive self_product: done' in l]
    if not si or not di: continue
    prev_t = prev_n = pipe = t_h2d = t_last = None; g = {}; psum = 0
    for l in L[si[0]:di[0] + 1]:
        m = TS.match(l)
        if not m: continue
        t = float(m.group(1)); p = PROF.search(m.group(2))
        if not p: continue
        pipe = p.group(1); nm = p.group(2); v = float(p.group(3))
        if nm == 'TOTAL(GPU)': continue
        if nm == 'h2d': t_h2d = t; prev_t = t; prev_n = nm; continue
        if prev_t is not None: g[(prev_n, nm)] = (t - prev_t) - v
        if nm != 'd2h': psum += v; t_last = t
        prev_t = t; prev_n = nm
    if t_h2d is None or t_last is None: continue
    tot.append((pipe, os.path.basename(f)[:-4], t_last - t_h2d, psum, (t_last - t_h2d) - psum))
    for k, v in g.items(): gaps.setdefault((pipe,) + k, []).append(v)
for pipe in ('hash', 'mrg3'):
    R = [x for x in tot if x[0] == pipe]
    print(pipe, 'n=%d 窗口(h2d 末→末相位末)中位 %.3f ms 相位和中位 %.3f 相位间中位 %.3f ms(占窗口中位 %.0f%%)' % (len(R), st.median(x[2] for x in R), st.median(x[3] for x in R), st.median(x[4] for x in R), 100 * st.median(x[4] / x[2] for x in R)))
    for k in sorted([k for k in gaps if k[0] == pipe], key=lambda k: -st.median(gaps[k])):
        v = gaps[k]
        if len(v) >= 5: print('   %-14s → %-14s n=%2d 间隔中位 %6.1f µs(最小 %6.1f 最大 %7.1f)' % (k[1], k[2], len(v), 1e3 * st.median(v), 1e3 * min(v), 1e3 * max(v)))
