#!/usr/bin/env python3
"""glue_phase_share.py — share of the four "glue" phases (count_flop, est_scan, binning, cnnz_scan) in
compute-only, by matrix size.  Two committed sources of [hash-prof] phase lines (hash pipeline only):
  (1) reference/n2f4/<mat>.def.p{1,2}.log   production default, sha fc0923aa (12-08), 54 training matrices,
      hot rounds (drop the first of each process), median;
  (2) compare/batch437/prof/<mat>__A.log    batch of 2026-10-15 (older binary; arm A runs the hash pipeline on
      every matrix), last round.  Used only as a second witness for the sub-millisecond band.
compute-only = sum of phases except h2d/d2h.  Glue phases hold 1-6 small kernels each plus blocking calls
(thrust scan/reduce, cudaStreamSynchronize, synchronous D2H) — see K:5894, 6072, 6272, 6370, 7847-7850."""
import re, sys, os, glob, statistics as st
repo = sys.argv[1]   # repo root
pat = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
GLUE = ('count_flop', 'est_scan', 'binning', 'cnnz_scan')
def rounds(path):
    out = []; cur = {}
    for line in open(path, errors='ignore'):
        m = pat.search(line)
        if not m: continue
        if m.group(1).startswith('TOTAL'): out.append(cur); cur = {}
        else: cur[m.group(1)] = cur.get(m.group(1), 0) + float(m.group(2)) * 1e3
    return [r for r in out if r]
def summarize(label, per):
    print(label, 'matrices', len(per))
    for lo, hi in ((0, 300), (300, 1000), (1000, 3000), (3000, 1e12)):
        s = [p for p in per if lo <= p[1] < hi]
        if not s: continue
        g = [p[2] for p in s]; sh = [p[2] / p[1] for p in s]
        print('  compute-only %5g-%-6g us n=%3d  glue us median %.0f (p10 %.0f p90 %.0f)  glue share median %.0f%%  ; est_scan %.0f cnnz_scan %.0f binning %.0f count_flop %.0f (medians)' % (
            lo, hi, len(s), st.median(g), sorted(g)[int(.1 * (len(g) - 1))], sorted(g)[int(.9 * (len(g) - 1))], 100 * st.median(sh),
            st.median(p[3]['est_scan'] for p in s), st.median(p[3]['cnnz_scan'] for p in s), st.median(p[3]['binning'] for p in s), st.median(p[3]['count_flop'] for p in s)))
per = []
for m in sorted(set(os.path.basename(f).split('.')[0] for f in glob.glob(f'{repo}/reference/n2f4/*.def.p1.log'))):
    hot = []
    for ps in ('p1', 'p2'):
        f = f'{repo}/reference/n2f4/{m}.def.{ps}.log'
        if os.path.exists(f): hot += rounds(f)[1:]
    hot = [r for r in hot if all(k in r for k in GLUE)]
    if not hot: continue
    med = {k: st.median(r.get(k, 0) for r in hot) for k in set().union(*hot)}
    co = sum(v for k, v in med.items() if k not in ('h2d', 'd2h'))
    per.append((m, co, sum(med[k] for k in GLUE), med))
summarize('(1) n2f4 def, fc0923aa:', per)
per2 = []
for f in sorted(glob.glob(f'{repo}/compare/batch437/prof/*__A.log')):
    r = rounds(f)
    if not r or not all(k in r[-1] for k in GLUE): continue
    med = r[-1]; co = sum(v for k, v in med.items() if k not in ('h2d', 'd2h'))
    per2.append((os.path.basename(f)[:-7], co, sum(med[k] for k in GLUE), med))
summarize('(2) batch437/prof arm A, 2026-10-15 binary:', per2)
for name in ('bcsstk12', 'bcsstm13', 'bcsstk14', 'bcsstk11'):
    for p in per2:
        if p[0] == name: print('   %-9s compute-only %.0f us: count_flop %.0f est_scan %.0f binning %.0f cnnz_scan %.0f | mh %.0f accumulate %.0f compact+sort %.0f' % (
            name, p[1], p[3]['count_flop'], p[3]['est_scan'], p[3]['binning'], p[3]['cnnz_scan'], p[3].get('mh_construct', 0) + p[3].get('mh_merge', 0), p[3].get('accumulate', 0), p[3].get('compact+sort', 0)))
