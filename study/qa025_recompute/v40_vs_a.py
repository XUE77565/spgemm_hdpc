"""v40_vs_a.py -- qa-040 答(三十四) 复算:variants40 的 A 列对 (a) 场 Ocean 读数、对 10-15 批读数的逐阵表,
以及"若 (b) 的 Ocean ≈ C、(a) 的 Ocean 不变"时的另一种换算。只读入库 csv,不运行任何项目程序。
用法: python3 -I v40_vs_a.py <repo 根>
"""
import csv, math, sys
repo = sys.argv[1]
V = list(csv.DictReader(open(f'{repo}/compare/s2field/variants40.csv')))
AR = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv'))}
POP = [34, 55, 338]
G = [('<0.3', lambda t: t < 0.3), ('0.3-1', lambda t: 0.3 <= t < 1.0), ('>=1', lambda t: t >= 1.0)]
def mse(ds):
    n = len(ds); m = sum(ds) / n
    return n, m, math.sqrt(sum((x - m) ** 2 for x in ds) / (n - 1) / n)
print('mat              o1015   (a)Ocean  A(v40)   B       C      A/(a)   A/o1015  (a)/C   our(a)  our(a)/C')
for r in V:
    m = r['mat']; a = AR[m]; t = float(r['ocn_1015_ms'])
    A, B, C = float(r['A_cur_detail']), float(r['B_cur_bench']), float(r['C_up_bench'])
    oa = float(a['ocn_ms']); ou = float(a['our_mean'])
    if t < 1.0:
        print(f'{m:16s} {t:6.3f}  {oa:7.4f}  {A:7.4f} {B:7.4f} {C:7.4f}  {A/oa:5.3f}   {A/t:5.3f}   {oa/C:5.3f}  {ou:7.4f} {ou/C:6.3f}')
print()
alt = {}
for name, pred in G:
    rows = [r for r in V if pred(float(r['ocn_1015_ms']))]
    d_ac = [math.log(float(r['A_cur_detail']) / float(r['C_up_bench'])) for r in rows]
    d_aa = [math.log(float(r['A_cur_detail']) / float(AR[r['mat']]['ocn_ms'])) for r in rows]
    d_a1 = [math.log(float(r['A_cur_detail']) / float(r['ocn_1015_ms'])) for r in rows]
    d_oc = [math.log(float(AR[r['mat']]['ocn_ms']) / float(r['C_up_bench'])) for r in rows]
    d_uc = [math.log(float(AR[r['mat']]['our_mean']) / float(r['C_up_bench'])) for r in rows]
    d_ua = [math.log(float(AR[r['mat']]['our_mean']) / float(AR[r['mat']]['ocn_ms'])) for r in rows]
    n, m, se = mse(d_oc); alt[name] = m
    print(f'{name:6s} n={n:2d}  A/C={math.exp(mse(d_ac)[1]):.4f}  A/(a)Ocean={math.exp(mse(d_aa)[1]):.4f}  A/o1015={math.exp(mse(d_a1)[1]):.4f}  '
          f'(a)Ocean/C={math.exp(m):.4f} [{math.exp(m-2*se):.3f},{math.exp(m+2*se):.3f}]')
    n2, m2, se2 = mse(d_uc); n3, m3, se3 = mse(d_ua)
    print(f'        同一批阵:我方(a) ÷ (a)Ocean = {math.exp(m3):.3f} [{math.exp(m3-2*se3):.3f},{math.exp(m3+2*se3):.3f}];'
          f'我方(a) ÷ C = {math.exp(m2):.3f} [{math.exp(m2-2*se2):.3f},{math.exp(m2+2*se2):.3f}]')
fg = math.exp(sum(p * alt[n] for p, (n, _) in zip(POP, G)) / sum(POP))
print(f'\n另一种全集因子((a)Ocean ÷ C,对数加权 34/55/338) = {fg:.4f};1.249 × = {1.249*fg:.3f};1.241 × = {1.241*fg:.3f}')
