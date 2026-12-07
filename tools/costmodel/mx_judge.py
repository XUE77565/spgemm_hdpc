#!/usr/bin/env python3
"""mx_judge.py —— qa-025 MX 四阵读数(答五 §四.2"要的读数";预测已在 31b6c3a 先行入库)。

读数件,不是裁定件:数字报外部模型审。常数与 n1_judge.py 同(写死):
  NSM=114、f=1.77 GHz、T_launch=1.8 µs、κ=0.5;B 哈希 14/6/3/2/1、两遍式 16/8/4/2/2。
节:
  1. rep2 采数核对:行数对 rep1、[bm2-stat] 对行数(.2.log)、bkid 分布。
  2. 发射归 bin(核名+块宽+grid==预测表行数,唯一)+ 12 热轮中位/自检1。
  3. 逐发射:|ln(T̂÷时长)|(事后式,归一+原始并排),哈希/两遍式分开,超 0.10 的列出。
  4. 每 bin 实测比(nogate÷off、def÷off)对预测比(归一+原始)——答五 §三.4 表的实测版。
  5. MX4 +27% 复现:过门那组行(8218)两遍式 Σ周期 nogate÷def,rep1 与 rep2 各算;
     rep1÷rep2 各组 Σ周期 A/A。
输入:compare/batch437/mx_predict.csv、mx_launches.csv;reference/mx/*.1.rt.gz;
     rep2:.2.rt.gz(repo,缺则 /tmp/mx/*.2.rt)。
用法:python3 -I tools/costmodel/mx_judge.py [repo_root=.]
"""
import collections, csv, glob, gzip, math, os, statistics as st, sys

NSM = 114
F0 = 1.77
T0 = 1.8
KAP = 0.5
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
MASK = (1 << 63) - 1
LINE = 0.10


def rt_open(repo, m, a, rep):
    p = f'{repo}/reference/mx/synv3_{m}.{a}.{rep}.rt.gz'
    if os.path.exists(p):
        return gzip.open(p, 'rt')
    return open(f'/tmp/mx/synv3_{m}.{a}.{rep}.rt', 'r')


def load(repo, m, a, rep):
    out = []
    with rt_open(repo, m, a, rep) as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            out.append((int(q[8]), c >> 63, c & MASK))
    return out


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    mats = ['MX1_b4b8', 'MX2_b7b9', 'MX3_b5b8', 'MX4_split']
    pred = {}
    for r in csv.DictReader(open(f'{root}/compare/batch437/mx_predict.csv')):
        for k in ('bin', 'n', 'n_zero', 'grid', 'Sc', 'MXc', 'B_own'):
            r[k] = int(r[k])
        for k in ('That_post_norm_us', 'That_post_raw_us'):
            r[k] = float(r[k]) if r[k] != '' else None
        pred[(r['mat'].replace('synv3_', ''), r['arm'], r['bin'], r['kern'])] = r

    # ---------- 1. rep2 采数核对 ----------
    print('== 1. rep2 核对(行数对 rep1;[bm2-stat] 对 .2.log)')
    RT = {}
    for m in mats:
        for a in ('off', 'def', 'nogate'):
            r1 = load(root, m, a, 1)
            r2 = load(root, m, a, 2)
            RT[(m, a)] = (r1, r2)
            same = len(r1) == len(r2) and all(x[0] == y[0] and x[1] == y[1] for x, y in zip(r1, r2))
            print(f'   synv3_{m}.{a}:行数 {len(r1)} 对 {len(r2)},bkid/bit63 序列{"相同" if same else "不同!"}')
    n_ok = n_bad = 0
    for m in mats:
        for a in ('def', 'nogate'):
            for rep in (1, 2):
                p = f'{root}/reference/mx/synv3_{m}.{a}.{rep}.log'
                if not os.path.exists(p):
                    p = f'/tmp/mx/synv3_{m}.{a}.{rep}.log'
                if not os.path.exists(p):
                    continue
                exp = {}
                for line in open(p, errors='replace'):
                    if line.startswith('[bm2-stat]'):
                        kv = dict(s.split('=') for s in line.split()[1:])
                        exp[int(kv['bin'])] = (int(kv['taken_rows']), int(kv['skip_rows']))
                for (mm, aa, b, k), pr in pred.items():
                    if mm == m and aa == a and pr['arm'] == a and b in exp:
                        want = exp[b][0 if k == 'bm2' else 1]
                        if want == pr['grid']:
                            n_ok += 1
                        else:
                            n_bad += 1
                            print(f'   [bm2-stat] 不符:{m}.{a} rep{rep} bin{b} {k} {want} 对 {pr["grid"]}')
    print(f'   [bm2-stat] 对行数:符 {n_ok} / 不符 {n_bad}')

    # ---------- 2. 发射归 bin ----------
    L = list(csv.DictReader(open(f'{root}/compare/batch437/mx_launches.csv')))
    P2 = collections.defaultdict(list)
    for r in L:
        P2[(r['mat'].replace('synv3_', ''), r['arm'], int(r['cyc']))].append(r)
    C = collections.defaultdict(list)
    for (m, a, c), v in P2.items():
        v.sort(key=lambda r: int(r['start_ns']))
        n = len(v) // 7
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] not in KNAME:
                    continue
                k0 = (m, a, r['name'], int(r['grid']), int(r['block']))
                C[k0 + (seen[k0],)].append(r)
                seen[k0] += 1
    A, unm = [], []
    for (m, a, name, grid, blk, j), rows in sorted(C.items()):
        kern = KNAME[name]
        cand = [b for b in BW2BINS.get(blk, ())
                if (m, a, b, kern) in pred and pred[(m, a, b, kern)]['grid'] == grid]
        if len(cand) != 1 or len(rows) != 12:
            unm.append((m, a, name, grid, blk, j, cand, len(rows)))
            continue
        pr = pred[(m, a, cand[0], kern)]
        ds = sorted(int(r['dur_ns']) for r in rows)
        med_ns = st.median(ds)
        A.append(dict(mat=m, arm=a, kern=kern, bin=cand[0], grid=grid, dur=med_ns / 1e3,
                      spread=(ds[-1] - ds[0]) / med_ns,
                      ok1=(ds[-1] - ds[0]) / med_ns <= 0.05 and med_ns / 1e3 >= 50,
                      pr=pr))
    print(f'\n== 2. HH 簇 {len(C)},唯一归上 {len(A)},没归上 {len(unm)}')
    for u in unm:
        print('   没归上:', u)

    # ---------- 3. 逐发射读数 ----------
    print(f'\n== 3. 逐发射 |ln(T̂÷时长)|(事后式;归一为主,原始并排;线 {LINE})')
    print('   阵            臂       bin 核    grid   时长µs  spread  T̂归一  T̂原始  ln归一  ln原始')
    v_norm = collections.defaultdict(list)
    for cl in sorted(A, key=lambda c: (c['kern'], c['bin'], c['mat'], c['arm'])):
        tn, tr = cl['pr']['That_post_norm_us'], cl['pr']['That_post_raw_us']
        if tn is None:
            print(f"   {cl['mat']:<13} {cl['arm']:<7} {cl['bin']:>3} {cl['kern']:<4} {cl['grid']:>6} {cl['dur']:>7.1f}  {cl['spread']*100:5.1f}%   legacy")
            continue
        ln_n, ln_r = math.log(tn / cl['dur']), math.log(tr / cl['dur'])
        cl['depth'] = cl['grid'] / (114 * cl['pr']['B_own'])
        v_norm[cl['kern']].append(ln_n)
        v_norm[(cl['kern'], 'raw')].append(ln_r)
        if cl['depth'] >= 2:
            v_norm[(cl['kern'], 'deep')].append(ln_n)
        print(f"   {cl['mat']:<13} {cl['arm']:<7} {cl['bin']:>3} {cl['kern']:<4} {cl['grid']:>6} {cl['dur']:>7.1f}  {cl['spread']*100:5.1f}%{'!' if not cl['ok1'] else ' '} {tn:>7.1f} {tr:>7.1f} {ln_n:>+7.3f} {ln_r:>+7.3f}"
              + ('  <超线>' if abs(ln_n) > LINE else '')
              + ('' if cl['ok1'] else '  <自检1超线>' if cl['dur'] >= 50 else '  <自检1不适用(<50µs)>'))
    for kern in ('hash', 'bm2'):
        v = v_norm[kern]
        vr = v_norm[(kern, 'raw')]
        vd = v_norm[(kern, 'deep')]
        if v:
            print(f'   {kern}:全部 n={len(v)} 归一 |ln| 中位 {st.median(map(abs, v)):.3f};'
                  f'深度≥2 n={len(vd)} |ln| 中位 {st.median(map(abs, vd)):.3f}(答六复算口径)、'
                  f'超线 {sum(abs(x) > LINE for x in v)};原始(全档) |ln| 中位 {st.median(map(abs, vr)):.3f}')

    # ---------- 4. 每 bin 实测比对预测 ----------
    print('\n== 4. 每 bin 实测比 ÷ 预测比(答五 §三.4 表的实测版;实测=该 bin 归上发射的 12 轮中位之和)')
    idx = {(cl['mat'], cl['arm'], cl['kern'], cl['bin']): cl for cl in A}
    tot = collections.defaultdict(float)
    tpred = collections.defaultdict(float)
    for cl in A:
        if cl['pr']['That_post_norm_us'] is None:
            continue
        tot[(cl['mat'], cl['bin'], cl['arm'])] += cl['dur']
        tpred[(cl['mat'], cl['bin'], cl['arm'])] += cl['pr']['That_post_norm_us']
    print('   阵            bin  实测nog÷off  预测归一  预测原始  实测def÷off  预测def归一   ln(nog)')
    for (m, b) in sorted(set((m_, b_) for m_, b_, _ in tot)):
        o, d, g_ = tot.get((m, b, 'off')), tot.get((m, b, 'def')), tot.get((m, b, 'nogate'))
        po, pd, pg = tpred.get((m, b, 'off')), tpred.get((m, b, 'def')), tpred.get((m, b, 'nogate'))
        if not o or not g_ or not po or not pg:
            continue
        print(f'   {m:<13} {b:>3}   {g_/o:>9.3f}   {pg/po:>7.3f}          '
              f'{(d/o) if d else float("nan"):>9.3f}   {(pd/po) if pd else float("nan"):>8.3f}   '
              f'{math.log((pg/po)/(g_/o)):+.3f}')

    # ---------- 5. MX4 +27% 复现 + A/A ----------
    print('\n== 5. MX4 bin8 过门组同行号两遍式 Σ周期 nogate÷def(+27% 复现);各组 rep1÷rep2 A/A')
    # 过门组行号 = def 臂 bkid=8 且 bit63 的行;去 nogate 臂取同一批行号(同行同核)
    for rep in (1, 2):
        d1 = RT[('MX4_split', 'def')][rep - 1]
        g1 = RT[('MX4_split', 'nogate')][rep - 1]
        o1 = RT[('MX4_split', 'off')][rep - 1]
        ti = [i for i, (bk, k, c) in enumerate(d1) if bk == 8 and k]
        sd = sum(d1[i][2] for i in ti if d1[i][2] > 0)
        sg = sum(g1[i][2] for i in ti if g1[i][2] > 0)
        si = [i for i, (bk, k, c) in enumerate(d1) if bk == 8 and not k]
        so = sum(o1[i][2] for i in si if o1[i][2] > 0)
        sh = sum(d1[i][2] for i in si if d1[i][2] > 0)
        print(f'   rep{rep}:过门 {len(ti)} 行 两遍式 Σ nogate {sg/1e6:.2f} M ÷ def {sd/1e6:.2f} M = {sg/sd:.3f};'
              f'不过门 {len(si)} 行 哈希 Σ off {so/1e6:.2f} M ÷ def {sh/1e6:.2f} M = {so/sh:.3f}')
    print('   各 (阵,臂,bin,核) 组 Σ周期 rep1÷rep2(|ln|,零周期行不计):')
    vals = []
    for (m, a), (r1, r2) in sorted(RT.items()):
        for kern in ('hash', 'bm2'):
            for b in (4, 5, 7, 8, 9):
                s1 = sum(c for bk, k, c in r1 if bk == b and (k == (kern == 'bm2')) and c > 0)
                s2 = sum(c for bk, k, c in r2 if bk == b and (k == (kern == 'bm2')) and c > 0)
                if s1 > 0 and s2 > 0:
                    vals.append(abs(math.log(s1 / s2)))
    if vals:
        print(f'   n={len(vals)},|ln| 中位 {st.median(vals):.4f},最大 {max(vals):.4f}')


if __name__ == '__main__':
    main()
