#!/usr/bin/env python3
"""n2_judge.py —— qa-025 N2 判定 v3(答十三协议+答十四补五条+答十五修正)。

v3 修正(答十五§一/§四):判据内=HH 行 ≥50 的阵(bcsstm38/mark3jac020sc 照跑不进);
  缺 m1 .rt 的阵只从含 m1 的对剔除(vibrobox);双预测表并排——r1(冷轮,def 借周期)与
  n2hot(各臂自己的热轮周期,判定以此为准);g7jac060.def 单列即定;log 读 reference/n2s1/。
量:accumulate 热轮中位(弃首轮);a=|ln(两进程中位)|≤0.03;重采件(p3/p4)只用新对。
线:有效≥42/52;九成 |ln 误差|≤0.10;斜率 0.7–1.3(过原点/带截距并排);排序一致=预测比≠1 的阵方向对+秩相关。
"""
import csv, math, os, re, statistics as st, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n3_eval import BH, BM, HTS, FX, comp, fits_src, load_rt, legacy_bins, that

ARMS = ('off', 'def', 'nogate', 'm1')
LOGDIR = 'reference/n2s1'


def acc_medians(path):
    txt = open(path, errors='replace').read()
    acc = [float(x) for x in re.findall(r'\[hash-prof\] accumulate\s+([\d.]+) ms', txt)]
    tot = [float(x) for x in re.findall(r'\[hash-prof\] TOTAL\(GPU\)\s+([\d.]+) ms', txt)]
    t = re.findall(r'^Time:\s*([\d.]+) ms', txt, re.M)
    if len(acc) < 2:
        return None
    hot = acc[1:]
    tv = float(t[-1]) if t else None
    return st.median(hot), min(hot), tv, ((tv - tot[-1]) if (tv and tot) else None)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rt = f'{root}/reference/r1'
    dense = set(open(f'{rt}/dense13.txt').read().split())
    allmats = [l.strip() for l in open(f'{rt}/r1_mats.txt') if l.strip() not in dense]
    # 判据内 = HH 行≥50(答十五)
    def hh_rows(m):
        try:
            return sum(1 for r in load_rt(f'{rt}/{m}.off.1.rt.gz') if r[0] in HTS)
        except FileNotFoundError:
            return 0
    mats = [m for m in allmats if hh_rows(m) >= 50]
    print(f'判据内 {len(mats)} 阵(HH≥50;bcsstm38/mark3jac020sc 不进,照跑)')
    # 计时侧
    data = {}
    still_bad = []
    for m in allmats:
        for arm in ARMS:
            ps = {}
            for p in ('p1', 'p2', 'p3', 'p4'):
                f = f'{root}/{LOGDIR}/{m}.{arm}.{p}.log'
                if os.path.exists(f):
                    r = acc_medians(f)
                    if r and r[0] > 0:
                        ps[p] = r
            use = ('p3', 'p4') if ('p3' in ps and 'p4' in ps) else (('p1', 'p2') if len(ps) >= 2 else None)
            if not use:
                continue
            a = abs(math.log(ps[use[0]][0] / ps[use[1]][0]))
            d = dict(med=(ps[use[0]][0] + ps[use[1]][0]) / 2, a=a, valid=a <= 0.03,
                     minv=min(ps[use[0]][1], ps[use[1]][1]), time=ps[use[0]][2], gap=ps[use[0]][3])
            data[(m, arm)] = d
            if not d['valid'] and m in mats:
                still_bad.append((m, arm, round(a, 4)))
    print(f'计时侧 {len(data)} (阵,臂);仍无效 {still_bad}(单列即定,答十五)')
    # 预测:r1 + n2hot 双表
    pred, pred_hot = {}, {}
    for m in allmats:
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
        # n2hot:各臂自己的热轮 .rt(明文);缺任一臂则该阵无 hot 表
        Sh = {}
        for arm in ('off', 'nogate', 'def'):
            fp = f'{root}/reference/n2hot/{m}.{arm}.1.rt'
            if not os.path.exists(fp):
                Sh = None; break
            rows_ = []
            for line in open(fp):
                q = line.split()
                if len(q) < 9: continue
                c = int(q[6])
                rows_.append((int(q[8]), c >> 63, c & ((1 << 63) - 1)))
            tot = 0.0
            for b in HTS:
                g = {}
                for bk, k, c in rows_:
                    if bk != b or c == 0: continue
                    x = g.setdefault(k, [0, 0, 0]); x[0] += 1; x[1] += c; x[2] = max(x[2], c)
                for k, (n_, sc, mx) in g.items():
                    tot += that(n_, sc, mx, BM[b] if k else BH[b])
            Sh[arm] = tot
        if Sh:
            Sh['m1'] = S['m1']
            pred_hot[m] = Sh
    PAIRS = [('nogate', 'off'), ('def', 'off'), ('def', 'nogate'), ('m1', 'off'), ('m1', 'def'), ('m1', 'nogate')]

    def run_pairs(tag, PR):
        print(f'\n== 策略对读数[{tag}]:')
        okp = 0
        allrows = []
        for (A, B) in PAIRS:
            xs = []
            for m in mats:
                da, db = data.get((m, A)), data.get((m, B))
                if not (da and db and da['valid'] and db['valid'] and m in PR
                       and (m, 'off') in data and data[(m, 'off')]['valid']):
                    continue
                # 缺 m1 .rt 的阵只从含 m1 的对剔除(答十五):m1 in pred 已保证;vibrobox 缺 m1 自然走这
                base = data[(m, 'off')]['med']
                if (A == 'm1' or B == 'm1') and 'm1' not in PR[m]: continue
                pa = base - PR[m]['off'] / 1e3 + PR[m][A] / 1e3
                pb = base - PR[m]['off'] / 1e3 + PR[m][B] / 1e3
                if pa <= 0 or pb <= 0:
                    continue
                xs.append((m, math.log(pa / pb), math.log(da['med'] / db['med'])))
            n_ok = len(xs)
            if n_ok < 42:
                print(f'   {A:6s} ÷ {B:6s}:有效 {n_ok};不足 42,不出读数')
                continue
            errs = [lp - lm for _, lp, lm in xs]
            within = sum(abs(e) <= 0.10 for e in errs)
            lp_ = [x[1] for x in xs]; lm_ = [x[2] for x in xs]
            k0 = sum(a * b for a, b in zip(lp_, lm_)) / sum(a * a for a in lp_)
            ml, sl = st.mean(lm_), st.stdev(lm_); mp, sp = st.mean(lp_), st.stdev(lp_)
            ki = sum((a - mp) * (b - ml) for a, b in zip(lp_, lm_)) / sum((a - mp) ** 2 for a in lp_) if sl else float('nan')
            rk = lambda v: [sorted(set(v)).index(x) for x in v]
            rho = st.correlation(rk(lp_), rk(lm_)) if len(xs) > 2 else float('nan')
            nz = [(lp, lm) for lp, lm in zip(lp_, lm_) if abs(lp) > 0.04]
            dirn = f"{sum((a > 0) == (b > 0) for a, b in nz)}/{len(nz)}(|ln预|>0.04)"
            verdict = '过' if (within / n_ok >= 0.9 and 0.7 <= k0 <= 1.3) else '不过'
            okp += verdict == '过'
            gap = [data[(x[0], 'def')]['gap'] for x in xs if x[0] in data and (x[0], 'def') in data and data[(x[0], 'def')]['gap'] is not None]
            gmed = f';墙钟−TOT中位 {st.median(gap):.2f}ms' if gap else ''
            print(f'   {A:6s} ÷ {B:6s}:有效 {n_ok};|ln|≤0.10 {within}({within/n_ok:.0%});'
                  f'中位 {st.median(errs):+.4f};斜率 {k0:.3f}/{ki:.3f};ρ {rho:.3f};方向 {dirn} → {verdict}')
            for m, lp, lm in xs:
                allrows.append(dict(mat=m, pair=f'{A}/{B}', src=tag, ln_pred=round(lp, 4),
                                    ln_meas=round(lm, 4), err=round(lp - lm, 4)))
        print(f'   [{tag}] 过线对数 {okp}/6(线 ≥4):{"够" if okp >= 4 else "不够→N2 未过(照报,可整轮重跑)"}')
        return allrows

    r1rows = run_pairs('r1(冷轮,def借周期)', pred)
    hotrows = run_pairs('n2hot(各臂自己热轮;判定以此为准)', pred_hot)
    with open(f'{root}/compare/batch437/n2_judge.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['mat', 'pair', 'src', 'ln_pred', 'ln_meas', 'err'])
        w.writeheader(); w.writerows(r1rows + hotrows)
    print(f"\n逐阵逐对 {len(r1rows) + len(hotrows)} 行 → compare/batch437/n2_judge.csv")


if __name__ == '__main__':
    main()
