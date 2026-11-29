#!/usr/bin/env python3
"""P1 地图刷新(2025-11-25):现役认证件(c0ea053)全 428 阵相位分解。

口径:与 phase_decomp_current.sh 同款 DBG=1 生产臂 env,单发;只读跑(无 WRITE_MTX)。
输出:compare/batch437/atlas1125_raw.csv(长表:mat,tag,phase,ms),断点续跑(有 mat 即跳)。
用法:python3 scripts/atlas1125.py [gpu_id 默认 1]
注意:相位行由编译宏 DBG 门控——先 `make DBG=1 TARGET=spgemm_atlas` 建别名件再跑本脚本;
env 用生产默认(HASH_LHT23 不设=1,qa-009 勘误:qa-005 误写了 =0 诊断逃生门)。
分析(池聚合+top20)另跑,不在本脚本。
"""
import csv, os, re, subprocess, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(REPO, "spgemm_atlas")             # make DBG=1 别名件(认证形态+相位行)
OUT = os.path.join(REPO, "compare/batch437/atlas1125_raw.csv")
GPU = sys.argv[1] if len(sys.argv) > 1 else "1"
RE_PHASE = re.compile(r"\[([\w-]+)-prof\]\s+(\S+)%?\s+([\d.]+)\s*ms")

mats = []
for r in csv.DictReader(open(os.path.join(REPO, "compare/batch437/confirm19_428.csv"))):
    m = (r.get("mat") or "").strip()
    if m and m != "mat":
        mats.append(m)

done = set()
if os.path.exists(OUT):
    for r in csv.reader(open(OUT)):
        if r and r[0] != "mat":
            done.add(r[0])

env = dict(os.environ, CUDA_VISIBLE_DEVICES=GPU, MP_HOST_MB="8192",
           USE_MEMPOOL="1", METHOD="adaptive", WARMUP_N="1")

fout = open(OUT, "a", newline="")
w = csv.writer(fout)
if not done:
    w.writerow(["mat", "tag", "phase", "ms"])

for i, m in enumerate(mats):
    if m in done:
        continue
    p = None
    for d in ("data/ocean/square", "data/first100"):
        c = os.path.join(REPO, d, m + ".mtx")
        if os.path.exists(c):
            p = c
            break
    if not p:
        w.writerow([m, "-", "NOMTX", ""]); fout.flush(); continue
    try:
        r = subprocess.run([BIN, p], capture_output=True, text=True, env=env,
                           cwd=REPO, timeout=1500)
        rows = [(m, t, ph, ms) for t, ph, ms in RE_PHASE.findall(r.stderr + r.stdout)]
        if not rows:
            w.writerow([m, "-", "NOPROF", ""]); fout.flush(); continue
        for row in rows:
            w.writerow(row)
    except subprocess.TimeoutExpired:
        w.writerow([m, "-", "TIMEOUT", ""])
    fout.flush()
    if (i + 1) % 25 == 0:
        print(f"[{i+1}/{len(mats)}] {m}", flush=True)

n = len(set(r[0] for r in csv.reader(open(OUT)) if r and r[0] != "mat"))
print(f"ATLAS_DONE mats={n}/{len(mats)}", flush=True)
