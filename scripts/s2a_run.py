#!/usr/bin/env python3
"""s2a_run.py —— 首场 (a) 三臂同卡交错驱动(v2,按答二十九改:sha 核验/env 白名单/认证级安静门
+三臂各自状态列+三臂小阵 5 进程+续跑 flush+起跑时刻列+双基线 sha 首行)。

臂序:每阵 our→ocn→speck 交错((b)(c) 场相反)。件冻结:spgemm_s2cand(5d26ecb3)。
注:本场 Ocean 的 bench_detail.json 开着 track_stage_time=true(答二十八(b) 前查清,先照跑)。
"""
import csv, hashlib, json, os, re, subprocess, sys, time

REPO = "/home/xueyizhou/spgemm-challenge"
OUT = "/tmp/s2a"
LIST = os.path.join(REPO, "compare/s2field/a_list.csv")
CSV = os.path.join(REPO, "compare/s2field/a_run1.csv")
OURS = os.path.join(os.path.expanduser("~"), "spgemm-certified/spgemm_s2cand")
OURS_SHA = "5d26ecb3b30f7aafbc21ebff72b3628c061ff77bce2e8f9b7c8f9254f60bcb2e"
OURS_SRC = "4e3e6bb"
OCN_BIN = os.path.join(REPO, "ocean/spgemm")
OCN_CFG = os.path.join(REPO, "ocean/config/bench_detail.json")
SPECK_BIN = os.path.join(REPO, "spECK/build/runspECK")
SPECK_CFG = os.path.join(REPO, "spECK/config.ini")
CSRTMP = "/tmp/s2a_csr"
ENV_BASE = {"CUDA_VISIBLE_DEVICES": "0", "USE_MEMPOOL": "1", "MP_HOST_MB": "8192",
            "D6EXP": "0", "SCOPE2": "1", "METHOD": "adaptive"}
BANNED = ("ADAPT_EXPAND", "H2DOVL", "USE_DEV_POOL", "HASH_EXPAND")
ARM_ORDER = "our->ocn->speck"
DRV_BLOB = "(unset)"

os.makedirs(OUT, exist_ok=True); os.makedirs(CSRTMP, exist_ok=True)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def child_env():
    """白名单:系统三项 + ENV_BASE。首行打它(答二十九§挡2:父环境的任何开关都会静默生效)。"""
    e = {k: os.environ[k] for k in ("PATH", "HOME", "LD_LIBRARY_PATH") if k in os.environ}
    e.update(ENV_BASE)
    for b in BANNED:
        if b in os.environ:
            sys.exit(f"FATAL: banned env {b} is set in parent")
    return e


def quiet():
    """认证级安静门(confirm24_replication.py:71-80 原样):load1≤5、无非本用户 >50%CPU、两卡零计算进程;读不到=不安静。"""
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


def wait_quiet(tag):
    while not quiet():
        print(f"[quiet-wait {tag}] load={open('/proc/loadavg').read().split()[0]} {time.strftime('%H:%M')}", flush=True)
        time.sleep(60)


def meta_line():
    return (f"# S2A FIELD meta start={time.strftime('%F %T')} arm_order={ARM_ORDER} "
            f"ours={OURS} ours_sha={sha256(OURS)} src={OURS_SRC} "
            f"ocn_bin_sha={sha256(OCN_BIN)[:16]} ocn_cfg_sha={sha256(OCN_CFG)[:16]}(10+10,track_stage_time=true) "
            f"speck_bin_sha={sha256(SPECK_BIN)[:16]} speck_cfg_sha={sha256(SPECK_CFG)[:16]}(10+10) "
            f"child_env={child_env()} banned={BANNED} drv_blob={DRV_BLOB}")


def check_ours_sha():
    got = sha256(OURS)
    if got != OURS_SHA:
        sys.exit(f"FATAL: ours sha drifted: {got}")


def run_our(mtx, m):
    """我方臂:SUMMARY mean;C_nnz<0 判败(答二十九§二);log 含 stderr。"""
    def once(tag):
        try:
            r = subprocess.run([OURS, mtx], capture_output=True, timeout=1500,
                               env=child_env(), cwd=OUT)
        except subprocess.TimeoutExpired:
            with open(os.path.join(OUT, f"{m}.our.{tag}.log"), "w") as lf:
                lf.write(meta_line() + "\nTIMEOUT\n")
            return None, "TIMEOUT", {}
        out = (r.stdout or b"").decode(errors="replace")
        err = (r.stderr or b"").decode(errors="replace")
        with open(os.path.join(OUT, f"{m}.our.{tag}.log"), "w") as lf:
            lf.write(meta_line() + "\n[stdout]\n" + out + "\n[stderr]\n" + err)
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
        if g[7] < 0:
            return None, "OVERFLOW", {}
        up = re.findall(r"uploads=(\d+)", out)
        return {"mean": g[0], "median": g[1], "min": g[2], "in": g[3], "out": g[4],
                "scan": g[5], "call": g[6], "C_nnz": g[7],
                "uploads": max(int(u) for u in up) if up else ""}, "", {}

    d, st, _ = once("r1")
    if d and d["mean"] < 1.0:
        meds = [d["mean"]]
        for k in range(2, 6):
            d2, _, _ = once(f"r{k}")
            if d2:
                meds.append(d2["mean"])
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
                           env=child_env())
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
        r = subprocess.run([SPECK_BIN, mtx], cwd=os.path.dirname(SPECK_BIN),
                           capture_output=True, timeout=1500, env=child_env())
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


def median5(fn, mtx, m):
    """三臂小阵同权:mean<1ms 的阵,每臂 5 进程取中位(答二十九§二)。"""
    v, st = fn(mtx, m)
    if v is not None and v < 1.0:
        vs = [v]
        for k in range(2, 6):
            v2, _ = fn(mtx, m)
            if v2 is not None:
                vs.append(v2)
        srt = sorted(vs)
        v = srt[len(srt) // 2]
    return v, st


def main():
    # 答三十§挡.3:只从入库版起跑——工作区脚本须与 HEAD 相同;log 首行记 blob hash
    r = subprocess.run(["git", "-C", "/tmp/mainwt", "diff", "--quiet", "HEAD", "--",
                        "scripts/s2a_run.py"], capture_output=True)
    if r.returncode != 0:
        sys.exit("FATAL: scripts/s2a_run.py differs from HEAD — commit first")
    rb = subprocess.run(["git", "-C", "/tmp/mainwt", "rev-parse", "HEAD:scripts/s2a_run.py"],
                        capture_output=True, text=True)
    globals()["DRV_BLOB"] = rb.stdout.strip()[:16]
    check_ours_sha()
    mats = list(csv.DictReader(open(LIST)))
    done = {}
    if os.path.exists(CSV):
        for r in csv.DictReader(open(CSV)):
            if r.get("our_status") and r["our_status"] not in ("", "pending"):
                done[r["mat"]] = r
    print(meta_line(), flush=True)
    f = open(CSV, "w", newline="")
    w = csv.writer(f)
    w.writerow(["mat", "start_ts", "our_status", "our_mean", "our_median", "our_min", "our_call",
                "our_in", "our_out", "our_scan", "uploads", "in_place", "C_nnz",
                "ocn_status", "ocn_ms", "speck_status", "speck_ms", "note"])
    for r in done.values():   # 续跑:重写旧行后立即 flush(答二十九§二:防中途被杀丢旧行)
        w.writerow([r.get(k, "") for k in CSV_HEADER])
    f.flush()
    for r in mats:
        m = r["mat"]; p = r["mtx_path"]
        if m in done:
            continue
        wait_quiet(m)
        check_ours_sha()   # 每阵前核件(答二十九§挡1)
        ts = time.strftime("%F %T")
        d, st, _ = run_our(p, m)
        nonna = st != "NA-non-square"
        o, ost = (median5(run_ocn, p, m) if nonna else (None, "NA-non-square"))
        s, sst = (median5(run_speck, p, m) if nonna else (None, "NA-non-square"))
        w.writerow([m, ts, st or "OK",
                    "" if not d else f"{d['mean']:.4f}", "" if not d else f"{d['median']:.4f}",
                    "" if not d else f"{d['min']:.4f}", "" if not d else f"{d['call']:.4f}",
                    "" if not d else f"{d['in']:.4f}", "" if not d else f"{d['out']:.4f}",
                    "" if not d else f"{d['scan']:.4f}", "" if not d else d["uploads"],
                    "", "" if not d else d["C_nnz"],
                    ost or "OK", "" if o is None else f"{o:.4f}",
                    sst or "OK", "" if s is None else f"{s:.4f}",
                    "track_stage_time=true"])
        f.flush()
        print(f"[{m}] our={d['mean'] if d else st} ocn={o} speck={s}", flush=True)
    print("S2A_RUN_DONE", flush=True)


CSV_HEADER = ["mat", "start_ts", "our_status", "our_mean", "our_median", "our_min", "our_call",
              "our_in", "our_out", "our_scan", "uploads", "in_place", "C_nnz",
              "ocn_status", "ocn_ms", "speck_status", "speck_ms", "note"]

if __name__ == "__main__":
    main()
