#!/usr/bin/env python3
"""s2_verdict.py —— (a)(b)(c) 场判法(答二十五§四 + 答二十九 spECK 同款;数据之前入库)。

d = ln(我方 our_mean ÷ 基线),两家读数都有效的阵。
带按【当场 Ocean 耗时】分七档(判法规定,不按我方时间)。
(a) 单场只报读数不下判词;判词要 (b)(c) 两场同向(mean±2se)。
对账 Fable 预测(答二十七更新版):全集 1.13–1.34;<0.3ms 带 0.63–0.93;其余带 ±0.02。
"""
import csv, math, sys

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else \
    "/home/xueyizhou/spgemm-challenge/compare/s2field/a_run1.csv"
BANDS = [(0.0, 0.3), (0.3, 1.0), (1.0, 3.0), (3.0, 10.0), (10.0, 30.0),
         (30.0, 100.0), (100.0, float("inf"))]
# Fable 答二十七更新后的预测区间(比值,非 ln)
PRED = {("ocn", 0): (0.63, 0.93), ("ocn", 1): (0.59, 0.80), ("ocn", 2): (1.25, 1.51),
        ("ocn", 3): (1.42, 1.62), ("ocn", 4): (1.36, 1.48), ("ocn", 5): (1.10, 1.22),
        ("ocn", 6): (0.77, 0.79), ("ocn", "all"): (1.13, 1.34)}


def band_of(ms):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= ms < hi:
            return i
    return None


def stats(ds):
    n = len(ds)
    if not n:
        return None
    m = sum(ds) / n
    var = sum((x - m) ** 2 for x in ds) / max(n - 1, 1)
    se = math.sqrt(var / n) if n > 1 else 0.0
    return n, m, se


def report(base_col, base_status, label):
    rows = list(csv.DictReader(open(CSV_PATH)))
    per = {i: [] for i in range(7)}
    alld, b337, rest = [], [], []
    o337 = None  # 337 名单来源:当场跑的阵里带判可用即可,(a) 124 阵为分层样本
    for r in rows:
        try:
            ours = float(r["our_mean"]); base = float(r[base_col])
        except (ValueError, KeyError, TypeError):
            continue
        if r.get("our_status") not in ("OK",) or r.get(base_status) not in ("OK", ""):
            continue
        if base <= 0 or ours <= 0:
            continue
        d = math.log(ours / base)
        b = band_of(base) if base_col == "ocn_ms" else band_of(float(r["ocn_ms"] or 0) or base)
        if b is not None:
            per[b].append(d)
        alld.append(d)
    print(f"\n===== 对 {label} =====")
    for i, (lo, hi) in enumerate(BANDS):
        s = stats(per[i])
        if not s:
            continue
        n, m, se = s
        gm = math.exp(m)
        lo90, hi90 = math.exp(m - 2 * se), math.exp(m + 2 * se)
        pv = PRED.get(("ocn", i)) if label == "Ocean" else None
        ptxt = f" 预测{pv[0]:.2f}-{pv[1]:.2f} " + ("命中" if pv[0] <= gm <= pv[1] else "**未命中**") if pv else ""
        print(f"  带[{lo},{hi if hi != float('inf') else '∞'})ms n={n:3d}  GM={gm:.3f}  "
              f"({lo90:.3f},{hi90:.3f}){ptxt}")
    if alld:
        n, m, se = stats(alld)
        gm = math.exp(m)
        pv = PRED.get(("ocn", "all")) if label == "Ocean" else None
        ptxt = f" 预测{pv[0]:.2f}-{pv[1]:.2f} " + ("命中" if pv[0] <= gm <= pv[1] else "**未命中**") if pv else ""
        print(f"  全集 n={n} GM={gm:.3f} ({math.exp(m-2*se):.3f},{math.exp(m+2*se):.3f}){ptxt}")
        print(f"  (单场读数;判词按答二十五§四需 (b)(c) 两场 mean±2se 同向)")


if __name__ == "__main__":
    print(f"# 判法脚本 s2_verdict.py(判据先于数据入库);数据={CSV_PATH}")
    report("ocn_ms", "ocn_status", "Ocean")
    report("speck_ms", "speck_status", "spECK")
