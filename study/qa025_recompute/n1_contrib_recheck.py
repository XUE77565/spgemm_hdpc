#!/usr/bin/env python3
"""n1_contrib_recheck.py —— 夜 1 相位表 v2 的独立复算(库内 compare/batch437/hmerge_n1_phase_permat.csv,4c6fb44)。
贡献的定义(答二十 §三.2):每阵每相位 c = (cand − c23) ÷ 该阵 c23 的 compute-only;
各相位(不含 h2d、d2h)相加正好等于该阵 compute-only 的相对变化。按带报阵间均值与中位。
注意:csv 的 share 列分母含 h2d、d2h(B 的脚本用全部相位之和);这里的份额分母是 compute-only。
用法:python3 n1_contrib_recheck.py <repo>
"""
import csv, math, sys, statistics as st, collections
repo = sys.argv[1]
M = collections.defaultdict(dict); band = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')):
    M[r['mat']][r['phase']] = (float(r['base_us']), float(r['cand_us']), float(r['aa_ratio']), float(r['share']))
    band[r['mat']] = r['band']
PH = ('count_flop', 'mh_construct', 'mh_merge', 'est_scan', 'binning', 'accumulate', 'retry', 'cnnz_scan', 'compact+sort')
def co(m, j): return sum(M[m][p][j] for p in PH if p in M[m])
print(f'{len(M)} 阵:', dict(collections.Counter(band.values())))
tot_all = []
for b, lab in (('small', 'c23 compute-only < 1 ms'), ('mid', '≥ 1 ms')):
    S = [m for m in M if band[m] == b]
    cb = {m: co(m, 0) for m in S}; cc = {m: co(m, 1) for m in S}
    rel = [(cc[m] - cb[m]) / cb[m] for m in S]
    lr = [math.log(cc[m] / cb[m]) for m in S]; tot_all += lr
    print(f'== {lab}:n={len(S)},compute-only 中位 {st.median(cb.values()):.0f} µs;cand÷c23 的 GM {math.exp(st.mean(lr)):.4f}'
          f'(ln 的标准误 {st.stdev(lr)/math.sqrt(len(S)):.4f}),相对变化均值 {100*st.mean(rel):+.2f}%、中位 {100*st.median(rel):+.2f}%')
    print(f'   {"相位":13s} {"份额中位":>8s} {"比值GM":>8s} {"n(>5µs)":>8s} {"贡献均值":>9s} {"贡献中位":>9s} {"差中位µs":>9s} {"A/A GM":>8s}')
    ssum = 0.0
    for p in PH:
        c = [(M[m][p][1] - M[m][p][0]) / cb[m] for m in S]
        sh = [M[m][p][0] / cb[m] for m in S]
        big = [m for m in S if M[m][p][0] > 5]
        gm = math.exp(st.mean(math.log(max(M[m][p][1], 1e-3) / M[m][p][0]) for m in big)) if big else float('nan')
        aa = math.exp(st.mean(math.log(M[m][p][2]) for m in big if M[m][p][2] > 0)) if big else float('nan')
        ssum += st.mean(c)
        print(f'   {p:13s} {100*st.median(sh):7.2f}% {gm:8.4f} {len(big):8d} {100*st.mean(c):+8.2f}% {100*st.median(c):+8.2f}% {st.median(M[m][p][1]-M[m][p][0] for m in S):+9.1f} {aa:8.4f}')
    print(f'   各相位贡献均值之和 {100*ssum:+.2f}%(应等于上面的相对变化均值)')
    # retry 只在有重试的阵上
    R = [m for m in S if M[m]['retry'][0] > 5]
    if R:
        c = [(M[m]['retry'][1] - M[m]['retry'][0]) / cb[m] for m in R]
        print(f'   retry 有量的 {len(R)} 阵:对这些阵自己的 compute-only 贡献均值 {100*st.mean(c):+.2f}%、中位 {100*st.median(c):+.2f}%;差中位 {st.median(M[m]["retry"][1]-M[m]["retry"][0] for m in R):+.1f} µs')
print(f'380 阵合计 cand÷c23 的 GM {math.exp(st.mean(tot_all)):.4f}')
# A/A:每阵 compute-only 的 cand÷aa(用各相位的 aa_ratio 还原 aa 的时长)
aa = []
for m in M:
    a = sum(M[m][p][1] / M[m][p][2] for p in PH if M[m][p][2] > 0)
    c = sum(M[m][p][1] for p in PH if M[m][p][2] > 0)
    if a > 0: aa.append((band[m], math.log(c / a)))
for b in ('small', 'mid'):
    x = [v for bb, v in aa if bb == b]
    print(f'A/A(cand÷aa,compute-only){b}: 带符号 GM {math.exp(st.mean(x)):.4f},ln 的标准误 {st.stdev(x)/math.sqrt(len(x)):.4f},n={len(x)}')
