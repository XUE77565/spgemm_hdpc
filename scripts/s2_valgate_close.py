#!/usr/bin/env python3
"""s2_valgate_close.py —— 值级门关门跑(判据见 dialog/qa-036-valgate-close.md,先于本脚本数据入 git)。

对 stage1 两态 60 阵 + stage2 三阵×21 转储,逐个:scipy 真值 → L1/L2/L3(nerr 口径)。
输出 compare/s2valgate/close_table.csv + 终判行。纯 CPU。
"""
import csv, os, subprocess, sys

REPO = "/home/xueyizhou/spgemm-challenge"
WT = "/tmp/mainwt"
DUMP = "/tmp/s2valgate/dump"
ST2 = "/tmp/s2valgate/stage2"
OUT = os.path.join(REPO, "compare/s2valgate/close_table.csv")
BATTERY = "/tmp/overnight/battery.txt"
NERR_MAX_LINE = 1e-10


def find_mtx(m):
    for d in ("data/ocean/square", "data/first100", "data/train_disp", "data/test_428", "/tmp/mainwt/data/synth_v2"):
        p = os.path.join(REPO, d, m + ".mtx")
        if os.path.exists(p):
            return p
    return None


def judge_one(A, dump):
    """跑 l3_diag.py,解析 NERR_MAX/OFFICIAL_BAD_ROWS;L1/L2 由 verify_sorted_truth 出。"""
    r = subprocess.run([sys.executable, os.path.join(WT, "scripts/l3_diag.py"), A,
                        f"dump={dump}"], capture_output=True, text=True, timeout=7200)
    nerr = None
    for ln in r.stdout.splitlines():
        if ln.startswith("NERR_MAX"):
            nerr = float(ln.split()[2])
    v = subprocess.run([sys.executable, os.path.join(REPO, "scripts/verify_sorted_truth.py"),
                        A, dump], capture_output=True, text=True, timeout=7200)
    vout = v.stdout + v.stderr
    # 门线(答二十八§一.6/Fable):L1 集合错行=0 且 L2 乱序行=0;官方 rel 口径的 L3 行数只记录不判
    # (深度相消条目 rel 必爆,nerr 才是判据;例:bcsstk12 r0 rel_max=2e-1 而 NERR_MAX=4.4e-16)
    l1 = l2 = None
    for ln in vout.splitlines():
        if ln.startswith("L1 集合错行:"):
            l1 = int(ln.split(":")[1].split("(")[0])
        elif ln.startswith("L2 乱序行:"):
            l2 = int(ln.split(":")[1])
    ok = (l1 == 0 and l2 == 0)
    return nerr, ok, f"L1={l1} L2={l2} relrec"


def main():
    rows = []
    mats = [ln.strip() for ln in open(BATTERY) if ln.strip()]
    # 去重(电池里 hcircuit 出现两次,答二十八§一.1)
    seen = set()
    uniq = []
    for m in mats:
        if m not in seen:
            seen.add(m)
            uniq.append(m)
    print(f"# battery 去重后 {len(uniq)} 阵(原始 {len(mats)})", flush=True)
    for m in uniq:
        m = os.path.basename(m)
        if m.endswith(".mtx"):
            m = m[:-4]
        A = find_mtx(m)
        if not A:
            rows.append([m, "-", "-", "-", "A_NOT_FOUND", "", ""]); continue
        for side in ("base", "new"):
            dump = os.path.join(DUMP, side, m + ".mtx")
            if not os.path.exists(dump):
                rows.append([m, side, "-", "-", "DUMP_MISSING", "", ""]); continue
            nerr, ok, last = judge_one(A, dump)
            verdict = "PASS" if (ok and nerr is not None and nerr <= NERR_MAX_LINE) else "FAIL"
            rows.append([m, side, f"{nerr}" if nerr is not None else "", "0" if ok else "?",
                         verdict, "", last[:80]])
            print(f"[{m}/{side}] nerr={nerr} verdict={verdict}", flush=True)
    # stage2:3 阵 × r0..r20(release 21 遍)
    for m in ("bcsstk12", "bcsstk15", "bcsstk38"):
        A = find_mtx(m)
        if not A:
            continue
        for k in range(0, 21):
            dump = os.path.join(ST2, f"{m}.r{k}.mtx")
            if not os.path.exists(dump):
                rows.append([m, f"r{k}", "-", "-", "DUMP_MISSING", "", ""]); continue
            nerr, ok, last = judge_one(A, dump)
            verdict = "PASS" if (ok and nerr is not None and nerr <= NERR_MAX_LINE) else "FAIL"
            rows.append([m, f"s2r{k}", f"{nerr}" if nerr is not None else "", "0" if ok else "?",
                         verdict, "", last[:80]])
            print(f"[{m}/r{k}] nerr={nerr} verdict={verdict}", flush=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mat", "arm", "NERR_MAX", "L1L2", "verdict", "note", "last_line"])
        w.writerows(rows)
    nfail = sum(1 for r in rows if r[4] == "FAIL" or r[4].endswith("_MISSING") or r[4] == "A_NOT_FOUND")
    print(f"VALGATE_CLOSE_DONE total={len(rows)} fail={nfail}", flush=True)


if __name__ == "__main__":
    main()
