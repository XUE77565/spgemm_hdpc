#!/usr/bin/env python3
"""spECK @456(卡0):runspECK <mtx> config.ini;parse 'var-SpGEMM SpGEMM: T ms';600s;fail 如实;断点续跑"""
import csv, glob, os, re, subprocess
REPO="/home/xueyizhou/spgemm-challenge"; BIN=REPO+"/spECK/build/runspECK"; CWD=REPO+"/spECK"
OUT="/tmp/sota456/speck.csv"
mats=sorted(glob.glob(REPO+"/data/test_428/*.mtx"), key=os.path.getsize)
done=set()
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)):
        if r["status"]=="ok": done.add(r["mat"])
f=open(OUT,"a",newline=""); w=csv.writer(f)
if not done: w.writerow(["mat","status","spgemm_ms","note"])
env=dict(os.environ, CUDA_VISIBLE_DEVICES="0")
for p in mats:
    m=os.path.basename(p)[:-4]
    if m in done: continue
    try:
        r=subprocess.run([BIN,p,"config.ini"],cwd=CWD,env=env,capture_output=True,text=True,timeout=600)
        t=re.findall(r"var-SpGEMM SpGEMM:\s+([\d.]+)\s*ms",r.stdout+r.stderr)
        w.writerow([m,"ok" if t else "NOPARSE",t[-1] if t else "",""]); f.flush()
    except subprocess.TimeoutExpired: w.writerow([m,"TIMEOUT","",""]); f.flush()
    except Exception as e: w.writerow([m,f"ERR:{type(e).__name__}","",""]); f.flush()
print("SPECK456_DONE",flush=True)
