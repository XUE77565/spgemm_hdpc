#!/usr/bin/env python3
"""TileSpGEMM @456(无人值守):BIN -d 0 mat;parse stir_spgemm_time;GPU=1;900s;fail 如实;断点续跑"""
import csv, glob, os, re, subprocess
REPO="/home/xueyizhou/spgemm-challenge"; BIN=REPO+"/external_sota/TileSpGEMM/test"
OUT="/tmp/sota456/tile.csv"
mats=sorted(glob.glob(REPO+"/data/test_428/*.mtx"), key=os.path.getsize)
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
        r=subprocess.run([BIN,"-d","0",p],cwd=os.path.dirname(BIN),env=env,capture_output=True,text=True,timeout=900)
        out=r.stdout+r.stderr
        t=re.findall(r"new stir_spgemm_time = ([\d.]+)",out)
        w.writerow([m,"ok" if t else "NOPARSE",t[-1] if t else "",""]); f.flush()
    except subprocess.TimeoutExpired: w.writerow([m,"TIMEOUT","",""]); f.flush()
    except Exception as e: w.writerow([m,f"ERR:{type(e).__name__}","",""]); f.flush()
print("TILE456_DONE",flush=True)
