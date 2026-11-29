#!/usr/bin/env python3
"""成本模型 v1:v0 基础上三件升级(study/71 v1 清单的 ①③)。

① 三特征回归:哈希/两遍式周期 ~ (flop/HT, 列字/HT, 1) —— 补 span 轴,检验哈希线 R² 修复;
② 合成阵 manifest 联表:逐阵 W/s → dup 结构,按阵回归 R(dup) —— 争用项的直接证据;
③ L2 roofline:K3 的 lts__throughput(peak%) 重排 hash_heavy vs hash_bm2 —— α 上限标定。
数据源同 v0(零新 GPU)。用法:nice -n 19 python3 -I tools/costmodel/v1_fit.py
"""
import csv, math, os, collections

R = '/home/xueyizhou'
SYN = f'{R}/exp-runs/syn_c1/out/g1_cal_cells.csv'
R4 = f'{R}/exp-runs/cen_rm1/out/r4_cal_cells.csv'
K3 = f'{R}/exp-runs/prof_p1/out/k3_ncu_long.csv'
MANI = f'{R}/exp-runs/syn_c1/out/g0_manifest.tsv'
GCAL = f'{R}/exp-runs/syn_c1/out/g1_cal.txt'

def load_cells(paths):
    rows = []
    for p in paths:
        if not os.path.exists(p):
            continue
        for r in csv.DictReader(open(p)):
            try:
                rows.append(dict(bin=int(r['bin']), mode=int(r['mode']),
                                 x=float(r['log2x2_flop_over_ht']),
                                 cw=float(r['log2x2_cw_over_ht']),
                                 rows=int(r['rows']),
                                 th=float(r['sum_th']), tk=float(r['sum_tk'])))
            except (ValueError, KeyError):
                pass
    return rows

def solve3(A, b):
    """3x3 线性方程组(克莱姆)。A=[ [a11,a12,a13],... ] b=[b1..]"""
    def det(m):
        return (m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])
              - m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])
              + m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]))
    D = det(A)
    if abs(D) < 1e-12:
        return None
    out = []
    for j in range(3):
        Aj = [row[:] for row in A]
        for i in range(3):
            Aj[i][j] = b[i]
        out.append(det(Aj)/D)
    return out

def fit3(cells, bin_id, mode_id, dep):
    """周期/行 ~ a·(flop/HT) + b·(cw/HT) + c —— 正规方程 3x3。dep='th'|'tk'"""
    pts = [c for c in cells if c['bin'] == bin_id and c['mode'] == mode_id and c['rows'] >= 30]
    if len(pts) < 6:
        return None
    X = [(2**(c['x']/2), 2**(c['cw']/2)) for c in pts]
    y = [c[dep]/c['rows'] for c in pts]
    S = [[0.0]*3 for _ in range(3)]; b = [0.0]*3
    feats = lambda x: (x[0], x[1], 1.0)
    for xi, yi in zip(X, y):
        f = feats(xi)
        for i in range(3):
            for j in range(3):
                S[i][j] += f[i]*f[j]
            b[i] += f[i]*yi
    sol = solve3(S, b)
    if not sol:
        return None
    my = sum(y)/len(y)
    ss = sum((t-my)**2 for t in y)
    sr = sum((t - (sol[0]*x[0]+sol[1]*x[1]+sol[2]))**2 for t, x in zip(y, X))
    return dict(n=len(pts), a=sol[0], b=sol[1], c=sol[2], r2=1-sr/ss if ss > 0 else float('nan'))

def manifest_dup():
    """合成阵 W/s → 每阵 dup 量级(flop/唯一列)。唯一列 ≈ W(组宽),flop ≈ k̄²·W 行均摊。
    g1_cal.txt 的逐阵 R 表 + manifest 联表按阵名。"""
    import re
    mani = {}
    for r in csv.DictReader(open(MANI), delimiter='\t'):
        mani[r['name']] = (int(r['W']), int(r['s']))
    per = []
    for line in open(GCAL):
        m = re.match(r'\s+(syn_\w+)\s+(\d+)\s+(\d+)\s+([\d.]+)', line)
        if m and m.group(1) in mani:
            W, s = mani[m.group(1)]
            per.append((m.group(1), W, s, float(m.group(4))))
    return per

def l2_roofline():
    d = collections.defaultdict(dict)
    for r in csv.DictReader(open(K3)):
        key = (r['mat'], 'bm2' if 'bm2' in r['kernel'] else 'heavy')
        try:
            d[key][r['metric']] = float(r['value'])
        except ValueError:
            pass
    out = []
    for (mat, ker), m in sorted(d.items()):
        lts = m.get('lts__throughput.avg.pct_of_peak_sustained_elapsed')
        sm = m.get('sm__throughput.avg.pct_of_peak_sustained_elapsed')
        if lts is not None:
            out.append((mat, ker, sm, lts, 'L2-bound' if lts > sm else 'SM-bound'))
    return out

if __name__ == '__main__':
    cells = load_cells([SYN, R4])
    print(f'===== ① 三特征回归(th: 哈希线 R² 修复检验)=====')
    print(f'{"bin":<5}{"n":>4}  {"a(flop)":>10}{"b(cw)":>10}{"c":>10}{"R²(2特征)":>10}{"R²(3特征)":>10}')
    for b_ in (4, 5, 7, 8, 9):
        f2 = fit3(cells, b_, 1, 'th')
        # 二特征对照(不含 cw):把 cw 列置零
        pts = [c for c in cells if c['bin'] == b_ and c['mode'] == 1 and c['rows'] >= 30]
        X = [(2**(c['x']/2), 0.0) for c in pts]
        y = [c['th']/c['rows'] for c in pts]
        import statistics
        my = sum(y)/len(y) if y else 0
        ss = sum((t-my)**2 for t in y)
        # 简单二元回归
        if len(pts) >= 3:
            Sxx = sum(x[0]**2 for x in X); Sx = sum(x[0] for x in X)
            Sxy = sum(x[0]*t for x, t in zip(X, y)); n = len(pts)
            det = n*Sxx - Sx*Sx
            a2 = (n*Sxy - Sx*sum(y))/det if abs(det) > 1e-12 else 0
            c2 = (Sxx*sum(y) - Sx*Sxy)/det if abs(det) > 1e-12 else 0
            sr = sum((t - (a2*x[0]+c2))**2 for t, x in zip(y, X))
            r2_2 = 1 - sr/ss if ss > 0 else float('nan')
        else:
            r2_2 = float('nan')
        if f2:
            print(f'{b_:<5}{f2["n"]:>4}  {f2["a"]:>10.1f}{f2["b"]:>10.1f}{f2["c"]:>10.0f}{r2_2:>10.2f}{f2["r2"]:>10.2f}')
    print('\n===== ② 合成阵 dup 结构(逐阵 R vs 组结构)=====')
    print(f'{"阵":<18}{"W":>6}{"s":>4}{"R(2遍式/哈希)":>14}')
    for name, W, s, rr in manifest_dup():
        print(f'{name:<18}{W:>6}{s:>4}{rr:>14.4f}')
    print('\n===== ③ L2 roofline(K3,SM% vs L2%)=====')
    print(f'{"阵":<16}{"核":<7}{"SM%":>7}{"L2%":>7}  判定')
    for mat, ker, sm, lts, tag in l2_roofline():
        print(f'{mat:<16}{ker:<7}{sm:>7.1f}{lts:>7.1f}  {tag}')
