#!/usr/bin/env python3
"""n3v2_check.py —— 答(十二):序报⑩(2761600)的核对(只读库内 csv 与 .rt.gz;不运行项目程序)。
用法:python3 -I n3v2_check.py <repo_root>
1. r1 的 54 阵:按行号取周期,照 n3_eval.py v2 的定义重算 sumH / sumM / sumG / E_gate / E_best / b / ok,对 n3_eval.csv 逐格;
   选噪线(同一组成两遍逐 bin 取小 ÷ 平均,(阵, bin, 组成) 为单位的中位)及其分布;
2. 同一批数换三种写法:b 取两遍各自的 Σ 口径 E 之差;"÷ 最好的基线"取逐阵最小 / 取固定的全两遍式;池合计与池合计口径的选噪;
3. N1 的 14 阵:逐阵 逐 bin 三选一 ÷ 全两遍式(T̂ / 实测)对 n3_readings.txt;14 阵合计;
   三选一低于全两遍式的 (阵, bin) 里,赢的那一臂与 nogate 臂是不是同一种组成(.rt 的 bit63 逐行);
4. MX 逐阵;
5. 旧 S 四个比值(两侧都读库内 .rt.gz)。
常数同 n3_eval.py。
"""
import collections, csv, gzip, math, re, statistics as st, sys

root = sys.argv[1]
R1, N1, S2, B437 = f'{root}/reference/r1', f'{root}/reference/n1/rt', f'{root}/reference/s2', f'{root}/compare/batch437'
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BUDGET = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}
MASK = (1 << 63) - 1
med = lambda v: st.median(list(v))


def load(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            out.append((int(q[0]), int(q[1]), int(q[2]), int(q[3]), int(q[4]), int(q[8]), c & MASK, c >> 63))
    return out      # 行号 a_len flop est span bkid 周期 标记


def fits(span, b):
    cw = (span + 31) // 32
    return cw > 0 and ((2 * cw + (cw + 31) // 32 + 2) & ~1) <= BUDGET[b]


def that(grid, sc, mx, B):
    if grid <= 0:
        return 0.0
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def two(hc, mc, b):
    return that(len(hc), sum(hc), max(hc, default=0), BH[b]) + that(len(mc), sum(mc), max(mc, default=0), BM[b])


def legacy(o1):
    agg = {}
    for x in o1:
        if x[5] in HT:
            g, t = agg.get(x[5], (0, 0))
            agg[x[5]] = (g + (x[2] if x[4] > BMW[x[5]] * 32 else 0), t + x[2])
    return {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}


# ---------- 1. r1 54 阵 ----------
dense = {l.strip() for l in open(f'{R1}/dense13.txt')}
mats = [l.strip() for l in open(f'{R1}/r1_mats.txt') if l.strip() not in dense]
ref = {r['mat']: r for r in csv.DictReader(open(f'{B437}/n3_eval.csv'))}
T = {}                                   # T[m][b][comp] = [rep1, rep2]
for m in mats:
    O = [load(f'{R1}/{m}.off.{r}.rt.gz') for r in (1, 2)]
    M2 = [load(f'{R1}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
    leg = legacy(O[0])
    T[m] = {}
    for b in HT:
        idx = [i for i, x in enumerate(O[0]) if x[5] == b]
        if not idx:
            continue
        ta = {i: fits(O[0][i][4], b) and b not in leg for i in idx}
        tg = {i: ta[i] and O[0][i][2] * 100 <= FX[b] * HT[b] for i in idx}
        res = {'H': [], 'M': [], 'G': []}
        for r in (0, 1):
            isb = lambda i: M2[r][i][7] and M2[r][i][6] > 0
            res['H'].append(two([O[r][i][6] for i in idx], [], b))
            res['M'].append(two([M2[r][i][6] for i in idx if not (ta[i] and isb(i))], [M2[r][i][6] for i in idx if ta[i] and isb(i)], b))
            res['G'].append(two([O[r][i][6] for i in idx if not (tg[i] and isb(i))], [M2[r][i][6] for i in idx if tg[i] and isb(i)], b))
        T[m][b] = res
mean = lambda v: sum(v) / len(v)
tot = lambda m, c, r=None: sum((mean(x[c]) if r is None else x[c][r]) for x in T[m].values())
orac = lambda m: sum(min(mean(x[c]) for c in 'HMG') for x in T[m].values())
orac_r = lambda m, r: sum(min(x[c][r] for c in 'HMG') for x in T[m].values())
rows = {}
noise = collections.defaultdict(list)
for m in mats:
    sH, sM, sG, sO = tot(m, 'H'), tot(m, 'M'), tot(m, 'G'), orac(m)
    er = [[min(x[c][r] for c in 'HMG') / x['G'][r] for x in T[m].values()] for r in (0, 1)]
    bB = abs(mean(er[0]) - mean(er[1]))                                   # n3_eval.py v2 的 b:逐 bin 比值的平均,两遍之差
    bS = abs(orac_r(m, 0) / tot(m, 'G', 0) - orac_r(m, 1) / tot(m, 'G', 1))   # Σ 口径的 E,两遍之差
    rows[m] = dict(sumH=sH, sumM=sM, sumG=sG, E_gate=sO / sG, E_best=sO / min(sH, sM, sG), b=bB, bS=bS, sO=sO,
                   ok='yes' if round(sO / sG, 4) < 1 - round(bB, 4) else 'no')
    for x in T[m].values():
        for c in 'HMG':
            noise[c].append(min(x[c]) / mean(x[c]))
bad = []
for m in mats:
    r, x = ref.get(m), rows[m]
    if r is None or any(abs(float(r[k]) - x[k]) > t for k, t in (('sumH', .051), ('sumM', .051), ('sumG', .051), ('E_gate', 6e-5), ('E_best', 6e-5), ('b', 6e-5))) or r['ok'] != x['ok']:
        bad.append(m)
allz = noise['H'] + noise['M'] + noise['G']
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
print(f'[1] r1 非 dense {len(mats)} 阵,n3_eval.csv {len(ref)} 行;按行号重算后七列有不同的阵 {len(bad)}{(":" + " ".join(bad)) if bad else ""}')
print(f'    E(÷ 现役门)< 1 − b 的 {sum(x["ok"] == "yes" for x in rows.values())} 阵;E_best(÷ 逐阵三个基线里最小的)< 1 − b 的 {sum(round(x["E_best"], 4) < 1 - round(x["b"], 4) for x in rows.values())} 阵;'
      f'E_best < 0.99995 的 {sum(x["E_best"] < 0.99995 for x in rows.values())} 阵:' + ';'.join(f'{m} {x["E_best"]:.4f}(b {x["b"]:.4f})' for m, x in rows.items() if x["E_best"] < 0.99995))
print(f'    选噪线((阵, bin, 组成) 为单位,同一组成两遍取小 ÷ 平均):{len(allz)} 个,中位 {med(allz):.4f},5% 分位 {q(allz, .05):.4f},最小 {min(allz):.4f};'
      f'分组成中位 全哈希 {med(noise["H"]):.4f} / 全两遍式 {med(noise["M"]):.4f} / 现役门 {med(noise["G"]):.4f}')

# ---------- 2. 换写法 ----------
n20 = [m for m in mats if rows[m]['E_gate'] < 1 - rows[m]['bS']]
print(f'[2] b 取 Σ 口径 E 的两遍之差:E < 1 − b 的 {len(n20)} 阵;与 csv 的 ok 列不同的 {sum((m in n20) != (ref[m]["ok"] == "yes") for m in mats)} 阵;'
      f'两种 b 之差最大 {max(abs(x["b"] - x["bS"]) for x in rows.values()):.4f};20 阵里 E 最大 {max(rows[m]["E_gate"] for m in n20):.4f},其余最小 {min(rows[m]["E_gate"] for m in mats if m not in n20):.4f}')
bM = {m: abs(orac_r(m, 0) / tot(m, 'M', 0) - orac_r(m, 1) / tot(m, 'M', 1)) for m in mats}
fx = [m for m in mats if rows[m]['sO'] / rows[m]['sumM'] < 1 - bM[m]]
print(f'    基线取固定的全两遍式:逐 bin 三选一 ÷ 全两遍式 < 1 − b 的 {len(fx)} 阵:' + ';'.join(f'{m} {rows[m]["sO"] / rows[m]["sumM"]:.4f}' for m in fx)
      + f';< 0.9999 的 {sum(rows[m]["sO"] / rows[m]["sumM"] < 0.9999 for m in mats)} 阵')
which = collections.Counter(min('HMG', key=lambda c: rows[m]['sum' + c]) for m in mats)
S = {c: sum(rows[m]['sum' + c] for m in mats) for c in 'HMG'}; SO = sum(rows[m]['sO'] for m in mats)
print(f'    逐阵最小的基线:全两遍式 {which["M"]} / 现役门 {which["G"]} / 全哈希 {which["H"]}(并列记前者);池合计 µs:H {S["H"]:.1f} / M {S["M"]:.1f} / G {S["G"]:.1f} / 三选一 {SO:.1f} / 逐阵取最小基线 {sum(min(rows[m]["sum" + c] for c in "HMG") for m in mats):.1f}')
print(f'    池合计:三选一 ÷ 全两遍式 {SO / S["M"]:.4f}(差 {S["M"] - SO:.1f} µs,其中 bcircuit {rows["bcircuit"]["sumM"] - rows["bcircuit"]["sO"]:.1f});去掉 bcircuit {(SO - rows["bcircuit"]["sO"]) / (S["M"] - rows["bcircuit"]["sumM"]):.4f}')
pn = {c: sum(min(x[c]) for m in mats for x in T[m].values()) / S[c] for c in 'HMG'}
print(f'    池合计口径的选噪(同一组成两遍逐 bin 取小之和 ÷ 平均之和):全哈希 {pn["H"]:.4f} / 全两遍式 {pn["M"]:.4f} / 现役门 {pn["G"]:.4f}')

# ---------- 3. N1 14 阵 ----------
tp, tz, legs = collections.defaultdict(float), collections.defaultdict(float), collections.defaultdict(list)
for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv')):
    tp[(r['mat'], int(r['bin']), r['arm'])] += float(r['That_post_norm_us'])
    legs[(r['mat'], int(r['bin']), r['arm'])].append((r['kern'], int(r['n'])))
for r in csv.DictReader(open(f'{B437}/n1_judge_clusters.csv')):
    tz[(r['mat'], int(r['bin']), r['arm'])] += float(r['dur'])
rd = {}
for line in open(f'{B437}/n3_readings.txt'):
    g = re.match(r'\s+(\S+)\s+T̂:三选一÷全两遍式 ([\d.]+);实测 ([\d.]+)', line)
    if g:
        rd[g.group(1)] = (float(g.group(2)), float(g.group(3)))
n1m = sorted({k[0] for k in tp})
A = dict(et=0.0, mt=0.0, ez=0.0, mz=0.0); per = {}; cells = []
for m in n1m:
    bins = sorted({b for (mm, b, a) in tp if mm == m} & {b for (mm, b, a) in tz if mm == m})
    et = mt = ez = mz = 0.0
    for b in bins:
        P = {a: tp.get((m, b, a)) for a in ('off', 'nogate', 'def')}; Z = {a: tz.get((m, b, a)) for a in ('off', 'nogate', 'def')}
        if not all(P.values()) or not all(Z.values()):
            continue
        et += min(P.values()); mt += P['nogate']; ez += min(Z.values()); mz += Z['nogate']
        cells.append((m, b, P, Z))
    per[m] = (et / mt, ez / mz)
    for k, v in zip(('et', 'mt', 'ez', 'mz'), (et, mt, ez, mz)):
        A[k] += v
dif = [m for m in n1m if m not in rd or abs(rd[m][0] - per[m][0]) > 6e-5 or abs(rd[m][1] - per[m][1]) > 6e-5]
print(f'[3] N1 {len(n1m)} 阵:逐阵 逐 bin 三选一 ÷ 全两遍式 与 n3_readings.txt 不同的 {len(dif)} 阵;T̂ 范围 {min(v[0] for v in per.values()):.4f}–{max(v[0] for v in per.values()):.4f},'
      f'实测范围 {min(v[1] for v in per.values()):.4f}–{max(v[1] for v in per.values()):.4f};14 阵合计 T̂ {A["et"]:.1f} ÷ {A["mt"]:.1f} = {A["et"] / A["mt"]:.4f},实测 {A["ez"]:.1f} ÷ {A["mz"]:.1f} = {A["ez"] / A["mz"]:.4f}')
print(f'    低于 0.9945 的阵:T̂ ' + ' '.join(f'{m} {v[0]:.4f}' for m, v in per.items() if v[0] < 0.9945) + ';实测 ' + ' '.join(f'{m} {v[1]:.4f}' for m, v in per.items() if v[1] < 0.9945))
same = {}                                # same[(阵, bin, 臂)]:该臂逐行标记与 nogate 臂相同(两次重复都相同)= 同一种组成
for m, b, P, Z in cells:
    G_ = [load(f'{N1}/{m}.nogate.{r}.rt.gz') for r in (1, 2)]
    idx = [i for i, x in enumerate(G_[0]) if x[5] == b]
    for a in ('def', 'off'):
        D_ = [load(f'{N1}/{m}.{a}.{r}.rt.gz') for r in (1, 2)]
        same[(m, b, a)] = all(len(D_[r]) == len(G_[r]) and all(D_[r][i][7] == G_[r][i][7] for i in idx) for r in (0, 1))
    same[(m, b, 'nogate')] = True
print(f'    {len(cells)} 格 (阵, bin) 里与 nogate 臂逐行标记相同(同一种组成)的:def 臂 {sum(same[(c[0], c[1], "def")] for c in cells)} 格,off 臂 {sum(same[(c[0], c[1], "off")] for c in cells)} 格')
for kind, V in (('T̂', 2), ('实测', 3)):
    lines = []; cnt = collections.Counter(); gain = gain_same = 0.0; dd_o = dd_m = 0.0
    for c in cells:
        m, b, v = c[0], c[1], c[V]
        w = min(v, key=v.get)
        # 按组成去重:与 nogate 同组成的臂不算另一个候选
        dd_o += min(v[a] for a in v if a == 'nogate' or not same[(m, b, a)]); dd_m += v['nogate']
        if v[w] < v['nogate']:
            tag = '同组成' if same[(m, b, w)] else '组成不同'
            cnt[(w, tag)] += 1; gain += v['nogate'] - v[w]; gain_same += (v['nogate'] - v[w]) if same[(m, b, w)] else 0.0
            lines.append(f'{m} b{b} {w} {v[w]:.1f} 对 {v["nogate"]:.1f}({v[w] / v["nogate"]:.3f},{tag};腿 {legs[(m, b, w)]} 对 {legs[(m, b, "nogate")]})')
    print(f'    {kind}:三选一低于全两遍式的 {len(lines)} 格,{dict(cnt)};差额合计 {gain:.2f} µs,其中赢的那一臂与 nogate 同组成的 {gain_same:.2f} µs({100 * gain_same / gain:.0f}%);'
          f'按组成去重后 三选一 ÷ 全两遍式 = {dd_o:.1f} ÷ {dd_m:.1f} = {dd_o / dd_m:.4f}')
    for l in lines:
        print('      ' + l)
# 同组成格上 def 对 nogate 的两臂之差(= 两次独立运行同一种组成)
sc = [(m, b, P, Z) for m, b, P, Z in cells if same[(m, b, 'def')]]
dd = [(abs(math.log(P['def'] / P['nogate'])), abs(math.log(Z['def'] / Z['nogate'])), m, b, Z) for m, b, P, Z in sc]
print(f'    def 与 nogate 同组成的 {len(dd)} 格上 |ln(def ÷ nogate)|:T̂ 中位 {med(d[0] for d in dd):.4f} / 最大 {max(d[0] for d in dd):.4f};实测 中位 {med(d[1] for d in dd):.4f} / 最大 {max(d[1] for d in dd):.4f};'
      f'实测最大的三格:' + ';'.join(f'{d[2]} b{d[3]} def {d[4]["def"]:.1f} / nogate {d[4]["nogate"]:.1f}' for d in sorted(dd, key=lambda d: -d[1])[:3]))
print(f'    这些格合计 def ÷ nogate:T̂ {sum(P["def"] for m, b, P, Z in sc) / sum(P["nogate"] for m, b, P, Z in sc):.4f},实测 {sum(Z["def"] for m, b, P, Z in sc) / sum(Z["nogate"] for m, b, P, Z in sc):.4f};'
      f'两臂取小 ÷ nogate:T̂ {sum(min(P["def"], P["nogate"]) for m, b, P, Z in sc) / sum(P["nogate"] for m, b, P, Z in sc):.4f},实测 {sum(min(Z["def"], Z["nogate"]) for m, b, P, Z in sc) / sum(Z["nogate"] for m, b, P, Z in sc):.4f}')
nsc = [(m, b, P, Z) for m, b, P, Z in cells if not same[(m, b, 'def')]]
print(f'    def 与 nogate 组成不同的 {len(nsc)} 格:' + ';'.join(f'{m} b{b} 实测 def ÷ nogate {Z["def"] / Z["nogate"]:.2f}' for m, b, P, Z in nsc))

# ---------- 4. MX ----------
tm = collections.defaultdict(lambda: collections.defaultdict(float))
for r in csv.DictReader(open(f'{B437}/mx_predict.csv')):
    if r['That_post_norm_us']:
        tm[r['mat'].replace('synv3_', '')][r['arm']] += float(r['That_post_norm_us'])
print('[4] MX 逐阵 min(H, M, G 的逐阵 Σ) ÷ G:' + ';'.join(f'{m} {min(d.values()) / d["def"]:.3f}(H {d["off"]:.1f} / M {d["nogate"]:.1f} / G {d["def"]:.1f})' for m, d in sorted(tm.items()) if len(d) == 3))

# ---------- 5. 旧 S ----------
out = []
for b in (5, 7, 8, 9):
    o = [x[6] for x in load(f'{S2}/old_S/synv3_S_b{b}s.off.1.rt.gz')[1024:1536] if x[6] > 0]
    n = [x[6] for x in load(f'{S2}/synv3_S2_b{b}_512.off.1.rt.gz') if x[6] > 0]
    out.append(f'bin{b} {mean(o):.0f}(n={len(o)}) ÷ {mean(n):.0f}(n={len(n)}) = {mean(o) / mean(n):.3f}')
print('[5] 旧 S 靶行 ÷ S2_512 靶行(两侧库内 .rt.gz):' + ';'.join(out))
