#!/usr/bin/env python3
"""s2_recheck.py —— 答(九):S2+T 读数由库内件重算(只读 csv 与 .rt.gz;不运行项目程序)。
用法:python3 -I s2_recheck.py <repo_root>
输入:compare/batch437/{s2_predict,s2_launches,mx1card_launches,mx_launches,n1_launches,n1_predict_launch,
      n1_judge_clusters}.csv、mx_cross.txt、data/synth_v3/cells.csv、reference/s2/synv3_S2_b*_512.off.1.rt.gz。
1. 归簇:每个 (文件, 核, grid, 块宽) 7 次,去掉最早的一次取 6 次的中位;与"按 start 排序去掉前 1/7"是否同一批;
2. 归到预测行;SMEM 核块数;
3. 分档读数(含 / 不含 avg_product ≤ 64 的格;文件名末位 1、2 分开);深度 ≥ 2 逐深度;
4. 两件之差、下界两支、自检 1;
5. κ̂ 逐深度;
6. 旧 S 对照的 S2 一侧;
7. 四张发射表里找 91 @ 128;
8. 卡 1 的 MX 发射表对 mx_cross.txt 的卡 1 一列;
9. N1 的真阵发射里落在"整数倍深度且行近乎等长"的个数。
"""
import collections, csv, gzip, math, statistics as st, sys

root = sys.argv[1]
B437 = f'{root}/compare/batch437'
NSM, F0, T0, KAP, LINE = 114, 1.77, 1.8, 0.5, 0.10
RSV, SMEM_SM = 1024, 233472
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
MASK = (1 << 63) - 1
med = lambda v: st.median(list(v))

# avg_product = naggr × a_len × L ÷ (span + 1024 + naggr);≤ 64 的格 est = flop(K:5726)
AVGP = {}
for r in csv.DictReader(open(f'{root}/data/synth_v3/cells.csv')):
    if r['tag'].startswith(('S2_', 'T_')):
        AVGP['synv3_' + r['tag']] = int(r['naggr']) * int(r['a_len']) * int(r['L']) / (int(r['span']) + 1024 + int(r['naggr']))
GATE = {c for c, v in AVGP.items() if v <= 64}
print(f'[0] cells.csv 里 S2 / T 格 {len(AVGP)};avg_product ≤ 64 的 {len(GATE)} 格:'
      + '、'.join(f'{c[6:]} {AVGP[c]:.1f}' for c in sorted(GATE)) + f';其余最小 {min(v for c, v in AVGP.items() if c not in GATE):.1f}')

pred = {}
for r in csv.DictReader(open(f'{B437}/s2_predict.csv')):
    for k in ('bin', 'n', 'grid', 'Sc', 'MXc', 'B_own'):
        r[k] = int(r[k])
    r['That'] = float(r['That_post_norm_us'])
    pred[(r['mat'], r['arm'], r['bin'], r['kern'])] = r

# 1. 归簇
F = collections.defaultdict(list)
with open(f'{B437}/s2_launches.csv') as f:
    for r in csv.DictReader(f):
        F[(r['mat'], r['arm'])].append((int(r['start_ns']), r['name'], int(r['grid']), int(r['block']), int(r['dur_ns']),
                                        int(r['smem_static']) + int(r['smem_dynamic']), int(r['smem_exec'])))
C = {}
n_files = n7 = same_as_b = 0
for (m, a), rows in F.items():
    rows.sort()
    n_files += 1
    n = len(rows) // 7
    n7 += (len(rows) % 7 == 0)
    g = collections.defaultdict(list)
    gb = collections.defaultdict(list)
    for i, r in enumerate(rows):
        if r[1] in KNAME:
            g[(r[1], r[2], r[3])].append(r)
            if i >= n:
                gb[(r[1], r[2], r[3])].append(r)
    for k, v in g.items():
        C[(m, a) + k] = v
        same_as_b += (v[1:] == gb[k])
print(f'[1] s2_launches.csv:文件 {n_files}(行数是 7 的倍数的 {n7}),HH 簇 {len(C)};每簇 7 次的 {sum(len(v) == 7 for v in C.values())};'
      f'"去掉最早一次"与"去掉前 1/7"取到同一批 6 次的 {same_as_b}')

# 2. 归到预测行
A = []
unmatched = 0
bdiff = []
for (m, a, name, grid, blk), v in sorted(C.items()):
    kern = KNAME[name]
    cand = [b for b in BW2BINS.get(blk, ()) if (m, a, b, kern) in pred and pred[(m, a, b, kern)]['grid'] == grid]
    if len(cand) != 1 or len(v) != 7:
        unmatched += 1
        continue
    pr = pred[(m, a, cand[0], kern)]
    ds = sorted(x[4] / 1e3 for x in v[1:])
    dur = med(ds)
    sd = sorted(set(x[5] for x in v)); ex = sorted(set(x[6] for x in v))
    Bs = min(2048 // blk, SMEM_SM // (sd[0] + RSV))
    if len(sd) > 1 or Bs != pr['B_own']:
        bdiff.append((m, a, kern, cand[0], sd, Bs, pr['B_own']))
    slots = NSM * pr['B_own']
    A.append(dict(mat=m, cell=m.rsplit('.', 1)[0], seed=m.rsplit('.', 1)[1], arm=a, kern=kern, bin=cand[0], grid=grid, dur=dur,
                  spread=(ds[-1] - ds[0]) / dur, d=grid / slots, slots=slots, Sc=pr['Sc'], MXc=pr['MXc'], n=pr['n'],
                  ln=math.log(pr['That'] / dur), exviol=pr['B_own'] * (sd[0] + RSV) > ex[0]))
print(f'[2] 归到预测行的簇 {len(A)}(归不上 {unmatched});预测表里没有对上簇的行 {len(pred) - len(A)}')
print(f'    SMEM:块数 = min(2048 ÷ 块宽, ⌊233472 ÷ (static + dynamic + 1024)⌋) 与预测表 B_own 不同的 {len(bdiff)} 簇;'
      f'B × (需求 + 1024) 超过 executed 的 {sum(x["exviol"] for x in A)} 簇')
for x in bdiff[:10]:
    print('     ', x)

# 3. 分档
def band(pool, kern, sel):
    return [x['ln'] for x in pool if x['kern'] == kern and sel(x)]


def show(tag, v):
    if not v:
        return f'{tag}: n=0'
    return f'{tag}: n={len(v)} ln 中位 {med(v):+.4f} |ln| 中位 {med(map(abs, v)):.4f} 超线 {sum(abs(t) > LINE for t in v)}'


isint = lambda x: abs(x['d'] - round(x['d'])) < .01
BANDS = (('深度≥2', lambda x: x['d'] >= 2),
         ('  2–4 整数倍', lambda x: 2 <= x['d'] < 4 and isint(x)),
         ('  2–4 非整数倍', lambda x: 2 <= x['d'] < 4 and not isint(x)),
         ('  ≥4', lambda x: x['d'] >= 4),
         ('1–2', lambda x: 1 < x['d'] < 2),
         ('≤1', lambda x: x['d'] <= 1))
ok = [x for x in A if x['cell'] not in GATE]
POOLS = (('不含 avg_product ≤ 64 的格', ok), ('含', A),
         ('不含,文件名末位 1(.rt 与 nsys 同为 seed 0)', [x for x in ok if x['seed'] == 's0']),
         ('不含,文件名末位 2(.rt 是 seed 0 的第 2 遍,nsys 是 seed 1)', [x for x in ok if x['seed'] == 's1']),
         ('不含,去掉自检 1 超线的簇', [x for x in ok if not (x['spread'] > 0.05 and x['dur'] >= 50)]))
print('[3] 分档 ln(T̂ ÷ 时长),线 0.10 压在深度 ≥ 2 整档的 |ln| 中位:')
for lab, pool in POOLS:
    print(f'  —— {lab}:{len(pool)} 簇')
    for kern in ('hash', 'bm2'):
        for tag, sel in BANDS:
            print('     ' + show(f'{kern:4s} {tag}', band(pool, kern, sel)))
print('    深度 ≥ 2 逐深度(不含;* = 整数倍);"整波" = T_launch + ⌈深度⌉ × 平均 c ÷ f,只作对照,不是候选式:')
for kern in ('hash', 'bm2'):
    by = collections.defaultdict(list)
    for x in ok:
        if x['kern'] == kern and x['d'] >= 2:
            by[round(x['d'], 2)].append(x)
    for d in sorted(by):
        v = [x['ln'] for x in by[d]]
        sk = [x['MXc'] / (x['Sc'] / x['n']) for x in by[d]]
        wv = [math.log((T0 + math.ceil(x['d'] - 1e-9) * (x['Sc'] / x['n']) / F0 / 1e3) / x['dur']) for x in by[d]]
        print(f'     {kern:4s} 深度 {d:6.2f}{"*" if isint(by[d][0]) else " "}: n={len(v):>2} ln 中位 {med(v):+.4f}(范围 {min(v):+.3f}~{max(v):+.3f})超线 {sum(abs(t) > LINE for t in v)};'
              f'max c ÷ 平均 c {min(sk):.2f}–{max(sk):.2f};整波 ln 中位 {med(wv):+.3f}')
tr = [x for x in ok if 1 < x['d'] < 4]
sk = [x['MXc'] / (x['Sc'] / x['n']) for x in tr]
print(f'    1 < 深度 < 4 的 {len(tr)} 簇:max c ÷ 平均 c {min(sk):.2f}–{max(sk):.2f}(中位 {med(sk):.2f})')
ni = [x['ln'] for x in tr if not isint(x)]
ii = [x['ln'] for x in tr if isint(x)]
print('    ' + show('1 < 深度 < 4 非整数倍(两核合计)', ni))
print('    ' + show('1 < 深度 < 4 整数倍(两核合计)', ii))
for x in tr:
    if not isint(x) and abs(x['ln']) > LINE:
        kap = ((x['dur'] - T0) * F0 * 1e3 - x['Sc'] / x['slots']) / x['MXc']
        print(f'      非整数倍里超线:{x["mat"][6:]} {x["arm"]} {x["kern"]} b{x["bin"]} 深度 {x["d"]:.2f} 每 SM {x["slots"] // NSM} 块 ln {x["ln"]:+.3f} κ̂ {kap:+.3f}')

# 4. 两件之差、下界、自检 1
pair = collections.defaultdict(dict)
for x in ok:
    pair[(x['cell'], x['arm'], x['kern'], x['bin'])][x['seed']] = x
P = [v for v in pair.values() if len(v) == 2]
print(f'[4] 同 (格, 臂, 核, bin) 的两件 {len(P)} 对:ln 之差 |Δ| 中位 {med(abs(v["s0"]["ln"] - v["s1"]["ln"]) for v in P):.4f};'
      f'时长之比 |ln| 中位 {med(abs(math.log(v["s1"]["dur"] / v["s0"]["dur"])) for v in P):.4f}、最大 {max(abs(math.log(v["s1"]["dur"] / v["s0"]["dur"])) for v in P):.4f};'
      f'T̂ 之比 |ln| 中位 {med(abs(math.log(pred[(v["s1"]["mat"], v["s1"]["arm"], v["s1"]["bin"], v["s1"]["kern"])]["That"] / pred[(v["s0"]["mat"], v["s0"]["arm"], v["s0"]["bin"], v["s0"]["kern"])]["That"])) for v in P):.4f}')
big = [v for v in P if v['s0']['d'] >= 2]
print(f'    其中深度 ≥ 2 的 {len(big)} 对:时长之比 |ln| 中位 {med(abs(math.log(v["s1"]["dur"] / v["s0"]["dur"])) for v in big):.4f}、最大 {max(abs(math.log(v["s1"]["dur"] / v["s0"]["dur"])) for v in big):.4f}')
for v in sorted(P, key=lambda v: -abs(math.log(v['s1']['dur'] / v['s0']['dur'])))[:5]:
    x = v['s0']
    print(f'      时长差最大:{x["cell"][6:]} {x["arm"]} {x["kern"]} b{x["bin"]} 深度 {x["d"]:.2f}:{v["s0"]["dur"]:.0f} 对 {v["s1"]["dur"]:.0f} µs,ln {math.log(v["s1"]["dur"] / v["s0"]["dur"]):+.3f}')
fh = [x for x in ok if x['Sc'] / x['slots'] + KAP * x['MXc'] < x['MXc']]
fb = [x for x in fh if x['grid'] > x['slots']]
fs = [x for x in fh if x['grid'] <= x['slots']]
print(f'    下界:Σc ÷ 槽数 + 0.5·max c < max c 的 {len(fh)} 簇;其中 grid > 槽数 {len(fb)},grid ≤ 槽数 {len(fs)}(|ln| 最大 {max(abs(x["ln"]) for x in fs):.3f})')
print(f'    grid ≤ 槽数(走 T_launch + max c ÷ f)的全部 {sum(x["grid"] <= x["slots"] for x in ok)} 簇;grid > 槽数的簇里 max c ÷ (Σc ÷ 槽数) 最大 {max(x["MXc"] / (x["Sc"] / x["slots"]) for x in ok if x["grid"] > x["slots"]):.2f}(超过 2 下界才起作用)')
n1 = [x for x in ok if x['spread'] > 0.05 and x['dur'] >= 50]
print(f'    自检 1(6 个热轮极差 ÷ 中位 > 5% 且时长 ≥ 50 µs)超线 {len(n1)} 簇:')
for x in n1:
    print(f'      {x["mat"][6:]} {x["arm"]} {x["kern"]} b{x["bin"]} 深度 {x["d"]:.2f} 时长 {x["dur"]:.0f} µs 极差 {x["spread"] * 100:.1f}% ln {x["ln"]:+.3f}')
sp = collections.defaultdict(list)
for x in ok:
    if x['dur'] >= 50:
        sp[(x['arm'], x['kern'])].append(x['spread'])
print('    极差中位(时长 ≥ 50 µs):' + ';'.join(f'{a}/{k} {med(v) * 100:.1f}%(n={len(v)},超 5% 的 {sum(t > 0.05 for t in v)})' for (a, k), v in sorted(sp.items())))

# 5. κ̂ 逐深度
print('[5] κ̂ = [(时长 − T_launch)·f − Σc ÷ 槽数] ÷ max c,1 < 深度 ≤ 4(不含 avg_product ≤ 64 的格,不加别的筛选):')
by = collections.defaultdict(list)
for x in ok:
    if 1 < x['d'] <= 4:
        by[round(x['d'], 2)].append(((x['dur'] - T0) * F0 * 1e3 - x['Sc'] / x['slots']) / x['MXc'])
for d in sorted(by):
    v = by[d]
    print(f'     深度 {d:.2f}: n={len(v):>2} 中位 {med(v):+.3f}(范围 {min(v):+.3f}~{max(v):+.3f})')
allk = [k for v in by.values() for k in v]
ik = [k for d, v in by.items() for k in v if abs(d - round(d)) < .01]
nk = [k for d, v in by.items() for k in v if abs(d - round(d)) >= .01]
print(f'     合计 n={len(allk)} 中位 {med(allk):+.3f};整数倍深度 n={len(ik)} 中位 {med(ik):+.3f};非整数倍 n={len(nk)} 中位 {med(nk):+.3f}(范围 {min(nk):+.3f}~{max(nk):+.3f})')

# 6. 旧 S 对照的 S2 一侧
print('[6] S2_b*_512 off 臂第 1 件的靶行(周期 > 0 的行)平均周期:')
for b in (4, 5, 7, 8, 9):
    cs = []; bk = collections.Counter()
    with gzip.open(f'{root}/reference/s2/synv3_S2_b{b}_512.off.1.rt.gz', 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6]) & MASK
            if c > 0:
                cs.append(c); bk[int(q[8])] += 1
    print(f'     bin{b}: n={len(cs)} 平均 {sum(cs) / len(cs):.0f} 周期/行,bkid {dict(bk)}')

# 7. 91 @ 128
print('[7] 四张发射表里 grid = 91 且块宽 = 128 的发射:')
for fn in ('s2_launches.csv', 'mx1card_launches.csv', 'mx_launches.csv', 'n1_launches.csv'):
    tot = hit = hh91 = 0
    b464 = collections.Counter()
    with open(f'{B437}/{fn}') as f:
        for r in csv.DictReader(f):
            tot += 1
            if r['grid'] == '91' and r['block'] == '128':
                hit += 1
            if r['grid'] == '91' and r['name'] in KNAME:
                hh91 += 1
            if r['mat'].startswith('synv3_S2_b4_64') and r['name'] in KNAME:
                b464[(r['mat'][6:], r['arm'], r['name'], r['grid'], r['block'])] += 1
    print(f'     {fn}: {tot} 条;91 @ 128 的 {hit} 条;grid = 91 的 HH 发射 {hh91} 条')
    for k, v in sorted(b464.items()):
        print(f'        {k} × {v}')

# 8. 卡 1 的 MX 发射表对 mx_cross.txt 的卡 1 一列
import re
rows = []
for line in open(f'{B437}/mx_cross.txt'):
    m = re.match(r'\s+(\S+)\s+(\S+)\s+(\S+)\s+grid\s+(\d+): 卡1\s+([\d.]+) / 卡0\s+([\d.]+)\s+ln ([+-][\d.]+)', line)
    if m:
        rows.append((m[1], m[2], m[3], int(m[4]), float(m[5]), float(m[6])))
def cl_med(fn):
    Pf = collections.defaultdict(list)
    with open(f'{B437}/{fn}') as f:
        for r in csv.DictReader(f):
            Pf[(r['mat'].replace('synv3_', ''), r['arm'], r['cyc'])].append(r)
    Cc = collections.defaultdict(list)
    for (m, a, c), v in Pf.items():
        v.sort(key=lambda r: int(r['start_ns']))
        n = len(v) // 7
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] in KNAME:
                    k = (m, a, KNAME[r['name']], int(r['grid']), int(r['block']))
                    Cc[k + (seen[k],)].append(int(r['dur_ns']) / 1e3); seen[k] += 1
    out = {}
    for k, ds in Cc.items():
        if len(ds) == 12:
            out[k] = st.median(ds)
    return out
c1 = cl_med('mx1card_launches.csv'); c0 = cl_med('mx_launches.csv')
miss = 0
for r in rows:
    if not any(abs(round(v, 1) - r[4]) <= 0.051 for k, v in c1.items() if k[:4] == (r[0], r[1], r[2], r[3])):
        miss += 1
both = sorted(set(c1) & set(c0))
ln = [math.log(c1[k] / c0[k]) for k in both]
print(f'[8] mx1card_launches.csv:HH 簇(2 进程 × 6 热轮)共 {len(c1)};mx_cross.txt 的卡 1 一列 {len(rows)} 行里对不上的 {miss} 行;'
      f'由两张发射表重算的卡 1 ÷ 卡 0:{len(both)} 簇 ln 中位 {med(ln):+.4f}、|ln| 中位 {med(map(abs, ln)):.4f}、范围 {min(ln):+.4f}~{max(ln):+.4f}')

# 9. N1 的真阵发射里,落在"整数倍深度且行近乎等长"的有几个
rows = list(csv.DictReader(open(f'{B437}/n1_predict_launch.csv')))
jc = {(r['mat'], r['arm'], r['kern'], r['bin']): r for r in csv.DictReader(open(f'{B437}/n1_judge_clusters.csv'))}
tr = []
for r in rows:
    j = jc.get((r['mat'], r['arm'], r['kern'], r['bin']))
    Bn = int(j['B_own']) if j else int(r['B_own'])
    d = int(r['grid']) / (NSM * Bn)
    if 1 < d <= 6.05:
        tr.append((d, int(r['MXc']) / (int(r['Sc']) / int(r['n']))))
sk = sorted(s for _, s in tr)
print(f'[9] N1 的 {len(rows)} 个发射里 1 < 深度 ≤ 6 的 {len(tr)} 个:max c ÷ 平均 c 最小 {sk[0]:.2f}、中位 {sk[len(sk) // 2]:.2f}、最大 {sk[-1]:.2f};'
      f'小于 1.3 的 {sum(s < 1.3 for s in sk)} 个;其中深度离整数不到 0.05 的 {sum(1 for d, s in tr if s < 1.3 and abs(d - round(d)) < 0.05)} 个')
