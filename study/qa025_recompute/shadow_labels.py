#!/usr/bin/env python3
"""qa-025 复算 2/4:影子 428(只读 csv,不运行任何项目程序)。

输入(results 分支):data/p1_shadow.csv.gz = prof_p1/out/p1_shadow.csv.gz(428 阵 × 臂 off/aa/cen/cm2,逐轮 co,ms;
      cm2 = 当时的无门两遍式);data/p1_shadow_phases.csv.gz = prof_p1/out/p1_shadow_phases.csv.gz
输出:标签计数;常数预测器;标签重测一致率(换基线 / 奇偶轮对半)与完美预测器上限;
      矩阵级两臂 oracle 的余量(朴素 / 两个相同臂的假余量 / 去偏);accumulate 相位占计分时间的比例。
用法:python3 -I shadow_labels.py [--data DIR]
"""
import argparse, collections, csv, gzip, math, os, statistics

med = statistics.median


def gm(v):
    return math.exp(sum(math.log(x) for x in v) / len(v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))
    a = ap.parse_args()
    d = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in csv.DictReader(gzip.open(os.path.join(a.data, 'p1_shadow.csv.gz'), 'rt')):
        try:
            c = float(r['co'])
        except ValueError:
            continue
        if c > 0:
            d[r['mat']][r['arm']].append((int(r['round']), c))
    M = [m for m in d if all(d[m][x] for x in ('off', 'aa', 'cm2'))]
    V = lambda m, arm: [c for _, c in d[m][arm]]
    off = {m: med(V(m, 'off')) for m in M}
    aa = {m: med(V(m, 'aa')) for m in M}
    cm = {m: med(V(m, 'cm2')) for m in M}
    r = {m: cm[m] / off[m] for m in M}
    for tag, S in (('全 428', M), ('非微级(off ≥ 1 ms)', [m for m in M if off[m] >= 1.0])):
        n = len(S)
        print(f"\n===== {tag}: n={n} =====")
        w = sum(1 for m in S if r[m] < 0.97); l = sum(1 for m in S if r[m] > 1.05)
        print(f"[labels] r<0.97 赢 {w} / 平 {n - w - l} / r>1.05 输 {l};GM(r) = {gm([r[m] for m in S]):.4f}")
        k = sum(1 for m in S if r[m] < 1)
        print(f"[const]  常数预测器(永远判 R<1)的方向一致率 = {k}/{n} = {100 * k / n:.1f}%")
        for band in (0.02, 0.03, 0.05):
            k = sum(1 for m in S if abs(r[m] - 1) <= band)
            print(f"[band]   |r−1| ≤ {band:.2f} 的阵 {k}({100 * k / n:.1f}%)")
        same = sum(1 for m in S if (cm[m] < off[m]) == (cm[m] < aa[m]))
        dec = [m for m in S if abs(r[m] - 1) > 0.03]
        same_d = sum(1 for m in dec if (cm[m] < off[m]) == (cm[m] < aa[m]))

        def half(m, arm, par):
            v = [c for rr, c in d[m][arm] if rr % 2 == par]
            return med(v) if v else None
        ok = tot = 0
        for m in S:
            h = [half(m, 'cm2', 0), half(m, 'cm2', 1), half(m, 'off', 0), half(m, 'off', 1)]
            if None in h:
                continue
            tot += 1
            ok += ((h[0] < h[2]) == (h[1] < h[3]))
        print(f"[retest] 方向标签重测一致:只换基线(off↔aa){same}/{n} = {100 * same / n:.1f}%;其中 |r−1|>3% 的阵 {same_d}/{len(dec)} = {100 * same_d / len(dec):.1f}%;"
              f" 两臂都按奇偶轮对半 {ok}/{tot} = {100 * ok / tot:.1f}%")
        for name, q in (('只换基线', same / n), ('奇偶对半', ok / tot)):
            p = (1 - math.sqrt(max(0.0, 2 * q - 1))) / 2      # 两次标签一致的概率 = 1 − 2p(1−p)
            print(f"         {name}:单次标签翻转概率 p = {100 * p:.1f}% → 完美预测器对一次标签的一致率上限 {100 * (1 - p):.1f}%")
        g_cm = gm([cm[m] / off[m] for m in S]); g_or = gm([min(cm[m], off[m]) / off[m] for m in S])
        print(f"[oracle] 朴素:全走两遍式 {g_cm:.4f};每阵取两臂较快者 {g_or:.4f};差 {100 * (1 - g_or / g_cm):.2f}%")
        print(f"[oracle] 两个相同臂(off 与 aa)之间取较快者:GM = {gm([min(off[m], aa[m]) / off[m] for m in S]):.4f}(应为 1,差值是取最小值的噪声)")
        for sel, SEL, sc, SC in (('off', off, 'aa', aa), ('aa', aa, 'off', off)):
            go = gm([(cm[m] / SC[m]) if cm[m] < SEL[m] else 1.0 for m in S]); gc = gm([cm[m] / SC[m] for m in S])
            print(f"[oracle] 去偏(用 {sel} 选臂、用 {sc} 计分):oracle {go:.4f};全走两遍式 {gc:.4f};差 {100 * (1 - go / gc):.2f}%")
    ph = collections.defaultdict(lambda: collections.defaultdict(list))
    for rr in csv.DictReader(gzip.open(os.path.join(a.data, 'p1_shadow_phases.csv.gz'), 'rt')):
        if rr['arm'] != 'off':
            continue
        try:
            ph[rr['mat']][rr['phase']].append(float(rr['ms']))
        except ValueError:
            pass
    sh = sorted(med(ph[m]['accumulate']) / off[m] for m in ph if ph[m].get('accumulate') and m in off)
    print(f"\n[phase] accumulate 相位 ÷ 计分时间(off 臂):有该相位的阵 {len(sh)} 个;中位 {100 * sh[len(sh) // 2]:.1f}%,"
          f"四分位 {100 * sh[len(sh) // 4]:.1f}%–{100 * sh[3 * len(sh) // 4]:.1f}%")


if __name__ == '__main__':
    main()
