#!/usr/bin/env python3
"""midway_arith.py -- qa-039 三节的中途读数(B 自报,85/124 阵):只做算术,不读 (a) 的数据(库里没有)。
1) 名单是按 10-15 批 Ocean 耗时升序排的(compare/s2field/a_list.csv),驱动按名单顺序跑(scripts/s2a_run.py:205-208)。
   前 85 行落在哪些抽样带。
2) scripts/s2_verdict.py 的"全集"行跳过没有阵的带(:74-76),分母只加有阵的带(:87)。
   前 85 行只盖住 Ocean<10 ms 的四个带时,这一行估的是哪个人口;与它对得上的预测区间是多少。
   预测区间的算法同答三十(pred_table.py):逐带 下沿 = R + (A扣剖析器 − 现行),上沿 = 下沿 + (B − A);
   子集的区间 = 各带下沿(上沿)按人口在对数上加权平均。全集用同一合成法复算一遍,对登记的 1.13-1.34。
3) 若其余三带落在各自的登记区间内,427 阵全集的读数会在哪(假设,不是读数)。
4) 1-3 ms 带 1.574 对登记区间与三种底的上沿(第三十一批 confirm22_mix_recheck 的三行)。
用法: python3 midway_arith.py <a_list.csv>
"""
import csv, math, sys
rows = list(csv.DictReader(open(sys.argv[1])))
edges = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
names = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']
pop = [34, 55, 87, 144, 61, 37, 9]
def band(lo): return edges.index(float(lo))
asc = all(float(rows[i]['ocn_1015_ms']) <= float(rows[i + 1]['ocn_1015_ms']) for i in range(len(rows) - 1))
quota = [0] * 7; first85 = [0] * 7
for i, r in enumerate(rows):
    b = band(r['band_lo']); quota[b] += 1
    if i < 85: first85[b] += 1
print(f'名单 {len(rows)} 行;按 ocn_1015_ms 升序 = {asc};第 85 行 = {rows[84]["mat"]}({rows[84]["ocn_1015_ms"]} ms),第 86 行 = {rows[85]["mat"]}')
print('带        ' + ' '.join(f'{n:>7s}' for n in names))
print('人口      ' + ' '.join(f'{p:7d}' for p in pop))
print('抽样配额  ' + ' '.join(f'{q:7d}' for q in quota))
print('前 85 行  ' + ' '.join(f'{q:7d}' for q in first85))
have = [i for i in range(7) if first85[i] > 0]; miss = [i for i in range(7) if first85[i] == 0]
ph = sum(pop[i] for i in have); pm = sum(pop[i] for i in miss)
print(f'有阵的带的人口 {ph} / {sum(pop)} = {ph / sum(pop):.3f};没有阵的带:{[names[i] for i in miss]},抽样 {sum(quota[i] for i in miss)} 阵,人口 {pm} = {pm / sum(pop):.3f}')

R   = [0.460, 0.331, 0.911, 1.119, 1.075, 0.980, 0.699]
cur = [0.501, 0.401, 1.009, 1.410, 1.373, 1.129, 0.746]
A   = [0.945, 0.804, 1.452, 1.736, 1.665, 1.241, 0.823]
Ap  = [0.675, 0.664, 1.407, 1.718, 1.659, 1.239, 0.822]
B   = [1.240, 1.020, 1.714, 1.937, 1.789, 1.363, 0.846]
lo = [R[i] + Ap[i] - cur[i] for i in range(7)]; hi = [lo[i] + B[i] - A[i] for i in range(7)]
print('\n逐带登记区间(未取整): ' + ' | '.join(f'{names[i]} {lo[i]:.3f}-{hi[i]:.3f}' for i in range(7)))
def comp(idx, v): return math.exp(sum(pop[i] * math.log(v[i]) for i in idx) / sum(pop[i] for i in idx))
print(f'按人口在对数上合成:全集 7 带 {comp(range(7), lo):.3f}-{comp(range(7), hi):.3f}(登记的全集区间 1.13-1.34,直接算的是 1.130-1.339)')
print(f'                  有阵的 {len(have)} 带({ph} 阵人口) {comp(have, lo):.3f}-{comp(have, hi):.3f}  <- 与 B 报的 1.248 对得上的区间')
g = 1.248
for tag, v in (('下沿', lo), ('中点', [math.sqrt(lo[i] * hi[i]) for i in range(7)]), ('上沿', hi)):
    full = math.exp((ph * math.log(g) + sum(pop[i] * math.log(v[i]) for i in miss)) / sum(pop))
    print(f'若前四带合计 = {g},其余三带各落在登记区间的{tag}:427 阵全集 = {full:.3f}')
print(f'\n1-3 ms 带:B 报 1.574;登记上沿 {hi[2]:.3f}(表里写 1.57),差 {1.574 - hi[2]:+.3f};')
for tag, r in (('confirm22 首场(纯 10+10)', 0.892), ('10-15 批(纯 10+10)', 0.880)):
    l2 = r + Ap[2] - cur[2]; h2 = l2 + B[2] - A[2]
    print(f'  底换成 {tag} R={r}: {l2:.3f}-{h2:.3f},1.574 在上沿之外 {1.574 - h2:+.3f}')
print(f'方向:d = ln(我方 ÷ Ocean)(s2_verdict.py:66)。1.248 = 我方时间是 Ocean 的 1.248 倍,多 {100 * (g - 1):.1f}%;倒数 {1 / g:.3f}。1.574 的倒数 {1 / 1.574:.3f}。')
