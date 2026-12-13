#!/usr/bin/env python3
"""s2a_sample.py —— (a) 场分层抽样名单(答二十七§一.3.5 / 答二十八§二.3)。

底:compare/batch437/batch_437.csv 的 OCN 臂(10-15 批,10+10 原版配置的 Ocean 耗时;
CALIBRATION.md 双证)。分七带,每带固定种子(seed=20261213)无放回抽,不读我方任何时间列。
名单先入库再跑(Fable 三核之一)。
"""
import csv, random, os, sys

REPO = "/home/xueyizhou/spgemm-challenge"
SRC = os.path.join(REPO, "compare/batch437/batch_437.csv")
OUT = os.path.join(REPO, "compare/s2field", "a_list.csv")

BANDS = [(0.0, 0.3), (0.3, 1.0), (1.0, 3.0), (3.0, 10.0), (10.0, 30.0),
         (30.0, 100.0), (100.0, float("inf"))]
SEED = 20261213
TOTAL_TARGET = 120

# 方阵池:数据在库的阵(ocean/square 337 + first100 有 mtx 的)
pool = {}
for d in ("data/ocean/square", "data/first100"):
    for f in os.listdir(os.path.join(REPO, d)):
        if f.endswith(".mtx"):
            pool[f[:-4]] = os.path.join(REPO, d, f)

rows = {}
with open(SRC) as f:
    for r in csv.DictReader(f):
        if r["arm"] == "OCN" and r["ms"]:
            try:
                rows[r["mat"]] = float(r["ms"])
            except ValueError:
                pass

rows = {m: t for m, t in rows.items() if m in pool}
rng = random.Random(SEED)
picked = []
for lo, hi in BANDS:
    band = sorted(m for m, t in rows.items() if lo <= t < hi)
    # 按带规模配额:120 × 带占比,至少 8 阵保证小带可判
    quota = max(8, round(TOTAL_TARGET * len(band) / len(rows)))
    quota = min(quota, len(band))
    take = rng.sample(band, quota)
    for m in take:
        picked.append((m, rows[m], lo, hi))
    print(f"band [{lo},{hi}) n={len(band)} quota={quota}")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["mat", "ocn_1015_ms", "band_lo", "band_hi", "mtx_path"])
    for m, t, lo, hi in sorted(picked, key=lambda x: x[1]):
        w.writerow([m, f"{t:.3f}", lo, "" if hi == float("inf") else hi, pool[m]])
print(f"\n名单 {len(picked)} 阵 → {OUT}")
print(f"seed={SEED} 底=batch_437.csv OCN 臂(10+10) 不读我方时间列")
