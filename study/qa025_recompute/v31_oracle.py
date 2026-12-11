#!/usr/bin/env python3
"""v31_oracle.py — on the v3.1 synthetic grid, which composition (H=off, M=nogate, G=def) has the lowest
measured-cycle T-hat per (matrix.seed, bin)?  Input: compare/batch437/v31_predict.csv (committed; launch-level
n/Sc/MXc from measured row cycles).  Purpose: does the training set contain the region where two-pass loses?"""
import csv, math, sys, collections, statistics as st, re
repo = sys.argv[1]   # repo root
rows = list(csv.DictReader(open(f'{repo}/compare/batch437/v31_predict.csv')))
T = collections.defaultdict(float); N = collections.defaultdict(int); KR = collections.defaultdict(dict)
for r in rows:
    k = (r['mat'], int(r['bin']), r['arm'])
    T[k] += float(r['That_post_norm_us']); N[k] += int(r['grid']); KR[k][r['kern']] = int(r['grid'])
cells = sorted(set((m, b) for (m, b, a) in T))
tab = collections.Counter(); out = []
for m, b in cells:
    t = {a: T.get((m, b, a)) for a in ('off', 'nogate', 'def')}
    if any(v is None for v in t.values()): tab['missing arm'] += 1; continue
    nb = KR[(m, b, 'nogate')].get('bm2', 0)
    if nb == 0: tab['no two-pass rows in nogate arm'] += 1; continue
    lnMH = math.log(t['nogate'] / t['off']); lnGH = math.log(t['def'] / t['off']); lnMG = math.log(t['nogate'] / t['def'])
    best = min(t, key=t.get)
    tab['best=' + best] += 1
    out.append((m, b, N[(m, b, 'off')], nb, KR[(m, b, 'def')].get('bm2', 0), t['off'], t['nogate'], t['def'], lnMH, lnMG))
print(dict(tab))
print('cells with two-pass rows: %d' % len(out))
for b in (4, 5, 7, 8, 9):
    s = [o for o in out if o[1] == b]
    if not s: continue
    l = sorted(o[8] for o in s)
    print(' bin%d n=%3d  ln(M/H): min %+.3f med %+.3f max %+.3f ; M worse than H by >3%%: %d ; M worse than G by >3%%: %d ; G worse than both H and M by >3%%: %d' % (
        b, len(s), l[0], st.median(l), l[-1], sum(1 for o in s if o[8] > 0.03), sum(1 for o in s if o[9] > 0.03),
        sum(1 for o in s if o[7] > o[5] * 1.03 and o[7] > o[6] * 1.03)))
print('cells where M (nogate) is worse than H (off) by >3%:')
for o in sorted(out, key=lambda o: -o[8]):
    if o[8] <= 0.03: break
    print('  %-34s b%d rows %5d bm2(nogate) %5d bm2(def) %5d  T H/M/G %.0f/%.0f/%.0f us  ln(M/H) %+.3f' % (o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7], o[8]))

# ---- policy scores per matrix.seed (sum over HH bins of measured-cycle T-hat) ----
mats = sorted(set(m for (m, b) in cells))
sc = []
for m in mats:
    tot = dict(off=0.0, nogate=0.0, def_=0.0, orc=0.0); ok = True
    for (mm, b) in cells:
        if mm != m: continue
        t = {a: T.get((m, b, a)) for a in ('off', 'nogate', 'def')}
        if any(v is None for v in t.values()): ok = False; break
        tot['off'] += t['off']; tot['nogate'] += t['nogate']; tot['def_'] += t['def']; tot['orc'] += min(t.values())
    if ok and tot['def_'] > 0: sc.append((m, tot))
g = lambda k: math.exp(st.mean(math.log(t[k] / t['def_']) for _, t in sc))
print('\nv3.1 policy scores over %d matrix.seed (ratio to current gate, measured-cycle T-hat):' % len(sc))
print('  all-H %.4f   all-M(nogate) %.4f   per-bin oracle %.4f' % (g('off'), g('nogate'), g('orc')))
print('  sum us: gate %.0f  H %.0f  M %.0f  oracle %.0f' % (sum(t['def_'] for _, t in sc), sum(t['off'] for _, t in sc), sum(t['nogate'] for _, t in sc), sum(t['orc'] for _, t in sc)))
w = sorted(sc, key=lambda x: x[1]['orc'] / x[1]['def_'])[:8]
print('  largest oracle headroom:'); [print('   %-34s gate %.0f oracle %.0f (%.3f) H %.0f M %.0f' % (m, t['def_'], t['orc'], t['orc'] / t['def_'], t['off'], t['nogate'])) for m, t in w]
