#!/usr/bin/env python3
"""hmerge_n1_phase.py v2 —— 夜1 相位拆分(答二十 §三 全项)。
出:①逐阵逐相位 csv(base_us/cand_us/aa_ratio/diff_us/ratio/share,各相位 diff 之和=该阵 compute-only 总 diff)
   ②两带(<1ms / ≥1ms,各写 n)每相位:中位 diff µs + GM + 份额中位 + 份额×(GM−1) 贡献 + A/A 同相位 GM
   ③retry 行数两臂对照(log 'row-retry: N 行')
"""
import glob, math, os, re
from collections import defaultdict
import numpy as np
W = '/tmp/hmerge_n1'
PH = ('h2d', 'count_flop', 'mh_construct', 'mh_merge', 'est_scan', 'binning', 'accumulate',
      'retry', 'cnnz_scan', 'compact+sort', 'd2h')
P_RE = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
RT_RE = re.compile(r'row-retry: (\d+) 行')

def last_phases(path):
    cur, out = {}, None
    for line in open(path, errors='ignore'):
        m = P_RE.search(line)
        if not m: continue
        k, v = m.group(1), float(m.group(2))
        if k.startswith('TOTAL'):
            out = cur; cur = {}
        else:
            cur[k] = cur.get(k, 0.0) + v
    return out or cur

def last_retry(path):
    xs = RT_RE.findall(open(path, errors='ignore').read())
    return int(xs[-1]) if xs else -1

runs = defaultdict(dict)
for p in glob.glob(f'{W}/*.log'):
    b = os.path.basename(p)[:-4]
    if '.' not in b: continue
    m, arm = b.rsplit('.', 1)
    if arm not in ('c23', 'cand', 'aa'): continue
    ph = last_phases(p)
    if ph: runs[m][arm] = ph
    if arm in ('c23', 'cand'): runs[m].setdefault('rt', {})[arm] = last_retry(p)

def co_of(ph):
    return sum(v for k, v in ph.items() if k not in ('h2d', 'd2h'))

rows_out = []
agg = defaultdict(lambda: defaultdict(list))
agg_share = defaultdict(lambda: defaultdict(list))
rt_diff = defaultdict(list)
for m, d in sorted(runs.items()):
    if 'c23' not in d or 'cand' not in d: continue
    b, c = d['c23'], d['cand']
    co_b, co_c = co_of(b), co_of(c)
    if co_b <= 0 or co_c <= 0: continue
    band = 'small' if co_b < 1.0 else 'mid'
    tot_b = sum(b.get(k, 0.0) for k in PH) or co_b
    for k in PH:
        pb, pc = b.get(k, 0.0), c.get(k, 0.0)
        diff = (pc - pb) * 1e3
        ratio = (pc / pb) if pb > 1e-6 else 1.0
        aa_r = 1.0
        if 'aa' in d and d['aa'].get(k, 0) > 1e-6 and pc > 1e-6:
            aa_r = pc / d['aa'][k]
        rows_out.append((m, band, k, pb * 1e3, pc * 1e3, diff, ratio, aa_r, (pb / tot_b) if tot_b else 0))
        if pb * 1e3 > 5:
            agg[band][k].append((diff, math.log(ratio), math.log(aa_r)))
            agg_share[band][k].append(pb / tot_b)
    rt = d.get('rt', {})
    if 'c23' in rt and 'cand' in rt and rt['c23'] >= 0 and rt['cand'] >= 0:
        rt_diff[band].append((m, rt['c23'], rt['cand']))

with open('/tmp/mainwt/compare/batch437/hmerge_n1_phase_permat.csv', 'w') as f:
    f.write('mat,band,phase,base_us,cand_us,diff_us,ratio,aa_ratio,share\n')
    for r in rows_out:
        f.write('%s,%s,%s,%.1f,%.1f,%+.1f,%.4f,%.4f,%.3f\n' % r)

for band, label in (('small', '<1ms'), ('mid', '≥1ms')):
    n_mats = len(set(r[0] for r in rows_out if r[1] == band))
    print(f'== {label}(n={n_mats} 阵)==')
    print(f'  {"phase":14s} {"中位diff":>9s} {"GM(c/c23)":>9s} {"份额":>6s} {"份额贡献":>8s} {"A/A GM":>7s}')
    for k in PH:
        xs = agg[band].get(k)
        if not xs: continue
        md = float(np.median([x[0] for x in xs]))
        gm = math.exp(float(np.mean([x[1] for x in xs])))
        sh = float(np.median(agg_share[band][k]))
        aa = math.exp(float(np.mean([x[2] for x in xs])))
        print(f'  {k:14s} {md:+9.1f} {gm:9.4f} {sh:6.1%} {sh*(gm-1):+8.1%} {aa:7.4f}')
    if rt_diff[band]:
        more = sum(1 for _, a, b in rt_diff[band] if b > a)
        print(f'  retry 行数:cand 更多 {more}/{len(rt_diff[band])} 阵;样例(c23,cand) {rt_diff[band][:4]}')
