#!/usr/bin/env python3
"""h1_recheck.py —— qa-025 答(十七):H1(6ad6ff6)的审码用到的库内读数。
只用标准库,只读库内 reference/ 下的 .rt / .rt.gz 与 log;不 import、不运行任何项目程序。
用法:python3 -I h1_recheck.py <repo_root>

.rt 九列(K:8326 的 fprintf):行号 a_len flop est span row_ovf 周期(bit63=两遍式核) nnz(C 行) bkid。
est 列是分桶时的 d_est 快照(K:6102),即这一行在 tmp 里的槽宽 d_off[i+1] − d_off[i](K:5898–5911 对 d_est 做 inclusive scan)。
门普查翻 legacy 的规则照 K:5383–5384:bin 内 span > 位图列数的行的 Σflop > 64M 或 > 5% × bin 总 Σflop。
legacy 形态的 HH 行分三处(只看没走两遍式核的行):
  A = bin5 且槽宽 > 384 → 6ad6ff6 的第一处检查(融合分支里 capf > 384 的无序写);bin4 的槽宽 ≤ 341,到不了这一处;
  F = bin4/5 且槽宽 ≤ 384 → 融合排序直写(6ad6ff6 没动;收集区 384 项,审码 H5);
  B = bin7/8/9 → 6ad6ff6 的第二处检查(纯 legacy 无序写)。
[1] 序报⑮的 7 阵:逐行特征、翻 bin、HH Σ周期对三份热轮基线(n2hot off.1、n1 off.1 / off.2)
[2] 库内哪些阵有翻 legacy 的 HH bin
[3] legacy 形态 HH 行的人口;旧件会越槽写的行(P1 = nnz > est ∧ row_ovf = 0;P2 = row_ovf = 1,探测环满表后提取仍写满整张表);
    F5 = F 处 nnz > 384;所有 bin 里 nnz > est ∧ row_ovf = 0 的行
[4] 槽宽离真实 nnz 多远(est ÷ nnz,只看 est < flop 的行,est 被 flop 封顶的行不会溢出)
[5] hcircuit:翻 legacy 的三个 bin 各处的行数与 Σ周期,九件热轮件之间的极差
[6] 造触发件:HH_SORTED=0 + 压低 HASH_EXPAND 时,n2hot off 臂上会溢出的 HH 行(粗估,不计重新分桶)
[7] BIN_HEAVY(12 号桶,K:251)的行
"""
import collections, glob, gzip, math, os, re, statistics as st, sys

root = sys.argv[1]
REF = f'{root}/reference'
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
M = (1 << 63) - 1
DIRS = ['r0b', 'r1', 'r1v2', 'n1/rt', 'n2hot', 'mx', 's2', 'h1check']
H1MATS = ['af23560', 'memplus', 'bcsstk38', 'circuit_3', 'vibrobox', 'graham1', 'bcircuit']
BIN_HEAVY = 12


class Row:
    __slots__ = ('al', 'fl', 'es', 'sp', 'ov', 'cy', 'bm', 'nz', 'bk')


def load(p):
    rows = []
    with (gzip.open(p, 'rt') if p.endswith('.gz') else open(p)) as f:
        for line in f:
            z = line.split()
            if len(z) >= 9:
                r = Row(); c = int(z[6])
                r.al, r.fl, r.es, r.sp, r.ov = int(z[1]), int(z[2]), int(z[3]), int(z[4]), int(z[5])
                r.cy, r.bm, r.nz, r.bk = c & M, c >> 63, int(z[7]), int(z[8])
                rows.append(r)
    return rows


def files(d):
    return sorted(set(glob.glob(f'{REF}/{d}/*.rt.gz')) |
                  {p for p in glob.glob(f'{REF}/{d}/*.rt') if not os.path.exists(p + '.gz')})


def matname(p):
    return re.sub(r'\.(off|def|nogate|m1|m2)\.\d+\.rt(\.gz)?$', '', os.path.basename(p))


def flipped(rows):
    agg = {}
    for r in rows:
        if r.bk in HT:
            g, t = agg.get(r.bk, (0, 0))
            agg[r.bk] = (g + (r.fl if r.sp > BMW[r.bk] * 32 else 0), t + r.fl)
    return {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}


def site(r):
    return 'A' if (r.bk == 5 and r.es > 384) else ('F' if r.bk in (4, 5) else 'B')


def hh_sums(rows):
    s = collections.Counter()
    for r in rows:
        if r.bk in HT:
            s[r.bk] += r.cy
    s['HH'] = sum(s.values())
    return s


def log_of(p):
    lp = re.sub(r'\.rt(\.gz)?$', '.log', p)
    return open(lp, errors='replace').read() if os.path.exists(lp) else None


# ---------------- [1] ----------------
print('== [1] 序报⑮的 7 阵(reference/h1check)对热轮基线 ==')
print('阵 | 逐行特征不同的行 | HH 行 | 翻 legacy 的 bin(复刻 / log 里"门普查"行数) | 两遍式标记 | row_ovf=1 | log 首行有 SHA/ENV')
cells = []
for m in H1MATS:
    p = f'{REF}/h1check/{m}.off.1.rt.gz'
    h = load(p); b = load(f'{REF}/n2hot/{m}.off.1.rt.gz')
    key = lambda r: (r.al, r.fl, r.es, r.sp, r.nz, r.bk, r.ov)
    diff = sum(1 for x, y in zip(h, b) if key(x) != key(y)) + abs(len(h) - len(b))
    txt = log_of(p)
    head = txt.split('\n', 1)[0]
    print(f'{m} | {diff} | {sum(1 for r in h if r.bk in HT)} | {sorted(flipped(h))} / {txt.count("门普查")} | '
          f'{sum(r.bm for r in h)} | {sum(r.ov for r in h)} | {"SHA=" in head or "ENV=" in head}')
print('\n阵 bin 行数 | ln(h1 ÷ n2hot.off.1) ln(h1 ÷ n1.off.1) ln(h1 ÷ n1.off.2) | 基线两两最大 |ln|')
for m in H1MATS:
    hr = load(f'{REF}/h1check/{m}.off.1.rt.gz'); h = hh_sums(hr)
    cnt = collections.Counter(r.bk for r in hr if r.bk in HT); cnt['HH'] = sum(cnt.values())
    bases = [hh_sums(load(f'{REF}/n2hot/{m}.off.1.rt.gz'))]
    for k in ('1', '2'):
        q = f'{REF}/n1/rt/{m}.off.{k}.rt.gz'
        if os.path.exists(q):
            bases.append(hh_sums(load(q)))
    for k in sorted(k for k in h if k != 'HH') + ['HH']:
        ls = [math.log(h[k] / s[k]) for s in bases]
        sp = max(abs(math.log(a[k] / c[k])) for a in bases for c in bases)
        cells.append((m, k, cnt[k], ls))
        print(f'{m} {k} {cnt[k]} | ' + ' '.join(f'{x:+.4f}' for x in ls) + f' | {sp:.4f}')
big = [(m, k, n, round(ls[0], 4)) for m, k, n, ls in cells if k != 'HH' and abs(ls[0]) > 0.03]
whole = [round(ls[0], 4) for m, k, n, ls in cells if k == 'HH']
print(f'对 n2hot:全 HH 的 ln {min(whole):+.4f} … {max(whole):+.4f};(阵, bin) 里 |ln| > 0.03 的:{big}')

# ---------------- [2] [3] [4] [7] 一遍扫完 ----------------
flips = collections.defaultdict(set); mats = collections.defaultdict(set)
per_dir = collections.defaultdict(collections.Counter)
detail, other, ovf_bk = [], collections.Counter(), collections.Counter()
margin_seen, margin = set(), collections.defaultdict(list)
heavy_seen, heavy_lines, heavy_files = set(), [], 0
nfiles = 0
for d in DIRS:
    for p in files(d):
        nfiles += 1
        rows = load(p); m = matname(p); mats[d].add(m)
        fl = flipped(rows)
        if fl:
            flips[d].add((m, tuple(sorted(fl))))
        c = per_dir[d]; c['files'] += 1; c['files_flip'] += bool(fl)
        for i, r in enumerate(rows):
            if r.ov:
                ovf_bk[(d, r.bk)] += 1
            if r.nz > r.es and not r.ov and r.es > 0:
                other[(d, r.bk, r.bk in fl)] += 1
            if r.bk in fl and not r.bm:
                s = site(r); c['leg'] += 1; c['site_' + s] += 1
                if s == 'F' and r.nz > 384:
                    c['F5'] += 1; detail.append((d, os.path.basename(p), i, r.bk, r.es, r.nz, 'F5'))
                kind = 'P1' if (r.nz > r.es and not r.ov) else ('P2' if r.ov else None)
                if kind:
                    c[kind + '_' + s] += 1; detail.append((d, os.path.basename(p), i, r.bk, r.es, r.nz, kind + '/' + s))
        if fl and d != 'h1check' and (d, m) not in margin_seen:
            margin_seen.add((d, m))
            for r in rows:
                if r.bk in fl and not r.bm and r.es < r.fl and r.nz > 0:
                    margin[site(r)].append((r.es / r.nz, d, m))
        hv = [r for r in rows if r.bk == BIN_HEAVY]
        if hv:
            heavy_files += 1
            if (d, m) not in heavy_seen:
                heavy_seen.add((d, m))
                u = [r.es / r.nz for r in hv if r.es < r.fl and r.nz > 0]
                heavy_lines.append(f'{d}/{os.path.basename(p)}: {len(hv)} 行,最大 est {max(r.es for r in hv)},'
                                   f'est<flop 的行里 est÷nnz 最小 {round(min(u), 3) if u else "-"},桶内 row_ovf=1 的 {sum(r.ov for r in hv)} 行')

print('\n== [2] 有翻 legacy 的 HH bin 的阵 ==')
for d in DIRS:
    print(f'{d}(阵 {len(mats[d])}):', sorted(flips[d]) or '无')

print('\n== [3] legacy 形态的 HH 行 ==')
print('目录 | 件数 | 有翻 bin 的件 | 行 | A | F | B | P1(A/F/B) | P2(A/F/B) | F5')
for d in DIRS:
    c = per_dir[d]
    print(f"{d} | {c['files']} | {c['files_flip']} | {c['leg']} | {c['site_A']} | {c['site_F']} | {c['site_B']} | "
          f"{c['P1_A']}/{c['P1_F']}/{c['P1_B']} | {c['P2_A']}/{c['P2_F']}/{c['P2_B']} | {c['F5']}")
print('P1 / P2 / F5 的行:', detail or '无')
print('所有 bin 里 nnz > est ∧ row_ovf = 0 的行(目录, bkid, 该 bin 是否翻 legacy):', dict(other) or '无')
print('row_ovf = 1 的行(目录, bkid):', dict(sorted(ovf_bk.items())))

print('\n== [4] legacy 形态 HH 行的 est ÷ nnz(est < flop 的行;每个 (目录, 阵) 取一件)==')
for s in 'AFB':
    u = sorted(margin[s])
    if u:
        v = [x[0] for x in u]
        print(f'{s}: {len(v)} 行,最小 {v[0]:.3f}({u[0][1]}/{u[0][2]}),5% 分位 {v[int(0.05 * (len(v) - 1))]:.3f},中位 {v[len(v) // 2]:.3f};'
              f'expand 从 1.8 降到 1.6 / 1.4 / 1.0 时 est < nnz 的行 {sum(x < 1.8 / 1.6 for x in v)} / {sum(x < 1.8 / 1.4 for x in v)} / {sum(x < 1.8 for x in v)}')
    else:
        print(f'{s}: 无 est < flop 的行')

# ---------------- [5] ----------------
print('\n== [5] hcircuit 翻 legacy 的 bin(n2hot 三臂 + n1 六件)==')
agg = collections.defaultdict(list)
for p in sorted(glob.glob(f'{REF}/n2hot/hcircuit.*.1.rt.gz') + glob.glob(f'{REF}/n1/rt/hcircuit.*.rt.gz')):
    rows = load(p); cl = collections.defaultdict(list)
    for r in rows:
        if r.bk in (4, 5, 7):
            cl[(r.bk, site(r), r.bm)].append(r)
    print(p.split('/reference/')[1], 'row_ovf=1 的行(行号, bkid):', [(i, r.bk) for i, r in enumerate(rows) if r.ov])
    for k in sorted(cl):
        v = cl[k]
        print(f'   bin{k[0]} 处{k[1]} 两遍式={k[2]}: {len(v)} 行,Σ周期 {sum(r.cy for r in v)},nnz 最大 {max(r.nz for r in v)},est {min(r.es for r in v)}–{max(r.es for r in v)}')
    s = hh_sums(rows)
    for b in (4, 5, 7):
        agg[b].append(s[b])
print('九件之间 Σ周期的极差 ln(最大 ÷ 最小):', {b: round(math.log(max(v) / min(v)), 4) for b, v in agg.items()})

# ---------------- [6] ----------------
print('\n== [6] HH_SORTED=0 + 压低 HASH_EXPAND:n2hot off 臂上会溢出的 HH 行(粗估)==')
res = []
for p in sorted(glob.glob(f'{REF}/n2hot/*.off.1.rt.gz')):
    m = matname(p); log = log_of(p) or ''
    ex = re.search(r'est_expand=([\d.]+)', log); bins = re.search(r'bins: (.*)', log)
    has12 = bool(bins and re.search(r'(^| )12:', bins.group(1)))
    cnt = {e: [0, 0] for e in (1.2, 1.0, 0.8)}; hh = 0
    for r in load(p):
        if r.bk in HT:
            hh += 1
            if r.es < r.fl and r.nz > 0:
                for e in cnt:
                    if r.nz * 1.8 > r.es * e:
                        cnt[e][0] += 1; cnt[e][1] += r.bk >= 5
    res.append((cnt[1.0][1], m, ex.group(1) if ex else '无', has12, hh, cnt))
res.sort(reverse=True)
print('阵 | est_expand | 有 12 号桶 | HH 行 | e=1.2 / 1.0 / 0.8 时会溢出的行(其中 bin5–9)')
for k, m, ex, h12, hh, cnt in res[:6]:
    print(f'{m} | {ex} | {h12} | {hh} | ' + ' / '.join(f'{cnt[e][0]}({cnt[e][1]})' for e in (1.2, 1.0, 0.8)))
print('有 12 号桶的阵:', [m for k, m, ex, h12, *_ in res if h12] or '无',
      ';log 里没有 est_expand 行的阵(est = flop 支):', len([1 for k, m, ex, *_ in res if ex == '无']))

# ---------------- [7] ----------------
print(f'\n== [7] BIN_HEAVY({BIN_HEAVY} 号桶)==')
for x in heavy_lines:
    print(x)
print(f'件数 {nfiles},有 {BIN_HEAVY} 号桶行的件 {heavy_files},阵 {len(heavy_seen)}')
