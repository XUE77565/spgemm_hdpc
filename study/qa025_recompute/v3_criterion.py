#!/usr/bin/env python3
"""v3_criterion.py -- 把 valgate_judge.py(e8b7b85,双文件模式 :44-63)的三把尺照定义重写一遍(自己的实现,不调用库里的脚本),回答三件事:
 (1) 三尺取"任一过即过",等价于哪一把;
 (2) 用约定的归一口径 nerr = |差| / Σ|a_ik*b_kj| 来量,v3 对一个条目放行的最大偏差是多少(随 D = R_i / S_ij 变);
 (3) 几类真错在合成行上过不过。全部是合成数,不读矩阵。
记号: R_i = 该行两份输出里的最大绝对值; S_ij = 该条目全部乘积的绝对值之和; m = max(|a|,|b|)。
"""
import math, random
def ulp_diff(a, b):
    if a == b: return 0
    m = max(abs(a), abs(b))
    if m == 0: return 0
    return abs(a - b) / (math.ulp(m) if m > 1e-290 else 1e-290)
def crit(a, b, R):
    m = max(abs(a), abs(b))
    c1 = ulp_diff(a, b) <= 4
    c2 = (abs(a - b) / m if m > 0 else 0.0) <= 1e-12
    c3 = abs(a - b) <= 1e-12 * R
    return c1, c2, c3
# (1) 随机对:c1 或 c2 过而 c3 不过的有没有(R >= m 恒成立,因为 R 取自同一行、含本条目)
random.seed(20261213)
n = 200000; only12 = 0; c3only = 0; allfail = 0
for _ in range(n):
    e = random.uniform(-30, 30); a = random.choice([-1, 1]) * 10 ** e
    k = random.choice(['ulp', 'rel', 'abs', 'big'])
    if k == 'ulp': b = a * (1 + random.randint(-6, 6) * 2.220446049250313e-16)
    elif k == 'rel': b = a * (1 + random.uniform(-3e-12, 3e-12))
    elif k == 'abs': b = a + random.uniform(-1, 1) * abs(a) * 10 ** random.uniform(-14, 14)
    else: b = -a * random.uniform(0, 2)
    R = max(abs(a), abs(b)) * 10 ** random.uniform(0, 16)      # 行内最大值,不小于本条目
    c1, c2, c3 = crit(a, b, R)
    if (c1 or c2) and not c3: only12 += 1
    if c3 and not (c1 or c2): c3only += 1
    if not (c1 or c2 or c3): allfail += 1
print(f'(1) {n} 个随机对: 第一或第二尺过、第三尺不过 = {only12} 个; 只靠第三尺过 = {c3only} 个; 三尺都不过 = {allfail} 个')
print('    => "三尺同爆才算败" 等价于只用第三尺: |a-b| <= 1e-12 * R_i')
# (2) 归一口径下放行的最大偏差 = 1e-12 * R_i / S_ij = 1e-12 * D
print('\n(2) v3 对一个条目放行的最大偏差,折成 nerr = |差|/S_ij:  nerr_max = 1e-12 * D,D = R_i/S_ij')
print('    D\tv3 放行到 nerr\t对约定线 1e-10\t对实测底噪 8.7e-16\t漏一项(nerr=1/k)能抓到的 k 上限')
for D in [1, 1e2, 1e4, 1e6, 1e8, 1e10, 1e12, 1e14]:
    t = 1e-12 * D
    k = 1 / t
    print(f'    {D:.0e}\t{t:.0e}\t{t / 1e-10:.0e} 倍\t{t / 8.7e-16:.1e} 倍\t' + (f'k < {k:.0e}' if t < 1 else '抓不到(整条目可以任意错)'))
# (3) 合成行:R = 1e20(对角),看几类错
print('\n(3) 合成行,R_i = 1e20:')
R = 1e20
cases = [
 ('条目 3e15,真值由 100 个 ~3e13 的同号项加成;漏一项', 3e15, 3e15 - 3e13),
 ('条目 3e9,真值由 100 个 ~3e7 的同号项加成;漏一项',   3e9, 3e9 - 3e7),
 ('条目 3e9;多加一遍(翻倍)',                          3e9, 6e9),
 ('条目 4e7;整条写成 0',                              4e7, 0.0),
 ('条目 4e7;符号反了',                                4e7, -4e7),
 ('条目 2e8;符号反了',                                2e8, -2e8),
 ('相消条目:各项 ~1e19,真和 0,两次残差 +2048 / -4096',  2048.0, -4096.0),
 ('对角 1e20;差 1 ulp',                               1e20, 1e20 + math.ulp(1e20)),
]
for name, a, b in cases:
    c1, c2, c3 = crit(a, b, R)
    print(f'    {name}: |差|={abs(a - b):.3g}, 第三尺的线={1e-12 * R:.3g} -> ' + ('过' if (c1 or c2 or c3) else '败'))
print('    结构类(错列、少条目、多条目、截断的行)不经过这三把尺: 维度/条目数不同或位置不同直接判败(valgate_judge.py:42-43, :57-58)')
