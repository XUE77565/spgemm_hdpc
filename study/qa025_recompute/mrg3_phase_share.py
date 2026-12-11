#!/usr/bin/env python3
"""mrg3_phase_share.py —— 认证集里不走哈希管线的小阵:是哪些、多少、它们的时间花在哪。
只读库内件,不跑项目程序。用法:python3 mrg3_phase_share.py <repo>
输入:
  reference/confirm23.csv                          认证线 428 阵的 compute-only(adpt_ms)
  compare/batch437/hmerge_n1_phase_permat.csv      夜 1 有 hash-prof 相位的阵(= 走了 hash_product 的阵)
  compare/batch437/prof/<阵>__ADPT.log             10-15 的 adaptive 臂 log(merge3 的相位行 [mrg3-prof];
                                                   src/spgemm_merge.cu 自 10-15 起没有改过)
  compare/batch437/features.csv                    n、nnz、max_row:按 src/spgemm_adaptive.cu:49–98 的规则复刻分流,作旁证
"""
import csv, glob, os, re, sys, math, statistics as st, collections
repo = sys.argv[1]
def fl(x):
    try: return float(x)
    except Exception: return None
c23 = {r['mat']: fl(r['adpt_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
c23 = {m: v for m, v in c23.items() if v is not None and v > 0}
hashp = set(r['mat'] for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')))
print(f'confirm23 有读数 {len(c23)} 阵;夜 1 有 hash-prof 相位的 {len(hashp)} 阵(其中在 confirm23 里 {len(hashp & set(c23))})')
for lo, hi in ((0, 0.3), (0.3, 1.0), (0, 1.0), (1.0, 1e9)):
    S = [m for m, v in c23.items() if lo <= v < hi]
    h = [m for m in S if m in hashp]
    lg = sum(math.log(c23[m]) for m in S)   # 只用来看这一带在 Σln 里的阵数权重
    print(f'  adpt_ms ∈ [{lo}, {hi if hi < 1e8 else "∞"}): {len(S):3d} 阵,走哈希管线 {len(h):3d},不走 {len(S) - len(h):3d}')
nonhash = sorted(m for m in c23 if m not in hashp)
print(f'不走哈希管线的 {len(nonhash)} 阵:adpt_ms 中位 {st.median(c23[m] for m in nonhash):.3f},最大 {max(c23[m] for m in nonhash):.3f}')
# 稀释算术:带内 GM = exp(占比 × ln(哈希阵上的比值))
n_s = len([m for m, v in c23.items() if v < 1.0]); n_h = len([m for m, v in c23.items() if v < 1.0 and m in hashp])
for r in (0.72, 0.79, 0.86, 0.93):
    print(f'  哈希阵上 GM {r:.2f} → 1 ms 以下整带({n_h}/{n_s} 走哈希)GM {math.exp(n_h / n_s * math.log(r)):.4f}')
# merge3 相位
pat = re.compile(r'\[mrg3-prof\] (\S+)\s+([\d.]+) ms')
PH = ('bnd', 'flop', 'fscan', 'merge', 'rscan', 'compact', 'count', 'scan')
per = {}
for f in sorted(glob.glob(f'{repo}/compare/batch437/prof/*__ADPT.log')):
    m = os.path.basename(f)[:-len('__ADPT.log')]
    rounds, cur = [], {}
    for line in open(f, errors='ignore'):
        mm = pat.search(line)
        if not mm: continue
        if mm.group(1).startswith('TOTAL'): rounds.append(cur); cur = {}
        else: cur[mm.group(1)] = cur.get(mm.group(1), 0.0) + float(mm.group(2)) * 1e3
    hot = [r for r in rounds[1:] if r]
    if not hot: continue
    co = [sum(v for k, v in r.items() if k not in ('h2d', 'd2h')) for r in hot]
    per[m] = dict(co=st.median(co), n=len(hot), **{p: st.median(r.get(p, 0.0) for r in hot) for p in PH},
                  **{'s_' + p: st.median(r.get(p, 0.0) / c for r, c in zip(hot, co)) for p in PH})
both = sorted(m for m in per if m in nonhash)
print(f'\n10-15 的 ADPT log 里走 merge3 的 {len(per)} 阵;其中属于上面"不走哈希管线"的 {len(both)} 阵。下面用这 {len(both)} 阵:')
S = [per[m] for m in both]
print(f'  compute-only 中位 {st.median(v["co"] for v in S):.0f} µs(10-15 件);confirm23 同一批阵中位 {1e3*st.median(c23[m] for m in both):.0f} µs')
for p in PH:
    if st.median(v[p] for v in S) == 0 and max(v[p] for v in S) == 0: continue
    print(f'  {p:8s} 时长中位 {st.median(v[p] for v in S):6.1f} µs   份额中位 {100*st.median(v["s_"+p] for v in S):5.1f}%')
sc = [v['fscan'] + v['rscan'] for v in S]
print(f'  fscan + rscan 合计中位 {st.median(sc):.1f} µs,占 compute-only 中位 {100*st.median((v["fscan"]+v["rscan"])/v["co"] for v in S):.1f}%')
print(f'  bnd + fscan + rscan(三个带同步回读的相位)合计中位 {st.median(v["bnd"]+v["fscan"]+v["rscan"] for v in S):.1f} µs,占 {100*st.median((v["bnd"]+v["fscan"]+v["rscan"])/v["co"] for v in S):.1f}%')

# 旁证:按特征表复刻分流规则(DISPATCH_MODEL 的权重抄自 src/structural_params.cuh:245;预门 n ≥ 5000 与 avg<2 ∧ n ≥ 10000 强制哈希)
W = (-1.8680, -1.4486, -0.1625, 0.0472, 15.6170)
pred = set()
for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv')):
    n, nnz, mr = int(r['n']), int(r['nnz']), int(float(r['max_row']))
    avg = nnz / n if n else 0.0; skew = mr / avg if avg else 0.0
    sc = W[0] * math.log10(max(nnz * nnz / max(n, 1), 1)) + W[1] * math.log10(n) + W[2] * math.log10(max(mr, 1)) + W[3] * math.log10(max(skew, 1)) + W[4]
    use_hash = sc < 0 or n >= 5000 or (avg < 2 and n >= 10000)
    if not use_hash and r['mat'] in c23: pred.add(r['mat'])
obs = set(nonhash)
print(f'\n按特征表复刻分流规则:判 merge3 的 {len(pred)} 阵;夜 1 没有 hash-prof 的 {len(obs)} 阵;交集 {len(pred & obs)};只在规则里 {sorted(pred - obs)};只在观测里 {sorted(obs - pred)}')
