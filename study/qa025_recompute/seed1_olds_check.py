#!/usr/bin/env python3
"""seed1_olds_check.py —— 答(十):序报⑦(4607e76)的核对(只读库内 csv 与 .rt / .rt.gz;不运行项目程序)。
用法:python3 -I seed1_olds_check.py <repo_root>
1. 旧 S 对照:reference/s2/old_S 的 4 件 .rt 对 reference/s2 的 S2_b*_512.off.1.rt.gz;
2. seed 1 的 .rt(reference/s2/seed1,6 件)对 seed 0 的两遍:结构列、行周期;
3. 用 seed 1 自己的周期重算 T̂,对 seed 1 的时长(s2_launches.csv 的 .s1);
4. 塌陷格规则的两种 n 的写法;
5. s2_judge_readings.txt 里换了口径的几行(两件之差、下界、κ̂)分含 / 不含塌陷格重算;
6. n1_judge_readings.txt 变了的三个数:由 n1_judge_clusters.csv 的列分别按有 / 无 max c 下界重算;
7. 两个种子的发射时长之比,逐格;
8. DISPATCH_MODEL 的标签阵(mrg3_labels.csv)对 428 清单。
"""
import collections, csv, gzip, math, os, statistics as st, sys

root = sys.argv[1]
B437 = f'{root}/compare/batch437'
S2 = f'{root}/reference/s2'
NSM, F0, T0, KAP, LINE = 114, 1.77, 1.8, 0.5, 0.10
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
MASK = (1 << 63) - 1
med = lambda v: st.median(list(v))


def rows(p):
    """.rt 一行:行号 nnzA flop est span ov 周期(最高位 = 两遍式核) nnzC bkid"""
    out = []
    op = gzip.open if p.endswith('.gz') else open
    with op(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            out.append((int(q[1]), int(q[2]), int(q[3]), int(q[4]), int(q[5]), c & MASK, c >> 63, int(q[7]), int(q[8])))
    return out


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


# ---------- 1. 旧 S ----------
print('[1] 旧 S(reference/s2/old_S,off 臂)对 S2_b*_512(off 臂第 1 件):靶行平均周期')
for b in (5, 7, 8, 9):
    old = rows(f'{S2}/old_S/synv3_S_b{b}s.off.1.rt.gz')
    new = rows(f'{S2}/synv3_S2_b{b}_512.off.1.rt.gz')
    head = open(f'{S2}/old_S/synv3_S_b{b}s.off.1.log', errors='replace').readline().strip()
    tg = [r for r in old[1024:1536] if r[5] > 0]
    o = sum(r[5] for r in tg) / len(tg)
    nt = [r for r in new if r[5] > 0]
    n_ = sum(r[5] for r in nt) / len(nt)
    allb = [r for r in old if r[5] > 0 and r[8] == b]
    oth = collections.Counter(r[8] for r in old if r[5] > 0)
    print(f'    bin{b}: 旧 S 行号 1024–1535 里周期 > 0 的 {len(tg)} 行(bkid {dict(collections.Counter(r[8] for r in tg))},两遍式核的 {sum(r[6] for r in tg)})'
          f'平均 {o:.0f};S2 {len(nt)} 行平均 {n_:.0f};比 {o / n_:.3f}')
    print(f'          旧 S 全件周期 > 0 的行按 bkid:{dict(sorted(oth.items()))};bkid = {b} 的 {len(allb)} 行平均 {sum(r[5] for r in allb) / len(allb):.0f}')
    print(f'          靶行的 flop 中位:旧 S {med(r[1] for r in tg):.0f} / S2 {med(r[1] for r in nt):.0f};est:{med(r[2] for r in tg):.0f} / {med(r[2] for r in nt):.0f};'
          f'nnzC:{med(r[7] for r in tg):.0f} / {med(r[7] for r in nt):.0f};nnzA:{med(r[0] for r in tg):.0f} / {med(r[0] for r in nt):.0f}')
    print(f'          log 首行:{head[:150]}')

# ---------- 2. seed 1 的 .rt ----------
print('\n[2] seed 1 的 .rt 对 seed 0 的两遍(每 (bkid, 核) 的行数、Σ周期、max 周期)')
CELLS = ('synv3_S2_b4_32768', 'synv3_T_b4_4788')
ARMS = ('off', 'def', 'nogate')
S1 = {}
for c in CELLS:
    for a in ARMS:
        r0a = rows(f'{S2}/{c}.{a}.1.rt.gz'); r0b = rows(f'{S2}/{c}.{a}.2.rt.gz'); r1 = rows(f'{S2}/seed1/{c}.{a}.seed1.rt.gz')
        head = open(f'{S2}/seed1/{c}.{a}.seed1.log', errors='replace').read(4000)
        mtx = [l.split('read_matrix_market:')[1].strip() for l in head.splitlines() if 'read_matrix_market:' in l][0]
        print(f'  {c[6:]} {a}: 行数 {len(r0a)} / {len(r0b)} / {len(r1)};seed 1 件读入 {os.path.basename(mtx)}')
        def grp(rs):
            g = {}
            for r in rs:
                if r[8] not in BH:
                    continue
                x = g.setdefault((r[8], r[6]), [0, 0, 0, 0])
                if r[5] == 0:
                    x[3] += 1
                else:
                    x[0] += 1; x[1] += r[5]; x[2] = max(x[2], r[5])
            return g
        g0a, g0b, g1 = grp(r0a), grp(r0b), grp(r1)
        for k in sorted(set(g0a) | set(g1)):
            x0, x0b, x1 = g0a.get(k), g0b.get(k), g1.get(k)
            if not x0 or not x1:
                print(f'      bkid {k[0]} {"bm2" if k[1] else "hash"}: seed 0 {x0} / seed 1 {x1}  —— 只有一侧有')
                continue
            print(f'      bkid {k[0]} {"bm2 " if k[1] else "hash"}: 行 {x0[0]} / {x1[0]};Σ周期 seed1 ÷ seed0 第 1 遍 {x1[1] / x0[1]:.4f};'
                  f'seed0 第 2 遍 ÷ 第 1 遍 {x0b[1] / x0[1]:.4f};max 周期之比 {x1[2] / x0[2]:.4f}')
            S1[(c, a, k[0], 'bm2' if k[1] else 'hash')] = dict(n=x1[0], grid=x1[0] + x1[3], Sc=x1[1], MXc=x1[2],
                                                               Sc0=x0[1], MXc0=x0[2], grid0=x0[0] + x0[3])
        # 结构列:靶行(周期 > 0 且 bkid 在表内)
        t0 = [r for r in r0a if r[5] > 0 and r[8] in BH]; t1 = [r for r in r1 if r[5] > 0 and r[8] in BH]
        names = ('nnzA', 'flop', 'est', 'span', 'ov', 'nnzC')
        idx = (0, 1, 2, 3, 4, 7)
        print('      靶行结构列的平均(seed 0 / seed 1):' + ';'.join(f'{nm} {sum(r[i] for r in t0) / len(t0):.1f} / {sum(r[i] for r in t1) / len(t1):.1f}' for nm, i in zip(names, idx)))
        if a == 'off':
            # 逐行周期之比的分布(行号对齐只是位置对齐,两个种子不是同一行)
            c0 = sorted(r[5] for r in t0); c1 = sorted(r[5] for r in t1)
            qs = (0.05, 0.25, 0.5, 0.75, 0.95)
            print('      行周期分位(seed 0 → seed 1):' + ';'.join(f'{int(q * 100)}% {c0[int(q * len(c0))]} → {c1[int(q * len(c1))]}' for q in qs))
            # 周期按 nnzC 分组:同一 nnzC 下两种子的平均周期
            by0 = collections.defaultdict(list); by1 = collections.defaultdict(list)
            for r in t0: by0[r[7]].append(r[5])
            for r in t1: by1[r[7]].append(r[5])
            common = sorted(set(by0) & set(by1), key=lambda k: -(len(by0[k]) + len(by1[k])))[:6]
            print('      同一 nnzC 下的平均周期(行数最多的几个 nnzC):' + ';'.join(
                f'nnzC {k}: {sum(by0[k]) / len(by0[k]):.0f}({len(by0[k])} 行)/ {sum(by1[k]) / len(by1[k]):.0f}({len(by1[k])} 行)' for k in common))
            print(f'      nnzC 的不同取值:seed 0 {len(by0)} 个({min(by0)}–{max(by0)}),seed 1 {len(by1)} 个({min(by1)}–{max(by1)});'
                  f'est 的不同取值:seed 0 {sorted(collections.Counter(r[2] for r in t0).items())[:4]},seed 1 {sorted(collections.Counter(r[2] for r in t1).items())[:4]}')

# ---------- 3. seed 1 自己的周期算 T̂,对 seed 1 的时长 ----------
print('\n[3] 两格 .s1 行:表里的 T̂(seed 0 第 2 遍的周期)与用 seed 1 的周期重算的 T̂,对 seed 1 的时长')
pred = {}
for r in csv.DictReader(open(f'{B437}/s2_predict.csv')):
    pred[(r['mat'], r['arm'], int(r['bin']), r['kern'])] = r
F = collections.defaultdict(list)
with open(f'{B437}/s2_launches.csv') as f:
    for r in csv.DictReader(f):
        if r['name'] in KNAME:
            F[(r['mat'], r['arm'], KNAME[r['name']], int(r['grid']), int(r['block']))].append((int(r['start_ns']), int(r['dur_ns']) / 1e3))
DUR = {}
for k, v in F.items():
    v.sort()
    if len(v) == 7:
        DUR[k] = med(d for _, d in v[1:])
lt_old, lt_new = [], []
for (c, a, b, kern), x in sorted(S1.items()):
    Bn = BM[b] if kern == 'bm2' else BH[b]
    blk = [w for w, bs in BW2BINS.items() if b in bs][0]
    d1 = DUR.get((c + '.s1', a, kern, x['grid'], blk)); d0 = DUR.get((c + '.s0', a, kern, x['grid0'], blk))
    p1 = pred.get((c + '.s1', a, b, kern)); p0 = pred.get((c + '.s0', a, b, kern))
    if d1 is None or p1 is None:
        print(f'  {c[6:]} {a} {kern} b{b}: 对不上(grid seed1 {x["grid"]},seed0 {x["grid0"]})')
        continue
    t_new = that_post(x['grid'], x['Sc'], x['MXc'], Bn)
    t_tab = float(p1['That_post_norm_us'])
    lo, ln_ = math.log(t_tab / d1), math.log(t_new / d1)
    lt_old.append((kern, lo)); lt_new.append((kern, ln_))
    print(f'  {c[6:]} {a} {kern} b{b} 深度 {x["grid"] / (NSM * Bn):.2f}: 时长 seed0 {d0:.1f} / seed1 {d1:.1f} µs(ln {math.log(d1 / d0):+.3f});'
          f'Σc 之比 {x["Sc"] / x["Sc0"]:.3f};.s0 行 ln {math.log(float(p0["That_post_norm_us"]) / d0):+.3f};'
          f'.s1 行:表 {t_tab:.1f} µs ln {lo:+.3f} → seed 1 周期 {t_new:.1f} µs ln {ln_:+.3f}')
for kern in ('hash', 'bm2'):
    a_ = [abs(v) for k, v in lt_old if k == kern]; b_ = [abs(v) for k, v in lt_new if k == kern]
    print(f'  {kern}: {len(a_)} 簇 |ln| 最大 {max(a_):.3f} → {max(b_):.3f},中位 {med(a_):.3f} → {med(b_):.3f}')

# ---------- 4. 塌陷格规则 ----------
print('\n[4] avg_product = naggr × a_len × L ÷ n,n 的两种写法')
cells = [r for r in csv.DictReader(open(f'{root}/data/synth_v3/cells.csv')) if r['tag'].startswith(('S2_', 'T_'))]
for lab, nf in (('n = span + 1024 + naggr(答九)', lambda al, w, na: w + 1024 + na),
                ('n = span + max(2·a_len, 1024) + naggr(s2_judge.py)', lambda al, w, na: w + max(2 * al, 1024) + na)):
    v = {r['tag']: int(r['naggr']) * int(r['a_len']) * int(r['L']) / nf(int(r['a_len']), int(r['span']), int(r['naggr'])) for r in cells}
    g = sorted(t for t, x in v.items() if x <= 64)
    print(f'  {lab}: {len(v)} 格里 ≤ 64 的 {len(g)} 格 {g};其余最小 {min(x for x in v.values() if x > 64):.1f}')
print(f'  a_len 的取值:{sorted(set(int(r["a_len"]) for r in cells))}(2·a_len ≤ 1024 时两种写法相同)')
# 对 log 里的行数与 avg_product
import glob, re
bad = tot = 0
for r in cells:
    p = f'{S2}/synv3_{r["tag"]}.off.1.log'
    if not os.path.exists(p):
        continue
    txt = open(p, errors='replace').read(6000)
    m = re.search(r'read done: (\d+) x', txt); m2 = re.search(r'avg_product=([\d.]+) \(total_flop=(\d+)\)', txt)
    if not m or not m2:
        continue
    tot += 1
    n = int(r['span']) + max(2 * int(r['a_len']), 1024) + int(r['naggr'])
    fl = int(r['naggr']) * int(r['a_len']) * int(r['L'])
    if n != int(m[1]) or fl != int(m2[2]):
        bad += 1
        if bad <= 5:
            print(f'    不同:{r["tag"]} n 式 {n} / log {m[1]};flop 式 {fl} / log {m2[2]}(avg_product log {m2[1]})')
print(f'  对 .rt 那一遍 off 臂 log 里的行数与 total_flop:{tot} 格,式子与 log 不同的 {bad} 格')

# ---------- 5. s2_judge_readings.txt 换了口径的几行 ----------
print('\n[5] 两件之差、下界、κ̂:不含 / 含塌陷格')
GATE = {'synv3_' + r['tag'] for r in cells
        if int(r['naggr']) * int(r['a_len']) * int(r['L']) / (int(r['span']) + max(2 * int(r['a_len']), 1024) + int(r['naggr'])) <= 64}
A = []
for (m, a, kern, grid, blk), dur in sorted(DUR.items()):
    cand = [b for b in BW2BINS.get(blk, ()) if (m, a, b, kern) in pred and int(pred[(m, a, b, kern)]['grid']) == grid]
    if len(cand) != 1:
        continue
    pr = pred[(m, a, cand[0], kern)]
    Bn = int(pr['B_own']); sc = int(pr['Sc']); mx = int(pr['MXc'])
    A.append(dict(mat=m, cell=m.rsplit('.', 1)[0], sfx=m.rsplit('.', 1)[1], arm=a, kern=kern, bin=cand[0], grid=grid, dur=dur, slots=NSM * Bn,
                  d=grid / (NSM * Bn), Sc=sc, MXc=mx, ln=math.log(float(pr['That_post_norm_us']) / dur)))
for lab, pool in (('不含', [x for x in A if x['cell'] not in GATE]), ('含', A)):
    pair = collections.defaultdict(list)
    for x in pool:
        pair[(x['cell'], x['arm'], x['kern'], x['bin'], round(x['d'], 2))].append(x['ln'])
    ds = [abs(v[0] - v[1]) for v in pair.values() if len(v) == 2]
    fh = [x for x in pool if x['Sc'] / x['slots'] + KAP * x['MXc'] < x['MXc']]
    by = collections.defaultdict(list)
    for x in pool:
        if 1 < x['d'] <= 4:
            by[round(x['d'], 2)].append(((x['dur'] - T0) * F0 * 1e3 - x['Sc'] / x['slots']) / x['MXc'])
    allk = [k for v in by.values() for k in v]
    print(f'  {lab}塌陷格({len(pool)} 簇):两件之差 {len(ds)} 对 |Δ| 中位 {med(ds):.4f};下界起作用 {len(fh)} 簇(grid > 槽数的 {sum(x["grid"] > x["slots"] for x in fh)});'
          f'κ̂ 深度 2.25 是 n={len(by[2.25])} 中位 {med(by[2.25]):+.3f},合计 n={len(allk)} 中位 {med(allk):+.3f}')
ok = [x for x in A if x['cell'] not in GATE]
isint = lambda x: abs(x['d'] - round(x['d'])) < .01
print('  读数件里现在没有的哈希核五行(不含塌陷格):')
for tag, sel in (('2–4 整数倍', lambda x: 2 <= x['d'] < 4 and isint(x)), ('2–4 非整数倍', lambda x: 2 <= x['d'] < 4 and not isint(x)),
                 ('≥4', lambda x: x['d'] >= 4), ('1–2', lambda x: 1 < x['d'] < 2), ('≤1', lambda x: x['d'] <= 1)):
    v = [x['ln'] for x in ok if x['kern'] == 'hash' and sel(x)]
    print(f'    hash {tag}: n={len(v)} ln 中位 {med(v):+.4f} |ln| 中位 {med(map(abs, v)):.4f} 超线 {sum(abs(t) > LINE for t in v)}')

# ---------- 6. N1 读数件变了的三行 ----------
print('\n[6] N1:n1_judge_clusters.csv(76471cb 版)的列,按无 / 有 max c 下界重算')
C = list(csv.DictReader(open(f'{B437}/n1_judge_clusters.csv')))
for lab, floor in (('无下界(76471cb 的读数件)', False), ('有下界(297907d 起的式子)', True)):
    lns = []
    for r in C:
        grid, sc, mx, Bl, dur = int(r['grid']), int(r['Sc']), int(r['MXc']), float(r['B_l']), float(r['dur'])
        if grid <= NSM * Bl:
            t = T0 + mx / F0 / 1e3
        else:
            thr = sc / (NSM * Bl) + KAP * mx
            t = T0 + (max(thr, mx) if floor else thr) / F0 / 1e3
        lns.append((r, math.log(t / dur), grid, Bl, sc, mx))
    hb = [abs(l) for r, l, g, Bl, sc, mx in lns if r['kern'] == 'hash' and g >= 2 * NSM * Bl]
    over = sorted([(r['mat'], r['arm'], r['kern'], r['bin'], round(l, 3)) for r, l, *_ in lns if abs(l) > LINE], key=lambda t: -abs(t[4]))
    print(f'  {lab}: 哈希 grid ≥ 2 × 槽数 {len(hb)} 簇 |ln| 中位 {med(hb):.3f};全部 {len(lns)} 簇 |ln| 中位 {med(abs(l) for _, l, *_ in lns):.3f};超线 {len(over)}:{over}')
    if floor:
        hit = [(r['mat'], r['arm'], r['kern'], r['bin'], g, round(g / (NSM * Bl), 2), round(mx / (sc / (NSM * Bl)), 2), round(l, 3))
               for r, l, g, Bl, sc, mx in lns if g > NSM * Bl and sc / (NSM * Bl) + KAP * mx < mx]
        print(f'  grid > 槽数且下界起作用的 {len(hit)} 簇(阵, 臂, 核, bin, grid, 深度, max c ÷ (Σc ÷ 槽数), ln):')
        for h in hit:
            print('     ', h)

# ---------- 7. 两个种子的时长差:逐格 ----------
print('\n[7] 两个种子的发射时长之比 ln(seed 1 ÷ seed 0),逐格(不含塌陷格;哈希取 off 臂,两遍式取 nogate 臂)')
D = collections.defaultdict(dict)
for x in A:
    if x['cell'] in GATE:
        continue
    if (x['arm'], x['kern']) in (('off', 'hash'), ('nogate', 'bm2')):
        D[(x['cell'], x['bin'], x['kern'])][x['sfx']] = x['dur']
H = {k[:2]: math.log(v['s1'] / v['s0']) for k, v in D.items() if k[2] == 'hash' and len(v) == 2}
Bm = {k[:2]: math.log(v['s1'] / v['s0']) for k, v in D.items() if k[2] == 'bm2' and len(v) == 2}
for lab, V in (('哈希', H), ('两遍式', Bm)):
    a_ = sorted(abs(v) for v in V.values())
    print(f'  {lab}: {len(a_)} 格 |ln| 中位 {med(a_):.4f}、最大 {a_[-1]:.4f};> 0.03 的 {sum(t > 0.03 for t in a_)} 格,> 0.05 的 {sum(t > 0.05 for t in a_)} 格')
    byb = collections.defaultdict(list)
    for (c, b), v in V.items():
        byb[b].append(abs(v))
    print('     逐 bin |ln| 中位 / 最大:' + ';'.join(f'bin{b} {med(v):.3f} / {max(v):.3f}(n={len(v)})' for b, v in sorted(byb.items())))
    for (c, b), v in sorted(V.items(), key=lambda t: -abs(t[1]))[:5]:
        print(f'     {c[6:]} b{b}: {v:+.3f}')
both = sorted(set(H) & set(Bm))
R = {k: Bm[k] - H[k] for k in both}
a_ = sorted(abs(v) for v in R.values())
print(f'  两遍式 ÷ 哈希 的时长比在两个种子之间的变动 |Δln|: {len(a_)} 格 中位 {med(a_):.4f}、最大 {a_[-1]:.4f};> 0.05 的 {sum(t > 0.05 for t in a_)} 格')
for k in sorted(R, key=lambda k: -abs(R[k]))[:4]:
    d = D[(k[0], k[1], 'hash')]; e = D[(k[0], k[1], 'bm2')]
    print(f'     {k[0][6:]} b{k[1]}: 两遍式 ÷ 哈希 seed 0 {e["s0"] / d["s0"]:.3f} → seed 1 {e["s1"] / d["s1"]:.3f}')
flip = [(k[0][6:], k[1], round(D[(k[0], k[1], 'bm2')]['s0'] / D[(k[0], k[1], 'hash')]['s0'], 3), round(D[(k[0], k[1], 'bm2')]['s1'] / D[(k[0], k[1], 'hash')]['s1'], 3))
        for k in both if (D[(k[0], k[1], 'bm2')]['s0'] < D[(k[0], k[1], 'hash')]['s0']) != (D[(k[0], k[1], 'bm2')]['s1'] < D[(k[0], k[1], 'hash')]['s1'])]
print(f'  两个种子下胜者(全哈希 / 全两遍式,单发射时长)不同的 {len(flip)} 格:{flip}')

# ---------- 8. DISPATCH_MODEL 的标签阵对 428 清单 ----------
lab = [r['mat'] for r in csv.DictReader(open(f'{B437}/mrg3_labels.csv'))]
m428 = {r['mat'].strip() for r in csv.DictReader(open(f'{root}/reference/mats_428.csv'))}
dtr = {r['matrix'].strip() for r in csv.DictReader(open(f'{root}/compare/disp_train.csv'))}
print(f'\n[8] compare/batch437/mrg3_labels.csv(c1859d6 入库)的 {len(lab)} 个阵:在 reference/mats_428.csv({len(m428)} 个)里的 {sum(m in m428 for m in lab)} 个,'
      f'在 compare/disp_train.csv({len(dtr)} 个)里的 {sum(m in dtr for m in lab)} 个')
