#!/usr/bin/env python3
"""q345_inputs.py —— 答(十三):序报⑪(5dc32de)的核对,和问三、问四、问五用到的输入(只读库内 csv、.rt.gz、log;不运行项目程序)。
用法:python3 -I q345_inputs.py <repo_root>
1. 5dc32de:n3_eval.csv 的池合计与 E_fixM 一列;N1 同组成去重的三种判法(序报⑪的 2% 启发式 / .rt 的 bit63 逐行 / 只读 csv 的"发射腿相同");
2. 设备侧发射时长的轮间极差,按发射时长分档,三批采集并排(N1、MX、S2;S2 的 load 取自 log 首行);
3. reference/r0c 的计时轮:同臂两进程的 accumulate 之差;accumulate 的臂间比对"单流 HH 发射时长之和"的预测(预演,不是 N2);
4. 真实训练池(r1 的 54 个非 dense 阵)各 bin 的行数、最大发射、过 FX 帽的行;
5. confirm23 / 24 在 337 清单内,train_356 与 heldout_72 两部分的逐阵 ln 比之差。
常数同 n3_eval.py。
"""
import collections, csv, glob, gzip, math, os, re, statistics as st, sys

root = sys.argv[1]
R1, N1, B437, R0C = f'{root}/reference/r1', f'{root}/reference/n1/rt', f'{root}/compare/batch437', f'{root}/reference/r0c'
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BUDGET = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}
MASK = (1 << 63) - 1
HH = ('hash_heavy_kernel', 'hash_bm2_kernel')
med = lambda v: st.median(list(v))
mean = lambda v: sum(v) / len(v)
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]


def load(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            z = line.split()
            if len(z) < 9:
                continue
            c = int(z[6])
            out.append((int(z[0]), int(z[1]), int(z[2]), int(z[3]), int(z[4]), int(z[8]), c & MASK, c >> 63))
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


# ---------- 1. 5dc32de ----------
dense = {l.strip() for l in open(f'{R1}/dense13.txt')}
mats = [l.strip() for l in open(f'{R1}/r1_mats.txt') if l.strip() not in dense]
ref = {r['mat']: r for r in csv.DictReader(open(f'{B437}/n3_eval.csv'))}
pool = collections.defaultdict(list)      # 第 4 节用:pool[b] = [(行数, 过帽行数, fits 行数, 阵, flop/HT 最大)]
fixM = {}
for m in mats:
    O = [load(f'{R1}/{m}.off.{r}.rt.gz') for r in (1, 2)]
    M2 = [load(f'{R1}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
    leg = legacy(O[0])
    sM = sO = 0.0
    for b in HT:
        idx = [i for i, x in enumerate(O[0]) if x[5] == b]
        if not idx:
            continue
        pool[b].append((len(idx), sum(O[0][i][2] * 100 > FX[b] * HT[b] for i in idx), sum(fits(O[0][i][4], b) for i in idx), m, max(O[0][i][2] / HT[b] for i in idx)))
        ta = {i: fits(O[0][i][4], b) and b not in leg for i in idx}
        tg = {i: ta[i] and O[0][i][2] * 100 <= FX[b] * HT[b] for i in idx}
        res = {'H': [], 'M': [], 'G': []}
        for r in (0, 1):
            isb = lambda i: M2[r][i][7] and M2[r][i][6] > 0
            res['H'].append(two([O[r][i][6] for i in idx], [], b))
            res['M'].append(two([M2[r][i][6] for i in idx if not (ta[i] and isb(i))], [M2[r][i][6] for i in idx if ta[i] and isb(i)], b))
            res['G'].append(two([O[r][i][6] for i in idx if not (tg[i] and isb(i))], [M2[r][i][6] for i in idx if tg[i] and isb(i)], b))
        sM += mean(res['M']); sO += min(mean(res[c]) for c in 'HMG')
    fixM[m] = sO / sM if sM else None
S = {k: sum(float(r[k]) for r in ref.values()) for k in ('sumH', 'sumM', 'sumG')}
tO = sum(float(r['E_gate']) * float(r['sumG']) for r in ref.values())
badf = [m for m in mats if fixM[m] is not None and abs(float(ref[m]['E_fixM']) - fixM[m]) > 6e-5]
print(f'[1] n3_eval.csv {len(ref)} 行;csv 各列之和(逐阵四舍五入后相加):全哈希 {S["sumH"]:.1f} / 全两遍式 {S["sumM"]:.1f} / 现役门 {S["sumG"]:.1f} / 三选一 {tO:.1f} → ÷ 全两遍式 {tO / S["sumM"]:.4f};'
      f'E_fixM 与按行号重算的"三选一 ÷ 全两遍式"不同的阵 {len(badf)};E_fixM < 0.9999 的 {sum(float(r["E_fixM"]) < 0.9999 for r in ref.values())} 阵,最小 {min((float(r["E_fixM"]), r["mat"]) for r in ref.values())}')

tp, tz, legs = collections.defaultdict(float), collections.defaultdict(float), collections.defaultdict(list)
for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv')):
    tp[(r['mat'], int(r['bin']), r['arm'])] += float(r['That_post_norm_us'])
    legs[(r['mat'], int(r['bin']), r['arm'])].append((r['kern'], int(r['n'])))
for r in csv.DictReader(open(f'{B437}/n1_judge_clusters.csv')):
    tz[(r['mat'], int(r['bin']), r['arm'])] += float(r['dur'])
cells = []
for m in sorted({k[0] for k in tp}):
    for b in sorted({b for (mm, b, a) in tp if mm == m} & {b for (mm, b, a) in tz if mm == m}):
        P = {a: tp.get((m, b, a)) for a in ('off', 'nogate', 'def')}; Z = {a: tz.get((m, b, a)) for a in ('off', 'nogate', 'def')}
        if all(P.values()) and all(Z.values()):
            cells.append((m, b, P, Z))
bit, leg_eq = {}, {}
for m, b, P, Z in cells:
    G_ = [load(f'{N1}/{m}.nogate.{r}.rt.gz') for r in (1, 2)]
    idx = [i for i, x in enumerate(G_[0]) if x[5] == b]
    for a in ('def', 'off'):
        D_ = [load(f'{N1}/{m}.{a}.{r}.rt.gz') for r in (1, 2)]
        bit[(m, b, a)] = all(len(D_[r]) == len(G_[r]) and all(D_[r][i][7] == G_[r][i][7] for i in idx) for r in (0, 1))
        leg_eq[(m, b, a)] = sorted(legs[(m, b, a)]) == sorted(legs[(m, b, 'nogate')])
print(f'    N1 的 {len(cells)} 格:与 nogate 同组成的臂,bit63 逐行判 def {sum(bit[(c[0], c[1], "def")] for c in cells)} 格 / off {sum(bit[(c[0], c[1], "off")] for c in cells)} 格;'
      f'"发射腿相同"(n1_predict_launch.csv 的 (核, 行数) 相同)判 def {sum(leg_eq[(c[0], c[1], "def")] for c in cells)} 格 / off {sum(leg_eq[(c[0], c[1], "off")] for c in cells)} 格;两种判法不一致的 {sum(bit[k] != leg_eq[k] for k in bit)} 个')
for kind, V in (('T̂', 2), ('实测', 3)):
    h_o = e_o = l_o = mm_ = 0.0; left = []
    for c in cells:
        m, b, v = c[0], c[1], c[V]
        heur = [v['off'], v['nogate']] if abs(v['def'] - v['nogate']) / v['nogate'] < 0.02 else [v['off'], v['nogate'], v['def']]
        h_o += min(heur); mm_ += v['nogate']
        e_o += min(v[a] for a in v if a == 'nogate' or not bit[(m, b, a)])
        l_o += min(v[a] for a in v if a == 'nogate' or not leg_eq[(m, b, a)])
        w = min(('off', 'nogate', 'def'), key=lambda a: v[a] if (a in ('off', 'nogate') or len(heur) == 3) else 9e99)
        if min(heur) < v['nogate']:
            left.append(f'{m} b{b} {w} {v[w] / v["nogate"]:.3f}')
    print(f'    {kind}:2% 启发式 {h_o:.1f} ÷ {mm_:.1f} = {h_o / mm_:.4f};bit63 判法 {e_o / mm_:.4f};发射腿判法 {l_o / mm_:.4f};启发式下仍低于全两遍式的格:' + ';'.join(left))

# ---------- 2. 设备侧发射时长的轮间极差 ----------
def launches(fn):
    P = collections.defaultdict(list)
    for r in csv.DictReader(open(f'{B437}/{fn}')):
        P[(r['mat'], r['arm'], r['cyc'])].append((int(r['kidx']), r['name'], int(r['grid']), int(r['block']), int(r['dur_ns']), int(r['start_ns'])))
    for L in P.values():
        L.sort()
    return P
s2load = []
for p in glob.glob(f'{root}/reference/s2/nsys/*.log'):
    g = re.search(r'load=([\d.]+)', open(p, errors='replace').readline())
    if g:
        s2load.append(float(g.group(1)))
LN1 = launches('n1_launches.csv')
print(f'[2] HH 发射的时长,单个进程 6 个热轮内的 (最大 − 最小) ÷ 中位,按发射时长分档(S2 的 252 个 nsys log 首行 load {min(s2load):.1f}–{max(s2load):.1f},中位 {med(s2load):.1f};N1 的 31.5、MX 的 55–69 出自 dialog,log 不在库)')
for tag, P in (('N1 真阵+N 格', LN1), ('MX', launches('mx_launches.csv')), ('S2', launches('s2_launches.csv'))):
    rows, pair = [], collections.defaultdict(dict)
    for (m, a, c), L in P.items():
        n = len(L) // 7
        if len(L) % 7:
            continue
        for j in range(n):
            if L[n + j][1] in HH:
                v = [L[rd * n + j][4] / 1e3 for rd in range(1, 7)]
                rows.append((med(v), (max(v) - min(v)) / med(v)))
                pair[(m, a, j)][c] = med(v)
    line = []
    for lo, hi in ((0, 50), (50, 150), (150, 1e12)):
        s = [r[1] for r in rows if lo <= r[0] < hi]
        if s:
            line.append(f'{"<50" if hi == 50 else ("50–150" if hi == 150 else "≥150")} µs:n={len(s)},中位 {100 * med(s):.1f}%,超 5% 的 {100 * sum(x > .05 for x in s) / len(s):.0f}%')
    aa = [abs(math.log(d['1'] / d['2'])) for d in pair.values() if len(d) == 2 and min(d.values()) >= 50]
    print(f'    {tag}:' + ';'.join(line) + (f';≥ 50 µs 的发射两进程中位 |ln| 中位 {med(aa):.4f} / 90% 分位 {q(aa, .9):.4f} / 最大 {max(aa):.4f}(n={len(aa)})' if aa else ''))

# ---------- 3. r0c 计时轮 ----------
pat = re.compile(r'\[hash-prof\]\s+(\S+)\s+([\d.]+) ms')
def rounds(path):
    out, cur = [], {}
    for line in open(path, errors='replace'):
        g = pat.search(line)
        if not g:
            continue
        cur[g.group(1)] = float(g.group(2))
        if g.group(1) == 'TOTAL(GPU)':
            out.append(cur); cur = {}
    return out
m0 = [l.strip() for l in open(f'{R0C}/mats.txt') if l.strip() and os.path.exists(f'{R0C}/{l.strip()}.def.1.log')]
arms7 = ('off', 'def', 'nogate', 'b4', 'b5', 'b7', 'b89')
acc = {(m, a): [[r['accumulate'] * 1e3 for r in rounds(f'{R0C}/{m}.{a}.{rep}.log')[1:]] for rep in (1, 2)] for m in m0 for a in arms7}
aa = {k: abs(math.log(med(v[0]) / med(v[1]))) for k, v in acc.items()}
A = {k: med(v[0] + v[1]) for k, v in acc.items()}
aav = list(aa.values())
print(f'[3] r0c:{len(m0)} 阵 × {len(arms7)} 臂,每臂 2 个进程 × {len(acc[(m0[0], "def")][0])} 个热轮(弃冷启动轮);accumulate {min(A.values()):.0f}–{max(A.values()):.0f} µs。同臂两进程 accumulate 中位的 |ln|:{len(aav)} 个,中位 {med(aav):.4f},90% 分位 {q(aav, .9):.4f},最大 {max(aav):.4f}({max(aa, key=aa.get)});≤ 0.03 的 {sum(x <= .03 for x in aav)} 个;'
      f'def、off 两臂都 ≤ 0.03 的阵 {sum(aa[(m, "def")] <= .03 and aa[(m, "off")] <= .03 for m in m0)}/{len(m0)}')
sz = collections.defaultdict(float); sp = collections.defaultdict(float)
for (m, b, a), v in tz.items():
    sz[(m, a)] += v
for (m, b, a), v in tp.items():
    sp[(m, a)] += v
def slope(P):
    mx, my = mean([p[0] for p in P]), mean([p[1] for p in P])
    return sum((p[0] - mx) * (p[1] - my) for p in P) / sum((p[0] - mx) ** 2 for p in P)
def spear(P):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
        for i, j in enumerate(o):
            r[j] = i
        return r
    a, b = rk([p[0] for p in P]), rk([p[1] for p in P]); n = len(P)
    return 1 - 6 * sum((x - y) ** 2 for x, y in zip(a, b)) / (n * (n * n - 1))
print('    预演(同一批 11 阵定过式子,只算复现):预测 accumulate(臂) = accumulate(基臂) − ΣHH(基臂) + ΣHH(臂),ΣHH 取 N1 的单流 T̂ 或 nsys 实测;对 r0c 的 accumulate 之比')
for x, y in (('nogate', 'off'), ('def', 'off'), ('def', 'nogate')):
    for src, Sx in (('T̂', sp), ('nsys', sz)):
        pts = [(math.log((A[(m, y)] - Sx[(m, y)] + Sx[(m, x)]) / A[(m, y)]), math.log(A[(m, x)] / A[(m, y)]), m) for m in m0]
        e = [abs(p[0] - p[1]) for p in pts]
        print(f'      {x} ÷ {y}({src}):|ln 误差| 中位 {med(e):.3f},最大 {max(e):.3f}({max(pts, key=lambda p: abs(p[0] - p[1]))[2]}),≤ 0.10 的 {sum(v <= .10 for v in e)}/{len(e)};实测对预测的斜率 {slope(pts):.2f},秩相关 {spear(pts):.2f}')
split = [m for m in m0 if any(not bit.get((m, b, 'def'), True) for b in HT)]
f = lambda m: f'{m} {A[(m, "def")] / A[(m, "nogate")]:.3f}(accumulate 差 {A[(m, "def")] - A[(m, "nogate")]:+.0f} µs,单流 HH 时长差 {sz[(m, "def")] - sz[(m, "nogate")]:+.0f} µs)'
print('    r0c 的 accumulate def ÷ nogate:有被劈开的格的阵 ' + ';'.join(f(m) for m in split))
print('      各 bin 都同组成的阵 ' + ';'.join(f(m) for m in m0 if m not in split))
# r0c 的 accumulate 对单流下 accumulate 段各核时长之和(看得出看不出流数)
isacc = lambda nm: nm.startswith('hash_') and not nm.startswith('hash_compact')
d = []
for m in m0:
    for a in ('off', 'def', 'nogate'):
        Sx = []
        for c in ('1', '2'):
            L = LN1[(m, a, c)]; n = len(L) // 7
            Sx += [sum(k[4] for k in L[rd * n:(rd + 1) * n] if isacc(k[1])) / 1e3 for rd in range(1, 7)]
        d.append((A[(m, a)] - med(Sx), m, a))
print(f'    r0c 的 accumulate − N1 单流下 accumulate 段各核时长之和:{len(d)} 个 (阵, 臂),中位 {med(x[0] for x in d):+.0f} µs,范围 {min(d)[0]:+.0f}({min(d)[1]} {min(d)[2]})到 {max(d)[0]:+.0f} µs;为负的 {sum(x[0] < 0 for x in d)} 个')

# ---------- 4. 真实训练池各 bin ----------
print(f'[4] r1 的 {len(mats)} 个非 dense 阵(off 臂第 1 遍的 .rt),按 bin:')
for b in (4, 5, 7, 8, 9):
    v = pool[b]; sh, sm = NSM * BH[b], NSM * BM[b]
    big = max(v)
    ov = max(v, key=lambda x: x[1])
    print(f'    bin{b}:有行的阵 {len(v)},共 {sum(x[0] for x in v)} 行;最大的发射 {big[0]} 行({big[3]});行数 ≥ 2 倍槽数(哈希 {2 * sh} / 两遍式 {2 * sm})的阵 {sum(x[0] >= 2 * sh for x in v)} / {sum(x[0] >= 2 * sm for x in v)};'
          f'过 FX 帽(flop ÷ 表长 > {FX[b] / 100:.2f})的行 {sum(x[1] for x in v)},分在 {sum(x[1] > 0 for x in v)} 阵,最多的一阵 {ov[3]} {ov[1]} 行(该 bin 共 {ov[0]} 行);行数 ≥ 2 倍哈希槽数且有过帽行的阵 {sum(x[0] >= 2 * sh and x[1] > 0 for x in v)};flop ÷ 表长 最大 {max(x[4] for x in v):.2f}')

# ---------- 5. 337 清单内 train_356 对 heldout_72 ----------
l337 = {r['mat'] if 'mat' in r else list(r.values())[0] for r in csv.DictReader(open(f'{root}/compare/l0_337/b_337.csv'))}
t356 = {l.strip() for l in open(f'{B437}/train_356.txt') if l.strip()}
h72 = {l.strip() for l in open(f'{B437}/heldout_72.txt') if l.strip()}
print('[5] 337 清单内,逐阵 ln(我方 ÷ Ocean):')
for tag, p in (('confirm23', 'reference/confirm23.csv'), ('confirm24', 'reference/confirm24_replication.csv')):
    R = {r['mat']: math.log(float(r['adpt_ms']) / float(r['ocn_ms'])) for r in csv.DictReader(open(f'{root}/{p}')) if r['adpt_ms'] and r['ocn_ms']}
    a = [v for k, v in R.items() if k in l337 and k in t356]; h = [v for k, v in R.items() if k in l337 and k in h72]
    se = math.sqrt(st.variance(a) / len(a) + st.variance(h) / len(h))
    print(f'    {tag}:train_356 部分 n={len(a)} 均值 {mean(a):+.4f}(GM {math.exp(mean(a)):.4f},标准差 {st.stdev(a):.3f});heldout_72 部分 n={len(h)} 均值 {mean(h):+.4f}(GM {math.exp(mean(h)):.4f},标准差 {st.stdev(h):.3f});'
          f'差 {mean(h) - mean(a):+.4f},标准误 {se:.4f},比值 {(mean(h) - mean(a)) / se:.2f};heldout 部分慢于 Ocean(比 > 1)的 {sum(v > 0 for v in h)}/{len(h)},train 部分 {sum(v > 0 for v in a)}/{len(a)}')
