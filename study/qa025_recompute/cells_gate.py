#!/usr/bin/env python3
"""qa-025 复算 3/4:训练账逐行配对周期的格表(只读 csv,不运行任何项目程序)。

输入(results 分支):data/g2_cal_cells.csv = syn_c1/out/g2_cal_cells.csv(真实训练池 data/train_disp);
                    data/g1_cal_cells.csv = syn_c1/out/g1_cal_cells.csv(合成训练阵 v1)
格 = (bin, floor(2·log2(flop/HT)), floor(2·log2(cw/HT)));sum_th = 哈希块周期之和,sum_tk = 两遍式块周期之和。
两种成本单位并排:
  raw  = 块周期
  norm = 块周期 ÷ 每 SM 块数(哈希 bin4/5/7/8/9 = 14/6/3/2/1,两遍式 = 16/8/4/2/2;出处:ncu_launch.py 的 [occ])
         norm 只在"发射网格 ≫ 并发槽数"时等价于时间;小发射上两种单位都不等于时间。
门值落在格内时的归边约定:centre = 按格的几何中心;edge = 整格都在门内才收(保守)。
用法:python3 -I cells_gate.py [--data DIR]
"""
import argparse, collections, csv, os

B_HH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
B_BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}


def load(fn, mode, unit):
    c = {}
    for r in csv.DictReader(open(fn)):
        if r['leg'] != '0' or int(r['mode']) != mode:
            continue
        b = int(r['bin'])
        k = (b, int(r['log2x2_flop_over_ht']), int(r['log2x2_cw_over_ht']))
        th, tk = float(r['sum_th']), float(r['sum_tk'])
        if unit == 'norm':
            th /= B_HH[b]; tk /= B_BM[b]
        v = c.setdefault(k, [0, 0.0, 0.0])
        v[0] += int(r['rows']); v[1] += th; v[2] += tk
    return c


def gate(fx, fx2, rule='centre'):
    def f(k):
        t = fx2 if k[0] >= 7 else fx
        if t is None:
            return True
        x = 2.0 ** ((k[1] + 0.5) / 2.0) if rule == 'centre' else 2.0 ** ((k[1] + 1) / 2.0)
        return x <= t
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))
    a = ap.parse_args()
    ALLH, ALLK = (lambda k: False), (lambda k: True)
    LIVE = gate(3.71, 1.31)
    POL = [('全走哈希', ALLH), ('全走两遍式', ALLK), ('FX=1.31(全 bin)', gate(1.31, 1.31)),
           ('现役门 FX 3.71 / FX2 1.31(centre)', LIVE), ('现役门(edge 约定)', gate(3.71, 1.31, 'edge'))]
    for tag, fn in (('真实训练池 g2', 'g2_cal_cells.csv'), ('合成训练阵 v1 g1', 'g1_cal_cells.csv')):
        for unit in ('raw', 'norm'):
            c = load(os.path.join(a.data, fn), 2, unit)
            R = sum(v[0] for v in c.values()); TH = sum(v[1] for v in c.values())
            orc = sum(min(v[1], v[2]) for v in c.values())
            print(f"\n===== {tag} | 模式 2,位图形态 | 单位 {unit} | {len(c)} 格,{R} 行 =====")
            if unit == 'raw':
                byb = collections.defaultdict(lambda: [0, 0.0, 10 ** 9, -10 ** 9])
                for (b, kf, kc), v in c.items():
                    x = byb[b]; x[0] += v[0]; x[1] += v[1]; x[2] = min(x[2], kf); x[3] = max(x[3], kf)
                print("[cover] " + ";".join(f"bin{b}: {x[0]} 行({100 * x[0] / R:.1f}%),哈希周期 {100 * x[1] / TH:.1f}%,flop/HT ∈ [{2 ** (x[2] / 2):.2f},{2 ** ((x[3] + 1) / 2):.2f})"
                                           for b, x in sorted(byb.items())))
            lose = [v for v in c.values() if v[2] > v[1]]
            print(f"[lose]  两遍式输的格:行 {100 * sum(v[0] for v in lose) / R:.2f}%,哈希成本 {100 * sum(v[1] for v in lose) / TH:.2f}%;"
                  f" 两核相差 ≤5% 的格:行 {100 * sum(v[0] for v in c.values() if abs(v[2] / v[1] - 1) <= 0.05) / R:.2f}%")
            print(f"  {'策略':<34}{'行对齐':>8}{'成本加权对齐':>10}{'遗憾':>9}{'÷全走哈希':>10}")
            for name, p in POL:
                cost = sum((v[2] if p(k) else v[1]) for k, v in c.items())
                ag = sum(v[0] for k, v in c.items() if p(k) == (v[2] < v[1])) / R
                agw = sum(v[1] for k, v in c.items() if p(k) == (v[2] < v[1])) / TH
                print(f"  {name:<34}{100 * ag:>7.2f}%{100 * agw:>9.2f}%{cost / orc:>10.4f}{cost / TH:>10.4f}")

            def rer(pa, pb, label):
                tot = sum((v[2] if pa(k) else v[1]) for k, v in c.items())
                n = old = new = 0.0
                for k, (rr, h, t) in c.items():
                    if pa(k) != pb(k):
                        n += rr; old += t if pa(k) else h; new += t if pb(k) else h
                if n:
                    print(f"[reroute] {label}:改判行 {100 * n / R:.2f}%;份额 s = {100 * old / tot:.2f}%;D = {new / old:.4f};对 HH 行的整体效果 1 − s(1−D) = {1 + (new - old) / tot:.4f}")
            rer(gate(1.31, 1.31), LIVE, 'FX=1.31 → 现役门')
            rer(LIVE, ALLK, '现役门 → 全走两遍式')
            byb = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
            for k, v in c.items():
                x = byb[k[0]]; x[0] += (v[2] if LIVE(k) else v[1]); x[1] += min(v[1], v[2]); x[2] += v[1]; x[3] += v[2]
            print("[bybin] 现役门的超额(占总 oracle 成本):" + ";".join(f"bin{b} {100 * (x[0] - x[1]) / orc:.2f}%" for b, x in sorted(byb.items()))
                  + f";去掉 bin9 后现役门遗憾 = {sum(x[0] for b, x in byb.items() if b != 9) / sum(x[1] for b, x in byb.items() if b != 9):.4f}")
            print("[bybin] 两遍式÷哈希(整 bin 合并):" + ";".join(f"bin{b} {x[3] / x[2]:.3f}" for b, x in sorted(byb.items())))
            binl = sum(min(x[2], x[3]) for x in byb.values())
            print(f"[binlvl] 每 bin 全有或全无的 oracle ÷ 格级 oracle = {binl / orc:.4f}")
            agg = collections.OrderedDict()
            for (b, kf, kc), v in sorted(c.items(), key=lambda t: t[0][1]):
                if b == 4:
                    x = agg.setdefault(kf, [0, 0.0, 0.0]); x[0] += v[0]; x[1] += v[1]; x[2] += v[2]
            print("[curve] bin4 的 R(flop/HT 桶下界:R;行数 ≥200 的桶):" + "  ".join(f"{2 ** (k / 2):.2f}:{v[2] / v[1]:.3f}" for k, v in agg.items() if v[0] >= 200))


if __name__ == '__main__':
    main()
