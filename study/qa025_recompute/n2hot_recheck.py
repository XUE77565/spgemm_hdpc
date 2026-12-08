#!/usr/bin/env python3
"""n2hot_recheck.py —— 答(十六):n2hot 入库件的核对,N2 单流判定在 n2hot 预测表上的独立复算。
只读库内件;不 import、不运行 n2_judge.py / n3_eval.py 或任何项目程序。
用法:python3 -I n2hot_recheck.py <repo_root> [逐阵逐对表的输出路径]
读:reference/n2hot/(162 件 .rt、.rt.gz、163 件 log)、compare/batch437/qa025_manifest_v3_n2hot.txt(8be7f72)、
    reference/n2s1/*.log(490 件,计时侧,同答十五)、reference/r1/*.rt.gz、compare/batch437/ 的 n2_judge.csv、n1_predict_launch.csv。
[0] n2hot 的文件对 8be7f72 的 sha256 清单;
[1] n2hot 的 log 与 .rt:首行、轮数、逐行特征对 r1、组成(bit63)对门的规则、[bm2-stat];
[2] ΣT̂:r1 冷轮(def 借周期,同答十五)与 n2hot(各臂自己的热轮周期与组成)并排;对 N1 的热轮预测表;
[3] 六个策略对,两张预测表;先照 n2_judge v3 的取法对 n2_judge.csv 逐行,再照协议;
[4] 斜率与相关系数的几种算法(n2_judge v3 的第二个"斜率"与"ρ"是什么);
[5] 稳健性:去掉 N1 的 11 阵;只看组成不同的阵;拆两半;去掉重采臂;m1 列的两种接法;基臂换成分母臂;
[6] 单列的阵与 r1 表上超线的三个阵。
常数与式子照 dialog 答六–答九冻结的写(与答十五的 n2_recheck.py 相同)。
"""
import collections, csv, datetime, glob, gzip, hashlib, math, os, re, statistics as st, sys

root = sys.argv[1]
D, R1, NH, B437 = f'{root}/reference/n2s1', f'{root}/reference/r1', f'{root}/reference/n2hot', f'{root}/compare/batch437'
ARMS = ('off', 'def', 'nogate', 'm1')
HARMS = ('off', 'nogate', 'def')
PAIRS = [('nogate', 'off'), ('def', 'off'), ('def', 'nogate'), ('m1', 'off'), ('m1', 'def'), ('m1', 'nogate')]
ENV = {'off': 'HH_BM2=0', 'def': '', 'nogate': 'HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0', 'm1': 'HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0'}
med = lambda v: st.median(list(v))
mean = lambda v: sum(v) / len(v)
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
TZ8 = datetime.timezone(datetime.timedelta(hours=8))

# ---------- 常数与式子 ----------
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BUDGET = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}
MASK = (1 << 63) - 1


def load_rt(p):
    out = []
    with (gzip.open(p, 'rt') if p.endswith('.gz') else open(p)) as f:
        for line in f:
            z = line.split()
            if len(z) >= 9:
                c = int(z[6]); out.append((int(z[2]), int(z[4]), int(z[8]), c & MASK, c >> 63, int(z[1]), int(z[3])))
    return out      # flop span bkid 周期 标记(1 = 两遍式核) a_len est;行号即下标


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
        if x[2] in HT:
            g, t = agg.get(x[2], (0, 0)); agg[x[2]] = (g + (x[0] if x[1] > BMW[x[2]] * 32 else 0), t + x[0])
    return {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}


def ols(P):
    mx, my = mean([p[0] for p in P]), mean([p[1] for p in P]); sxx = sum((p[0] - mx) ** 2 for p in P)
    return sum((p[0] - mx) * (p[1] - my) for p in P) / sxx if sxx else float('nan')


def thru0(P):
    s = sum(p[0] ** 2 for p in P)
    return sum(p[0] * p[1] for p in P) / s if s else float('nan')


def se_ols(P):
    k = ols(P); mx, my = mean([p[0] for p in P]), mean([p[1] for p in P]); sxx = sum((p[0] - mx) ** 2 for p in P)
    rss = sum((p[1] - my - k * (p[0] - mx)) ** 2 for p in P)
    return math.sqrt(rss / (len(P) - 2) / sxx)


def se_thru0(P):
    k = thru0(P); sxx = sum(p[0] ** 2 for p in P); rss = sum((p[1] - k * p[0]) ** 2 for p in P)
    return math.sqrt(rss / (len(P) - 1) / sxx)


def pearson(P):
    mx, my = mean([p[0] for p in P]), mean([p[1] for p in P])
    den = math.sqrt(sum((p[0] - mx) ** 2 for p in P) * sum((p[1] - my) ** 2 for p in P))
    return sum((p[0] - mx) * (p[1] - my) for p in P) / den if den else float('nan')


def sdratio(P):      # n2_judge v3 第 153 行的量:sd(ln 预测比) ÷ sd(ln 实测比)
    sp, sl = st.stdev([p[0] for p in P]), st.stdev([p[1] for p in P])
    return sp / sl if sl else float('nan')


def spear(P):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    a, b = rk([p[0] for p in P]), rk([p[1] for p in P])
    return pearson(list(zip(a, b)))


dense = {l.strip() for l in open(f'{R1}/dense13.txt')}
mats = [l.strip() for l in open(f'{R1}/r1_mats.txt') if l.strip() and l.strip() not in dense]

# ================= [0] 清单 =================
def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


man = {}
for line in open(f'{B437}/qa025_manifest_v3_n2hot.txt'):
    g = re.match(r'^n2hot/([0-9a-f]{64})\s+(\S+)$', line.rstrip('\n'))
    if g:
        man[g.group(2)] = g.group(1)
files = sorted(os.listdir(NH))
plain = [f for f in files if not f.endswith('.rt.gz')]
okc = sum(1 for n, hx in man.items() if os.path.exists(f'{NH}/{n}') and sha(f'{NH}/{n}') == hx)
gzok = 0
for f in files:
    if f.endswith('.rt.gz'):
        with gzip.open(f'{NH}/{f}', 'rb') as g:
            gzok += hashlib.sha256(g.read()).hexdigest() == man.get(f[:-3])
want = {f'{m}.{a}.1.rt' for m in mats for a in HARMS}
print(f'[0] 清单(8be7f72 的 qa025_manifest_v3_n2hot.txt)里 n2hot 条目 {len(man)} 行 = .rt {sum(n.endswith(".rt") for n in man)} + log {sum(n.endswith(".log") for n in man)};'
      f'reference/n2hot 共 {len(files)} 个文件(.rt {sum(f.endswith(".rt") for f in files)}、.rt.gz {sum(f.endswith(".rt.gz") for f in files)}、log {sum(f.endswith(".log") for f in files)});'
      f'逐件 sha256 相符 {okc}/{len(man)};库里有而清单没有的明文件 {[f for f in plain if f not in man]};'
      f'.rt.gz 解压后等于清单里同名 .rt 的 {gzok}/{sum(f.endswith(".rt.gz") for f in files)};'
      f'.rt 的名字 = r1 名单去掉 dense13 的 {len(mats)} 阵 × off / nogate / def:{set(f for f in files if f.endswith(".rt")) == want}')

# ================= [1] n2hot 的 log 与 .rt =================
bad = collections.Counter(); ts = []
statmis = 0
H = {}
for m in mats:
    for a in HARMS:
        txt = open(f'{NH}/{m}.{a}.1.log', errors='replace').read()
        head = txt.split('\n', 1)[0]
        g = re.search(r'SHA=(\S+)', head); bad['SHA'] += (g.group(1) if g else '') != 'fc0923aa13459cb2'
        g = re.search(r' ENV=(.*?) T=', head); bad['ENV'] += (g.group(1).strip() if g else None) != ENV[a]
        g = re.search(r' T=(\S+)', head); ts.append(datetime.datetime.fromisoformat(g.group(1)).timestamp())
        bad['首行记了 NS / WN / load'] += bool(re.search(r' (NS|WN|load1)=', head))
        acc = re.findall(r'\[hash-prof\] accumulate\s+([\d.]+) ms', txt)
        bad['不是 2 轮'] += len(acc) != 2
        bad['WARMINGUP 不是 1 轮'] += 'WARMINGUP (1 rounds)' not in txt
        rtl = re.findall(r'rowtime\((\d+) 行\)→ (\S+)', txt)
        bad['rowtime 行不是 2 条或路径不符'] += not (len(rtl) == 2 and all(os.path.basename(x[1]) == f'{m}.{a}.1.rt' for x in rtl))
        bad['阵名'] += f'/{m}.mtx' not in txt
        H[(m, a)] = load_rt(f'{NH}/{m}.{a}.1.rt')
        # [bm2-stat] 第 2 轮的 taken_rows 对 .rt 里 bit63 的行数
        stt = re.findall(r'\[bm2-stat\] bin=(\d+) mode=\d+ leg=\d+ rows=(\d+) taken_rows=(\d+)', txt)
        half = stt[len(stt) // 2:]
        flag = collections.Counter(x[2] for x in H[(m, a)] if x[4])
        tk = {int(b): int(t) for b, r, t in half if int(t) > 0}
        if a == 'off':
            bad['off 臂有 bm2-stat 或 bit63'] += bool(stt) or bool(flag)
        elif tk != dict(flag):
            statmis += 1
print(f'[1] n2hot 的 162 件 log:首行与内容不符的件数 {dict(bad)};起始时刻 {datetime.datetime.fromtimestamp(min(ts), TZ8).strftime("%m-%d %H:%M")}–{datetime.datetime.fromtimestamp(max(ts), TZ8).strftime("%H:%M")}(+08:00);'
      f'def / nogate 的 108 件里热轮 [bm2-stat] 的 taken_rows 与 .rt 里 bit63 行数不同的 {statmis} 件')

O1 = {m: load_rt(f'{R1}/{m}.off.1.rt.gz') for m in mats}
featdiff = zero = hhrows = 0; rule_mis = collections.Counter(); comp = {}; hh = {}; legs = {}
for m in mats:
    leg = legacy(O1[m]); legs[m] = leg; hh[m] = sum(x[2] in HT for x in O1[m]); split = 0
    for a in HARMS:
        assert len(H[(m, a)]) == len(O1[m])
        featdiff += sum((x[0], x[1], x[2], x[5], x[6]) != (y[0], y[1], y[2], y[5], y[6]) for x, y in zip(H[(m, a)], O1[m]))
        zero += sum(x[2] in HT and x[3] == 0 for x in H[(m, a)])
    for i, x in enumerate(O1[m]):
        b = x[2]
        if b not in HT:
            continue
        hhrows += 1
        ta = fits(x[1], b) and b not in leg
        tg = ta and x[0] * 100 <= FX[b] * HT[b]
        rule_mis['nogate'] += bool(H[(m, 'nogate')][i][4]) != ta
        rule_mis['def'] += bool(H[(m, 'def')][i][4]) != tg
        rule_mis['off'] += bool(H[(m, 'off')][i][4])
        split += H[(m, 'nogate')][i][4] != H[(m, 'def')][i][4]
    comp[m] = split
crit = [m for m in mats if hh[m] >= 50]
print(f'    .rt:三臂与 r1 的 off 臂逐行特征(a_len、flop、est、span、bkid)不同的行 {featdiff};HH bin 的行 {hhrows}/阵集,其中周期为 0 的 {zero};'
      f'bit63 对门的规则(fits ∧ 非 legacy,def 再加 flop × 100 ≤ FX × 槽数)不符的行 {dict(rule_mis)};有 legacy bin 的阵 {dict((m, sorted(l)) for m, l in legs.items() if l)};'
      f'判据内(HH 行 ≥ 50){len(crit)} 阵;def 与 nogate 组成不同的阵 {sum(comp[m] > 0 for m in crit)}/{len(crit)}')

# ================= 计时侧(同答十五,reference/n2s1 没有变) =================
PH = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash-prof\] (\S+)\s+([\d.]+) ms')
STT = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash\] start')


def parse_log(path):
    rounds, cur = [], None
    with open(path, errors='replace') as f:
        for i, line in enumerate(f):
            if i == 0:
                continue
            m = STT.search(line)
            if m:
                cur = {'ph': {}}; rounds.append(cur); continue
            m = PH.search(line)
            if m and cur is not None:
                cur['ph'][m.group(2)] = float(m.group(3))
    hot = [r['ph']['accumulate'] * 1e3 for r in rounds[1:]]
    return dict(hot=hot, med=med(hot))


L = {}
for p in sorted(glob.glob(f'{D}/*.log')):
    b = os.path.basename(p)
    if b != 'progress.log':
        m, arm, pp, _ = b.rsplit('.', 3); L[(m, arm, pp)] = parse_log(p)


def arm_stat(m, a):
    ps = ('p3', 'p4') if (m, a, 'p3') in L else ('p1', 'p2')
    x, y = L[(m, a, ps[0])]['med'], L[(m, a, ps[1])]['med']
    return dict(a=abs(math.log(x / y)), mean=(x + y) / 2, h1=x, h2=y, new=ps[0] == 'p3')
T = {(m, a): arm_stat(m, a) for m in mats for a in ARMS}
nz = lambda path: (re.search(r'Result C: .* nnz = (\d+)', open(path, errors='replace').read()) or [None, None])[1]
mp = lambda path: (re.search(r'start read_matrix_market: (\S+)', open(path, errors='replace').read()) or [None, None])[1]
nnzdiff = sum(nz(f'{NH}/{m}.{a}.1.log') != nz(f'{D}/{m}.{a}.p1.log') or nz(f'{NH}/{m}.{a}.1.log') is None for m in mats for a in HARMS)
pathdiff = sum(mp(f'{NH}/{m}.{a}.1.log') != mp(f'{D}/{m}.{a}.p1.log') for m in mats for a in HARMS)
print(f'    n2hot 的 log 对 n2s1 同阵同臂 p1 的 log:nnz(C) 不同的 {nnzdiff}/162 件;读入的 mtx 路径不同的 {pathdiff}/162 件')
print(f'    计时侧:reference/n2s1 {len(L)} 件,(阵, 臂) {len(T)} 个,判据内有效 {sum(T[(m, a)]["a"] <= .03 for m in crit for a in ARMS)}/{len(crit) * 4};'
      f'无效的 {[(m, a, round(T[(m, a)]["a"], 4)) for m in crit for a in ARMS if T[(m, a)]["a"] > .03]}')

# ================= [2] ΣT̂ 两张表 =================
S, nom1 = {}, []
for m in mats:
    O = [load_rt(f'{R1}/{m}.off.{r}.rt.gz') for r in (1, 2)]
    M2 = [load_rt(f'{R1}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
    M1 = [load_rt(f'{R1}/{m}.m1.{r}.rt.gz') for r in (1, 2)] if os.path.exists(f'{R1}/{m}.m1.1.rt.gz') else None
    if M1 is None:
        nom1.append(m)
    leg = legs[m]; tot = collections.defaultdict(float)
    for b in HT:
        idx = [i for i, x in enumerate(O[0]) if x[2] == b]
        if not idx:
            continue
        ta = {i: fits(O[0][i][1], b) and b not in leg for i in idx}
        tg = {i: ta[i] and O[0][i][0] * 100 <= FX[b] * HT[b] for i in idx}
        for r in (0, 1):
            isb = lambda i: M2[r][i][4] and M2[r][i][3] > 0
            tot['off'] += two([O[r][i][3] for i in idx], [], b) / 2
            tot['nogate'] += two([M2[r][i][3] for i in idx if not (ta[i] and isb(i))], [M2[r][i][3] for i in idx if ta[i] and isb(i)], b) / 2
            tot['def'] += two([O[r][i][3] for i in idx if not (tg[i] and isb(i))], [M2[r][i][3] for i in idx if tg[i] and isb(i)], b) / 2
            if M1:
                f1 = lambda i: M1[0][i][4] and M1[r][i][3] > 0
                tot['m1'] += two([M1[r][i][3] for i in idx if not f1(i)], [M1[r][i][3] for i in idx if f1(i)], b) / 2
    S[m] = dict(tot)
SH = {}       # n2hot:每个臂用自己那一件 .rt 的组成(bit63)与周期;每个 HH bin 至多两个发射(哈希腿、两遍式腿)
for m in mats:
    d = {}
    for a in HARMS:
        t = 0.0
        for b in HT:
            rows = [x for x in H[(m, a)] if x[2] == b]
            if rows:
                t += two([x[3] for x in rows if not x[4]], [x[3] for x in rows if x[4]], b)
        d[a] = t
    if 'm1' in S[m]:
        d['m1'] = S[m]['m1']                                      # m1 没有 n2hot:列取 r1(答十五;n2_judge v3 同)
        d['m1d'] = d['off'] + S[m]['m1'] - S[m]['off']            # 另一种接法:m1 − off 之差整个取 r1
    SH[m] = d
print('[2] ΣT̂(µs)。r1 = 冷启动轮两遍平均,def 的哈希腿取 off 臂周期、两遍式腿取 m2 臂周期(同答十五);n2hot = 各臂自己那一件热轮 .rt 的组成与周期')
for a in HARMS:
    v = {m: math.log(S[m][a] / SH[m][a]) for m in crit}
    sp = [v[m] for m in crit if comp[m] > 0]; sm = [v[m] for m in crit if comp[m] == 0]
    big = sorted(((x, m) for m, x in v.items() if abs(x) > .03), key=lambda t: -abs(t[0]))
    print('    ln(r1 ÷ n2hot) %-6s:52 阵中位 %+.4f、范围 %+.4f 到 %+.4f;组成不同的 %d 阵中位 %+.4f、最大 %+.4f;组成相同的 %d 阵中位 %+.4f、范围 %+.4f 到 %+.4f;|ln| > 0.03 的 %d 阵%s' % (
        a, med(v.values()), min(v.values()), max(v.values()), len(sp), med(sp), max(sp), len(sm), med(sm), min(sm), max(sm), len(big),
        (':' + '、'.join('%s %+.3f' % (m, x) for x, m in big[:12])) if big else ''))
tp = collections.defaultdict(float)
for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv')):
    tp[(r['mat'], r['arm'])] += float(r['That_post_norm_us'])
n1m = [m for m in mats if (m, 'off') in tp]
SN = {m: {a: tp[(m, a)] for a in HARMS} for m in n1m}
print(f'    N1 的 {len(n1m)} 个真阵,ln(n2hot ÷ N1 热轮预测表):' + ';'.join('%s 中位 %+.4f、范围 %+.4f 到 %+.4f' % (
    a, med(math.log(SH[m][a] / SN[m][a]) for m in n1m), min(math.log(SH[m][a] / SN[m][a]) for m in n1m), max(math.log(SH[m][a] / SN[m][a]) for m in n1m)) for a in HARMS)
      + ';ln(r1 ÷ N1 表)def:' + '、'.join('%s %+.3f' % (m, math.log(S[m]['def'] / SN[m]['def'])) for m in n1m if abs(math.log(S[m]['def'] / SN[m]['def'])) > .03))

# ================= [3] 六个策略对 =================
def judge(pool, tag, Sx, comb='mean', base='off', drop_new=False, show=True, m1key='m1', vib_all=False):
    res = {}
    for (A, B) in PAIRS:
        pts = []
        for m in pool:
            if vib_all and m in nom1:                # n2_judge v3 的实际取法:缺 m1 .rt 的阵六对都不进
                continue
            bs = 'off' if base == 'off' else B
            key = lambda x: m1key if x == 'm1' else x
            if any(key(x) not in Sx[m] for x in (A, B, bs)) or any(T[(m, x)]['a'] > .03 for x in {A, B, bs}):
                continue
            if drop_new and any(T[(m, x)]['new'] for x in {A, B, bs}):
                continue
            mb = T[(m, bs)][comb]; pa, pb = mb - Sx[m][key(bs)] + Sx[m][key(A)], mb - Sx[m][key(bs)] + Sx[m][key(B)]
            if pa <= 0 or pb <= 0:
                print('    !! 预测为负', m, A, B); continue
            pts.append((math.log(pa / pb), math.log(T[(m, A)][comb] / T[(m, B)][comb]), m))
        res[(A, B)] = pts
    if show:
        print(f'    —— {tag}')
        for (A, B), pts in res.items():
            if not pts:
                continue
            e = [p[0] - p[1] for p in pts]; n = len(e); big = [p for p in pts if abs(p[0]) > .04]; nz = [p for p in pts if abs(p[0]) > 1e-9]
            print('       %-6s ÷ %-6s 有效 %2d;ln 误差中位 %+.4f,|ln 误差| 中位 %.4f、九成 %.4f、最大 %.3f(%s);≤ 0.10 的 %d/%d = %.1f%%;斜率 过原点 %.3f、带截距 %.3f;秩相关 %.3f;方向一致 %d/%d(|ln 预测比| > 0.04)、%d/%d(预测比 ≠ 1)' % (
                A, B, n, med(e), med(abs(x) for x in e), q([abs(x) for x in e], .9), max(abs(x) for x in e), max(pts, key=lambda p: abs(p[0] - p[1]))[2],
                sum(abs(x) <= .1 for x in e), n, 100 * sum(abs(x) <= .1 for x in e) / n,
                thru0(pts), ols(pts), spear(pts), sum((p[0] > 0) == (p[1] > 0) for p in big), len(big), sum((p[0] > 0) == (p[1] > 0) for p in nz), len(nz)))
    return res


print('[3] 六个策略对。预测的 accumulate(臂) = off 臂实测 − ΣT̂(off) + ΣT̂(臂);ln 误差 = ln 预测比 − ln 实测比;实测取两个进程热轮中位的均值')
bc = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{B437}/n2_judge.csv')):
    bc[('hot' if r['src'].startswith('n2hot') else 'r1', r['pair'])][r['mat']] = (float(r['ln_pred']), float(r['ln_meas']))
print('    n2_judge.csv:%d 行;两张表各 %s 行;vibrobox 的行数 %d;HH 行 < 50 的两阵的行数 %d' % (
    sum(len(v) for v in bc.values()), '/'.join(str(sum(len(v) for k, v in bc.items() if k[0] == t)) for t in ('r1', 'hot')),
    sum('vibrobox' in v for v in bc.values()), sum(m in v for v in bc.values() for m in mats if hh[m] < 50)))
for t, Sx, nm in (('r1', S, 'r1 表'), ('hot', SH, 'n2hot 表')):
    rb = judge(crit, f'A-{t}. 照 n2_judge v3 实际的取法({nm};判据内 52 阵,vibrobox 六对都不进)', Sx, vib_all=True)
    same = all(set(bc[(t, f'{A}/{B}')]) == {p[2] for p in pts} for (A, B), pts in rb.items())
    dm = max(max(abs(bc[(t, f'{A}/{B}')][m][0] - lp), abs(bc[(t, f'{A}/{B}')][m][1] - lm)) for (A, B), pts in rb.items() for lp, lm, m in pts if m in bc[(t, f'{A}/{B}')])
    print('       对 n2_judge.csv 的 %s:各对的阵相同 %s;ln 预测比、ln 实测比逐行最大差 %.5f(csv 四位小数)' % (nm, same, dm))
rp1 = judge(crit, 'B-r1. 协议(r1 表):vibrobox 只从含 m1 的对里去掉;g7jac060 从含 def 的对里去掉', S)
rph = judge(crit, 'B-hot. 协议(n2hot 表;m1 列取 r1)', SH)
if len(sys.argv) > 2:
    with open(sys.argv[2], 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mat', 'pair', 'src', 'ln_pred', 'ln_meas', 'err'])
        for nm, rr in (('r1', rp1), ('n2hot', rph)):
            for (A, B), pts in rr.items():
                w.writerows([m, f'{A}/{B}', nm, round(lp, 4), round(lm, 4), round(lp - lm, 4)] for lp, lm, m in pts)

# ================= [4] 斜率与相关系数 =================
print('[4] 斜率与相关的几种算法。n2_judge v3 第 151–154 行打印的三个数 = 过原点斜率、sd(ln 预测比) ÷ sd(ln 实测比)、线性相关')
ra1 = judge(crit, '', S, vib_all=True, show=False); rah = judge(crit, '', SH, vib_all=True, show=False)
for nm, rr in (('v3 取法 r1', ra1), ('v3 取法 n2hot', rah), ('协议 r1', rp1), ('协议 n2hot', rph)):
    print(f'    —— {nm}')
    for (A, B), pts in rr.items():
        print('       %-6s ÷ %-6s n %2d;过原点 %.3f ± %.3f;带截距(实测对预测的最小二乘)%.3f ± %.3f;sd(预测) ÷ sd(实测) %.3f;线性相关 %.3f;秩相关 %.3f;ln 预测比 sd %.3f、范围 %+.3f 到 %+.3f;|ln 预测比| > 0.04 的 %d 阵' % (
            A, B, len(pts), thru0(pts), se_thru0(pts), ols(pts), se_ols(pts), sdratio(pts), pearson(pts), spear(pts), st.stdev([p[0] for p in pts]), min(p[0] for p in pts), max(p[0] for p in pts), sum(abs(p[0]) > .04 for p in pts)))

# ================= [5] 稳健性 =================
print('[5] 稳健性(n2hot 表)')
judge([m for m in crit if m not in n1m], 'L. 去掉 N1 的 11 阵(f、T_launch、0.5 与下界是看着它们定的),n2hot 表', SH)
judge([m for m in crit if m not in n1m], 'L-r1. 同一子集,r1 表(答十五的 0.734 / 0.662 那一行)', S)
judge([m for m in crit if comp[m] > 0], 'S. 只看 def 与 nogate 组成不同的阵,n2hot 表', SH)
judge([m for m in crit if comp[m] > 0], 'S-r1. 同一子集,r1 表', S)
judge(crit, 'F. 只用每臂的第一个进程(p1 或 p3)', SH, comb='h1')
judge(crit, 'G. 只用每臂的第二个进程(p2 或 p4)', SH, comb='h2')
judge(crit, 'H. 去掉用到重采臂的阵', SH, drop_new=True)
judge(crit, 'M. m1 列换一种接法:ΣT̂(m1) = n2hot 的 ΣT̂(off) + r1 的 [ΣT̂(m1) − ΣT̂(off)]', SH, m1key='m1d')
judge(crit, 'C. 基臂换成该对的分母臂', SH, base='den')

# ================= [6] 单列 =================
print('[6] 单列的阵(不进读数,除非注明)')
def one_row(Sx, m, A, B):
    mb = T[(m, 'off')]['mean']; lp = math.log((mb - Sx[m]['off'] + Sx[m][A]) / (mb - Sx[m]['off'] + Sx[m][B])); lm = math.log(T[(m, A)]['mean'] / T[(m, B)]['mean'])
    return '%s÷%s %+.3f' % (A, B, lp - lm)
print('    vibrobox(n2hot 表;进不含 m1 的三对):' + '、'.join(one_row(SH, 'vibrobox', A, B) for A, B in PAIRS if 'm1' not in (A, B)) + ';r1 表:' + '、'.join(one_row(S, 'vibrobox', A, B) for A, B in PAIRS if 'm1' not in (A, B)))
g = 'g7jac060'
print('    g7jac060 的 def 臂(a %.4f,无效):若计入,n2hot 表的 ln 误差 ' % T[(g, 'def')]['a'] + '、'.join(one_row(SH, g, A, B) for A, B in PAIRS if 'def' in (A, B)))
for m in mats:
    if hh[m] < 50:
        print('    %s(HH 行 %d,不进判据):n2hot 表的 ln 误差 ' % (m, hh[m]) + '、'.join(one_row(SH, m, A, B) for A, B in PAIRS))
for m in ('cavity21', 'cavity25', 'memplus'):
    print('    %s(r1 表上超线):ΣT̂ r1 %s;n2hot %s;实测 %s µs;ln 误差 r1 → n2hot:%s' % (
        m, ' / '.join('%s %.1f' % (a, S[m][a]) for a in ARMS), ' / '.join('%s %.1f' % (a, SH[m][a]) for a in HARMS), ' / '.join('%.1f' % T[(m, a)]['mean'] for a in ARMS),
        ';'.join(one_row(S, m, A, B) + ' → ' + one_row(SH, m, A, B).split()[-1] for A, B in PAIRS if 'def' in (A, B))))

# ================= [7] 顺带:按 µs 记的差(不是判定) =================
print('[7] 顺带的读数(不是判定):ΣT̂ 之差对 accumulate 之差,µs,n2hot 表')
for (A, B) in (('def', 'nogate'), ('off', 'nogate'), ('off', 'def')):
    for nm, pool in (('组成不同的阵', [m for m in crit if comp[m] > 0]), ('判据内全部', crit)):
        ms = [m for m in pool if T[(m, A)]['a'] <= .03 and T[(m, B)]['a'] <= .03]
        dp = [SH[m][A] - SH[m][B] for m in ms]; dm = [T[(m, A)]['mean'] - T[(m, B)]['mean'] for m in ms]
        d1 = [S[m][A] - S[m][B] for m in ms]
        print('    %-3s − %-6s %s %2d 阵:预测之差合计 %.0f(r1 表 %.0f),实测之差合计 %.0f;逐阵 |预测差 − 实测差| 中位 %.1f、最大 %.1f µs(%s);实测 accumulate 合计 %s %.0f、%s %.0f' % (
            A, B, nm, len(ms), sum(dp), sum(d1), sum(dm), med(abs(x - y) for x, y in zip(dp, dm)), max(abs(x - y) for x, y in zip(dp, dm)),
            max(zip(ms, dp, dm), key=lambda t: abs(t[1] - t[2]))[0], A, sum(T[(m, A)]['mean'] for m in ms), B, sum(T[(m, B)]['mean'] for m in ms)))
