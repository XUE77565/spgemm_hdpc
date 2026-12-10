#!/usr/bin/env python3
"""cuSPARSE @456(无人值守):我方二进制 METHOD=cu;GPU=1;600s;fail 如实;断点续跑"""
import csv, glob, os, re, subprocess
BIN="/tmp/mainwt/spgemm_c23"; OUT="/tmp/sota456/cusparse.csv"
mats=sorted(glob.glob("/home/xueyizhou/spgemm-challenge/data/test_428/*.mtx"), key=os.path.getsize)
done=set()
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)):
        if r["status"]=="ok": done.add(r["mat"])
f=open(OUT,"a",newline=""); w=csv.writer(f)
if not done: w.writerow(["mat","status","total_ms","note"])
env=dict(os.environ, CUDA_VISIBLE_DEVICES="1", METHOD="cu", WARMUP_N="3", USE_MEMPOOL="1", MP_HOST_MB="8192", D6EXP="0")
for p in mats:
    m=os.path.basename(p)[:-4]
    if m in done: continue
    try:
        r=subprocess.run([BIN,p],cwd="/tmp/mainwt",env=env,capture_output=True,text=True,timeout=600)
        out=r.stdout+r.stderr
        t=re.findall(r"Time:\s+([\d.]+)\s+ms",out)
        w.writerow([m,"ok" if t else "NOPARSE",t[-1] if t else "",""]); f.flush()
    except subprocess.TimeoutExpired: w.writerow([m,"TIMEOUT","",""]); f.flush()
    except Exception as e: w.writerow([m,f"ERR:{type(e).__name__}","",""]); f.flush()
print("CUSPARSE456_DONE",flush=True)
