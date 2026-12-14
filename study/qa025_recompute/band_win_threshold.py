"""band_win_threshold.py -- qa-040 答(三十四) 复算:换到主表基线之后,哪个带还够得上判"赢"。
判法(答二十五四节):赢 = 两场都有 mean(d) + 2se(d) < 0。这里用 (a) 的带内离散度 sd 与带的人口 n 估 (b)(c) 的 2se,
得"带 GM 要低于多少才判得了赢";再与两种换算后的带读数比。只读入库 csv,不运行任何项目程序。
用法: python3 -I band_win_threshold.py <repo 根>
"""
import csv, math, sys
repo = sys.argv[1]
EDGES = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']
POP = [34, 55, 87, 144, 61, 37, 9]
def band_of(ms):
    b = 0
    for i, e in enumerate(EDGES):
        if ms >= e: b = i
    return b
def mse(ds):
    n = len(ds); m = sum(ds) / n
    return n, m, math.sqrt(sum((x - m) ** 2 for x in ds) / (n - 1) / n)
AR = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv'))}
V = list(csv.DictReader(open(f'{repo}/compare/s2field/variants40.csv')))
G = [lambda t: t < 0.3, lambda t: 0.3 <= t < 1.0, lambda t: t >= 1.0]
f_hi = []; f_lo = []        # 入库因子 A÷C;另一种 (a) 的 Ocean ÷ C
for pred in G:
    rows = [r for r in V if pred(float(r['ocn_1015_ms']))]
    f_hi.append(mse([math.log(float(r['A_cur_detail']) / float(r['C_up_bench'])) for r in rows])[1])
    f_lo.append(mse([math.log(float(AR[r['mat']]['ocn_ms']) / float(r['C_up_bench'])) for r in rows])[1])
g_of = [0, 1, 2, 2, 2, 2, 2]
per = {i: [] for i in range(7)}
for r in AR.values():
    per[band_of(float(r['ocn_ms']))].append(math.log(float(r['our_mean']) / float(r['ocn_ms'])))
print('带      (a)n  (a)GM   sd(ln)  人口n  (b)(c)的2se  判赢须GM<  判输须GM>  换算后(入库因子)  换算后((a)Ocean÷C)  看法')
tot_hi = tot_lo = 0.0
for b in range(7):
    n, m, se = mse(per[b]); sd = se * math.sqrt(n)
    tse = 2 * sd / math.sqrt(POP[b])
    hi = math.exp(m + f_hi[g_of[b]]); lo = math.exp(m + f_lo[g_of[b]])
    tot_hi += POP[b] * (m + f_hi[g_of[b]]); tot_lo += POP[b] * (m + f_lo[g_of[b]])
    wl, wh = math.exp(-tse), math.exp(tse)
    def tag(x): return '赢' if x < wl else ('输' if x > wh else '持平')
    print(f'{NAMES[b]:7s} {n:3d}  {math.exp(m):.3f}  {sd:.3f}   {POP[b]:3d}    {tse:.3f}       {wl:.3f}      {wh:.3f}      {hi:.3f} {tag(hi)}        {lo:.3f} {tag(lo)}')
print(f'全集(当场带分层,人口加权):入库因子 {math.exp(tot_hi/427):.3f};(a)Ocean÷C {math.exp(tot_lo/427):.3f}')
print('三组因子:入库 A÷C = ' + ' / '.join(f'{math.exp(x):.4f}' for x in f_hi) + ';(a)Ocean÷C = ' + ' / '.join(f'{math.exp(x):.4f}' for x in f_lo))
