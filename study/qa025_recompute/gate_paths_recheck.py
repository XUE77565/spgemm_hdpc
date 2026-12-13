#!/usr/bin/env python3
"""gate_paths_recheck.py -- qa-039 一节的有限性判据堵不堵得住:在合成数上把值级门的几条判式照抄一遍,不调用库里的脚本。
照抄的行:scripts/verify_sorted_truth.py:77-83(L1 软判)、:93(L2)、:101-108(L3);scripts/l3_diag.py:104(order_ok)、
:108-118(nerr 与 NERR_MAX)、:115(hit_rev);scripts/s2_valgate_close.py:45、:72(终判)。
看几条路:(a) 行内任何位置有 inf;(b) NaN 在结构之外(行首 / 不在行首)与结构之内;(c) 输入带 NaN(T、S、转储都是 NaN)或 S 溢出成 inf;
(d) 真值有、转储缺的条目;(e) 空转储 / 空行,阵的数值很小;(f) 相邻重复列。最后看 NaN / inf 的几种文本写法解析成什么。
不读库内任何文件。用法: python3 gate_paths_recheck.py
"""
import io, math
import numpy as np
nan, inf = float('nan'), float('inf')

def l1_soft(c, t):
    """c = [(col, val)] 按文件序;t = {col: val}。返回 'same' / 'benign' / 'L1_bad'(verify_sorted_truth.py:77-85)"""
    c_cols = [x[0] for x in c]; t_cols = sorted(t)
    if sorted(c_cols) == t_cols: return 'same', None
    eps = 1e-12 * (max((abs(v) for _, v in c), default=1.0) + max((abs(v) for v in t.values()), default=1.0) + 1e-300)
    cz = sorted(j for j, v in c if abs(v) > eps); tz = sorted(j for j, v in t.items() if abs(v) > eps)
    return ('benign' if cz == tz else 'L1_bad'), eps

def l3_official(c, t, tol=1e-9):
    for j, v in c:
        ref = t.get(j)
        if ref is None: continue
        rel = abs(v - ref) / max(abs(ref), 1e-300)
        if rel > tol: return 'L3_bad'
    return 'ok'

def nerr_max(c, t, s):
    """l3_diag.py:108-118:只在转储的键上算。c=[(col,val)], t/s={col: val}。另返回并集口径(缺的条目 got=0)。"""
    dv = np.array([v for _, v in c], dtype=float)
    want = np.array([t.get(j, 0.0) for j, _ in c], dtype=float)
    scale = np.array([s.get(j, 0.0) for j, _ in c], dtype=float)
    diff = np.abs(dv - want)
    with np.errstate(divide='ignore', invalid='ignore'):
        nerr = np.where(scale > 0, diff / np.where(scale > 0, scale, 1.0), np.where(diff > 0, np.inf, 0.0))
    nmax = float(nerr.max()) if nerr.size else 0.0
    have = {j for j, _ in c}
    miss = [abs(t[j]) / s[j] if s.get(j, 0.0) > 0 else inf for j in t if j not in have]
    return nmax, (max([nmax] + miss) if miss else nmax), len(miss)

def close(l1, nmax):   # s2_valgate_close.py:45、:72;L2 在这些例子里都是 0
    return 'PASS' if (l1 != 'L1_bad' and nmax is not None and nmax <= 1e-10) else 'FAIL'

def nonfinite(c, t, s):  # 提议的守门:三处都数
    return sum(1 for _, v in c if not math.isfinite(v)), sum(1 for v in t.values() if not math.isfinite(v)), sum(1 for v in s.values() if not math.isfinite(v))

cases = [
 ('(a) 转储多出一列且值为 inf,不在行首',           [(0, 1.0), (1, 2.0), (5, inf)],  {0: 1.0, 1: 2.0},   {0: 1.0, 1: 2.0}),
 ('(a2) 转储缺一列、另一个真值内的值是 inf',        [(0, inf)],                      {0: 1.0, 1: 2.0},   {0: 1.0, 1: 2.0}),
 ('(b) 转储多出一列且值为 NaN,不在行首',           [(0, 1.0), (1, 2.0), (5, nan)],  {0: 1.0, 1: 2.0},   {0: 1.0, 1: 2.0}),
 ('(b0) 转储多出一列且值为 NaN,在行首',             [(0, nan), (1, 1.0), (2, 2.0)],  {1: 1.0, 2: 2.0},   {1: 1.0, 2: 2.0}),
 ('(b1) 结构内的值是 NaN(列集合相同)',              [(0, 1.0), (1, nan)],            {0: 1.0, 1: 2.0},   {0: 1.0, 1: 2.0}),
 ('(b2) 行首为 NaN、同一行还缺一个真值条目',         [(0, nan)],                      {0: 1.0, 1: 2.0},   {0: 1.0, 1: 2.0}),
 ('(c) 输入带 NaN:T、S、转储同一条目都是 NaN',     [(0, 1.0), (1, nan)],            {0: 1.0, 1: nan},   {0: 1.0, 1: nan}),
 ('(c2) S 溢出成 inf,转储值错',                   [(0, 1.0), (1, 9.0)],            {0: 1.0, 1: 2.0},   {0: 1.0, 1: inf}),
 ('(d) 缺一个真条目:它比本行最大值小 13 个量级',    [(0, 1.0)],                      {0: 1.0, 1: 1e-13}, {0: 1.0, 1: 1e-13}),
 ('(d2) 缺一个相消残差:|want| = 1e-17 × S',        [(0, 1.0)],                      {0: 1.0, 1: 1e-17}, {0: 1.0, 1: 1.0}),
 ('(e) 空行,真值两个条目都是 1e-14 量级',           [],                              {0: 1e-14, 1: 3e-14}, {0: 1e-14, 1: 3e-14}),
 ('(f) 正常行',                                    [(0, 1.0), (1, 2.0)],            {0: 1.0, 1: 2.0},   {0: 1.0, 1: 2.0}),
]
print('例 | L1 软判(eps) | 官方 L3 | NERR_MAX(现脚本:只算转储的键) | 现终判 | 非有限条数(转储,T,S) | NERR_MAX(并集:缺的条目 got=0) | 加两条之后')
for tag, c, t, s in cases:
    l1, eps = l1_soft(c, t); l3 = l3_official(c, t); nmax, numax, nmiss = nerr_max(c, t, s)
    nf = nonfinite(c, t, s)
    new = 'FAIL' if (sum(nf) > 0 or l1 == 'L1_bad' or not (math.isfinite(numax) and numax <= 1e-10)) else 'PASS'
    print(f'{tag} | {l1}({eps}) | {l3} | {nmax:.3g} | {close(l1, nmax)} | {nf} | {numax:.3g}(缺 {nmiss}) | {new}')

print('\n(g) 相邻重复列:verify_sorted_truth.py:93 的 L2 是"文件序 == 自身排序",l3_diag.py:104 的 order_ok 是严格升序')
c_cols = [0, 3, 3, 7]; dk = np.array(c_cols)
print(f'    列 {c_cols}: L2 记乱序 = {c_cols != sorted(c_cols)};order_ok = {bool(np.all(dk[1:] > dk[:-1]))}')

print('\n(h) NaN / inf 的文本写法(glibc 的 printf 对符号位为 1 的 NaN 打 -nan):Python float() 与 numpy.loadtxt 各解析成什么')
for tok in ('nan', '-nan', 'NaN', 'inf', '-inf', 'Infinity', '-nan(ind)'):
    try: a = repr(float(tok))
    except Exception as e: a = 'ValueError'
    try: b = repr(float(np.loadtxt(io.StringIO(f'1 1 {tok}\n'), dtype=np.float64, ndmin=2)[0, 2]))
    except Exception as e: b = type(e).__name__
    print(f'    {tok!r:12s} float() -> {a:8s} loadtxt -> {b}')
print(f'    numpy {np.__version__}')
