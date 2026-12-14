#!/usr/bin/env python3
"""s2_variants40.py —— 40 阵三变体对照(九条.5,名单已入库 2008e46;判据先于数据)。
三变体(每阵同卡交错三遍):
  A 现役件 ocean/spgemm + bench_detail.json(track=true,= (a) 场配置)
  B 现役件 + bench.json(track=false)
  C 上游件 certified/spgemm_ocean_upstream + bench.json
换算因子(进 s2_verdict.py 用):组 g 的因子 = exp(组内 mean ln(A÷C));分组 <0.3/0.3-1/≥1ms;
B 用于分离"分段开销"与"件差异"。2se 随行。
"""
import csv, json, os, subprocess, sys, time, math

REPO = "/home/xueyizhou/spgemm-challenge"
OUT = "/tmp/s2var40"
LIST = os.path.join(REPO, "compare/s2field/variants40_list.csv")
CSV = os.path.join(REPO, "compare/s2field/variants40.csv")
CUR_BIN = os.path.join(REPO, "ocean/spgemm")            # 现役 c8869939
UP_BIN = os.path.expanduser("~/spgemm-certified/spgemm_ocean_upstream")
CFG_D = os.path.join(REPO, "ocean/config/bench_detail.json")
CFG_B = os.path.expanduser("~/spgemm-certified/ocean_bench_upstream.json")
CSRTMP = "/tmp/s2var40_csr"
VARIANTS = [("A_cur_detail", CUR_BIN, CFG_D), ("B_cur_bench", CUR_BIN, CFG_B),
            ("C_up_bench", UP_BIN, CFG_B)]
os.makedirs(OUT, exist_ok=True); os.makedirs(CSRTMP, exist_ok=True)


def quiet():
    try:
        l1 = float(open("/proc/loadavg").read().split()[0])
        ps = subprocess.run(["ps", "-eo", "user:20=,pcpu="], capture_output=True, text=True).stdout.splitlines()
        fg = sum(1 for l in ps if l.strip() and not l.strip().startswith("xueyizhou")
                 and float(l.split()[-1]) > 50.0)
        gp = len([l for l in subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                                            capture_output=True, text=True).stdout.splitlines() if l.strip()])
        return l1 <= 5 and fg == 0 and gp == 0
    except Exception:
        return False


def run_variant(tag, binp, cfg, csr, m):
    stats = os.path.join(REPO, "ocean", "stats.json")
    if os.path.exists(stats):
        os.remove(stats)
    try:
        r = subprocess.run([binp, csr, cfg], cwd=os.path.join(REPO, "ocean"), capture_output=True,
                           timeout=1500, env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
    except subprocess.TimeoutExpired:
        return None
    if os.path.exists(stats):
        return json.load(open(stats))["total_time"]
    import re as _re
    m = _re.search(r"Average SpGEMM time over \d+ iters:\s*([\d.eE+-]+)\s*ms", (r.stdout or b"").decode(errors="replace"))
    return float(m.group(1)) if m else None


def main():
    print(f"# variants40 start={time.strftime('%F %T')} 名单=variants40_list.csv(2008e46 先于数据)", flush=True)
    mats = list(csv.DictReader(open(LIST)))
    rows = {}
    if os.path.exists(CSV):
        for r in csv.DictReader(open(CSV)):
            if r.get("A") and r.get("B") and r.get("C"):
                rows[r["mat"]] = r
    f = open(CSV, "w", newline="")
    w = csv.writer(f)
    w.writerow(["mat", "ocn_1015_ms", "A_cur_detail", "B_cur_bench", "C_up_bench"])
    for r in mats:
        m = r["mat"]
        if m not in rows:
            csr = os.path.join(CSRTMP, m + ".csr")
            if not os.path.exists(csr):
                subprocess.run([os.path.join(REPO, "ocean/convert"), r["mtx_path"], csr],
                               capture_output=True, timeout=600, check=True)
            vals = {}
            while not quiet():
                time.sleep(60)
            for tag, binp, cfg in VARIANTS:
                vals[tag] = run_variant(tag, binp, cfg, csr, m)
            rows[m] = {"ocn_1015_ms": r["ocn_1015_ms"],
                       "A_cur_detail": vals["A_cur_detail"], "B_cur_bench": vals["B_cur_bench"],
                       "C_up_bench": vals["C_up_bench"]}
            print(f"[{m}] A={vals['A_cur_detail']} B={vals['B_cur_bench']} C={vals['C_up_bench']}", flush=True)
        rr = rows[m]
        w.writerow([m, rr["ocn_1015_ms"], rr["A_cur_detail"], rr["B_cur_bench"], rr["C_up_bench"]])
        f.flush()
    # 因子计算(组内 mean ln(A/C))
    groups = {"<0.3": lambda t: t < 0.3, "0.3-1": lambda t: 0.3 <= t < 1.0, ">=1": lambda t: t >= 1.0}
    print("\n# 换算因子(A_cur_detail ÷ C_up_bench):")
    for gname, pred in groups.items():
        ds = []
        for m, rr in rows.items():
            try:
                a, c, t = float(rr["A_cur_detail"]), float(rr["C_up_bench"]), float(rr["ocn_1015_ms"])
            except (TypeError, ValueError):
                continue
            if a > 0 and c > 0 and pred(t):
                ds.append(math.log(a / c))
        if ds:
            n = len(ds); mean = sum(ds) / n
            se = (sum((x - mean) ** 2 for x in ds) / max(n - 1, 1) / n) ** 0.5 if n > 1 else 0
            print(f"  {gname}: n={n} factor={math.exp(mean):.4f} ±{2*se:.4f}(2se ln)")
    print("VARIANTS40_DONE", flush=True)


if __name__ == "__main__":
    main()
