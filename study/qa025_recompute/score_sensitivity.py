#!/usr/bin/env python3
"""score_sensitivity.py — how a fixed per-multiply saving on our side moves the certified score.
Input: reference/confirm23.csv (mat,adpt_ms,ocn_ms; certified confirm23, GM 0.8678 over 427).  Pure arithmetic:
the saving is assumed additive and capped at a fraction of our time; nothing here is a measurement."""
import csv, math, sys
repo = sys.argv[1]   # repo root
v = [(r['mat'], float(r['adpt_ms']), float(r['ocn_ms'])) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv')) if r['adpt_ms'] and r['ocn_ms'] and float(r['adpt_ms']) > 0 and float(r['ocn_ms']) > 0]
gm = lambda f: math.exp(sum(math.log(f(a) / o) for _, a, o in v) / len(v))
base = gm(lambda a: a); print('n %d base GM %.4f' % (len(v), base))
bands = [(0, .3), (.3, 1), (1, 3), (3, 10), (10, 100), (100, 1e18)]
for lo, hi in bands:
    s = [(a, o) for _, a, o in v if lo <= a < hi]
    print('ours %6g-%-6g ms n=%3d  GM %.3f  contribution to ln(GM) %+.4f' % (lo, hi, len(s), math.exp(sum(math.log(a / o) for a, o in s) / len(s)), sum(math.log(a / o) for a, o in s) / len(v)))
print('additive saving on every matrix, capped at 30% of our time:')
for x in (10, 20, 40, 80): print('  -%3d us  -> GM %.4f (%+.1f%%)' % (x, gm(lambda a: max(a - x / 1e3, 0.7 * a)), 100 * (gm(lambda a: max(a - x / 1e3, 0.7 * a)) / base - 1)))
print('additive saving only where ours >= 0.5 ms (hash pipeline with glue phases), capped at 30%:')
for x in (50, 100, 150): print('  -%3d us  -> GM %.4f (%+.1f%%)' % (x, gm(lambda a: max(a - x / 1e3, 0.7 * a) if a >= 0.5 else a), 100 * (gm(lambda a: max(a - x / 1e3, 0.7 * a) if a >= 0.5 else a) / base - 1)))
print('proportional gain of g on every matrix -> GM changes by the same g (e.g. 1%% of time = 1%% of GM)')
