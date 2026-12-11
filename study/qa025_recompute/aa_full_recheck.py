#!/usr/bin/env python3
"""aa_full_recheck.py — recompute B's A/A full noise floor (序报⑳) from the committed csv.
Input: compare/batch437/aa_full_judge.csv (mat,t1_ms,t2_ms,mid_ms,abs_ln). Reads only; no project code run."""
import csv, math, sys
import statistics as st
repo = sys.argv[1]   # repo root
rows = list(csv.DictReader(open(f'{repo}/compare/batch437/aa_full_judge.csv')))
def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)
d = []
for r in rows:
    t1, t2 = float(r['t1_ms']), float(r['t2_ms'])
    d.append((r['mat'], t1, t2, (t1 + t2) / 2, math.log(t1 / t2)))
print('n pairs', len(d))
al = [abs(x[4]) for x in d]
print('all |ln| p50 %.4f p90 %.4f p99 %.4f max %.4f' % (q(al, .5), q(al, .9), q(al, .99), max(al)))
sg = [x[4] for x in d]
m = st.mean(sg); sd = st.pstdev(sg)
print('signed ln(t1/t2): mean %.5f  (GM %.4f)  sd %.4f  se %.4f  median %.5f' % (m, math.exp(m), sd, sd / math.sqrt(len(sg)), st.median(sg)))
bands = [(0, 1), (1, 5), (5, 20), (20, 100), (100, 1e18)]
for lo, hi in bands:
    s = [x for x in d if lo <= x[3] < hi]
    a = [abs(x[4]) for x in s]; g = [x[4] for x in s]
    print('band %6g-%-6g n=%3d |ln| p50 %.3f p90 %.3f  signed mean %+.4f  share>0.05 %.2f share>0.10 %.2f' % (
        lo, hi, len(s), q(a, .5), q(a, .9), st.mean(g), sum(1 for v in a if v > .05) / len(a), sum(1 for v in a if v > .10) / len(a)))
ge1 = [x for x in d if x[3] >= 1]
print('>=1ms n=%d share |ln|>0.05: %.3f (PLAYBOOK A.5 line: <=2%%)' % (len(ge1), sum(1 for x in ge1 if abs(x[4]) > 0.05) / len(ge1)))
print('worst 12:')
for x in sorted(d, key=lambda x: -abs(x[4]))[:12]:
    print('  %-22s t1 %10.3f t2 %10.3f |ln| %.3f' % (x[0], x[1], x[2], abs(x[4])))
# how often does a single pair exceed a "band p90" line by construction: 10% per band -> expected false wins/losses
tot = 0
for lo, hi in bands:
    s = [abs(x[4]) for x in d if lo <= x[3] < hi]
    if not s: continue
    p90 = q(s, .9); tot += sum(1 for v in s if v > p90)
print('pairs beyond own-band p90 (by construction ~10%%): %d of %d' % (tot, len(d)))
