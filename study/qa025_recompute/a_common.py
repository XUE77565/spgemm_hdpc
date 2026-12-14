"""a_common.py -- qa-040 复算的公共读入(只读库内文件与解包后的原始 log,不运行任何项目程序)。
用法:由同目录脚本 import;repo = 仓库根,raw = a_run1_rawlogs.tar.gz 解包出来的 s2a 目录。"""
import csv, glob, json, math, os, re
EDGES = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']
POP = [34, 55, 87, 144, 61, 37, 9]
PRED = [(0.63, 0.93), (0.59, 0.81), (1.31, 1.57), (1.43, 1.63), (1.36, 1.48), (1.09, 1.21), (0.77, 0.80)]
def band_of(ms):
    b = 0
    for i, e in enumerate(EDGES):
        if ms >= e: b = i
    return b
def fl(x):
    try:
        v = float(x); return v if v > 0 else None
    except Exception: return None
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
def med(xs):
    s = sorted(xs); n = len(s)
    return float('nan') if not n else (s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2]))
def mse(ds):
    n = len(ds); m = sum(ds) / n
    return n, m, (math.sqrt(sum((x - m) ** 2 for x in ds) / (n - 1) / n) if n > 1 else 0.0)

TS = re.compile(r'^\[dbg\s+([\d.]+) ms\]\s?(.*)$'); PROF = re.compile(r'\[(\w+)-prof\]\s+(\S+)\s+([\d.]+) ms')
def parse_1015(path):
    """10-15 批 ADPT log 的重切(与第二十六批 scope_refine.py 的 parse 相同),另留各相位的毫秒数。"""
    L = open(path, errors='replace').read().splitlines(); si = di = None
    for i, l in enumerate(L):
        if 'T4f adaptive self_product: start' in l: si = i
        if 'T4f adaptive self_product: done' in l: di = i
    if si is None or di is None or di < si: return None
    t0 = float(TS.match(L[si]).group(1)); t1 = float(TS.match(L[di]).group(1))
    ta = None; segs = []; th = tl = None; T = h = d = 0.0; nph = 0; ph = {}
    for l in L[si:di + 1]:
        m = TS.match(l)
        if not m: continue
        t = float(m.group(1)); s = m.group(2)
        if '[adapt]' in s and ta is None: ta = t
        p = PROF.search(s)
        if not p: continue
        v = float(p.group(3)); nm = p.group(2)
        if nm == 'TOTAL(GPU)': T += v; continue
        nph += 1; ph[nm] = ph.get(nm, 0.0) + v
        if nm == 'h2d': h += v; th = t; tl = t
        elif nm == 'd2h':
            d += v
            if th is not None: segs.append((th, tl, t))
        else: tl = t
    if T <= 0 or ta is None or not segs: return None
    pipe = sum(b - a for a, b, c in segs)
    co = T - h - d; scan = ta - t0; free = t1 - segs[-1][2]
    A = scan + pipe; Ap = max(A - 0.008 * nph, co)
    return dict(co=co, scan=scan, pipe=pipe, free=free, nph=nph, A=A, Ap=Ap, B=A + free, ph=ph, pipeline=p.group(1) if p else '')

META = re.compile(r'^# S2A FIELD meta start=(\S+ \S+) ')
def meta_time(path):
    try:
        with open(path, errors='replace') as f: m = META.match(f.readline())
        return m.group(1) if m else None
    except OSError: return None

def load(repo, raw):
    lst = list(csv.DictReader(open(f'{repo}/compare/s2field/a_list.csv')))
    rows = list(csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv')))
    L = {r['mat']: r for r in lst}
    P = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
    C22 = {r['mat']: fl(r['ocn_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm22_1130.csv'))}
    D = {}
    for r in rows:
        m = r['mat']; x = dict(mat=m, ts=r['start_ts'], st=(r['our_status'], r['ocn_status'], r['speck_status']))
        for k in ('our_mean', 'our_median', 'our_min', 'our_call', 'ocn_ms', 'speck_ms'):
            x[k] = fl(r[k])
        for k in ('our_in', 'our_out', 'our_scan'):      # 这三列可以是 0
            x[k] = float(r[k]) if r[k] != '' else None
        x['C_nnz'] = int(r['C_nnz']) if r['C_nnz'] else None
        x['uploads'] = r['uploads']
        x['o1015'] = float(L[m]['ocn_1015_ms']); x['sband'] = EDGES.index(float(L[m]['band_lo']))
        x['cband'] = band_of(x['ocn_ms']); x['d'] = math.log(x['our_mean'] / x['ocn_ms'])
        x['m3'] = float(P[m]['m3_us']) / 1000 if m in P and fl(P[m]['m3_us']) else None
        x['o22'] = C22.get(m)
        p = f'{repo}/compare/batch437/prof/{m}__ADPT.log'
        x['p'] = parse_1015(p) if os.path.exists(p) else None
        j = f'{repo}/compare/batch437/ocn_stats/{m}.json'
        try: x['oj'] = json.load(open(j))
        except Exception: x['oj'] = None
        x['n'] = x['nnz'] = None
        try:
            s = open(f'{raw}/{m}.our.r1.log', errors='replace').read()
            mm = re.search(r'\[SCOPE2\] cfg .* rows=(\d+) cols=(\d+) nnz=(\d+)', s)
            if mm: x['n'] = int(mm.group(1)); x['nnz'] = int(mm.group(3))
            ad = re.search(r'\[adapt\].*→ (\w+)', s); x['disp'] = ad.group(1) if ad else '?'
            x['rounds'] = [float(v) for v in re.findall(r'round=\d+ .* scope2=([\d.]+)', s)]
        except OSError: x['disp'] = '?'; x['rounds'] = []
        D[m] = x
    return lst, rows, D
