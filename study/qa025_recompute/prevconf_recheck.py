#!/usr/bin/env python3
"""prevconf_recheck.py —— 由库内 compare/batch437/prevconf/prevconf_permat.csv 复算预演 confirm 的各读数(零 GPU)。
另按 src/spgemm_adaptive.cu:49-97 的规则 + compare/batch437/features.csv 复刻 L0 分流(merge3 / hash),分组报。
用法:python3 prevconf_recheck.py <repo>
"""
import csv, sys, math, statistics as st
repo = sys.argv[1]
R = list(csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv')))
F = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
W = (-1.8680, -1.4486, -0.1625, 0.0472, 15.6170)   # structural_params.cuh:245
def disp(m):
    f = F.get(m)
    if not f: return 'nofeat'
    n = int(f['n']); nnz = int(f['nnz']); mr = int(float(f['max_row']))
    avg = nnz / n; skew = mr / avg if avg > 0 else 0
    fp = nnz * nnz / max(n, 1)
    s = W[0]*math.log10(max(fp, 1)) + W[1]*math.log10(n) + W[2]*math.log10(max(mr, 1)) + W[3]*math.log10(max(skew, 1)) + W[4]
    h = s < 0
    if n >= 5000: h = True
    if avg < 2 and n >= 10000: h = True
    return 'hash' if h else 'merge3'
def gm(xs): return math.exp(sum(xs)/len(xs))
def ms(xs):
    m = sum(xs)/len(xs); sd = st.pstdev(xs) if len(xs) > 1 else 0
    return m, (st.stdev(xs)/math.sqrt(len(xs)) if len(xs) > 1 else float('nan'))
rows = []
for r in R:
    c, h, a, m = (float(r[k]) for k in ('c23_us', 'head_us', 'aa_us', 'm3_us'))
    rows.append(dict(mat=r['mat'], c=c, h=h, a=a, m=m, d=disp(r['mat'])))
print(f'阵数 {len(rows)};有 features 的 {sum(1 for r in rows if r["d"]!="nofeat")};不在 428 的 {sum(1 for r in rows if r["d"]=="nofeat")}')
def rep(tag, sel):
    if not sel: return
    out = [f'{tag:<34} n={len(sel):>3}']
    for nm, f in (('head÷c23', lambda r: math.log(r['h']/r['c'])), ('m3÷c23', lambda r: math.log(r['m']/r['c'])),
                  ('m3÷head', lambda r: math.log(r['m']/r['h'])), ('aa÷c23', lambda r: math.log(r['a']/r['c'])),
                  ('aa÷head', lambda r: math.log(r['a']/r['h']))):
        xs = [f(r) for r in sel]; m_, se = ms(xs)
        out.append(f'{nm} {math.exp(m_):.4f} (ln {m_:+.4f}±{se:.4f})')
    print('  ' + ' | '.join(out))
print('== 带按 c23_us 分(<1000 µs)==')
rep('全集', rows); rep('<1 ms', [r for r in rows if r['c'] < 1000]); rep('≥1 ms', [r for r in rows if r['c'] >= 1000])
print('== 按复刻的 L0 分流 ==')
for d in ('merge3', 'hash', 'nofeat'):
    rep(f'{d} 全部', [r for r in rows if r['d'] == d])
    rep(f'{d} <1 ms', [r for r in rows if r['d'] == d and r['c'] < 1000])
    rep(f'{d} ≥1 ms', [r for r in rows if r['d'] == d and r['c'] >= 1000])
# 贡献:各组对全集 ln GM(m3÷c23) 的贡献
tot = sum(math.log(r['m']/r['c']) for r in rows) / len(rows)
print(f'== 对全集 ln GM(m3÷c23)={tot:+.4f} 的贡献 ==')
for tag, sel in (('merge3 分流', [r for r in rows if r['d'] == 'merge3']), ('hash <1 ms', [r for r in rows if r['d'] == 'hash' and r['c'] < 1000]),
                 ('hash ≥1 ms', [r for r in rows if r['d'] == 'hash' and r['c'] >= 1000]), ('不在 428', [r for r in rows if r['d'] == 'nofeat'])):
    s = sum(math.log(r['m']/r['c']) for r in sel) / len(rows)
    print(f'  {tag:<12} n={len(sel):>3} 贡献 {s:+.4f} ({100*s/tot:.0f}%)')
# A/A:aa 与 head 是同一个件
xs = [math.log(r['a']/r['h']) for r in rows]
m_, se = ms(xs)
ab = sorted(abs(x) for x in xs)
print(f'== A/A(aa÷head,同件)== 带符号均值 {m_:+.4f}±{se:.4f}(GM {math.exp(m_):.4f});|ln| 中位 {ab[len(ab)//2]:.4f},九成位 {ab[int(len(ab)*0.9)]:.4f},最大 {ab[-1]:.4f}')
big = [r for r in rows if r['c'] >= 1000]
xs = [math.log(r['a']/r['h']) for r in big]; m_, se = ms(xs)
print(f'   ≥1 ms:{m_:+.4f}±{se:.4f};超 ±5% 的 {sum(1 for x in xs if abs(x) > 0.05)} 阵 / {len(xs)}')
sm = [r for r in rows if r['c'] < 1000]
xs = [math.log(r['a']/r['h']) for r in sm]; m_, se = ms(xs)
print(f'   <1 ms:{m_:+.4f}±{se:.4f};超 ±5% 的 {sum(1 for x in xs if abs(x) > 0.05)} 阵 / {len(xs)}')
# 判词:m3÷c23 对 A/A
for tag, sel in (('全集', rows), ('<1 ms', sm), ('≥1 ms', big)):
    d = [math.log(r['m']/r['c']) for r in sel]; a = [math.log(r['a']/r['h']) for r in sel]
    md, sd = ms(d); ma, sa = ms(a)
    print(f'   判词 {tag}: mean(d)={md:+.4f}±{sd:.4f}  mean(a)={ma:+.4f}±{sa:.4f}  |d|>|a|+2se(a): {abs(md) > abs(ma)+2*sa}  d+2se<0: {md+2*sd < 0}')
    d = [math.log(r['h']/r['c']) for r in sel]; md, sd = ms(d)
    print(f'        head÷c23: mean(d)={md:+.4f}±{sd:.4f}  |d|>|a|+2se(a): {abs(md) > abs(ma)+2*sa}  d+2se<0: {md+2*sd < 0}')
# ≥1 ms 单阵 >1.05
print('== ≥1 ms 里 m3÷c23 > 1.05 的阵 ==', [(r['mat'], round(r['m']/r['c'], 3)) for r in big if r['m']/r['c'] > 1.05])
print('== ≥1 ms 里 head÷c23 > 1.05 的阵 ==', [(r['mat'], round(r['h']/r['c'], 3)) for r in big if r['h']/r['c'] > 1.05])
# 非方阵(CALIBRATION.md:32-34 列的 8 个杂文件)
ns = ('abb313', 'ash219', 'ash331', 'ash608', 'ash958', 'beacxc', 'beaflw', 'beause')
print('== 8 个非方阵在表里的行 ==')
for r in rows:
    if r['mat'] in ns: print('  ', r['mat'], r['c'], r['h'], r['a'], r['m'])
print('   缺行:', [n for n in ns if n not in set(r['mat'] for r in rows)])
