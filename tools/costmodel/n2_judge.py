#!/usr/bin/env python3
"""n2_judge.py —— qa-025 N2 判定(答十三§二协议+答十四补五条)。

量:每进程 [hash-prof] accumulate 热轮中位(弃第 1 轮;WN=6 恰 6 热轮);Time 照记不判,最小值并排。
有效臂:a = |ln(进程1中位 ÷ 进程2中位)| ≤ 0.03;重采件(p3/p4)只用新对;仍无效→该阵从用到此臂的策略对剔除,单列。
预测:accumulate(臂) = off 臂实测 − ΣT̂(off) + ΣT̂(臂);T̂ 组成照 n3_eval(off=全哈希;nogate=fits∧¬legacy;
  def=加 FX 帽;m1=m1 臂 .rt 实测组成),周期两重复平均,.rt 整数读入,源码式 fits。
线(答十三§二):策略对内有效阵 <42/52 → 该对不出读数;够数对 <4 → 整轮作废(照报,不算 N2 没过);
  够数:≥4 对排序一致 + 对数斜率 0.7–1.3 + 有效阵九成 |ln 误差| ≤ 0.10。
输入:/tmp/n2s1/logs/*.log;reference/r1/*.rt.gz;输出:stdout + compare/batch437/n2_judge.csv。
"""
import csv, glob, math, os, re, statistics as st, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n3_eval import BH, BM, HTS, FX, comp, fits_src, load_rt, legacy_bins, that

ARMS = ('off', 'def', 'nogate', 'm1')


def acc_medians(path):
    """返回 (热轮 accumulate 中位 ms, 最小 ms, Time ms, 墙钟−TOTAL 差 ms)。"""
    txt = open(path, errors='replace').read()
    acc = [float(x) for x in re.findall(r'\[hash-prof\] accumulate\s+([\d.]+) ms', txt)]
    tot = [float(x) for x in re.findall(r'\[hash-prof\] TOTAL\(GPU\)\s+([\d.]+) ms', txt)]
    t = re.findall(r'^Time:\s*([\d.]+) ms', txt, re.M)
    if len(acc) < 2:
        return None
    hot = acc[1:]
    tv = float(t[-1]) if t else None
    gap = (tv - tot[-1]) if (tv and tot) else None
    return st.median(hot), min(hot), tv, gap


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rt = f'{root}/reference/r1'
    mats = [l.strip() for l in open(f'{rt}/r1_mats.txt')
            if l.strip() not in set(open(f'{rt}/dense13.txt').read().split())]
    # ---- 计时侧 ----
    data = {}   # (mat, arm) -> dict(med=均值 of 两进程中位, a, valid, p1, p2, minv, time, gap)
    invalid, resampled = [], []
    for m in mats:
        for arm in ARMS:
            ps = {}
            for p in ('p1', 'p2', 'p3', 'p4'):
                f = f'/tmp/n2s1/logs/{m}.{arm}.{p}.log'
                if os.path.exists(f):
                    r = acc_medians(f)
                    if r and r[0] > 0:
                        ps[p] = r
            use = ('p3', 'p4') if ('p3' in ps and 'p4' in ps) else (('p1', 'p2') if ('p1' in ps and 'p2' in ps) else None)  # 重采件只用新对(答十四§二.4)
            if not use:
                continue
            m1_, m2_ = ps[use[0]][0], ps[use[1]][0]
            a = abs(math.log(m1_ / m2_))
            d = dict(med=(m1_ + m2_) / 2, a=a, valid=a <= 0.03, p1=m1_, p2=m2_,
                     minv=min(ps[use[0]][1], ps[use[1]][1]), time=ps[use[0]][2], gap=ps[use[0]][3])
            data[(m, arm)] = d
            if not d['valid']:
                (resampled if 'p3' in ps else invalid).append((m, arm, round(a, 4)))
    print(f'== 计时侧:{len(data)} (阵,臂);无效 {len(invalid)}(待重采):{invalid[:12]};重采后仍无效 {len(resampled)}:{resampled[:8]}')
    # ---- 预测侧(组成 T̂,照 n3_eval)----
    pred = {}
    for m in mats:
        try:
            O = [load_rt(f'{rt}/{m}.off.{r}.rt.gz') for r in (1, 2)]
            M2 = [load_rt(f'{rt}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
            M1 = [load_rt(f'{rt}/{m}.m1.{r}.rt.gz') for r in (1, 2)]
        except FileNotFoundError:
            continue
        leg = legacy_bins(O[0])
        off_c = [[r[4] for r in O[i]] for i in (0, 1)]
        m2_bm2 = [[(r[4] if r[3] else 0) for r in M2[i]] for i in (0, 1)]
        m2_all = [[r[4] for r in M2[i]] for i in (0, 1)]
        m1_bm2 = [[(r[4] if r[3] else 0) for r in M1[i]] for i in (0, 1)]
        m1_all = [[r[4] for r in M1[i]] for i in (0, 1)]
        S = {}
        for arm in ARMS:
            tot = 0.0
            for b in HTS:
                idx = [i for i, r in enumerate(O[0]) if r[0] == b]
                if not idx:
                    continue
                if arm == 'off':
                    th = comp(idx, b, lambda i: False, off_c, m2_bm2)
                elif arm == 'nogate':
                    th = comp(idx, b, lambda i: fits_src(O[0][i][2], b) and b not in leg, m2_all, m2_bm2)
                elif arm == 'def':
                    th = comp(idx, b, lambda i: fits_src(O[0][i][2], b) and b not in leg
                              and O[0][i][1] * 100 <= FX[b] * HTS[b], off_c, m2_bm2)
                else:
                    th = comp(idx, b, lambda i: bool(M1[0][i][3]), m1_all, m1_bm2)
                tot += sum(th) / 2
            S[arm] = tot
        pred[m] = S
    # ---- 策略对 ----
    PAIRS = [('nogate', 'off'), ('def', 'off'), ('def', 'nogate'), ('m1', 'off'), ('m1', 'def'), ('m1', 'nogate')]
    rows, pair_sum = [], {}
    for (A, B) in PAIRS:
        xs = []
        for m in mats:
            da, db = data.get((m, A)), data.get((m, B))
            if not (da and db and da['valid'] and db['valid'] and m in pred and (m, 'off') in data
                   and data[(m, 'off')]['valid']):
                continue
            base = data[(m, 'off')]['med']
            pa = base - pred[m]['off'] / 1e3 + pred[m][A] / 1e3   # ΣT̂ µs→ms
            pb = base - pred[m]['off'] / 1e3 + pred[m][B] / 1e3
            if pa <= 0 or pb <= 0 or da['med'] <= 0 or db['med'] <= 0:
                print(f'# 跳过 {m} {A}/{B}:pa={pa:.4f} pb={pb:.4f}(预测为负=ΣT̂(off) 超实测)', file=sys.stderr)
                continue
            lp, lm = math.log(pa / pb), math.log(da['med'] / db['med'])
            xs.append((m, lp, lm, lp - lm))
        n_ok = len(xs)
        if n_ok < 42:
            pair_sum[(A, B)] = (n_ok, '有效阵不足,不出读数')
            for x in xs:
                rows.append(dict(mat=x[0], pair=f'{A}/{B}', valid_n=n_ok, ln_pred=round(x[1], 4),
                                 ln_meas=round(x[2], 4), err=round(x[3], 4)))
            continue
        errs = [x[3] for x in xs]
        med_e = st.median(errs)
        within_n = sum(abs(e) <= 0.10 for e in errs)
        within = within_n / n_ok
        pair_sum[(A, B)] = (n_ok, f'ln误差中位 {med_e:+.4f},九成线 {within:.1%},超0.10 {n_ok - within_n}')
        for x in xs:
            rows.append(dict(mat=x[0], pair=f'{A}/{B}', valid_n=n_ok, ln_pred=round(x[1], 4),
                             ln_meas=round(x[2], 4), err=round(x[3], 4)))
    print('\n== 策略对读数:')
    for (A, B), (n_, s_) in pair_sum.items():
        print(f'   {A:6s} ÷ {B:6s}:有效 {n_};{s_}')
    ok_pairs = [k for k, v in pair_sum.items() if isinstance(v[1], str) and '中位' in v[1]]
    print(f'\n够数策略对 {len(ok_pairs)} 个(线:≥4):{"够" if len(ok_pairs) >= 4 else "不够→整轮作废照报"}')
    if ok_pairs:
        for (A, B) in ok_pairs:
            xs = [r for r in rows if r['pair'] == f'{A}/{B}']
            lp = [r['ln_pred'] for r in xs]; lm = [r['ln_meas'] for r in xs]
            k = sum(a * b for a, b in zip(lp, lm)) / sum(a * a for a in lp)
            sgn = sum((a > 0) == (b > 0) for a, b in zip(lp, lm))
            print(f'   {A}/{B}:斜率 {k:.3f}(线 0.7–1.3,{"过" if 0.7 <= k <= 1.3 else "不过"});排序一致 {sgn}/{len(xs)}')
    with open(f'{root}/compare/batch437/n2_judge.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['mat', 'pair', 'valid_n', 'ln_pred', 'ln_meas', 'err'])
        w.writeheader(); w.writerows(rows)
    print(f'\n逐阵逐对 {len(rows)} 行 → compare/batch437/n2_judge.csv')


if __name__ == '__main__':
    main()
