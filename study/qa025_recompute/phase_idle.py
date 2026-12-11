#!/usr/bin/env python3
"""phase_idle.py — how much of each profiled phase is kernel execution, and how much is GPU waiting on the host?
(a) phase elapsed: reference/n2f4/<mat>.def.p{1,2}.log, production default (4 streams), sha fc0923aa, no nsys;
    [hash-prof] lines, hot rounds (drop the first), median.   compute-only = sum of phases except h2d/d2h.
(b) kernel execution: compare/batch437/n1_launches.csv, def arm, hot multiplies (split at b_interleave_kernel),
    median over multiplies of the per-phase sum of kernel durations (kernel name -> phase map below).
in-phase idle = (a) - (b).  Different runs of the same binary: (b) is single-stream under nsys (kernel durations
are device-side); treat the result as an estimate of the split, not a paired measurement."""
import csv, re, sys, os, collections, statistics as st
repo = sys.argv[1]   # repo root
PH = ['count_flop', 'mh_construct', 'mh_merge', 'est_scan', 'binning', 'accumulate', 'retry', 'cnnz_scan', 'compact+sort']
def phase_of(nm, state):
    n = nm
    if n.startswith('count_flop') or n.startswith('row_span') or n.startswith('count_inter'): return 'count_flop'
    if n == 'mh_construct_kernel': return 'mh_construct'
    if n == 'mh_merge_kernel': return 'mh_merge'
    if n in ('binning_zero2_kernel', 'compute_bucket_kernel', 'scatter_rows_kernel') or n.startswith('hh_gate_census') or n.startswith('hh_census_part') or n.startswith('hh_bm2_part'): return 'binning'
    if n.startswith('hash_spa') or n.startswith('hash_esc') or n.startswith('hash_heavy') or n.startswith('hash_bm2') or n.startswith('hash_global') or n.startswith('hash_sspan') or n.startswith('heavy_') or n.startswith('hash_dense') or n.startswith('hash_lht') or n.startswith('hash_tiny'): return 'accumulate'
    if n.startswith('retry') or n == 'gather_flop_kernel': return 'retry'
    if n.startswith('hash_compact') or n.startswith('csort') or n.startswith('k_count_copy') or n.startswith('fus_gather') or n.startswith('k_copy') or n.startswith('flat') : return 'compact+sort'
    return None   # thrust-internal etc.: assigned by position (state)
rows = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')))
R = collections.defaultdict(list)
for r in rows:
    if int(r['cyc']) >= 2 and r['arm'] == 'def': R[r['mat']].append((int(r['start_ns']), int(r['dur_ns']), r['name']))
kern = {}; unk = collections.Counter(); nlaunch = {}
for m, L in R.items():
    L.sort(); segs = []; seg = []
    for x in L:
        if x[2] == 'b_interleave_kernel' and seg: segs.append(seg); seg = []
        seg.append(x)
    if seg: segs.append(seg)
    acc = collections.defaultdict(list); nl = collections.defaultdict(list)
    for s in segs:
        d = collections.Counter(); c = collections.Counter(); last = 'pre'
        for i, (st_, du, nm) in enumerate(s):
            p = phase_of(nm, last)
            if nm == 'b_interleave_kernel' or nm == 'margin_kernel': p = 'outside'
            if p is None:
                # thrust-internal kernel: belongs to the phase of the surrounding named kernels
                nxt = next((phase_of(y[2], None) for y in s[i + 1:] if phase_of(y[2], None)), None)
                if last == 'count_flop': p = 'count_flop'                       # total_flop reduce
                elif last in ('mh_merge', 'mh_construct', 'pre') or (last == 'count_flop'): p = 'est_scan'
                elif last == 'binning' and nxt == 'binning': p = 'binning'      # 26-bin scan
                elif last == 'binning': p = 'binning'
                elif last in ('accumulate', 'retry') and nxt in ('compact+sort', None): p = 'cnnz_scan'
                elif last == 'accumulate': p = 'accumulate'
                else: p = last; unk[nm] += 1
                if last == 'count_flop' and nm.startswith('DeviceScan'): p = 'est_scan'
            else:
                last = p
            if p == 'est_scan': last = 'est_scan' if last in ('count_flop', 'mh_merge', 'mh_construct', 'pre', 'est_scan') else last
            d[p] += du; c[p] += 1
        for p in PH + ['outside']: acc[p].append(d.get(p, 0)); nl[p].append(c.get(p, 0))
    kern[m] = {p: st.median(v) / 1e3 for p, v in acc.items()}; nlaunch[m] = {p: st.median(v) for p, v in nl.items()}
pat = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
elapsed = {}
for m in kern:
    per_round = []
    for ps in ('p1', 'p2'):
        f = f'{repo}/reference/n2f4/{m}.def.{ps}.log'
        if not os.path.exists(f): continue
        cur = {}
        for line in open(f, errors='ignore'):
            mm = pat.search(line)
            if not mm: continue
            k, v = mm.group(1), float(mm.group(2))
            if k.startswith('TOTAL'): per_round.append(cur); cur = {}
            else: cur[k] = cur.get(k, 0) + v * 1e3
    hot = [r for i, r in enumerate(per_round) if i % 7 != 0 and r]
    if hot: elapsed[m] = {p: st.median(r.get(p, 0) for r in hot) for p in PH}
ms = sorted(set(kern) & set(elapsed))
print('matrices %d (N1 nsys def arm x n2f4 def logs): %s' % (len(ms), ' '.join(ms)))
print('%-12s %9s %9s %9s %6s   per-phase idle us: %s' % ('mat', 'phase_sum', 'kern_sum', 'idle', 'idle%', ' '.join('%s' % p[:9] for p in PH)))
tot = collections.Counter(); totk = collections.Counter(); shares = []
for m in ms:
    e = elapsed[m]; k = kern[m]; es = sum(e.values()); ks = sum(k[p] for p in PH)
    idle = {p: e[p] - k[p] for p in PH}; shares.append((es - ks) / es)
    for p in PH: tot[p] += e[p]; totk[p] += k[p]
    print('%-12s %9.0f %9.0f %9.0f %5.0f%%   %s' % (m, es, ks, es - ks, 100 * (es - ks) / es, ' '.join('%9.0f' % idle[p] for p in PH)))
print('idle share of compute-only: median %.0f%% min %.0f%% max %.0f%%' % (100 * st.median(shares), 100 * min(shares), 100 * max(shares)))
print('pooled per phase:  phase   elapsed_us  kernel_us  idle_us  idle%%  launches/multiply(median over mats)')
for p in PH:
    if tot[p] > 0: print('  %-13s %9.0f %9.0f %9.0f %5.0f%%   %.1f' % (p, tot[p], totk[p], tot[p] - totk[p], 100 * (tot[p] - totk[p]) / tot[p], st.median(nlaunch[m][p] for m in ms)))
print('  %-13s %9.0f %9.0f %9.0f %5.0f%%' % ('ALL', sum(tot.values()), sum(totk.values()), sum(tot.values()) - sum(totk.values()), 100 * (1 - sum(totk.values()) / sum(tot.values()))))
print('fixed-overhead phases (count_flop+est_scan+binning+cnnz_scan) per matrix: elapsed us / kernel us')
for m in ms:
    f = ('count_flop', 'est_scan', 'binning', 'cnnz_scan')
    print('  %-12s %5.0f / %4.0f   (%.0f%% of compute-only)' % (m, sum(elapsed[m][p] for p in f), sum(kern[m][p] for p in f), 100 * sum(elapsed[m][p] for p in f) / sum(elapsed[m].values())))
print('thrust kernels placed by fallback rule:', dict(unk))
