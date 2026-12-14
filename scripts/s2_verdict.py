#!/usr/bin/env python3
"""s2_verdict.py —— (a)(b)(c) 场判法 v2(答三十§一改三处,数据之前入库)。

d = ln(our_mean ÷ 基线);带按当场 Ocean 耗时七档;(a) 单场只报读数。
v2 改动:①预测表换答三十重算版(1-3ms 带 1.31-1.57)②全集按人口分层加权(配额非比例,
≥100ms 带样本 6.5% vs 人口 2.1%,与 1.13-1.34 对的是加权行)③排除行计数打印,
spECK 分带改用名单里 10-15 批的 Ocean 耗时。
"""
import csv, math, sys

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else \
    "/home/xueyizhou/spgemm-challenge/compare/s2field/a_run1.csv"
LIST_PATH = "/home/xueyizhou/spgemm-challenge/compare/s2field/a_list.csv"
BANDS = [(0.0, 0.3), (0.3, 1.0), (1.0, 3.0), (3.0, 10.0), (10.0, 30.0),
         (30.0, 100.0), (100.0, float("inf"))]
POP = [34, 55, 87, 144, 61, 37, 9]   # 名单底(答二十九核过)
# 答三十 pred_table.py 重算的预测(比值)
# 40 阵三变体对照因子(cdeea6c 后 variants40.csv,2008e46 名单;<0.3 n=10 / 0.3-1 n=15 / >=1 n=15)
# 因子=A(现役+detail) ÷ C(上游+bench.json)。(b)(c) 的 Ocean=健康 C 侧,(a) 的=A 侧;
# 对照 (a) 读数时乘因子,或对照 (b) 预测=登记区间×组因子。
VFACT = {0: 1.7132, 1: 1.5901, 2: 1.1083, 3: 1.1083, 4: 1.1083, 5: 1.1083, 6: 1.1083,
         "all_pop": (34*1.7132+55*1.5901+338*1.1083)/427}

PRED = {0: (0.63, 0.93), 1: (0.59, 0.81), 2: (1.31, 1.57), 3: (1.43, 1.63),
        4: (1.36, 1.48), 5: (1.09, 1.21), 6: (0.77, 0.80), "all": (1.13, 1.34)}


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
    return n, m, math.sqrt(var / n) if n > 1 else 0.0


def main():
    ocn_1015 = {}
    for r in csv.DictReader(open(LIST_PATH)):
        try:
            ocn_1015[r["mat"]] = float(r["ocn_1015_ms"])
        except (ValueError, KeyError):
            pass
    rows = list(csv.DictReader(open(CSV_PATH)))
    print(f"# 判法 s2_verdict.py v2(答三十);数据={CSV_PATH};读 {len(rows)} 行")

    for base_col, base_status, label in (("ocn_ms", "ocn_status", "Ocean"),
                                         ("speck_ms", "speck_status", "spECK")):
        per = {i: [] for i in range(7)}
        used = excl = 0
        why = {}
        for r in rows:
            st_our = r.get("our_status"); st_b = r.get(base_status)
            try:
                ours = float(r["our_mean"]); base = float(r[base_col])
            except (ValueError, KeyError, TypeError):
                excl += 1; why[r.get("our_status") or "NOPARSE"] = why.get(r.get("our_status") or "NOPARSE", 0) + 1
                continue
            if st_our not in ("OK",) or st_b not in ("OK", ""):
                excl += 1
                k = f"our={st_our},base={st_b}"
                why[k] = why.get(k, 0) + 1
                continue
            used += 1
            d = math.log(ours / base)
            # 分带:Ocean 表按当场;spECK 表按名单里 10-15 批 Ocean 耗时(答三十§一.3)
            b = band_of(base) if base_col == "ocn_ms" else band_of(ocn_1015.get(r["mat"], base))
            if b is not None:
                per[b].append(d)
        print(f"\n===== 对 {label}:用 {used} 行,排除 {excl} 行({why}) =====")
        strat = []
        for i, (lo, hi) in enumerate(BANDS):
            s = stats(per[i])
            if not s:
                continue
            n, m, se = s
            strat.append((POP[i], m, se))
            gm = math.exp(m)
            pv = PRED.get(i) if label == "Ocean" else None
            ptxt = ""
            if pv:
                ptxt = f" 预测{pv[0]:.2f}-{pv[1]:.2f} " + ("命中" if pv[0] <= gm <= pv[1] else "**未命中**")
            print(f"  带[{lo},{hi if hi != float('inf') else '∞'})ms n={n:3d}  GM={gm:.3f}  "
                  f"({math.exp(m-2*se):.3f},{math.exp(m+2*se):.3f}){ptxt}")
        # 全集:人口分层加权(答三十§一.2;与 1.13-1.34 对的是这一行)
        N = sum(p for p, _, _ in strat)
        wm = sum(p * m_ for p, m_, _ in strat) / N
        wvar = sum(p * p * se_ * se_ for p, _, se_ in strat) ** 0.5 / N
        print(f"  全集(人口分层加权) GM={math.exp(wm):.3f} "
              f"({math.exp(wm-2*wvar):.3f},{math.exp(wm+2*wvar):.3f})"
              + (f" 预测1.13-1.34 " + ("命中" if 1.13 <= math.exp(wm) <= 1.34 else "**未命中**")
                 if label == "Ocean" else ""))
        print("  (单场读数;判词按答二十五§四需 (b)(c) 两场 mean±2se 同向)")


if __name__ == "__main__":
    main()
