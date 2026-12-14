#!/usr/bin/env python3
"""s2bc_run.py —— (b)(c) 双臂驱动(答三十三补记九条;由入库 v2 blob f9da3c5e 派生,只改四处:
①去 spECK 臂 ②Ocean 二进制/配置=上游基线路径 ③臂序与输出名按场 ④自检核正在跑的文件)。
env 白名单/安静门/每阵核件/解析/续跑逻辑一行不动。开跑前 pgrep 归零记 log。
用法:python3 s2bc_run.py b   # 或 c(臂序相反)
"""
import csv, hashlib, json, os, re, subprocess, sys, time

FIELD = sys.argv[1] if len(sys.argv) > 1 else "b"
assert FIELD in ("b", "c")
REPO = "/home/xueyizhou/spgemm-challenge"
OUT = f"/tmp/s2{FIELD}"
LIST = os.path.join(REPO, "compare/s2field/bc_list.csv")   # 448 全量名单(b/c 同单)
CSV = os.path.join(REPO, f"compare/s2field/{FIELD}_run.csv")
OURS = os.path.join(os.path.expanduser("~"), "spgemm-certified/spgemm_s2cand")
OURS_SHA = "5d26ecb3b30f7aafbc21ebff72b3628c061ff77bce2e8f9b7c8f9254f60bcb2e"
OCN_BIN = os.path.join(os.path.expanduser("~"), "spgemm-certified/spgemm_ocean_upstream")
OCN_CFG = os.path.join(os.path.expanduser("~"), "spgemm-certified/ocean_bench_upstream.json")
CSRTMP = f"/tmp/s2{FIELD}_csr"
ENV_BASE = {"CUDA_VISIBLE_DEVICES": "0", "USE_MEMPOOL": "1", "MP_HOST_MB": "8192",
            "D6EXP": "0", "SCOPE2": "1", "METHOD": "adaptive"}
BANNED = ("ADAPT_EXPAND", "H2DOVL", "USE_DEV_POOL", "HASH_EXPAND")
ARM_ORDER = "our->ocn" if FIELD == "b" else "ocn->our"

os.makedirs(OUT, exist_ok=True); os.makedirs(CSRTMP, exist_ok=True)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def child_env():
    e = {k: os.environ[k] for k in ("PATH", "HOME", "LD_LIBRARY_PATH") if k in os.environ}
    e.update(ENV_BASE)
    for b in BANNED:
        if b in os.environ:
            sys.exit(f"FATAL: banned env {b} is set in parent")
    return e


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


def wait_quiet(tag):
    while not quiet():
        print(f"[quiet-wait {tag}] load={open('/proc/loadavg').read().split()[0]} {time.strftime('%H:%M')}", flush=True)
        time.sleep(60)


def selfcheck():
    # 九条.3④:核正在跑的文件(realpath→hash-object==HEAD blob)与名单
    me = os.path.realpath(__file__)
    rb = subprocess.run(["git", "-C", "/tmp/mainwt", "hash-object", me], capture_output=True, text=True)
    hb = subprocess.run(["git", "-C", "/tmp/mainwt", "rev-parse", f"HEAD:{os.path.relpath(me, '/tmp/mainwt')}"],
                        capture_output=True, text=True)
    if rb.stdout.strip() != hb.stdout.strip():
        sys.exit(f"FATAL: driver file != HEAD blob ({rb.stdout.strip()[:12]} vs {hb.stdout.strip()[:12]})")
    return hb.stdout.strip()[:16]


def snapshot():
    # 九条.1:开跑快照(答三十三〇节命令)
    out = []
    out.append(subprocess.run(["date", "+%F %T %z"], capture_output=True, text=True).stdout)
    out.append(subprocess.run(["uptime"], capture_output=True, text=True).stdout)
    out.append(subprocess.run(["who"], capture_output=True, text=True).stdout)
    out.append(subprocess.run(["nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used", "--format=csv"],
                              capture_output=True, text=True).stdout)
    out.append(subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv"],
                              capture_output=True, text=True).stdout)
    left = subprocess.run(["pgrep", "-af", "s2a_run|s2bc_run|spgemm_s2cand|spgemm_ocean|runspECK"],
                          capture_output=True, text=True).stdout
    out.append(f"pgrep 计时类进程(应为空): {left or '(空)'}\n")
    return "".join(out)


def meta_line(drv_blob):
    return (f"# S2{FIELD.upper()} FIELD meta start={time.strftime('%F %T')} arm_order={ARM_ORDER} "
            f"ours_sha={sha256(OURS)} src=4e3e6bb "
            f"ocn_bin=certified/spgemm_ocean_upstream sha={sha256(OCN_BIN)} "
            f"ocn_cfg=certified/ocean_bench_upstream.json sha={sha256(OCN_CFG)}(上游 cb09396+sm90+NUM_SM114+c++17+ESC一行,track=false,10+10) "
            f"drv_blob={drv_blob} child_env={child_env()} banned={BANNED} note=双臂无spECK(用户令)")


def run_our_once(mtx, m, tag):
    try:
        r = subprocess.run([OURS, mtx], capture_output=True, timeout=1500, env=child_env(), cwd=OUT)
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT", {}
    out = (r.stdout or b"").decode(errors="replace")
    with open(os.path.join(OUT, f"{m}.our.{tag}.log"), "w") as lf:
        lf.write(meta_line(DRV_BLOB) + "\n[stdout]\n" + out + "\n[stderr]\n" + (r.stderr or b"").decode(errors="replace"))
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


def run_our(mtx, m):
    # 小阵 5 进程取中位(答二十五四节的场;入库 v2 blob f9da3c5e 的 run_our 末 10 行原样,once→run_our_once)
    d, st, _ = run_our_once(mtx, m, "r1")
    if d and d["mean"] < 1.0:
        meds = [d["mean"]]
        for k in range(2, 6):
            d2, _, _ = run_our_once(mtx, m, f"r{k}")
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
        r = subprocess.run([OCN_BIN, csr, OCN_CFG],
                           cwd=os.path.join(REPO, "ocean"), capture_output=True, timeout=1500,
                           env=child_env())
        with open(os.path.join(OUT, f"{m}.ocn.log"), "wb") as lf:
            lf.write((meta_line(DRV_BLOB) + "\n").encode() + (r.stdout or b"") + (r.stderr or b""))
        if os.path.exists(stats):
            return float(json.load(open(stats))["total_time"]), ""
        # bench.json(track=false)不写 stats.json → 从 stdout 抓 Average 行(variants40 同款)
        mo = re.search(r"Average SpGEMM time over \d+ iters:\s*([\d.eE+-]+)\s*ms",
                       (r.stdout or b"").decode(errors="replace"))
        return (float(mo.group(1)), "") if mo else (None, "NOPROF")
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    except Exception as e:
        return None, f"ERR:{type(e).__name__}"


def median5(fn, mtx, m):
    # 入库 v2 blob f9da3c5e 的 median5 原样:读数 < 1 ms 的阵,这一臂 5 进程取中位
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
    global DRV_BLOB
    DRV_BLOB = selfcheck()
    check = subprocess.run(["sha256sum", OURS], capture_output=True, text=True).stdout
    if not check.startswith(OURS_SHA):
        sys.exit(f"FATAL: ours sha drifted: {check[:16]}")
    snap = snapshot()
    with open(os.path.join(OUT, "prerun_snapshot.txt"), "w") as f:
        f.write(snap)
    print(meta_line(DRV_BLOB), flush=True)
    print("# 快照:\n" + snap, flush=True)
    mats = list(csv.DictReader(open(LIST)))
    done = {}
    if os.path.exists(CSV):
        for r in csv.DictReader(open(CSV)):
            if r.get("our_status") and r["our_status"] not in ("", "pending"):
                done[r["mat"]] = r
    f = open(CSV, "w", newline="")
    w = csv.writer(f)
    hdr = ["mat", "start_ts", "our_status", "our_mean", "our_median", "our_min", "our_call",
           "our_in", "our_out", "our_scan", "uploads", "C_nnz", "ocn_status", "ocn_ms", "note"]
    w.writerow(hdr)
    for r in done.values():
        w.writerow([r.get(k, "") for k in hdr])
    f.flush()
    for r in mats:
        m = r["mat"]; p = r["mtx_path"]
        if m in done:
            continue
        wait_quiet(m)
        ts = time.strftime("%F %T")
        got = sha256(OURS)
        if got != OURS_SHA:
            sys.exit(f"FATAL: ours sha drifted mid-field: {got[:16]}")
        if FIELD == "b":
            d, st, _ = run_our(p, m)
            o, ost = median5(run_ocn, p, m) if st != "NA-non-square" else (None, "NA-non-square")
        else:
            o, ost = median5(run_ocn, p, m)
            d, st, _ = run_our(p, m) if ost != "NA-non-square" else (None, "NA-non-square")
        w.writerow([m, ts, st or "OK",
                    "" if not d else f"{d['mean']:.4f}", "" if not d else f"{d['median']:.4f}",
                    "" if not d else f"{d['min']:.4f}", "" if not d else f"{d['call']:.4f}",
                    "" if not d else f"{d['in']:.4f}", "" if not d else f"{d['out']:.4f}",
                    "" if not d else f"{d['scan']:.4f}", "" if not d else d["uploads"],
                    "" if not d else d["C_nnz"], ost or "OK",
                    "" if o is None else f"{o:.4f}", ""])
        f.flush()
        print(f"[{m}] our={d['mean'] if d else st} ocn={o}", flush=True)
    print(f"S2{FIELD.upper()}_RUN_DONE", flush=True)


CSV_HEADER = None
if __name__ == "__main__":
    main()
