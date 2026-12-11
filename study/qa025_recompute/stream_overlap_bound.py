#!/usr/bin/env python3
"""stream_overlap_bound.py — pre-account for the K:5147 fix (per-bin default-stream symbol copy serialises the
bin kernels): how much accumulate time could real stream overlap remove at most?
Input: compare/batch437/n1_launches.csv (single-stream nsys, def arm, hot multiplies) for kernel durations in
launch order; reference/n2f4/<mat>.def.p*.log for the production (4-stream) accumulate / compute-only elapsed.
Bounds (arithmetic, not measurements):  serial = sum of accumulate-kernel durations;
  rr4 = max over 4 round-robin streams (launch order) of the per-stream sum  -> 'ideal 4 streams, no contention';
  best = max single kernel -> absolute floor.  Real gain is smaller wherever a kernel already fills the GPU."""
import csv, re, sys, os, collections, statistics as st
repo = sys.argv[1]   # repo root
ACC = ('hash_spa', 'hash_esc', 'hash_heavy', 'hash_bm2', 'hash_global', 'hash_sspan', 'hash_dense', 'hash_lht', 'hash_tiny')
R = collections.defaultdict(list)
for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')):
    if int(r['cyc']) >= 2 and r['arm'] == 'def': R[r['mat']].append((int(r['start_ns']), int(r['dur_ns']), r['name']))
pat = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
print('%-12s %5s %8s %8s %8s %8s | %9s %9s | rr4 saving as %% of compute-only' % ('mat', 'nacc', 'serial', 'rr4', 'best', 'acc_el', 'compute', 'acc/serial'))
out = []
for m, L in sorted(R.items()):
    L.sort(); segs = []; seg = []
    for x in L:
        if x[2] == 'b_interleave_kernel' and seg: segs.append(seg); seg = []
        seg.append(x)
    if seg: segs.append(seg)
    ser = []; rr = []; best = []; nacc = []
    for s in segs:
        k = [x[1] for x in s if x[2].startswith(ACC) and not x[2].startswith('hash_compact')]
        if not k: continue
        streams = [0, 0, 0, 0]
        for i, d in enumerate(k): streams[i % 4] += d
        ser.append(sum(k)); rr.append(max(streams)); best.append(max(k)); nacc.append(len(k))
    rounds = []
    for ps in ('p1', 'p2'):
        f = f'{repo}/reference/n2f4/{m}.def.{ps}.log'
        if not os.path.exists(f): continue
        cur = {}
        for line in open(f, errors='ignore'):
            mm = pat.search(line)
            if not mm: continue
            if mm.group(1).startswith('TOTAL'): rounds.append(cur); cur = {}
            else: cur[mm.group(1)] = cur.get(mm.group(1), 0) + float(mm.group(2)) * 1e3
    hot = [r for i, r in enumerate(rounds) if i % 7 != 0 and r]
    if not hot or not ser: continue
    acc_el = st.median(r.get('accumulate', 0) for r in hot); comp = st.median(sum(v for k, v in r.items() if k not in ('h2d', 'd2h')) for r in hot)
    S, RR, B = st.median(ser) / 1e3, st.median(rr) / 1e3, st.median(best) / 1e3
    out.append((S - RR) / comp)
    print('%-12s %5d %8.0f %8.0f %8.0f %8.0f | %9.0f %9.2f | %5.1f%%' % (m, st.median(nacc), S, RR, B, acc_el, comp, acc_el / S, 100 * (S - RR) / comp))
print('rr4 upper bound of saving, share of compute-only: median %.1f%% min %.1f%% max %.1f%%  (n=%d)' % (100 * st.median(out), 100 * min(out), 100 * max(out), len(out)))
