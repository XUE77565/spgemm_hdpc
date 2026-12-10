#!/usr/bin/env python3
"""HSMU @456(无人值守):BIN mat;parse cnnz+相位和;GPU=1;600s 超时;fail 如实记;断点续跑"""
import csv, glob, os, re, subprocess
REPO="/home/xueyizhou/spgemm-challenge"; BIN=REPO+"/external_sota/HSMU-SpGEMM/evaluation/script/test"
OUT="/tmp/sota456/hsmu.csv"
mats=sorted(glob.glob(REPO+"/data/test_428/*.mtx"), key=os.path.getsize)
done=set()
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)):
        if r["status"]=="ok": done.add(r["mat"])
f=open(OUT,"a",newline=""); w=csv.writer(f)
if not done: w.writerow(["mat","status","total_ms","cnnz","note"])
env=dict(os.environ, CUDA_VISIBLE_DEVICES="1")
for p in mats:
    m=os.path.basename(p)[:-4]
    if m in done: continue
    try:
        r=subprocess.run([BIN,p],cwd=os.path.dirname(BIN),env=env,capture_output=True,text=True,timeout=600)
        out=r.stdout+r.stderr
        cnnz=re.findall(r"cnnz = (\d+)",out)
        ph=[float(x) for x in re.findall(r"run time for \w+ is ([\d.]+)",out)]
        tot=sum(ph) if ph else -1
        w.writerow([m,"ok" if ph else "NOPARSE",f"{tot:.3f}",cnnz[-1] if cnnz else "",""]); f.flush()
    except subprocess.TimeoutExpired: w.writerow([m,"TIMEOUT","","",""]); f.flush()
    except Exception as e: w.writerow([m,f"ERR:{type(e).__name__}","","",""]); f.flush()
print("HSMU456_DONE",flush=True)
