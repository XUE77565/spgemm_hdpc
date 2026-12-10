#!/usr/bin/env python3
"""cuBLAS dense-for-sparse @456(无人值守):GPU=1;900s;fail 如实;断点续跑"""
import csv, glob, os, re, subprocess
BIN="/home/xueyizhou/spgemm-challenge/spgemm_dense_cublas"; OUT="/tmp/sota456/cublas_dense.csv"
mats=sorted(glob.glob("/home/xueyizhou/spgemm-challenge/data/test_428/*.mtx"), key=os.path.getsize)
done=set()
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)):
        if r["status"]=="ok": done.add(r["mat"])
f=open(OUT,"a",newline=""); w=csv.writer(f)
if not done: w.writerow(["mat","status","time_ms","note"])
env=dict(os.environ, CUDA_VISIBLE_DEVICES="1")
for p in mats:
    m=os.path.basename(p)[:-4]
    if m in done: continue
    try:
        r=subprocess.run([BIN,p],cwd=os.path.dirname(BIN),env=env,capture_output=True,text=True,timeout=900)
        t=re.findall(r"Kernel time:\s+([\d.]+)\s*ms",r.stdout+r.stderr)
        w.writerow([m,"ok" if t else "NOPARSE",t[-1] if t else "",""]); f.flush()
    except subprocess.TimeoutExpired: w.writerow([m,"TIMEOUT","",""]); f.flush()
    except Exception as e: w.writerow([m,f"ERR:{type(e).__name__}","",""]); f.flush()
print("CUBLAS456_DONE",flush=True)
