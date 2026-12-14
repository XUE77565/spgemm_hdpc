"""v40_factors.py -- qa-040 答(三十四) 复算:40 阵三变体对照的换算因子与派生读数。
只读库内 csv(compare/s2field/variants40.csv、a_run1.csv、a_list.csv),不运行任何项目程序。
用法: python3 -I v40_factors.py <repo 根>
"""
import csv, math, sys

repo = sys.argv[1]
EDGES = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']
POP = [34, 55, 87, 144, 61, 37, 9]
PRED = [(0.63, 0.93), (0.59, 0.81), (1.31, 1.57), (1.43, 1.63), (1.36, 1.48), (1.09, 1.21), (0.77, 0.80)]
PRED_ALL = (1.13, 1.34)


def band_of(ms):
    b = 0
    for i, e in enumerate(EDGES):
        if ms >= e:
            b = i
    return b


def mse(ds):
    n = len(ds)
    m = sum(ds) / n
    se = math.sqrt(sum((x - m) ** 2 for x in ds) / (n - 1) / n) if n > 1 else float('nan')
    return n, m, se


V = []
for r in csv.DictReader(open(f'{repo}/compare/s2field/variants40.csv')):
    V.append(dict(mat=r['mat'], t=float(r['ocn_1015_ms']), A=float(r['A_cur_detail']),
                  B=float(r['B_cur_bench']), C=float(r['C_up_bench'])))
print(f'variants40.csv: {len(V)} 行;A 列小数位数 {min(len(r["A_cur_detail"].split(".")[1]) for r in csv.DictReader(open(f"{repo}/compare/s2field/variants40.csv")))}'
      f'–{max(len(r["A_cur_detail"].split(".")[1]) for r in csv.DictReader(open(f"{repo}/compare/s2field/variants40.csv")))},'
      f' C 列有效数字 ≤ {max(len(r["C_up_bench"].replace(".", "").lstrip("0")) for r in csv.DictReader(open(f"{repo}/compare/s2field/variants40.csv")))}')

# ── 一、三组因子(入库规则:组按名单的 ocn_1015_ms 分;因子 = exp(组内 mean ln(A/C)))
print('\n== 一、三组因子(规则 = 331bcbc / s2_variants40.py:分组按 ocn_1015_ms)')
G3 = [('<0.3', lambda t: t < 0.3), ('0.3-1', lambda t: 0.3 <= t < 1.0), ('>=1', lambda t: t >= 1.0)]
F3 = {}
for name, pred in G3:
    rows = [v for v in V if pred(v['t'])]
    for key, num, den in (('A/C', 'A', 'C'), ('A/B', 'A', 'B'), ('B/C', 'B', 'C')):
        n, m, se = mse([math.log(v[num] / v[den]) for v in rows])
        if key == 'A/C':
            F3[name] = (n, m, se)
        print(f'  {name:6s} {key}: n={n:2d} 因子={math.exp(m):.4f}  2se(ln)={2*se:.4f}  区间 {math.exp(m-2*se):.3f}–{math.exp(m+2*se):.3f}')
    d = [v['A'] - v['C'] for v in rows]
    ds = sorted(d)
    print(f'         A−C(ms): 中位 {ds[len(ds)//2]:.3f}  最小 {ds[0]:.3f}  最大 {ds[-1]:.3f}')

# ── 二、按七带细分(同一份数据;≥1 ms 那一组内部并不均匀)
print('\n== 二、A/C 按七带(名单的 ocn_1015_ms)')
F7 = {}
for b in range(7):
    rows = [v for v in V if band_of(v['t']) == b]
    if not rows:
        print(f'  {NAMES[b]:7s} n= 0  (名单里没有这一带的阵)')
        continue
    ds = [math.log(v['A'] / v['C']) for v in rows]
    n, m, se = mse(ds)
    F7[b] = (n, m, se)
    print(f'  {NAMES[b]:7s} n={n:2d} 因子={math.exp(m):.4f}  2se(ln)={(2*se if n > 1 else float("nan")):.4f}'
          f'  逐阵 {" ".join("%.3f" % math.exp(x) for x in sorted(ds))}')
print('  ≥1 ms 组的 15 阵逐阵(按 C 升序):')
for v in sorted([v for v in V if v['t'] >= 1.0], key=lambda v: v['C']):
    print(f'    {v["mat"]:16s} C={v["C"]:8.3f}  A/C={v["A"]/v["C"]:.4f}  A−C={v["A"]-v["C"]:+.3f} ms  B/C={v["B"]/v["C"]:.4f}')

# ── 三、variants40 的 A 与 (a) 场同一配置的 Ocean 读数对不对得上
print('\n== 三、variants40 的 A(现役件+detail,单进程) ÷ (a) 场的 ocn_ms(同件同配置;<1 ms 是 5 进程中位)')
AR = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv'))}
for name, pred in G3:
    ds = [math.log(v['A'] / float(AR[v['mat']]['ocn_ms'])) for v in V if pred(v['t']) and v['mat'] in AR]
    n, m, se = mse(ds)
    print(f'  {name:6s} n={n:2d} GM={math.exp(m):.4f}  2se(ln)={2*se:.4f}  最小 {math.exp(min(ds)):.3f} 最大 {math.exp(max(ds)):.3f}')
miss = [v['mat'] for v in V if v['mat'] not in AR]
print(f'  不在 (a) 名单里的阵: {miss}')

# ── 四、(a) 的各带读数换到主表基线
print('\n== 四、(a) 各带(当场带) × 因子')
per = {i: [] for i in range(7)}
sper = {i: [] for i in range(7)}
LST = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_list.csv'))}
for r in AR.values():
    d = math.log(float(r['our_mean']) / float(r['ocn_ms']))
    per[band_of(float(r['ocn_ms']))].append(d)
    sper[EDGES.index(float(LST[r['mat']]['band_lo']))].append(d)
g3_of_band = ['<0.3', '0.3-1', '>=1', '>=1', '>=1', '>=1', '>=1']
print('  带      n   (a)GM  (a)区间         三组因子  换算后  区间(合 (a) 与因子的 2se)   登记×因子')
conv3 = {}
for b in range(7):
    n, m, se = mse(per[b])
    fn, fm, fse = F3[g3_of_band[b]]
    tot = math.sqrt(se * se + fse * fse)
    conv3[b] = (m + fm, tot)
    print(f'  {NAMES[b]:7s} {n:3d} {math.exp(m):.3f}  {math.exp(m-2*se):.3f}–{math.exp(m+2*se):.3f}   {math.exp(fm):.4f}   {math.exp(m+fm):.3f}  '
          f'{math.exp(m+fm-2*tot):.3f}–{math.exp(m+fm+2*tot):.3f}          {PRED[b][0]*math.exp(fm):.3f}–{PRED[b][1]*math.exp(fm):.3f}')

# 全集
def strat(perd, add):
    N = sum(POP[b] for b in range(7) if perd[b])
    wm = sum(POP[b] * (mse(perd[b])[1] + add[b]) for b in range(7) if perd[b]) / N
    return wm

zero = [0.0] * 7
add3 = [F3[g3_of_band[b]][1] for b in range(7)]
a_s = strat(sper, zero)
a_c = strat(per, zero)
print(f'\n  (a) 全集:抽样带分层 {math.exp(a_s):.3f};当场带分层 {math.exp(a_c):.3f}')
f_arith = (34 * math.exp(F3['<0.3'][1]) + 55 * math.exp(F3['0.3-1'][1]) + 338 * math.exp(F3['>=1'][1])) / 427
f_geo = math.exp((34 * F3['<0.3'][1] + 55 * F3['0.3-1'][1] + 338 * F3['>=1'][1]) / 427)
print(f'  全集因子:算术加权(s2_verdict.py VFACT["all_pop"]) = {f_arith:.4f};对数加权 = {f_geo:.4f}')
print(f'  全集换算:抽样带 {math.exp(a_s):.3f} × {f_geo:.4f} = {math.exp(a_s)*f_geo:.3f}(对数加权);× {f_arith:.4f} = {math.exp(a_s)*f_arith:.3f}(算术)')
print(f'           当场带 {math.exp(a_c):.3f} × {f_geo:.4f} = {math.exp(a_c)*f_geo:.3f};× {f_arith:.4f} = {math.exp(a_c)*f_arith:.3f}')
print(f'  登记的全集区间 × 因子:对数加权 {PRED_ALL[0]*f_geo:.3f}–{PRED_ALL[1]*f_geo:.3f};算术 {PRED_ALL[0]*f_arith:.3f}–{PRED_ALL[1]*f_arith:.3f}')

# 七带细分的因子(10-30 只有 1 阵、≥100 没有阵:≥100 用 30-100 的两阵代,只作旁证)
add7 = []
for b in range(7):
    if b in F7:
        add7.append(F7[b][1])
    else:
        add7.append(F7[5][1])
print('\n  七带细分因子(旁证,不是入库的规则): ' + ' '.join(f'{NAMES[b]}={math.exp(add7[b]):.3f}' for b in range(7)))
print('  各带换算: ' + ' '.join(f'{NAMES[b]}={math.exp(mse(per[b])[1]+add7[b]):.3f}' for b in range(7)))
f7_geo = math.exp(sum(POP[b] * add7[b] for b in range(7)) / 427)
print(f'  全集因子(对数加权,七带) = {f7_geo:.4f};全集换算:抽样带 {math.exp(a_s)*f7_geo:.3f},当场带 {math.exp(a_c)*f7_geo:.3f}')

# 不加权(124 阵逐阵乘各自所属三组因子)
ds = []
for r in AR.values():
    b = band_of(float(r['ocn_ms']))
    ds.append(math.log(float(r['our_mean']) / float(r['ocn_ms'])) + F3[g3_of_band[b]][1])
print(f'  124 阵不加权:(a) {math.exp(sum(ds)/len(ds) - 0):.3f}(已乘三组因子);未乘 = '
      f'{math.exp(sum(math.log(float(r["our_mean"])/float(r["ocn_ms"])) for r in AR.values())/len(AR)):.3f}')

# ── 五、换算后哪个带还可能判赢(判法:两场都 mean(d)+2se<0)
print('\n== 五、换算后各带 mean(d) ± 2se 的符号(只用 (a) 一场与因子;判词要 (b)(c))')
for b in range(7):
    m, tot = conv3[b]
    lo, hi = m - 2 * tot, m + 2 * tot
    tag = '输侧(下界>0)' if lo > 0 else ('赢侧(上界<0)' if hi < 0 else '跨 0')
    print(f'  {NAMES[b]:7s} 三组因子: mean={m:+.3f} [{lo:+.3f},{hi:+.3f}] {tag}')
    n, m0, se0 = mse(per[b])
    m7 = m0 + add7[b]
    print(f'          七带因子: GM={math.exp(m7):.3f}  [(a) 自身 2se] {math.exp(m7-2*se0):.3f}–{math.exp(m7+2*se0):.3f}')
