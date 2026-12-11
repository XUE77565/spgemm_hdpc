#!/usr/bin/env python3
"""knife_consistency.py —— 序报㉙ 的终判读数之间自洽不自洽(库内件 + B 自报的几个数,零 GPU)。
读数出自 compare/batch437/knife_rt_judge.txt(a4242ed 入库的判定全文)与 dialog/qa-027-launch-knives-reply.md;
逐阵 csv(/tmp/knife_rt/knife_rt_permat.csv)没有入库,这里只做算术核对:
  ① 1 ms 以下整带 = 走哈希 22 阵与 merge3 71 阵两组的合成;
  ② 用夜 1 的 cand 臂(源码树与电池的 base 相同:a847d32..4713e54 之间 src 无 commit)在认证集上的相位份额,
     乘 B 自报的逐相位比值,看能不能还原两个带的 GM。逐相位比值是 46 阵合在一起的 GM,两带共用,所以只看量级。
  ③ 判定全文里两组(走哈希 22 阵、merge3 71 阵)的 n、均值、标准误能不能合成整带的均值与标准误;三条判词与两条解除条件的算术。
用法:python3 knife_consistency.py <repo>
"""
import csv, math, sys, statistics as st, collections
repo = sys.argv[1]
# ---- B 自报 ----
G_HASH_S, G_MRG3, G_MID, G_BAND = 0.7924, 1.0024, 0.9230, 0.9482
R = {'cnnz_scan': 0.4511, 'est_scan': 0.7658, 'binning': 0.8267, 'accumulate': 0.8246, 'compact+sort': 1.0018,
     'count_flop': 1.0132, 'mh_construct': 1.0047, 'mh_merge': 0.9999, 'retry': 1.0018}
print('① 合成:exp((22·ln %.4f + 71·ln %.4f)/93) = %.4f(B 报 %.4f)' % (G_HASH_S, G_MRG3, math.exp((22 * math.log(G_HASH_S) + 71 * math.log(G_MRG3)) / 93), G_BAND))
def fl(x):
    try: return float(x)
    except Exception: return None
t = {r['mat']: fl(r['adpt_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
M = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')):
    M[r['mat']][r['phase']] = float(r['cand_us'])
PH = list(R)
def pred(m):
    co = sum(M[m][p] for p in PH)
    return sum(M[m][p] * R[p] for p in PH) / co, co
print('② 份额(夜 1 cand 臂)× 逐相位比值:')
for lab, sel in (('confirm23 < 1 ms 且走哈希', lambda m: t.get(m) and t[m] < 1.0), ('confirm23 1–8 ms(都走哈希)', lambda m: t.get(m) and 1.0 <= t[m] <= 8.0)):
    S = [m for m in M if sel(m)]
    pr = [pred(m) for m in S]
    sh = {p: st.median(M[m][p] / sum(M[m][q] for q in PH) for m in S) for p in ('cnnz_scan', 'est_scan', 'binning', 'accumulate', 'compact+sort')}
    print(f'   {lab}:{len(S)} 阵,cand 的 compute-only 中位 {st.median(c for _, c in pr):.0f} µs;预期 GM {math.exp(st.mean(math.log(x) for x, _ in pr)):.4f}')
    print('      份额中位:' + ', '.join(f'{p} {100*v:.1f}%' for p, v in sh.items()))
    part = {p: st.mean(M[m][p] * (R[p] - 1) / sum(M[m][q] for q in PH) for m in S) for p in PH}
    print('      各相位贡献均值:' + ', '.join(f'{p} {100*v:+.2f}%' for p, v in part.items() if abs(v) > 0.0005))
print('   B 报:走哈希的小阵 %.4f,1 ms 以上护栏 %.4f(24 阵,是 1–8 ms 里选的,名单不在库)' % (G_HASH_S, G_MID))

# ③ 判定全文的数(n, mean ln, se):整带、两组;d = ln(knife÷base),a = ln(knife÷aa)
BAND = dict(n=93, d=(-0.0532, 0.0133), a=(+0.0005, 0.0077))
HASH = dict(n=22, d=(-0.2327, 0.0141), a=(+0.0122, 0.0099))
MRG3 = dict(n=71, d=(+0.0024, 0.0100), a=(-0.0031, 0.0095))
MID  = dict(n=24, d=(-0.0801, 0.0135), a=(-0.0007, 0.0008))
def combine(g1, g2, key):
    n1, n2 = g1['n'], g2['n']; N = n1 + n2
    m1, s1 = g1[key]; m2, s2 = g2[key]
    mean = (n1 * m1 + n2 * m2) / N
    v1, v2 = s1 * s1 * n1, s2 * s2 * n2                      # 组内样本方差
    ss = (n1 - 1) * v1 + (n2 - 1) * v2 + n1 * (m1 - mean) ** 2 + n2 * (m2 - mean) ** 2
    return mean, math.sqrt(ss / (N - 1) / N)
for key, lab in (('d', 'mean(d) ± se(d)'), ('a', 'mean(a) ± se(a)')):
    m, se = combine(HASH, MRG3, key)
    print('③ 两组合成 %s = %+.4f ± %.4f(判定全文 %+.4f ± %.4f)' % (lab, m, se, BAND[key][0], BAND[key][1]))
md, sd = BAND['d']; ma, sa = BAND['a']
print('   三判词:mean(d) < 0 %s;|mean(d)| %.4f > |mean(a)| + 2se(a) = %.4f %s;mean(d) + 2se(d) = %+.4f < 0 %s'
      % (md < 0, abs(md), abs(ma) + 2 * sa, abs(md) > abs(ma) + 2 * sa, md + 2 * sd, md + 2 * sd < 0))
print('   解除条件一:exp(%.4f) = %.4f,在 0.72–0.93 之内 %s' % (HASH['d'][0], math.exp(HASH['d'][0]), 0.72 <= math.exp(HASH['d'][0]) <= 0.93))
dm = MRG3['d'][0] - MRG3['a'][0]
print('   解除条件二:merge3 组 mean(d) − mean(a) = %+.4f,2se(a) = %.4f,带内 %s' % (dm, 2 * MRG3['a'][1], abs(dm) <= 2 * MRG3['a'][1]))
print('   阴性对照 count_flop:ln 1.0132 = %+.4f,A/A %+.4f ± %.4f,差 %.4f ≤ 2se %.4f %s' % (math.log(1.0132), 0.0091, 0.0055, abs(math.log(1.0132) - 0.0091), 0.011, abs(math.log(1.0132) - 0.0091) <= 0.011))
print('   1 ms 以上:exp(%.4f) = %.4f;A/A %+.4f ± %.4f' % (MID['d'][0], math.exp(MID['d'][0]), MID['a'][0], MID['a'][1]))
