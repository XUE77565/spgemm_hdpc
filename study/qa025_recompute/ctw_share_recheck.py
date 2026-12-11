#!/usr/bin/env python3
"""ctw_share_recheck.py — recompute the estimator-share numbers (count-then-write forensic 1) from
compare/batch437/ctw_est_share.csv (committed). Also: per-matrix dedup (the csv has repeated runs),
and est share against the HH-launch share from our measured-cycle T-hat (out_trouter_score_cells.csv)."""
import csv, sys, statistics as st, collections
repo = sys.argv[1]   # repo root
rows = list(csv.DictReader(open(f'{repo}/compare/batch437/ctw_est_share.csv')))
q = lambda v, p: sorted(v)[min(len(v) - 1, int(round((len(v) - 1) * p)))]
e = [float(r['est_pct']) for r in rows]
print('rows %d  est_pct median %.1f p10 %.1f p90 %.1f max %.1f ; weighted %.1f' % (len(rows), st.median(e), q(e, .1), q(e, .9), max(e),
      100 * sum(float(r['est_us']) for r in rows) / sum(float(r['tot_us']) for r in rows)))
by = collections.defaultdict(list)
for r in rows: by[r['mat']].append(r)
print('distinct matrices %d ; runs per matrix: %s' % (len(by), dict(collections.Counter(len(v) for v in by.values()))))
pm = {m: (st.mean(float(r['est_us']) for r in v), st.mean(float(r['tot_us']) for r in v), st.mean(float(r['acc_pct']) for r in v), st.mean(float(r['sort_pct']) for r in v)) for m, v in by.items()}
e2 = [100 * a / b for a, b, _, _ in pm.values()]
print('per-matrix (dedup): n %d  median %.1f p10 %.1f p90 %.1f ; weighted %.1f ; total kernel time %.1f ms' % (len(pm), st.median(e2), q(e2, .1), q(e2, .9),
      100 * sum(a for a, _, _, _ in pm.values()) / sum(b for _, b, _, _ in pm.values()), sum(b for _, b, _, _ in pm.values()) / 1e3))
# kernel-time shares straight from the launch table (hot rounds, all arms): estimator vs HH kernels
L = list(csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')))
tot = collections.Counter(); part = collections.defaultdict(collections.Counter)
for r in L:
    if int(r['cyc']) < 2: continue
    d = int(r['dur_ns']); n = r['name']; tot[r['mat']] += d
    k = 'mh_merge' if n == 'mh_merge_kernel' else 'mh_construct' if n == 'mh_construct_kernel' else 'HH(heavy+bm2)' if n in ('hash_heavy_kernel', 'hash_bm2_kernel') else 'copy/sort' if (n.startswith('hash_compact') or n.startswith('csort') or n.startswith('k_count_copy')) else 'other'
    part[r['mat']][k] += d
T = sum(tot.values())
for k in ('mh_merge', 'mh_construct', 'HH(heavy+bm2)', 'copy/sort'):
    sh = [100 * part[m][k] / tot[m] for m in tot]
    print('n1_launches kernel-time share %-14s pooled %.1f%%  per-matrix median %.1f%% min %.1f max %.1f' % (k, 100 * sum(part[m][k] for m in tot) / T, st.median(sh), min(sh), max(sh)))
print('est-heaviest 10 overall:'); [print('   %-14s est %.1f%% acc %.1f%% sort %.1f%% tot %.0f us' % (m, 100 * v[0] / v[1], v[2], v[3], v[1])) for m, v in sorted(pm.items(), key=lambda kv: -kv[1][0] / kv[1][1])[:10]]
