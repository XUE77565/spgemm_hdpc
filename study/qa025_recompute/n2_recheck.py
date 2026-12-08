#!/usr/bin/env python3
"""n2_recheck.py —— 答(十五):N2 单流判定的独立复算(只读库内件;不 import、不运行 n2_judge.py / n3_eval.py)。
用法:python3 -I n2_recheck.py <repo_root> [逐阵逐对表的输出路径]
读:reference/n2s1/*.log(490 件)、reference/r1/*.rt.gz、compare/batch437/ 下的 n3_eval.csv、n2_judge.csv、
    n1_predict_launch.csv、n1_judge_clusters.csv、n1_launches.csv。
[1] 计时侧:文件、首行、轮数、跑的次序、load 与外来进程、同臂两进程的 a、重采;
[2] 预测侧:ΣT̂(off / nogate / def / m1)由 reference/r1 的 .rt 重算,对 n3_eval.csv;
[3] 六个策略对:先照 n2_judge 的取法(对 n2_judge.csv 逐行),再照答四、答十三的协议(判据内 52 阵);各种口径并排;
[4] 稳健性:每臂两个进程拆成两半各判一遍;去掉重采臂;宿主被扰的指示(一轮墙钟 − TOTAL(GPU));扰动在时间上聚不聚;
[5] N1 的 11 个真阵:r1 冷轮(def 借周期)的 ΣT̂ 对 N1 热轮预测表;自检 3;accumulate − 单流 nsys 的 accumulate 段核时长之和;
[6] 单列的阵。
常数与式子照 dialog 答六–答九冻结的写。
"""
import collections, csv, datetime, glob, gzip, math, os, re, statistics as st, sys

root = sys.argv[1]
D, R1, B437 = f'{root}/reference/n2s1', f'{root}/reference/r1', f'{root}/compare/batch437'
ARMS = ('off', 'def', 'nogate', 'm1')
PAIRS = [('nogate', 'off'), ('def', 'off'), ('def', 'nogate'), ('m1', 'off'), ('m1', 'def'), ('m1', 'nogate')]
ENV = {'off': 'HH_BM2=0', 'def': '', 'nogate': 'HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0', 'm1': 'HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0'}
med = lambda v: st.median(list(v))
mean = lambda v: sum(v) / len(v)
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
hm = lambda ts: datetime.datetime.fromtimestamp(ts, datetime.timezone(datetime.timedelta(hours=8))).strftime('%H:%M:%S')

# ---------- log ----------
PH = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash-prof\] (\S+)\s+([\d.]+) ms')
STT = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash\] start')


def parse_log(path):
    rounds, cur, time, nnz, mtx, head, stat = [], None, None, None, None, '', 0
    with open(path, errors='replace') as f:
        for i, line in enumerate(f):
            if i == 0:
                head = line.strip(); continue
            m = STT.search(line)
            if m:
                cur = {'t0': float(m.group(1)), 'ph': {}}; rounds.append(cur); continue
            m = PH.search(line)
            if m and cur is not None:
                cur['ph'][m.group(2)] = float(m.group(3))
                if m.group(2) == 'TOTAL(GPU)':
                    cur['gap'] = float(m.group(1)) - cur['t0'] - float(m.group(3))     # 一轮墙钟 − TOTAL(GPU),ms
                continue
            if line.startswith('Time:'):
                time = float(line.split()[1])
            elif line.startswith('Result C:'):
                nnz = int(re.search(r'nnz = (\d+)', line).group(1))
            elif 'start read_matrix_market' in line:
                mtx = os.path.basename(line.split()[-1])
            elif 'bm2-stat' in line:
                stat += 1
    h = {k: (re.search(r'(?:^| )' + k + r'=(\S*)', head) or [None, None])[1] for k in ('SHA', 'SM', 'NS', 'WN', 'PASS', 'RESAMPLE', 'T', 'load1')}
    g = re.search(r' ENV=(.*?) NS=', head); h['ENV'] = g.group(1).strip() if g else None
    g = re.search(r' ext=(.*?)(?: N2S1=|$)', head); h['ext'] = g.group(1).strip() if g else None
    h['ts'] = datetime.datetime.fromisoformat(h['T']).timestamp()
    hot = [r['ph']['accumulate'] * 1e3 for r in rounds[1:]]          # µs,弃第 1 轮
    return dict(h=h, rounds=rounds, time=time, nnz=nnz, mtx=mtx, stat=stat, hot=hot, med=med(hot) if hot else None, gap=med(r['gap'] for r in rounds[1:]) if len(rounds) > 1 else None)


# ---------- .rt 与 T̂ ----------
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
    with gzip.open(p, 'rt') as f:
        for line in f:
            z = line.split()
            if len(z) >= 9:
                c = int(z[6]); out.append((int(z[2]), int(z[4]), int(z[8]), c & MASK, c >> 63))
    return out      # flop span bkid 周期 标记(1 = 两遍式核);行号即下标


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
    for fl, sp, bk, c, k in o1:
        if bk in HT:
            g, t = agg.get(bk, (0, 0)); agg[bk] = (g + (fl if sp > BMW[bk] * 32 else 0), t + fl)
    return {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}


def ols(P):
    mx, my = mean([p[0] for p in P]), mean([p[1] for p in P]); sxx = sum((p[0] - mx) ** 2 for p in P)
    return sum((p[0] - mx) * (p[1] - my) for p in P) / sxx if sxx else float('nan')


def thru0(P):
    s = sum(p[0] ** 2 for p in P)
    return sum(p[0] * p[1] for p in P) / s if s else float('nan')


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
    a, b = rk([p[0] for p in P]), rk([p[1] for p in P]); ma, mb = mean(a), mean(b)
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / den if den else float('nan')


dense = {l.strip() for l in open(f'{R1}/dense13.txt')}
mats = [l.strip() for l in open(f'{R1}/r1_mats.txt') if l.strip() and l.strip() not in dense]
L = {}
for p in sorted(glob.glob(f'{D}/*.log')):
    b = os.path.basename(p)
    if b != 'progress.log':
        m, arm, pp, _ = b.rsplit('.', 3); L[(m, arm, pp)] = parse_log(p)

# ================= [1] 计时侧 =================
cnt = collections.Counter(k[2] for k in L)
bad = collections.Counter()
for (m, a, p), d in L.items():
    h = d['h']
    bad['SHA'] += h['SHA'] != 'fc0923aa13459cb2'; bad['SM'] += h['SM'] != '114'; bad['NS'] += h['NS'] != '0'; bad['WN'] += h['WN'] != '6'
    bad['ENV'] += h['ENV'] != ENV[a]; bad['轮数'] += len(d['rounds']) != 7 or any('accumulate' not in r['ph'] for r in d['rounds'])
    bad['Time'] += d['time'] is None; bad['阵'] += d['mtx'] != m + '.mtx'; bad['bm2-stat'] += d['stat'] > 0
    bad['PASS/RESAMPLE'] += (h['PASS'] != p[1]) if p in ('p1', 'p2') else (h['RESAMPLE'] != a)
nnzbad = sum(len({d['nnz'] for k, d in L.items() if k[0] == m}) != 1 for m in mats)
print(f'[1] reference/n2s1:{len(L)} 件 = {dict(cnt)};非 dense 阵 {len(mats)};缺 p1/p2 的 {sum((m, a, p) not in L for m in mats for a in ARMS for p in ("p1", "p2"))};'
      f'首行与内容不符的件数 {dict(bad)};各臂各进程 nnz(C) 不一致的阵 {nnzbad}')
for pp in ('p1', 'p2'):
    seq = sorted((d['h']['ts'], m, a) for (m, a, p), d in L.items() if p == pp)
    blk = []
    for s in seq:
        if not blk or blk[-1][0] != s[2]:
            blk.append([s[2], s[0], s[0], 1])
        else:
            blk[-1][2] = s[0]; blk[-1][3] += 1
    print(f'    第 {pp[1]} 遍的次序:' + ' → '.join(f'{b[0]} 臂 {b[3]} 阵({hm(b[1])}–{hm(b[2])})' for b in blk) + ';每个臂段内的阵序与名单相同:' + str(all([s[1] for s in seq if s[2] == a] == mats for a in ARMS)))
g1 = [abs(L[(m, a, 'p1')]['h']['ts'] - L[(m, b, 'p1')]['h']['ts']) for m in mats for a, b in (('off', 'def'), ('def', 'nogate'), ('nogate', 'm1'))]
print('    同一遍里同阵相邻两臂相隔 %d–%d 秒;同臂两个进程相隔(中位):' % (min(g1), max(g1)) + ';'.join('%s %d 秒' % (a, med(L[(m, a, 'p2')]['h']['ts'] - L[(m, a, 'p1')]['h']['ts'] for m in mats)) for a in ARMS))
ld = [float(d['h']['load1']) for d in L.values()]
ext = collections.Counter(re.sub(r'\s*\d+ ps;', '', d['h']['ext']).strip() for d in L.values())
print('    load1 %.2f–%.2f(中位 %.2f);外来进程一栏(去掉 ps 自身):%s' % (min(ld), max(ld), med(ld), dict(ext)))
a12 = {(m, a): abs(math.log(L[(m, a, 'p1')]['med'] / L[(m, a, 'p2')]['med'])) for m in mats for a in ARMS}
inv1 = sorted(k for k, v in a12.items() if v > .03)
res = sorted({(k[0], k[1]) for k in L if k[2] == 'p3'})
rs = sorted(d['h']['ts'] for k, d in L.items() if k[2] in ('p3', 'p4'))
print('    首轮 a:中位 %.4f,九成 %.4f,最大 %.4f;a > 0.03 的 %d/%d 臂(按臂 %s,分在 %d 阵);重采的 %d 臂,与首轮无效名单相同:%s;重采 %s–%s,p3、p4 相隔 %d–%d 秒' % (
    med(a12.values()), q(list(a12.values()), .9), max(a12.values()), len(inv1), len(a12), dict(collections.Counter(k[1] for k in inv1)), len({k[0] for k in inv1}), len(res), inv1 == res, hm(rs[0]), hm(rs[-1]),
    min(L[(m, a, 'p4')]['h']['ts'] - L[(m, a, 'p3')]['h']['ts'] for m, a in res), max(L[(m, a, 'p4')]['h']['ts'] - L[(m, a, 'p3')]['h']['ts'] for m, a in res)))
print('    按臂(同臂两进程相隔越来越短):' + ';'.join('%s a 中位 %.4f、> 0.03 的 %d、p2÷p1 的 GM %.4f' % (a, med(a12[(m, a)] for m in mats), sum(a12[(m, a)] > .03 for m in mats), math.exp(mean([math.log(L[(m, a, 'p2')]['med'] / L[(m, a, 'p1')]['med']) for m in mats]))) for a in ARMS))


def arm_stat(m, a):
    ps = ('p3', 'p4') if (m, a, 'p3') in L else ('p1', 'p2')
    x, y = L[(m, a, ps[0])]['med'], L[(m, a, ps[1])]['med']
    return dict(a=abs(math.log(x / y)), mean=(x + y) / 2, gm=math.sqrt(x * y), mn=min(x, y), h1=x, h2=y, new=ps[0] == 'p3', ps=ps,
                pool=med(L[(m, a, ps[0])]['hot'] + L[(m, a, ps[1])]['hot']))
T = {(m, a): arm_stat(m, a) for m in mats for a in ARMS}
a34 = {k: T[k]['a'] for k in res}
print('    重采的新对 a:中位 %.4f,最大 %.4f;仍 > 0.03 的 %s;用到的 216 对 a 中位 %.4f、九成 %.4f、最大 %.4f,有效 %d/216,p2÷p1(或 p4÷p3)的 GM %.4f' % (
    med(a34.values()), max(a34.values()), [(k, round(v, 4)) for k, v in a34.items() if v > .03], med(v['a'] for v in T.values()), q([v['a'] for v in T.values()], .9), max(v['a'] for v in T.values()),
    sum(v['a'] <= .03 for v in T.values()), math.exp(mean([math.log(v['h2'] / v['h1']) for v in T.values()]))))
lo_old = {k: min(L[(k[0], k[1], 'p1')]['med'], L[(k[0], k[1], 'p2')]['med']) for k in res}
dn = {k: math.log(T[k]['mean'] / lo_old[k]) for k in res}
print('    重采的新对(两进程均值)对旧对里较低的那个进程,ln:中位 %+.4f;|ln| ≤ 0.011 的 %d/%d;超过的:%s;新对高过旧对两个进程的 %d 臂' % (
    med(dn.values()), sum(abs(v) <= .011 for v in dn.values()), len(dn), [(k[0], k[1], round(v, 3)) for k, v in sorted(dn.items()) if abs(v) > .011],
    sum(min(T[k]['h1'], T[k]['h2']) > max(L[(k[0], k[1], 'p1')]['med'], L[(k[0], k[1], 'p2')]['med']) for k in res)))

# ================= [2] 预测侧 =================
S, hh, comp, nom1 = {}, {}, {}, []
for m in mats:
    O = [load_rt(f'{R1}/{m}.off.{r}.rt.gz') for r in (1, 2)]
    M2 = [load_rt(f'{R1}/{m}.m2.{r}.rt.gz') for r in (1, 2)]
    M1 = [load_rt(f'{R1}/{m}.m1.{r}.rt.gz') for r in (1, 2)] if os.path.exists(f'{R1}/{m}.m1.1.rt.gz') else None
    if M1 is None:
        nom1.append(m)
    leg = legacy(O[0]); hh[m] = sum(x[2] in HT for x in O[0])
    tot = collections.defaultdict(float); split = 0
    for b in HT:
        idx = [i for i, x in enumerate(O[0]) if x[2] == b]
        if not idx:
            continue
        ta = {i: fits(O[0][i][1], b) and b not in leg for i in idx}
        tg = {i: ta[i] and O[0][i][0] * 100 <= FX[b] * HT[b] for i in idx}
        split += sum(ta[i] and not tg[i] and bool(M2[0][i][4]) for i in idx)
        for r in (0, 1):
            isb = lambda i: M2[r][i][4] and M2[r][i][3] > 0
            tot['off'] += two([O[r][i][3] for i in idx], [], b) / 2
            tot['nogate'] += two([M2[r][i][3] for i in idx if not (ta[i] and isb(i))], [M2[r][i][3] for i in idx if ta[i] and isb(i)], b) / 2
            tot['def'] += two([O[r][i][3] for i in idx if not (tg[i] and isb(i))], [M2[r][i][3] for i in idx if tg[i] and isb(i)], b) / 2
            if M1:      # m1 臂:组成取 m1 臂第 1 遍的标记,周期取 m1 臂各遍自己的
                f1 = lambda i: M1[0][i][4] and M1[r][i][3] > 0
                tot['m1'] += two([M1[r][i][3] for i in idx if not f1(i)], [M1[r][i][3] for i in idx if f1(i)], b) / 2
    S[m] = dict(tot); comp[m] = split
ref = {r['mat']: r for r in csv.DictReader(open(f'{B437}/n3_eval.csv'))}
dmax = max(max(abs(S[m]['off'] - float(ref[m]['sumH'])), abs(S[m]['nogate'] - float(ref[m]['sumM'])), abs(S[m]['def'] - float(ref[m]['sumG']))) for m in mats)
out2 = [m for m in mats if hh[m] < 50]
crit = [m for m in mats if hh[m] >= 50]
print(f'[2] ΣT̂ 由 reference/r1 的 .rt 重算(off、m2、m1 三臂各两遍,冷启动轮;def 的哈希腿取 off 臂的周期、两遍式腿取 m2 臂的):off / nogate / def 三列对 n3_eval.csv 的 sumH / sumM / sumG 最大差 {dmax:.2f} µs(csv 取一位小数);'
      f'没有 m1 臂 .rt 的阵 {nom1};HH 行 < 50 的阵 {dict((m, hh[m]) for m in out2)};判据内 {len(crit)} 阵;def 与 nogate 组成不同(有过帽行留在哈希)的阵 {sum(comp[m] > 0 for m in crit)}/{len(crit)}')

# ================= [3] 六个策略对 =================
def judge(pool, tag, comb='mean', base='off', drop_new=False, Sx=None, show=True, keep=None):
    Sx = Sx or S; res = {}
    for (A, B) in PAIRS:
        pts = []
        for m in pool:
            bs = 'off' if base == 'off' else B
            if any(x not in Sx[m] for x in (A, B, bs)) or any(T[(m, x)]['a'] > .03 for x in {A, B, bs}):
                continue
            if drop_new and any(T[(m, x)]['new'] for x in {A, B, bs}):
                continue
            mb = T[(m, bs)][comb]; pa, pb = mb - Sx[m][bs] + Sx[m][A], mb - Sx[m][bs] + Sx[m][B]
            if pa <= 0 or pb <= 0:
                print('    !! 预测为负', m, A, B); continue
            pts.append((math.log(pa / pb), math.log(T[(m, A)][comb] / T[(m, B)][comb]), m))
        if pts:
            res[(A, B)] = pts
    if show:
        print(f'    —— {tag}')
        for (A, B), pts in res.items():
            e = [p[0] - p[1] for p in pts]; n = len(e); big = [p for p in pts if abs(p[0]) > .04]; nz = [p for p in pts if abs(p[0]) > 1e-9]
            print('       %-6s ÷ %-6s 有效 %2d;ln 误差中位 %+.4f,|ln 误差| 中位 %.4f、最大 %.3f;≤ 0.10 的 %d/%d = %.1f%%%s;斜率 过原点 %.3f、带截距 %.3f;秩相关 %.3f;符号一致 %d/%d(预测比 ≠ 1 的 %d/%d,|ln 预测比| > 0.04 的 %d/%d)' % (
                A, B, n, med(e), med(abs(x) for x in e), max(abs(x) for x in e), sum(abs(x) <= .1 for x in e), n, 100 * sum(abs(x) <= .1 for x in e) / n,
                (',超线 ' + '、'.join('%s %+.3f' % (p[2], p[0] - p[1]) for p in pts if abs(p[0] - p[1]) > .1)) if any(abs(x) > .1 for x in e) else '',
                thru0(pts), ols(pts), spear(pts), sum((p[0] > 0) == (p[1] > 0) for p in pts), n, sum((p[0] > 0) == (p[1] > 0) for p in nz), len(nz), sum((p[0] > 0) == (p[1] > 0) for p in big), len(big)))
    return res

print('[3] 六个策略对。预测的 accumulate(臂) = off 臂实测 − ΣT̂(off) + ΣT̂(臂);ln 误差 = ln 预测比 − ln 实测比;实测取两个进程热轮中位的均值')
rb = judge([m for m in mats if m not in nom1], 'A. 照 n2_judge 的取法:54 阵去掉 vibrobox(53 阵),HH 行 < 50 的两阵在内')
bc = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{B437}/n2_judge.csv')):
    bc[r['pair']][r['mat']] = (float(r['ln_pred']), float(r['ln_meas']))
dm = max(max(abs(bc[f'{A}/{B}'][m][0] - lp), abs(bc[f'{A}/{B}'][m][1] - lm)) for (A, B), pts in rb.items() for lp, lm, m in pts)
print('       对 n2_judge.csv:行数 %d 对 %d,各对的阵相同:%s;ln 预测比、ln 实测比逐行最大差 %.5f(csv 四位小数)' % (sum(len(v) for v in bc.values()), sum(len(v) for v in rb.values()), all(set(bc[f'{A}/{B}']) == {p[2] for p in pts} for (A, B), pts in rb.items()), dm))
rp = judge(crit, 'B. 协议:判据内 52 阵;vibrobox 只从含 m1 的对里去掉;g7jac060 从含 def 的对里去掉')
if len(sys.argv) > 2:      # 第二个参数给了路径,就把 B 取法的逐阵逐对表写出来
    with open(sys.argv[2], 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mat', 'pair', 'ln_pred', 'ln_meas', 'err'])
        for (A, B), pts in rp.items():
            w.writerows([m, f'{A}/{B}', round(lp, 4), round(lm, 4), round(lp - lm, 4)] for lp, lm, m in pts)
judge(crit, 'C. 同 B,基臂换成该对的分母臂', base='den')
judge(crit, 'D. 同 B,两个进程的 12 个热轮合并取中位', comb='pool')
judge(crit, 'E. 同 B,取两个进程里较小的中位(只作敏感性)', comb='mn')

# ================= [4] 稳健性 =================
print('[4] 稳健性')
h1 = judge(crit, 'F. 同 B,只用每臂的第一个进程(p1 或 p3)', comb='h1')
h2 = judge(crit, 'G. 同 B,只用每臂的第二个进程(p2 或 p4)', comb='h2')
print('       两半的 ln 实测比之差(同对同阵)|差| 中位 / 九成 / 最大:' + ';'.join('%s÷%s %.4f / %.4f / %.4f' % (*pr, med(abs(x[1] - y[1]) for x, y in zip(h1[pr], h2[pr])), q([abs(x[1] - y[1]) for x, y in zip(h1[pr], h2[pr])], .9), max(abs(x[1] - y[1]) for x, y in zip(h1[pr], h2[pr]))) for pr in PAIRS))
judge(crit, 'H. 同 B,去掉用到重采臂的阵(只剩两遍里采的件)', drop_new=True)
# 宿主被扰的指示
pts = []
for (m, a, p), d in L.items():
    ks = [(m, a, x) for x in ('p1', 'p2', 'p3', 'p4') if (m, a, x) in L]; lo = min(ks, key=lambda k: L[k]['med'])
    if (m, a, p) != lo:
        pts.append((d['gap'] - L[lo]['gap'], math.log(d['med'] / L[lo]['med'])))
big = [p for p in pts if p[1] > .03]
gbase = {m: min(d['gap'] for k, d in L.items() if k[0] == m) for m in mats}
both = [k for k, v in T.items() if min(L[(k[0], k[1], x)]['gap'] - gbase[k[0]] for x in v['ps']) > .15]
one = [k for k, v in T.items() if max(L[(k[0], k[1], x)]['gap'] - gbase[k[0]] for x in v['ps']) > .15 and k not in both]
allg = [d['gap'] for d in L.values()]
print('    一轮墙钟 − TOTAL(GPU)(热轮中位,ms):490 个进程中位 %.3f、九成 %.3f、最大 %.3f。同臂里 accumulate 比最低的进程高 3%% 以上的 %d 个进程,其中这一列也高出 0.1 ms 以上的 %d 个;不高 3%% 的 %d 个进程里这一列高出 0.1 ms 的 %d 个' % (
    med(allg), q(allg, .9), max(allg), len(big), sum(p[0] > .1 for p in big), len(pts) - len(big), sum(p[0] > .1 for p in pts if p[1] <= .03)))
print('    用到的 216 对里,两个进程的这一列都比本阵最低值高 0.15 ms 以上的 %d 对;只一个高的 %d 对:%s' % (len(both), len(one), [(k[0], k[1], round(T[k]['a'], 4)) for k in one]))
seq = sorted((d['h']['ts'], math.log(d['med'] / min(L[(m, a, x)]['med'] for x in ('p1', 'p2', 'p3', 'p4') if (m, a, x) in L)) > .03) for (m, a, p), d in L.items() if p in ('p1', 'p2'))
hit = [s[1] for s in seq]; t0 = seq[0][0]; bym = collections.defaultdict(list)
for s in seq:
    bym[int((s[0] - t0) // 180)].append(s[1])
print('    两遍 432 发按起始时刻排:比本臂最低进程高 3%% 以上的 %d 发;相邻两发都高的 %d 对(各发独立时的期望 %.1f);每 3 分钟一段的个数:%s' % (
    sum(hit), sum(hit[i] and hit[i + 1] for i in range(len(hit) - 1)), sum(hit) ** 2 / len(hit), ' '.join('%d/%d' % (sum(v), len(v)) for k, v in sorted(bym.items()))))
for m in ('mplate', 'msc01440'):
    print('    %s 的 m1 臂:' % m + ';'.join('%s %s 起,accumulate 中位 %.1f µs,墙钟 − TOTAL %.2f ms' % (p, hm(L[(m, 'm1', p)]['h']['ts']), L[(m, 'm1', p)]['med'], L[(m, 'm1', p)]['gap']) for p in ('p1', 'p2', 'p3', 'p4')))

# ================= [5] N1 的 11 个真阵 =================
tp, tz = collections.defaultdict(float), collections.defaultdict(float)
for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv')):
    tp[(r['mat'], r['arm'])] += float(r['That_post_norm_us'])
for r in csv.DictReader(open(f'{B437}/n1_judge_clusters.csv')):
    tz[(r['mat'], r['arm'])] += float(r['dur'])
n1m = [m for m in mats if (m, 'off') in tp]
SN = {m: {a: tp[(m, a)] for a in ('off', 'def', 'nogate')} for m in n1m}
SZ = {m: {a: tz[(m, a)] for a in ('off', 'def', 'nogate')} for m in n1m}
print(f'[5] N1 与 r1 重合的真阵 {len(n1m)} 个:{" ".join(n1m)}')
print('    ΣT̂,r1 冷轮(def 借周期)÷ N1 热轮表(每臂自己的周期;n1_predict_launch.csv 的 That_post_norm_us),ln:' + ';'.join(
    '%s 中位 %+.4f、范围 %+.4f 到 %+.4f%s' % (a, med(math.log(S[m][a] / SN[m][a]) for m in n1m), min(math.log(S[m][a] / SN[m][a]) for m in n1m), max(math.log(S[m][a] / SN[m][a]) for m in n1m),
                                       (',|ln| > 0.03 的 ' + '、'.join('%s %+.3f' % (m, math.log(S[m][a] / SN[m][a])) for m in n1m if abs(math.log(S[m][a] / SN[m][a])) > .03)) if any(abs(math.log(S[m][a] / SN[m][a])) > .03 for m in n1m) else '') for a in ('off', 'nogate', 'def')))
judge(n1m, 'I. 这 11 阵,预测取 r1 冷轮(同 n2_judge)')
judge(n1m, 'J. 这 11 阵,预测取 N1 热轮表', Sx=SN)
judge(n1m, 'K. 这 11 阵,ΣT̂ 换成 nsys 实测的 HH 发射时长之和(n1_judge_clusters.csv)', Sx=SZ)
bad3, rows3 = 0, []
for m in n1m:
    for x in ('nogate', 'off'):
        dnn = SZ[m][x] - SZ[m]['def']; da = T[(m, x)]['mean'] - T[(m, 'def')]['mean']
        tol = max(.03 * T[(m, 'def')]['mean'], abs(T[(m, 'def')]['h1'] - T[(m, 'def')]['h2']))
        bad3 += abs(dnn - da) > tol; rows3.append((abs(dnn - da), abs(dnn - da) / T[(m, 'def')]['mean'], m, x, tol))
print('    自检 3(nogate − def、off − def 两个差,nsys 的 Σ(HH 发射时长)对 accumulate 热轮中位;容差 = def 的 accumulate 的 3%% 与 def 两进程之差取大者):%d 个差里不过的 %d;两边之差最大 %.1f µs(%s 的 %s − def,容差 %.1f),占 accumulate 最大 %.1f%%' % (
    len(rows3), bad3, max(rows3)[0], max(rows3)[2], max(rows3)[3], max(rows3)[4], 100 * max(r[1] for r in rows3)))
P = collections.defaultdict(list)
for r in csv.DictReader(open(f'{B437}/n1_launches.csv')):
    P[(r['mat'], r['arm'], r['cyc'])].append((int(r['kidx']), r['name'], int(r['dur_ns'])))
isacc = lambda nm: nm.startswith('hash_') and not nm.startswith('hash_compact')
dd = []
for m in n1m:
    for a in ('off', 'def', 'nogate'):
        sx, nk = [], 0
        for c in ('1', '2'):
            K = sorted(P[(m, a, c)]); n = len(K) // 7
            sx += [sum(k[2] for k in K[rd * n:(rd + 1) * n] if isacc(k[1])) / 1e3 for rd in range(1, 7)]; nk = sum(isacc(k[1]) for k in K[n:2 * n])
        dd.append((T[(m, a)]['mean'] - med(sx), m, a, nk))
print('    accumulate − N1 单流 nsys 里 accumulate 段各核时长之和:%d 个 (阵, 臂),中位 %+.0f µs,范围 %+.0f(%s %s)到 %+.0f(%s %s);对该段核数(%d–%d 个)的斜率 %.1f µs/核' % (
    len(dd), med(x[0] for x in dd), min(dd)[0], min(dd)[1], min(dd)[2], max(dd)[0], max(dd)[1], max(dd)[2], min(x[3] for x in dd), max(x[3] for x in dd), ols([(x[3], x[0]) for x in dd])))

# ================= [6] 单列 =================
print('[6] 单列的阵(不进读数;预测、实测同 [3] 的算法)')
def one_row(m, A, B):
    mb = T[(m, 'off')]['mean']; lp = math.log((mb - S[m]['off'] + S[m][A]) / (mb - S[m]['off'] + S[m][B])); lm = math.log(T[(m, A)]['mean'] / T[(m, B)]['mean'])
    return '%s÷%s %+.3f' % (A, B, lp - lm)
g = 'g7jac060'
print('    g7jac060 的 def 臂四个进程的热轮中位(µs):' + ' / '.join('%.1f' % L[(g, 'def', p)]['med'] for p in ('p1', 'p2', 'p3', 'p4')) + ';首轮 a %.4f,重采 a %.4f;若计入,ln 误差:' % (a12[(g, 'def')], T[(g, 'def')]['a']) + '、'.join(one_row(g, A, B) for A, B in PAIRS if 'def' in (A, B)))
for m in out2:
    print('    %s(HH 行 %d):ln 误差 ' % (m, hh[m]) + '、'.join(one_row(m, A, B) for A, B in PAIRS))
print('    vibrobox(无 m1 臂 .rt;n2_judge 把它从六对里都去掉了):ln 误差 ' + '、'.join(one_row('vibrobox', A, B) for A, B in PAIRS if 'm1' not in (A, B)))
for m in ('cavity21', 'cavity25', 'memplus'):
    print('    %s:ΣT̂ %s;实测 %s µs;def 与 nogate 组成不同的行 %d' % (m, ' / '.join('%s %.1f' % (a, S[m][a]) for a in ARMS), ' / '.join('%.1f' % T[(m, a)]['mean'] for a in ARMS), comp[m]))

# ================= [7] 定常数时没看过的阵;各臂的 accumulate 合计 =================
print('[7] 另两种取法与合计')
judge([m for m in crit if m not in n1m], 'L. 同 B,去掉 N1 的 11 阵(f、T_launch、0.5 与下界是看着 N1 定的)')
ok4 = [m for m in crit if all(T[(m, a)]['a'] <= .03 for a in ARMS)]
tot = {a: sum(T[(m, a)]['mean'] for m in ok4) for a in ARMS}
print('    四臂都有效的 %d 阵,accumulate 合计 µs:' % len(ok4) + ' / '.join('%s %.0f' % (a, tot[a]) for a in ARMS) + ';÷ nogate:' + ' / '.join('%s %.4f' % (a, tot[a] / tot['nogate']) for a in ARMS))
sp_ = sorted(((T[(m, 'def')]['mean'] / T[(m, 'nogate')]['mean'], m) for m in crit if comp[m] > 0 and T[(m, 'def')]['a'] <= .03 and T[(m, 'nogate')]['a'] <= .03), reverse=True)
same = [T[(m, 'def')]['mean'] / T[(m, 'nogate')]['mean'] for m in crit if comp[m] == 0 and T[(m, 'def')]['a'] <= .03 and T[(m, 'nogate')]['a'] <= .03]
print('    单流 accumulate 的 def ÷ nogate:组成不同的 %d 阵 %.3f–%.3f,中位 %.3f,> 1.05 的 %d 阵(%s);组成相同的 %d 阵 %.3f–%.3f,中位 %.3f' % (
    len(sp_), sp_[-1][0], sp_[0][0], med(x[0] for x in sp_), sum(x[0] > 1.05 for x in sp_), '、'.join('%s %.3f' % (m, r) for r, m in sp_ if r > 1.05), len(same), min(same), max(same), med(same)))
