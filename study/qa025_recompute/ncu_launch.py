#!/usr/bin/env python3
"""qa-025 复算 1/4:ncu 逐发射读数(只读 csv,不运行任何项目程序)。

输入(results 分支):data/k3_ncu_long.csv = prof_p1/out/k3_ncu_long.csv;data/r3_ncu_long.csv = cen_rm1/out/r3_ncu_long.csv
输出:
  [P_I]    P_I = smsp__inst_executed.sum / (sm__throughput% × gpu__time_duration);时长按 unit 列换算
  [pairs]  按 (阵, NT, grid) 把 off 与 cm2 两臂的发射配对:实测时间比、κ = 1/max(SM%,L2%)、κ 之比、
           max 形式的比 = [max(SM%,L2%)·T]_cm2 / [max(SM%,L2%)·T]_off
  [occ]    每 SM 块数 = min(launch__occupancy_limit_{shared_mem,warps,registers,blocks})
  [small]  grid ≤ 100 的发射时长
用法:python3 -I ncu_launch.py [--data DIR]
"""
import argparse, collections, csv, os, re, statistics

U = {'ms': 1.0, 'us': 1e-3, 'ns': 1e-6, 's': 1e3}


def load(fn):
    d = collections.defaultdict(dict)
    for r in csv.DictReader(open(fn)):
        k = (r['mat'], r['arm'], int(r['launch']), r['kernel'].split('(')[0].replace('void ', ''))
        v = float(r['value'].replace(',', ''))
        if r['metric'] == 'gpu__time_duration.sum':
            v *= U[r['unit']]                      # → ms
        d[k][r['metric']] = v
    return d


def lnt(kn):
    return int(re.search(r'<(\d+)', kn).group(1))


def blocks_per_sm(m):
    return int(min(m['launch__occupancy_limit_shared_mem'], m['launch__occupancy_limit_warps'],
                   m['launch__occupancy_limit_registers'], m['launch__occupancy_limit_blocks']))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))
    a = ap.parse_args()
    for tag, fn, big in (('K3', 'k3_ncu_long.csv', 1000), ('R3', 'r3_ncu_long.csv', 500)):
        d = load(os.path.join(a.data, fn))
        print(f"\n===== {tag}: {len(d)} 个发射 =====")
        SM = 'sm__throughput.avg.pct_of_peak_sustained_elapsed'
        L2 = 'lts__throughput.avg.pct_of_peak_sustained_elapsed'
        pis = []
        for k, m in d.items():
            if m[SM] > 0:
                pis.append((m['smsp__inst_executed.sum'] / (m[SM] / 100 * m['gpu__time_duration.sum'] / 1e3), k))
        out = [(f"{p / 1e11:.2f}", k[0], k[1], int(d[k]['launch__grid_size'])) for p, k in pis if not 4.85e11 <= p <= 5.07e11]
        print(f"[P_I] n={len(pis)} min={min(p for p, _ in pis) / 1e11:.2f}e11 max={max(p for p, _ in pis) / 1e11:.2f}e11;"
              f" 落在 4.85–5.07e11 之外的 {len(out)} 个: {out}")
        by = collections.defaultdict(dict)
        for k, m in d.items():
            fam = 'bm2' if 'bm2' in k[3] else 'hh'
            by[(k[0], lnt(k[3]), int(m['launch__grid_size']))][(k[1], fam)] = m
        print(f"[pairs] grid ≥ {big} 的两臂发射对(NT = 2^lnt 线程/块)")
        print(f"  {'阵':<17}{'NT':>5}{'grid':>7} | {'T_cm2/T_off':>11} | {'κ_off':>6}{'κ_cm2':>6}{'κ比':>7} | {'max形式':>8} | 块/SM off→cm2")
        ko, kc, kr, wrong, n = [], [], [], 0, 0
        for key in sorted(by):
            o = [v for (arm, fam), v in by[key].items() if arm == 'off' and fam == 'hh']
            c = [v for (arm, fam), v in by[key].items() if arm == 'cm2' and fam == 'bm2']
            if not o or not c or key[2] < big:
                continue
            o, c = o[0], c[0]
            To, Tc = o['gpu__time_duration.sum'], c['gpu__time_duration.sum']
            uo, uc = max(o[SM], o[L2]) / 100, max(c[SM], c[L2]) / 100
            rm = (uc * Tc) / (uo * To)
            n += 1
            wrong += ((rm < 1) != (Tc / To < 1))
            ko.append(1 / uo); kc.append(1 / uc); kr.append((1 / uc) / (1 / uo))
            print(f"  {key[0]:<17}{2 ** key[1]:>5}{key[2]:>7} | {Tc / To:>11.3f} | {1 / uo:>6.2f}{1 / uc:>6.2f}{(1 / uc) / (1 / uo):>7.3f} | {rm:>8.3f} |"
                  f" {blocks_per_sm(o)}→{blocks_per_sm(c)}")
        if n:
            print(f"  κ_off {min(ko):.2f}–{max(ko):.2f}(中位 {statistics.median(ko):.2f});κ_cm2 {min(kc):.2f}–{max(kc):.2f}(中位 {statistics.median(kc):.2f});"
                  f" κ_cm2/κ_off {min(kr):.2f}–{max(kr):.2f};max 形式方向判错 {wrong}/{n}")
        occ = collections.defaultdict(set)
        for k, m in d.items():
            occ[k[3].split('(')[0]].add((blocks_per_sm(m), round(m.get('launch__shared_mem_per_block_dynamic', float('nan')), 2)))
        print("[occ] 核实例 → {(每 SM 块数, 每块动态 SMEM,单位见 csv)}")
        for kk in sorted(occ):
            print(f"  {kk:<44} {sorted(occ[kk])}")
        small = sorted((int(m['launch__grid_size']), int(m['launch__block_size']), m['gpu__time_duration.sum'] * 1e3, k[0], k[1])
                       for k, m in d.items() if m['launch__grid_size'] <= 100)
        print(f"[small] grid ≤ 100 的发射 {len(small)} 个: " + "; ".join(f"grid {g} 块宽 {b} {t:.0f}µs({mm[:10]}/{arm})" for g, b, t, mm, arm in small))


if __name__ == '__main__':
    main()
