#!/usr/bin/env python3
"""confirm22(11-30):路线② 翻默认(FX=371+FX2=131)后的认证批,口径与 confirm21 完全相同(compute-only,同日同卡配对),直接对照 confirm21=0.9063。

列:ADPT = /tmp/spgemm_c22 默认形态;OCN = ocean 同日重跑。
口径:compute-only(WARMUP_N=3)/ocean total_time,同 batch437;同日=同日配对纪律。
输出:compare/batch437/confirm24_replication.csv;断点续跑(有值即跳)。
"""
import csv, json, math, os, re, shutil, subprocess, datetime, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = "/tmp/mainwt/spgemm_c23"  # confirm23:翻转件(FX=371+FX2=131+(b)+双修复,415cb61)
OUT = os.path.join(REPO, "compare", "batch437")
CSRTMP = "/tmp/confirm17_csr"
os.makedirs(CSRTMP, exist_ok=True)
TOT = re.compile(r"TOTAL\(GPU\)\s+([\d.]+)")
H2D = re.compile(r"\[hash-prof\] h2d\s+([\d.]+)")
D2H = re.compile(r"\[hash-prof\] d2h\s+([\d.]+)")
M3_H = re.compile(r"\[mrg3-prof\] h2d\s+([\d.]+)")
M3_D = re.compile(r"\[mrg3-prof\] d2h\s+([\d.]+)")

o337 = [r["mat"] for r in csv.DictReader(open(os.path.join(REPO, "compare/l0_337/l0_337_results.csv")))]
seen = set(o337)
july = [r["matrix"] for r in csv.DictReader(open(os.path.join(REPO, "compare/methods_cmp_first100.csv")))]
mats = [(m, os.path.join(REPO, "data", "ocean", "square", m + ".mtx")) for m in o337]
mats += [(m, os.path.join(REPO, "data", "first100", m + ".mtx")) for m in july
         if m not in seen and os.path.exists(os.path.join(REPO, "data/first100", m + ".mtx"))]
mats.sort(key=lambda x: os.path.getsize(x[1]))

csv_path = os.path.join(OUT, "confirm24_replication.csv")
rows = {}
if os.path.exists(csv_path):
    for r in csv.DictReader(open(csv_path)):
        rows[r["mat"]] = (float(r["adpt_ms"]) if r["adpt_ms"] else None,
                          float(r["ocn_ms"]) if r["ocn_ms"] else None, r["note"])
# 11-24 重标:ocean 列本日全新重跑,不继承任何旧种子

def adpt2(m, p):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", WARMUP_N="3", USE_MEMPOOL="1",
               MP_HOST_MB="8192", D6EXP="0", METHOD="adaptive")   # Gv4.2 正式臂(默认形态)
    try:
        r = subprocess.run([BIN, p], capture_output=True, text=True, env=env, timeout=1500)
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    t = TOT.findall(r.stderr)
    if not t: return None, "NOPROF"
    h = H2D.findall(r.stderr); d = D2H.findall(r.stderr)
    h3 = M3_H.findall(r.stderr); d3 = M3_D.findall(r.stderr)
    hh = float(h[-1]) if h else (float(h3[-1]) if h3 else 0)
    dd = float(d[-1]) if d else (float(d3[-1]) if d3 else 0)
    return float(t[-1]) - hh - dd, ""

def ocn(m, p):
    csr = os.path.join(CSRTMP, m + ".csr")
    stats = os.path.join(REPO, "ocean", "stats.json")
    try:
        if not os.path.exists(csr):
            subprocess.run([os.path.join(REPO, "ocean", "convert"), p, csr],
                           capture_output=True, timeout=600, check=True)
        if os.path.exists(stats): os.remove(stats)
        subprocess.run(["./spgemm", csr, "config/bench_detail.json"],
                       cwd=os.path.join(REPO, "ocean"), capture_output=True, timeout=1500,
                       env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
        if not os.path.exists(stats): return None, "NOPROF"
        return float(json.load(open(stats))["total_time"]), ""
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    except Exception as e:
        return None, f"ERR:{type(e).__name__}"

STOP_ON_NOISE = '--stop-on-noise' in sys.argv
def quiet():
    """安静判据(qa-018/qa-021):load1≤5、无非本用户 >50%CPU 进程、两张卡上零计算进程(本脚本自己不起跑时)。"""
    try:
        l1 = float(open('/proc/loadavg').read().split()[0])
        ps = subprocess.run(['ps', '-eo', 'user:20=,pcpu='], capture_output=True, text=True).stdout.splitlines()
        fg = sum(1 for l in ps if l.strip() and not l.strip().startswith('xueyizhou') and float(l.split()[-1]) > 50.0)
        gp = len([l for l in subprocess.run(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], capture_output=True, text=True).stdout.splitlines() if l.strip()])
        return l1 <= 5 and fg == 0 and gp == 0
    except Exception:
        return False
if STOP_ON_NOISE:
    import time as _t
    waited = 0
    while not quiet():
        if waited == 0: print(f"# 不安静,等待(load1={open('/proc/loadavg').read().split()[0]}) {datetime.datetime.now():%H:%M}", flush=True)
        _t.sleep(30); waited += 30
        if waited % 600 == 0: print(f"# 仍在等安静 {waited//60} 分钟 {datetime.datetime.now():%H:%M}", flush=True)
print(f"# confirm24 复测批(同件 415cb61,认证分夜间稳定性 A/A)启动 {datetime.datetime.now():%m-%d %H:%M} BIN=修复件 spgemm_fx(FX=131 默认;只含 FLATB 修复)", flush=True)
for i, (m, p) in enumerate(mats):
    if STOP_ON_NOISE:
        _w = 0
        while not quiet():
            if _w == 0: print(f"# [{i+1}/{len(mats)}] 前不安静,等待 {datetime.datetime.now():%H:%M}", flush=True)
            _t.sleep(30); _w += 30
    cur = rows.get(m, (None, None, ""))
    if cur[0] is None:
        cur = (adpt2(m, p)[0], cur[1], "")
    if cur[1] is None:
        o = ocn(m, p)
        cur = (cur[0], o[0], o[1] if o[0] is None else "")
    rows[m] = cur
    a, o, nt = cur
    print(f"[{i+1}/{len(mats)}] {m:<26} ADPT16={a if a else nt} OCN16={o if o else ''}", flush=True)
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mat", "adpt_ms", "ocn_ms", "note"])
        for mm, (aa, oo, nn) in sorted(rows.items()):
            w.writerow([mm, "" if aa is None else f"{aa:.3f}", "" if oo is None else f"{oo:.3f}", nn])

pairs = [(a, o) for a, o, _ in rows.values() if a and o]
if pairs:
    gm = math.exp(sum(math.log(a / o) for a, o in pairs) / len(pairs))
    reg = max((rows[m][0] / oldA for m in rows if rows[m][0] and (oldA := None)), default=0)
    print(f"\nADPT16/OCN16 配对 GM = {gm:.4f} (n={len(pairs)})", flush=True)
print("CONFIRM_DONE", flush=True)
