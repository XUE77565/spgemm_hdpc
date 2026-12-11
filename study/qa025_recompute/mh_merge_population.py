#!/usr/bin/env python3
"""mh_merge_population.py — who consumes the MinHash merge work?  From committed n2hot .rt (54 training matrices,
off arm): per row a_len (col 1), flop (col 2), est (col 3), bkid (col 8).  mh_merge reads MH_M*4 = 512 B per A
element for every row (src K:375-), so merge work ~ sum of a_len.  We split sum(a_len) by row population:
HH bins 4..9 (where the two-pass population lives) vs the rest, and by small-flop rows (nnz <= flop exactly)."""
import gzip, os, sys, statistics as st, collections
repo = sys.argv[1]   # repo root
nh = f'{repo}/reference/n2hot'
mats = sorted(set(f.split('.')[0] for f in os.listdir(nh) if f.endswith('.off.1.rt.gz')))
res = []
for m in mats:
    tot = hh = 0; small = {32: 0, 64: 0, 128: 0, 256: 0}; rows = 0; hhrows = 0; slack = {128: [0, 0]}
    bk_al = collections.Counter()
    with gzip.open(f'{nh}/{m}.off.1.rt.gz', 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            al, fl, es, bk = int(q[1]), int(q[2]), int(q[3]), int(q[8])
            rows += 1; tot += al; bk_al[bk] += al
            if 4 <= bk <= 9: hh += al; hhrows += 1
            for t in small:
                if fl <= t: small[t] += al
            if fl <= 128: slack[128][0] += fl; slack[128][1] += es
    if tot: res.append((m, rows, tot, hh / tot, hhrows / rows, {t: v / tot for t, v in small.items()}, slack[128], bk_al))
q = lambda v, p: sorted(v)[min(len(v) - 1, int(round((len(v) - 1) * p)))]
print('matrices %d' % len(res))
s = [r[3] for r in res]
print('share of A elements (merge work) in HH bins 4..9: median %.1f%% p10 %.1f p90 %.1f ; pooled %.1f%%' % (100 * st.median(s), 100 * q(s, .1), 100 * q(s, .9), 100 * sum(r[2] * r[3] for r in res) / sum(r[2] for r in res)))
s = [r[4] for r in res]
print('share of rows in HH bins: median %.1f%%' % (100 * st.median(s)))
for t in (32, 64, 128, 256):
    s = [r[5][t] for r in res]
    print('share of A elements on rows with flop <= %3d: median %.1f%% p10 %.1f p90 %.1f ; pooled %.1f%%' % (t, 100 * st.median(s), 100 * q(s, .1), 100 * q(s, .9), 100 * sum(r[2] * r[5][t] for r in res) / sum(r[2] for r in res)))
sl = [r[6][0] / r[6][1] for r in res if r[6][1] > 0]
print('rows with flop<=128: sum(flop)/sum(est) per matrix: median %.2f p10 %.2f p90 %.2f  (slot growth if est:=flop)' % (st.median(sl), q(sl, .1), q(sl, .9)))
pool = collections.Counter()
for r in res: pool.update(r[7])
T = sum(pool.values())
print('pooled A-element share by bkid:', ' '.join('%d:%.1f%%' % (b, 100 * v / T) for b, v in sorted(pool.items())))
for name in ('hcircuit', 'circuit_3', 'bcsstk38', 'memplus', 'cavity13', 'af23560'):
    for r in res:
        if r[0] == name: print('  %-10s rows %6d  HH share of A elems %.1f%%  flop<=128 share %.1f%%' % (name, r[1], 100 * r[3], 100 * r[5][128]))
