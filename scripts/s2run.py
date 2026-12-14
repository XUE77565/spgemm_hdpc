#!/usr/bin/env python3
"""s2run.py —— S2 计时驱动(协议 dialog/qa-041-protocol.md)。一张运行卡 = 一次起跑 = 一个 csv;不续跑。

用法(在仓库树的根目录,由 flock 包着起;stdout 就是驱动 log):
  flock -n /tmp/s2field.lock python3 scripts/s2run.py compare/s2field/cards/<run_id>.json \
        > compare/s2field/<run_id>.log 2>&1

运行卡(json,先入库;二进制的 sha256 由 sha256sum 的输出程序化填入,不手抄):
  {"run_id": "dev0", "kind": "dev", "list": "dialog/qa-041-dev-list.csv", "list_blob": "<git blob>",
   "order": ["old", "new", "ocn"], "rotate": true,
   "arms": {"old": {"type": "ours", "path": "/abs/spgemm_s2cand", "sha256": "…", "env": {}},
            "new": {"type": "ours", "path": "/abs/cand", "sha256": "…", "env": {"MALLOC_ASYNC": "1"}},
            "ocn": {"type": "ocean", "path": "/abs/spgemm_ocean_upstream", "sha256": "…",
                    "cfg": "/abs/ocean_bench_upstream.json", "cfg_sha256": "…",
                    "convert": "/abs/ocean/convert", "convert_sha256": "…", "cwd": "/abs/ocean"}}}

起跑前自己核(任何一条不成立即退出,不写任何行):本文件、运行卡、名单都等于 HEAD 里的 blob;已跟踪的文件没有改动;
各臂文件的 sha256 等于运行卡;输出 csv 与原始 log 目录不存在;本用户名下没有别的计时进程;父环境没有禁用的开关。
每阵之前:安静门(load1 ≤ 5、无外人 > 50% CPU 的进程、两卡零计算进程;读不到 = 不安静),再核一遍各臂文件的 sha256。
每臂:首个进程的读数 < 1 ms 就再跑 4 个进程取中位;5 个里有一个失败,这一臂记失败,不拿少于 5 个的中位顶替。
我方臂:只认 "[SCOPE2] cfg warmup=10 bench=10 build=release" 的件;读数 = SUMMARY 行的 mean。
Ocean 臂:读数 = stdout 的 "Average SpGEMM time over 10 iters";N ≠ 10 记 BADN。不读 stats.json。
rotate=true 时各臂的先后按行号在全部排列里轮换;false 时每行都按 order。
"""
import csv, ctypes, hashlib, itertools, json, os, pwd, re, signal, subprocess, sys, time

ENV_BASE = {"CUDA_VISIBLE_DEVICES": "0", "USE_MEMPOOL": "1", "MP_HOST_MB": "8192",
            "D6EXP": "0", "SCOPE2": "1", "METHOD": "adaptive"}
BANNED = ("ADAPT_EXPAND", "H2DOVL", "USE_DEV_POOL", "HASH_EXPAND")
QUIET_LOAD1 = 5.0
QUIET_FOREIGN_CPU = 50.0
SMALL_MS = 1.0
NPROC = 5
TIMEOUT_S = 1500
DRIVER_NAMES = (b"s2run.py", b"s2bc_run.py", b"s2a_run.py", b"s2_variants40.py")
ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
ME = pwd.getpwuid(os.getuid()).pw_name
_LIBC = ctypes.CDLL("libc.so.6", use_errno=True)


def _pdeathsig():
    _LIBC.prctl(1, signal.SIGKILL)      # PR_SET_PDEATHSIG:驱动一死,子进程跟着死


def die(msg):
    sys.exit("FATAL: " + msg)


def git(*args):
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def blob_check(path):
    """文件必须等于 HEAD 里的同名 blob。返回 40 位 blob。"""
    rel = os.path.relpath(os.path.realpath(path), ROOT)
    if rel.startswith(".."):
        die(f"{path} is outside the repo tree {ROOT}")
    rc1, h1 = git("hash-object", os.path.realpath(path))
    rc2, h2 = git("rev-parse", f"HEAD:{rel}")
    if rc1 != 0 or rc2 != 0 or len(h1) != 40 or len(h2) != 40 or h1 != h2:
        die(f"{rel} != HEAD blob ({h1[:12]} vs {h2[:12]}) — commit first")
    return h1


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def child_env(extra):
    e = {k: os.environ[k] for k in ("PATH", "HOME", "LD_LIBRARY_PATH") if k in os.environ}
    e.update(ENV_BASE)
    for b in BANNED:
        if b in os.environ or (extra and b in extra):
            die(f"banned env {b} is set")
    if extra:
        if any(k in ENV_BASE for k in extra):
            die("arm env may not override the base env")
        e.update({str(k): str(v) for k, v in extra.items()})
    return e


def quiet():
    try:
        l1 = float(open("/proc/loadavg").read().split()[0])
        ps = subprocess.run(["ps", "-eo", "user:20=,pcpu="], capture_output=True, text=True).stdout.splitlines()
        fg = sum(1 for l in ps if l.strip() and not l.strip().startswith(ME)
                 and float(l.split()[-1]) > QUIET_FOREIGN_CPU)
        gp = len([l for l in subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                                            capture_output=True, text=True, check=True).stdout.splitlines() if l.strip()])
        return l1 <= QUIET_LOAD1 and fg == 0 and gp == 0
    except Exception:
        return False


def wait_quiet(tag):
    while not quiet():
        print(f"[quiet-wait {tag}] load={open('/proc/loadavg').read().split()[0]} {time.strftime('%F %T')}", flush=True)
        time.sleep(60)


def arm_files(spec):
    if spec["type"] == "ours":
        return [("path", "sha256")]
    return [("path", "sha256"), ("cfg", "cfg_sha256"), ("convert", "convert_sha256")]


def check_shas(arms, when):
    for name, spec in arms.items():
        for pk, sk in arm_files(spec):
            got = sha256(spec[pk])
            if got != spec[sk]:
                die(f"sha256 mismatch {when}: arm {name} {pk}={spec[pk]} got {got} card {spec[sk]}")


def leftover(arms):
    """本用户名下的别的计时进程:exe 是某一臂的二进制,或是另一个计时驱动。"""
    bins = {os.path.realpath(spec["path"]) for spec in arms.values()}
    found = []
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == os.getpid():
            continue
        try:
            exe = os.readlink(f"/proc/{d}/exe")
            argv = open(f"/proc/{d}/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        if exe in bins:
            found.append(f"{d}:{exe}")
        elif os.path.basename(argv[0]).startswith(b"python") and any(os.path.basename(a) in DRIVER_NAMES for a in argv[1:]):
            found.append(f"{d}:" + b" ".join(argv).decode(errors="replace").strip())
    return found


def cmd_out(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=60)
        return r.stdout + r.stderr
    except Exception as e:
        return f"({args[0]} failed: {type(e).__name__})\n"


def snapshot(arms):
    out = ["$ date\n" + cmd_out(["date", "+%F %T %z"]), "$ uptime\n" + cmd_out(["uptime"]), "$ who\n" + cmd_out(["who"])]
    ps = cmd_out(["ps", "-eo", "user:20,pid,pcpu,pmem,etime,args", "--sort=-pcpu"]).splitlines()
    foreign = ps[:1] + [l for l in ps[1:] if l.split() and l.split()[0] != ME][:15]
    out.append("$ ps (not %s, top 15 by cpu)\n" % ME + "\n".join(foreign) + "\n")
    out.append("$ nvidia-smi gpu\n" + cmd_out(["nvidia-smi", "--query-gpu=index,name,driver_version,temperature.gpu,utilization.gpu,memory.used,power.draw", "--format=csv"]))
    out.append("$ nvidia-smi compute-apps\n" + cmd_out(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid,process_name,used_memory", "--format=csv"]))
    out.append("$ leftover timing processes (must be empty)\n" + ("\n".join(leftover(arms)) or "(empty)") + "\n")
    return "".join(out)


SUMMARY = re.compile(r"\[SCOPE2\] adaptive SUMMARY N=10 mean=([\d.]+) median=([\d.]+) "
                     r"min=([\d.]+) in_mean=([\d.]+) out_mean=([\d.]+) scan_mean=([\d.]+) "
                     r"call_mean=([\d.]+) C_nnz=(-?\d+)")
CFG = re.compile(r"\[SCOPE2\] cfg warmup=(\d+) bench=(\d+) build=(\w+)")
AVG = re.compile(r"Average SpGEMM time over (\d+) iters:\s*([\d.eE+-]+)\s*ms")
ITER = re.compile(r"^Iteration \d+ done", re.M)


def parse_ours(out):
    """返回 (读数或 None, 状态, 附加列)。"""
    if "[SCOPE2] NA non-square" in out:
        return None, "NA-non-square", {}
    c = CFG.search(out)
    if not c or c.groups() != ("10", "10", "release"):
        return None, "BADCFG", {}
    mt = SUMMARY.search(out)
    if not mt:
        return None, "NOPARSE", {}
    g = [float(x) for x in mt.groups()[:-1]] + [int(mt.groups()[-1])]
    if g[7] < 0:
        return None, "OVERFLOW", {}
    up = re.findall(r"uploads=(\d+)", out)
    return g[0], "", {"median": g[1], "call": g[6], "in": g[3], "out": g[4], "scan": g[5],
                      "uploads": max(int(u) for u in up) if up else "", "C_nnz": g[7]}


def parse_ocean(out):
    mo = AVG.search(out)
    n_iter = len(ITER.findall(out))
    if not mo:
        return None, "NOPROF", {"N": "", "iterlines": n_iter}
    if mo.group(1) != "10":
        return None, "BADN", {"N": mo.group(1), "iterlines": n_iter}
    return float(mo.group(2)), "", {"N": mo.group(1), "iterlines": n_iter}


def run_once(spec, args, cwd, logpath, header):
    try:
        r = subprocess.run(args, capture_output=True, timeout=TIMEOUT_S, env=child_env(spec.get("env")),
                           cwd=cwd, preexec_fn=_pdeathsig)
    except subprocess.TimeoutExpired:
        with open(logpath, "w") as lf:
            lf.write(header + "\nTIMEOUT\n")
        return None, "TIMEOUT", {}
    out = (r.stdout or b"").decode(errors="replace")
    with open(logpath, "w") as lf:
        lf.write(header + "\n[stdout]\n" + out + "\n[stderr]\n" + (r.stderr or b"").decode(errors="replace")
                 + f"\n[rc] {r.returncode}\n")
    if spec["type"] == "ours":
        if r.returncode != 0:
            return None, f"RC={r.returncode}", {}
        return parse_ours(out)
    return parse_ocean(out)


EXTRA = {"ours": ["median", "call", "in", "out", "scan", "uploads", "C_nnz"], "ocean": ["N", "iterlines"]}


def measure(name, spec, mtx, m, row, out_dir, header):
    """一臂在一个阵上的读数:首个进程 < 1 ms 则共 5 个进程取中位。"""
    res = {"status": "", "ms": "", "nproc": 0, "r1": "", "min": ""}
    res.update({k: "" for k in EXTRA[spec["type"]]})
    if spec["type"] == "ours":
        args, cwd = [spec["path"], mtx], out_dir
    else:
        csr = os.path.join(out_dir, "csr", m + ".csr")
        try:
            subprocess.run([spec["convert"], mtx, csr], capture_output=True, timeout=600, check=True,
                           preexec_fn=_pdeathsig)
        except Exception as e:
            res["status"] = f"ERR:CONVERT:{type(e).__name__}"
            return res
        args, cwd = [spec["path"], csr, spec["cfg"]], spec["cwd"]
    vals = []
    for k in range(1, NPROC + 1):
        v, st, info = run_once(spec, args, cwd, os.path.join(out_dir, f"{row:03d}_{m}.{name}.r{k}.log"),
                               header + f" arm={name} proc=r{k} t={time.strftime('%F %T')}")
        if k == 1:
            res.update(info)
        if v is None:
            res["status"] = st if k == 1 else f"PROC{k}:{st}"
            res["nproc"] = len(vals)
            return res
        vals.append(v)
        if k == 1:
            res["r1"] = f"{v:.6f}"        # 原样记:小阵规则的判定用的就是这个数
            if v >= SMALL_MS:
                break
    srt = sorted(vals)
    res.update(status="OK", ms=f"{srt[len(srt) // 2]:.4f}", nproc=len(vals), min=f"{srt[0]:.4f}")
    return res


def main():
    if len(sys.argv) != 2:
        die("usage: s2run.py <card.json>")
    rc, top = git("rev-parse", "--show-toplevel")
    if rc != 0 or os.path.realpath(top) != ROOT:
        die(f"{ROOT} is not the top of a git work tree")
    rc, head = git("rev-parse", "HEAD")
    rc2, dirty = git("status", "--porcelain", "--untracked-files=no")
    if rc != 0 or rc2 != 0 or dirty:
        die("tracked files differ from HEAD:\n" + dirty)
    drv_blob = blob_check(__file__)
    card_path = sys.argv[1]
    card_blob = blob_check(card_path)
    card = json.load(open(card_path))
    for k in ("run_id", "kind", "list", "list_blob", "order", "rotate", "arms"):
        if k not in card:
            die(f"card lacks {k}")
    run_id, arms, base = card["run_id"], card["arms"], card["order"]
    if not re.fullmatch(r"[A-Za-z0-9._-]+", run_id) or card["kind"] not in ("dev", "final") or card["rotate"] not in (True, False):
        die("bad run_id, kind or rotate")
    if sorted(base) != sorted(arms) or len(arms) < 2 or not all(re.fullmatch(r"[a-z][a-z0-9]*", a) for a in arms):
        die("order must list every arm once; arm names are [a-z][a-z0-9]*")
    for name, spec in arms.items():
        if spec.get("type") not in EXTRA:
            die(f"arm {name}: unknown type")
        need = [k for pair in arm_files(spec) for k in pair] + (["cwd"] if spec["type"] == "ocean" else [])
        for k in need:
            if k not in spec or (not k.endswith("sha256") and not os.path.isabs(spec[k])):
                die(f"arm {name}: {k} missing or not an absolute path")
    list_path = os.path.join(ROOT, card["list"])
    list_blob = blob_check(list_path)
    if list_blob != card["list_blob"]:
        die(f"list blob {list_blob} != card {card['list_blob']}")
    check_shas(arms, "at start")
    for spec in arms.values():
        child_env(spec.get("env"))
    out_dir = f"/tmp/s2run_{run_id}"
    csv_path = os.path.join(ROOT, "compare", "s2field", f"{run_id}.csv")
    if os.path.exists(out_dir) or os.path.exists(csv_path):
        die(f"{out_dir} or {csv_path} exists — one card = one start; archive the old files under another name")
    lo = leftover(arms)
    if lo:
        die("other timing processes are alive: " + "; ".join(lo))
    os.makedirs(os.path.join(out_dir, "csr"))
    mats = list(csv.DictReader(open(list_path, newline="")))
    perms = [list(p) for p in itertools.permutations(base)] if card["rotate"] else [list(base)]
    tag = f"run_id={run_id} drv_blob={drv_blob[:16]} card_blob={card_blob[:16]}"
    print(f"# S2RUN meta {tag} kind={card['kind']} start={time.strftime('%F %T %z')} root={ROOT} head={head} "
          f"list={card['list']} list_blob={list_blob} rows={len(mats)} order={'>'.join(base)} rotate={card['rotate']} "
          f"quiet=load1<={QUIET_LOAD1},foreign_cpu<={QUIET_FOREIGN_CPU}%,gpu_apps=0 small=<{SMALL_MS}ms→{NPROC}proc "
          f"timeout={TIMEOUT_S}s env_base={ENV_BASE} banned={BANNED} user={ME} pid={os.getpid()} "
          f"python={sys.version.split()[0]} arms={json.dumps(arms, sort_keys=True)}", flush=True)
    snap = snapshot(arms)
    with open(os.path.join(out_dir, "prerun_snapshot.txt"), "w") as f:
        f.write(snap)
    print("# snapshot:\n" + snap, flush=True)
    names = list(base)
    hdr = ["run_id", "drv_blob", "card_blob", "row", "mat", "start_ts", "order"]
    for a in names:
        hdr += [f"{a}_{k}" for k in ["status", "ms", "nproc", "r1", "min"] + EXTRA[arms[a]["type"]]]
    f = open(csv_path, "w", newline="")
    w = csv.writer(f)
    w.writerow(hdr)
    f.flush()
    for row, r in enumerate(mats):
        m, mtx = r["mat"], r["mtx_path"]
        wait_quiet(m)
        check_shas(arms, f"before row {row} {m}")
        ts = time.strftime("%F %T")
        order = perms[row % len(perms)]
        res = {}
        for a in order:
            res[a] = measure(a, arms[a], mtx, m, row, out_dir, f"# S2RUN {tag} row={row} mat={m} order={'>'.join(order)}")
        line = [run_id, drv_blob[:16], card_blob[:16], row, m, ts, ">".join(order)]
        for a in names:
            line += [res[a][k] for k in ["status", "ms", "nproc", "r1", "min"] + EXTRA[arms[a]["type"]]]
        w.writerow(line)
        f.flush()
        print(f"[{row + 1}/{len(mats)} {m}] order={'>'.join(order)} " +
              " ".join(f"{a}={res[a]['ms'] or res[a]['status']}" for a in names), flush=True)
    f.close()
    print(f"S2RUN_DONE {tag} rows={len(mats)} end={time.strftime('%F %T %z')} leftover={leftover(arms) or '(empty)'}", flush=True)


if __name__ == "__main__":
    main()
