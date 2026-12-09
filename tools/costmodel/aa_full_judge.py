#!/usr/bin/env python3
"""aa_full_judge.py —— qa-025:全量 456 阵 A/A 噪声底判定(A/A 全量,912 件,fc0923aa)。
方法:每阵 A1/A2 两臂同二进制同环境,|ln(T_A1/T_A2)| = 噪声底;
输出:全体分布(p50/p90/p99/max)、按时长分带、最吵阵清单、失效件清单。
用途:T̂ 路由器全部裁决的"底"——赢幅小于对应带噪声底的判例不许宣布赢。
"""
import glob, math, os, re
import numpy as np

W = '/tmp/aafull'
pat_t = re.compile(r'^Time:\s+([0-9.]+)\s+ms', re.M)
pat_load = re.compile(r'^BIN=\S+ SHA=(\S+) ARM=(\S+) T=(\S+) load1=([\d.]+)', re.M)

mats = {}
bad = []
for p in sorted(glob.glob(f'{W}/*.log')):
    m = os.path.basename(p).rsplit('.', 2)[0]
    arm = os.path.basename(p).rsplit('.', 2)[1]
    s = open(p, errors='ignore').read()
    mt = pat_t.search(s)
    if not mt:
        bad.append((os.path.basename(p), 'no Time'))
        continue
    mats.setdefault(m, {})[arm] = float(mt.group(1))

rows = []
for m, d in sorted(mats.items()):
    if 'A1' not in d or 'A2' not in d:
        bad.append((m, f"arms={sorted(d)}"))
        continue
    t1, t2 = d['A1'], d['A2']
    rows.append(dict(mat=m, t1=t1, t2=t2, mid=(t1 + t2) / 2,
                     dln=abs(math.log(t1 / t2))))

arr = np.array([r['dln'] for r in rows])
print(f'A/A 全量噪声底:{len(rows)} 阵配对(fc0923aa,同二进制同环境,吵日 load~15)')
print(f'  |ln(A1/A2)|:p50={np.median(arr):.4f} p90={np.percentile(arr,90):.4f} '
      f'p99={np.percentile(arr,99):.4f} max={arr.max():.4f}')
print(f'  比值域:e^p50={math.exp(np.median(arr)):.4f} e^p90={math.exp(np.percentile(arr,90)):.4f} e^max={math.exp(arr.max()):.3f}')
print()
print('按时长分带(判例裁决用对照表):')
for lo, hi, name in [(0, 1, '<1ms 微级(不裁单阵)'), (1, 5, '1-5ms'), (5, 20, '5-20ms'),
                     (20, 100, '20-100ms'), (100, 1e9, '>100ms')]:
    sub = [r for r in rows if lo <= r['mid'] < hi]
    if not sub:
        continue
    a = np.array([r['dln'] for r in sub])
    print(f'  {name:>16s}: n={len(sub):>3}  p50={np.median(a):.4f} p90={np.percentile(a,90):.4f} max={a.max():.4f}')
print()
worst = sorted(rows, key=lambda r: -r['dln'])[:12]
print('最吵 12 阵:')
for r in worst:
    print(f'  {r["mat"]:<28s} t={r["mid"]:>10.3f}ms  |ln|={r["dln"]:.4f}  ({r["t1"]:.3f} vs {r["t2"]:.3f})')
if bad:
    print(f'\n失效件 {len(bad)}:')
    for b in bad[:10]:
        print(f'  {b[0]}: {b[1]}')

import csv
with open('compare/batch437/aa_full_judge.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['mat', 't1_ms', 't2_ms', 'mid_ms', 'abs_ln'])
    w.writeheader()
    for r in sorted(rows, key=lambda r: r['mat']):
        w.writerow(dict(mat=r['mat'], t1_ms=r['t1'], t2_ms=r['t2'], mid_ms=r['mid'], abs_ln=round(r['dln'], 5)))
print(f'\n{len(rows)} 行 → compare/batch437/aa_full_judge.csv')
