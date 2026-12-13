#!/usr/bin/env python3
"""s2a_run.py —— 首场 (a) 三臂同卡交错驱动(答二十七§一.3 五条 / 答二十六§五清单)。

臂序:每阵 our→ocn→speck 交错((b)(c) 场相反)。件冻结:spgemm_s2cand(5d26ecb3)。
csv 列(答二十六§五):阵/状态/我方mean/median/min/call/in/out/scan/uploads/in_place/C_nnz/Ocean/spECK。
断点续跑:csv 内已有有效行的阵跳过(单场内,不跨场拼数)。
"""
import csv, json, os, re, shutil, subprocess, sys, time

REPO = "/home/xueyizhou/spgemm-challenge"
OUT = "/tmp/s2a"
LIST = os.path.join(REPO, "compare/s2field/a_list.csv")
CSV = os.path.join(REPO, "compare/s2field/a_run1.csv")
OURS = os.path.join(os.path.expanduser("~"), "spgemm-certified/spgemm_s2cand")
OURS_SHA = "5d26ecb3b30f7aafbc21ebff72b3628c061ff77bce2e8f9b7c8f9254f60bcb2e"
OURS_SRC = "4e3e6bb"
OCN_CFG = os.path.join(REPO, "ocean/config/bench_detail.json")   # 实际生效(已恢复 10+10)
SPECK = os.path.join(REPO, "spECK")
CSRTMP = "/tmp/s2a_csr"
ENV_BASE = {"CUDA_VISIBLE_DEVICES": "0", "USE_MEMPOOL": "1", "MP_HOST_MB": "8192",
            "D6EXP": "0", "SCOPE2": "1", "METHOD": "adaptive"}
BANNED = ("ADAPT_EXPAND", "H2DOVL", "USE_DEV_POOL", "HASH_EXPAND")
ARM_ORDER = "our->ocn->speck"

os.makedirs(OUT, exist_ok=True); os.makedirs(CSRTMP, exist_ok=True)


def meta_line():
    return (f"# S2A FIELD meta start={time.strftime('%F %T')} arm_order={ARM_ORDER} "
            f"ours={OURS} sha={OURS_SHA[:16]} src={OURS_SRC} "
            f"ocn_cfg_sha={sha256(OCN_CFG)[:16]}(10+10) speck=config.ini(10+10) "
            f"env={ENV_BASE} banned={BANNED}")


def sha256(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def quiet():
    try:
        load1 = float(open("/proc/loadavg").read().split()[0])
    except Exception:
        return True
    return load1 < 6.0


def wait_quiet(tag):
    while not quiet():
        print(f"[quiet-wait {tag}] load high, waiting 60s", flush=True)
        time.sleep(60)


def run_our(mtx, m):
    """我方臂:取 SUMMARY mean;<1ms 的阵 5 进程取中位(答二十六§五)。in_place 列 release 件
    打不出(答二十七§一.4:决策留档由 DBG 件场外跑),留空。"""
    def once2(tag):
        env = dict(os.environ)
        for k in ENV_BASE:
            env[k] = ENV_BASE[k]
        for b in BANNED:
            if env.get(b):
                sys.exit(f"FATAL: banned env {b} is set")
        try:
            r = subprocess.run([OURS, mtx], capture_output=True, timeout=1500,
                               env=env, cwd=OUT)
        except subprocess.TimeoutExpired:
            with open(os.path.join(OUT, f"{m}.our.{tag}.log"), "w") as lf:
                lf.write(meta_line() + "\nTIMEOUT\n")
            return None, "TIMEOUT", {}
        out = (r.stdout or b"").decode(errors="replace")
        with open(os.path.join(OUT, f"{m}.our.{tag}.log"), "w") as lf:
            lf.write(meta_line() + "\n" + out)
        if r.returncode != 0:
            return None, f"RC={r.returncode}", {}
        if "[SCOPE2] NA non-square" in out:
            return None, "NA-non-square", {}
        mt = re.search(r"\[SCOPE2\] adaptive SUMMARY N=10 mean=([\d.]+) median=([\d.]+) "
                       r"min=([\d.]+) in_mean=([\d.]+) out_mean=([\d.]+) scan_mean=([\d.]+) "
                       r"call_mean=([\d.]+) C_nnz=(-?\d+)", out)
        if not mt:
            return None, "NOPARSE", {}
        g = [float(x) for x in mt.groups()[:-1]] + [int(mt.groups()[-1])]
        up = re.findall(r"uploads=(\d+)", out)
        return {"mean": g[0], "median": g[1], "min": g[2], "in": g[3], "out": g[4],
                "scan": g[5], "call": g[6], "C_nnz": g[7],
                "uploads": max(int(u) for u in up) if up else ""}, "", {}

    d, st, _ = once2("r1")
    if d and d["mean"] < 1.0:   # 小阵:5 进程取中位
        meds = [d["mean"]]
        for k in range(2, 6):
            d2, st2, _ = once2(f"r{k}")
            if d2:
                meds.append(d2["mean"])
            elif st2 == "NA-non-square":
                return None, st2, {}
        srt = sorted(meds)
        d["mean"] = srt[len(srt) // 2]
        d["min"] = min(meds)
    return d, st, {}


def run_ocn(mtx, m):
    csr = os.path.join(CSRTMP, m + ".csr")
    stats = os.path.join(REPO, "ocean", "stats.json")
    try:
        if not os.path.exists(csr):
            subprocess.run([os.path.join(REPO, "ocean/convert"), mtx, csr],
                           capture_output=True, timeout=600, check=True)
        if os.path.exists(stats):
            os.remove(stats)
        r = subprocess.run(["./spgemm", csr, "config/bench_detail.json"],
                           cwd=os.path.join(REPO, "ocean"), capture_output=True, timeout=1500,
                           env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
        with open(os.path.join(OUT, f"{m}.ocn.log"), "wb") as lf:
            lf.write((meta_line() + "\n").encode() + (r.stdout or b"") + (r.stderr or b""))
        if not os.path.exists(stats):
            return None, "NOPROF"
        return float(json.load(open(stats))["total_time"]), ""
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    except Exception as e:
        return None, f"ERR:{type(e).__name__}"


def run_speck(mtx, m):
    try:
        r = subprocess.run([os.path.join(SPECK, "build/runspECK"), mtx],
                           cwd=SPECK, capture_output=True, timeout=1500,
                           env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
        with open(os.path.join(OUT, f"{m}.speck.log"), "wb") as lf:
            lf.write((meta_line() + "\n").encode() + (r.stdout or b"") + (r.stderr or b""))
        mt = re.search(r"var-SpGEMM SpGEMM:\s*([\d.]+)\s*ms", (r.stdout or b"").decode(errors="replace"))
        if not mt:
            return None, "NOPARSE"
        return float(mt.group(1)), ""
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    except Exception as e:
        return None, f"ERR:{type(e).__name__}"


def main():
    mats = list(csv.DictReader(open(LIST)))
    done = {}
    if os.path.exists(CSV):
        for r in csv.DictReader(open(CSV)):
            if r.get("status") and r["status"] not in ("", "pending"):
                done[r["mat"]] = r
    print(meta_line(), flush=True)
    with open(CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mat", "status", "our_mean", "our_median", "our_min", "our_call",
                    "our_in", "our_out", "our_scan", "uploads", "in_place", "C_nnz",
                    "ocn_ms", "speck_ms", "note"])
        for r in mats:
            m = r["mat"]; p = r["mtx_path"]
            if m in done:
                w.writerow([done[m].get(k, "") for k in
                            ["mat", "status", "our_mean", "our_median", "our_min", "our_call",
                             "our_in", "our_out", "our_scan", "uploads", "in_place", "C_nnz",
                             "ocn_ms", "speck_ms", "note"]])
                continue
            wait_quiet(m)
            d, st, _ = run_our(p, m)
            o, ost = run_ocn(p, m) if st != "NA-non-square" else (None, "NA-non-square")
            s, sst = run_speck(p, m) if st != "NA-non-square" else (None, "NA-non-square")
            status = st or "OK"
            note = ";".join(x for x in (ost, sst) if x and x != "OK")
            w.writerow([m, status,
                        "" if not d else f"{d['mean']:.4f}", "" if not d else f"{d['median']:.4f}",
                        "" if not d else f"{d['min']:.4f}", "" if not d else f"{d['call']:.4f}",
                        "" if not d else f"{d['in']:.4f}", "" if not d else f"{d['out']:.4f}",
                        "" if not d else f"{d['scan']:.4f}", "" if not d else d["uploads"],
                        "", "" if not d else d["C_nnz"],
                        "" if o is None else f"{o:.4f}", "" if s is None else f"{s:.4f}", note])
            f.flush()
            print(f"[{m}] our={d['mean'] if d else status} ocn={o} speck={s}", flush=True)
    print("S2A_RUN_DONE", flush=True)


if __name__ == "__main__":
    main()
