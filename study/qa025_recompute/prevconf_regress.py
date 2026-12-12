#!/usr/bin/env python3
"""prevconf_regress.py —— 预演 confirm 里 HEAD 的三个臂(head / aa / m3,前两个是同一个件,m3 只多 merge3 两刀)
都比 c23 慢的 ≥1 ms 阵:三臂一致 = 不像噪声。库内 compare/batch437/prevconf/prevconf_permat.csv,零 GPU。
用法:python3 prevconf_regress.py <repo>
"""
import csv, sys, math
repo = sys.argv[1]
R = list(csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv')))
F = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
big = [r for r in R if float(r['c23_us']) >= 1000]
out = []
for r in big:
    c = float(r['c23_us']); x = [float(r[k])/c for k in ('head_us', 'aa_us', 'm3_us')]
    out.append((min(x), r['mat'], c, x))
out.sort(reverse=True)
print(f'≥1 ms 共 {len(big)} 阵;三臂都慢于 c23 超过 2% 的 {sum(1 for o in out if o[0] > 1.02)} 阵,超过 1% 的 {sum(1 for o in out if o[0] > 1.01)} 阵;三臂都快于 c23 超过 2% 的 {sum(1 for o in out if max(o[3]) < 0.98)} 阵')
print('三臂最小比值 > 1.02 的阵(c23 µs;head / aa / m3 ÷ c23;行数;最长行):')
for mn, m, c, x in out:
    if mn > 1.02:
        f = F.get(m, {})
        print(f'  {m:<22} {c:>9.0f}  {x[0]:.3f} {x[1]:.3f} {x[2]:.3f}  n={f.get("n","?")} maxrow={f.get("max_row","?")} avg={f.get("avg_row","?")}')
# 按 c23 时长分带看 head÷c23 的中位与 GM
bands = ((1e3, 3e3), (3e3, 1e4), (1e4, 3e4), (3e4, 1e5), (1e5, 1e12))
print('≥1 ms 按 c23 时长分带:GM(head÷c23) / GM(aa÷c23) / GM(m3÷c23) / 三臂都慢 >1% 的阵数')
for lo, hi in bands:
    s = [o for o in out if lo <= o[2] < hi]
    if not s: continue
    g = [math.exp(sum(math.log(o[3][i]) for o in s)/len(s)) for i in range(3)]
    print(f'  {lo/1e3:>5.0f}–{hi/1e3 if hi < 1e11 else float("inf"):<6.0f} ms n={len(s):>3}  {g[0]:.4f} {g[1]:.4f} {g[2]:.4f}  {sum(1 for o in s if o[0] > 1.01)}')
