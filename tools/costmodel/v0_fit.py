#!/usr/bin/env python3
"""成本模型 v0:四特征全参白盒路由(study/71,用户会议方向的第一版落地)。

模型:T_kernel(行) = α·F + β·S/32 + γ·HT + δ·(F−U)
  F=flop, S=span, HT=表长(=est 档), U=独立列数;dup=F/U 进 δ 争用项。
每个核族一组系数;本 v0 先落两族(hash_heavy vs hash_bm2 两遍式),
数据源(全部已有,零新 GPU):
  ① syn_c1 合成标定逐桶 Σ周期(g1_cal_cells.csv,x=log2²flop/HT)
  ② cen_rm1 R4 训练池同构(r4_cal_cells.csv)
  ③ K3 ncu 指令/字节/时长(roofline 侧)
  ④ 影子 428 off/cm2 赢家(验证集)
用法:python3 tools/costmodel/v0_fit.py
"""
import csv, math, os, re, collections

R = '/home/xueyizhou'
SYN = f'{R}/exp-runs/syn_c1/out/g1_cal_cells.csv'
R4 = f'{R}/exp-runs/cen_rm1/out/r4_cal_cells.csv'
K3 = f'{R}/exp-runs/prof_p1/out/k3_ncu_long.csv'
SHADOW = f'{R}/exp-runs/prof_p1/p1/shadow.csv'

# ---------- ①+② 标定桶:每桶 Σth(哈希周期) Σtk(两遍式周期) ----------
# 桶坐标 x = log2²(flop/HT),即 flop/HT = 2^(x/2)。
# 同桶内 HT 由 bin 定(表长档),F ≈ ratio×HT;CW(位图字)= span/32,桶自带 cw/HT 轴。
# 模型按桶平均坐标做最小二乘:周期/行 = a·(F/HT) + b  → 斜率 a(每 flop 项)+ 截距 b(表固项)。
def load_cells(paths):
    rows = []
    for p in paths:
        if not os.path.exists(p):
            continue
        for r in csv.DictReader(open(p)):
            try:
                rows.append(dict(bin=int(r['bin']), mode=int(r['mode']), leg=int(r['leg']),
                                 x=float(r['log2x2_flop_over_ht']),
                                 cw=float(r['log2x2_cw_over_ht']),
                                 rows=int(r['rows']),
                                 th=float(r['sum_th']), tk=float(r['sum_tk'])))
            except (ValueError, KeyError):
                pass
    return rows

def fit_two_line(cells, bin_id, mode_id=1):
    """对给定 bin+mode 的桶做两线拟合:th/row, tk/row 各回归到 (ratio, 1)。"""
    pts = [c for c in cells if c['bin'] == bin_id and c['mode'] == mode_id and c['rows'] >= 30]
    if len(pts) < 4:
        return None
    # 特征:ratio = 2^(x/2)(flop/HT);cw_ratio = 2^(cw/2)(列字/HT)
    X = [[2 ** (c['x'] / 2), 1.0] for c in pts]
    Yh = [c['th'] / c['rows'] for c in pts]
    Yk = [c['tk'] / c['rows'] for c in pts]
    cw = [2 ** (c['cw'] / 2) for c in pts]
    def lstsq(X, y):
        n = len(X)
        Sxx = sum(x[0] * x[0] for x in X); Sx = sum(x[0] for x in X)
        Sxy = sum(x[0] * t for x, t in zip(X, y)); Sy = sum(y)
        det = n * Sxx - Sx * Sx
        if abs(det) < 1e-9:
            return None
        return ((n * Sxy - Sx * Sy) / det, (Sxx * Sy - Sx * Sxy) / det)
    ah, bh = lstsq(X, Yh)
    ak, bk = lstsq(X, Yk)
    # 拟合质量
    def r2(X, y, a, b):
        yh = [a * x[0] + b for x in X]
        my = sum(y) / len(y)
        ss = sum((t - my) ** 2 for t in y); sr = sum((t - p) ** 2 for t, p in zip(y, yh))
        return 1 - sr / ss if ss > 0 else float('nan')
    return dict(bin=bin_id, n=len(pts), rows=sum(c['rows'] for c in pts),
                a_hash=ah, b_hash=bh, r2_hash=r2(X, Yh, ah, bh),
                a_2pass=ak, b_2pass=bk, r2_2pass=r2(X, Yk, ak, bk),
                crossover=(-bk + bh) / (ak - ah) if abs(ak - ah) > 1e-12 else float('nan'))

# ---------- ③ K3 roofline 侧:指令/字节 → 算术强度 ----------
def roofline():
    d = collections.defaultdict(dict)
    for r in csv.DictReader(open(K3)):
        key = (r['mat'], r['arm'], 'bm2' if 'bm2' in r['kernel'] else 'heavy')
        try:
            d[key][r['metric']] = float(r['value'])
        except ValueError:
            pass
    out = []
    for (mat, arm, ker), m in sorted(d.items()):
        inst = m.get('smsp__inst_executed.sum', 0)
        rd = m.get('dram__bytes_read.sum', 0)
        wr = m.get('dram__bytes_write.sum', 0)
        dur = m.get('gpu__time_duration.sum', 0)
        if inst > 0:
            out.append((mat, arm, ker, inst / 1e6, (rd + wr), dur,
                        inst / max(rd + wr, 1e-9)))
    return out

# ---------- ④ 验证:影子赢家 ----------
def validate(cross_by_bin):
    """用逐 bin 交点做行门预测,对影子 428 的 off vs cm2 逐阵判对错。
    代理:无行级特征时用阵级签名不可得 → 用 FX 语义(flop×100≤FX×HT)需行级;
    v0 验证口径:阵级——阵内 HH 行的 flop/HT 分布未知,退化用交点中位数做
    'bin 级投票'作为占位,行级验证留给外部模型接入行签名后(v1)。"""
    # v0 交付:逐 bin 交点表 + 全局中位;完整行级验证标记为 v1 TODO(需行签名 dump)
    xs = [c for c in cross_by_bin.values() if c and c == c]
    return xs

if __name__ == '__main__':
    cells = load_cells([SYN, R4])
    print(f'标定桶: {len(cells)} 行(合成+训练池)')
    print(f'{"bin":<5}{"n桶":>4}{"行数":>9}{"α_hash":>10}{"β_hash":>10}{"R²":>7}'
          f'{"α_2pass":>10}{"β_2pass":>10}{"R²":>7}{"交点(flop/HT)":>14}')
    crosses = {}
    for b in (4, 5, 7, 8, 9):
        f = fit_two_line(cells, b)
        if f:
            crosses[b] = f['crossover']
            print(f"{b:<5}{f['n']:>4}{f['rows']:>9}{f['a_hash']:>10.1f}{f['b_hash']:>10.0f}{f['r2_hash']:>7.2f}"
                  f"{f['a_2pass']:>10.1f}{f['b_2pass']:>10.0f}{f['r2_2pass']:>7.2f}{f['crossover']:>14.2f}")
    ok = [v for v in crosses.values() if v == v]
    if ok:
        print(f'\n交点中位 = {sorted(ok)[len(ok)//2]:.2f}  (对照:qa-016 实测空带 (2.4, 10),'
              f'syn_c1 交点 2.02,FX=131 门 ⇒ 1.31)')
    print('\n===== roofline 侧(K3,指令/字节/时长)=====')
    print(f'{"阵":<16}{"臂":<5}{"核":<6}{"指令(M)":>9}{"DRAM(MB)":>9}{"时长(us)":>10}{"强度(inst/B)":>13}')
    for mat, arm, ker, inst, bytes_, dur, inten in roofline():
        print(f'{mat:<16}{arm:<5}{ker:<6}{inst:>9.1f}{bytes_:>9.3f}{dur:>10.1f}{inten:>13.1f}')
