#!/usr/bin/env python3
"""launch_census.py — per-multiply launch census from compare/batch437/n1_launches.csv (committed).
A profile's hot section (cyc>=2) holds several multiplies; each multiply starts with b_interleave_kernel.
Per multiply: launches, sum of kernel durations, span, idle = span - sum(dur); gaps attributed to the kernel
that follows.  thrust-internal kernels = Device*Kernel, _kernel_agent.  nsys inflates host latency: use shares."""
import csv, sys, collections, statistics as st
repo = sys.argv[1]   # repo root
rows = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')))
R = collections.defaultdict(list)
for r in rows:
    if int(r['cyc']) >= 2: R[(r['mat'], r['arm'])].append((int(r['start_ns']), int(r['dur_ns']), r['name']))
q = lambda v, p: sorted(v)[min(len(v) - 1, int(round((len(v) - 1) * p)))]
is_thrust = lambda nm: nm.startswith('Device') or nm == '_kernel_agent'
mult = []; gap_nm = collections.defaultdict(list); cnt_nm = collections.Counter(); dur_nm = collections.Counter()
for (m, a), L in sorted(R.items()):
    L.sort(); seg = []
    for x in L:
        if x[2] == 'b_interleave_kernel' and seg: mult.append((m, a, seg)); seg = []
        seg.append(x)
    if seg: mult.append((m, a, seg))
stats = []
for m, a, s in mult:
    n = len(s); sd = sum(x[1] for x in s); span = s[-1][0] + s[-1][1] - s[0][0]; idle = span - sd
    nth = sum(1 for x in s if is_thrust(x[2])); gth = 0
    for i in range(1, n):
        g = s[i][0] - (s[i - 1][0] + s[i - 1][1]); gap_nm[s[i][2]].append(g)
        if is_thrust(s[i][2]): gth += g
    for x in s: cnt_nm[x[2]] += 1; dur_nm[x[2]] += x[1]
    stats.append((m, a, n, sd, span, idle, nth, gth))
N = len(stats); print('multiplies (hot) %d over %d profiles' % (N, len(R)))
v = [s[2] for s in stats]; print('launches per multiply: median %d p10 %d p90 %d max %d ; of which thrust-internal: median %d (share %.0f%%)' % (st.median(v), q(v, .1), q(v, .9), max(v), st.median(s[6] for s in stats), 100 * sum(s[6] for s in stats) / sum(v)))
v = [s[5] / s[4] for s in stats]; print('idle share of multiply span: median %.2f p10 %.2f p90 %.2f' % (st.median(v), q(v, .1), q(v, .9)))
v = [s[5] / s[2] / 1e3 for s in stats]; print('idle per launch (us, under nsys): median %.1f p10 %.1f p90 %.1f' % (st.median(v), q(v, .1), q(v, .9)))
v = [s[7] / s[5] for s in stats if s[5] > 0]; print('share of idle sitting right before thrust-internal kernels: median %.2f p10 %.2f p90 %.2f' % (st.median(v), q(v, .1), q(v, .9)))
print('per matrix, def arm (medians over multiplies): launches  sum_dur_us  span_us  idle_us  idle%  thrust_gap_us')
for m in sorted(set(s[0] for s in stats)):
    t = [s for s in stats if s[0] == m and s[1] == 'def']
    if t: print('  %-12s %3d  %7.0f  %7.0f  %7.0f  %3.0f%%  %7.0f' % (m, st.median(s[2] for s in t), st.median(s[3] for s in t) / 1e3, st.median(s[4] for s in t) / 1e3, st.median(s[5] for s in t) / 1e3, 100 * st.median(s[5] / s[4] for s in t), st.median(s[7] for s in t) / 1e3))
tot_idle = sum(s[5] for s in stats)
print('idle attributed to the kernel that follows the gap: name  per-multiply count  median gap us  share of idle')
for nm, g in sorted(gap_nm.items(), key=lambda kv: -sum(kv[1]))[:20]:
    print('  %-40s %5.2f  %7.1f  %5.1f%%' % (nm[:40], len(g) / N, st.median(g) / 1e3, 100 * sum(g) / tot_idle))
T = sum(dur_nm.values())
print('kernel-time share: thrust-internal %.1f%% ; top:' % (100 * sum(d for nm, d in dur_nm.items() if is_thrust(nm)) / T))
for nm, d in dur_nm.most_common(12): print('  %-40s %5.2f/multiply  %5.1f%%' % (nm[:40], cnt_nm[nm] / N, 100 * d / T))
