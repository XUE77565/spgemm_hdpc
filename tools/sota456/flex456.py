#!/usr/bin/env python3
"""FlexSpGEMM @456(无人值守):src/test -d 0 -aat 0 -tau 0.7 -csr2tile gpu→CUDA错重试cpu;
parse results_tile.csv 追加行(time_tile=cols[7],nnz=cols[5]);GPU=1;1500s;fail 如实;断点续跑"""
import csv, glob, os, subprocess
REPO="/home/xueyizhou/spgemm-challenge"; FLEX=REPO+"/external_sota/FlexSpGEMM"; SRC=FLEX+"/src"
OUT="/tmp/sota456/flex.csv"
mats=sorted(glob.glob(REPO+"/data/test_428/*.mtx"), key=os.path.getsize)
done={}
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT)):
        if r["status"]=="ok": done[r["mat"]]=r
f=open(OUT,"a",newline=""); w=csv.writer(f)
if not done: w.writerow(["mat","status","time_tile_ms","nnzC","backend","note"])
res_csv=SRC+"/../result/results_tile.csv" if os.path.exists(SRC+"/../result/results_tile.csv") else FLEX+"/result/results_tile.csv"
env=dict(os.environ, CUDA_VISIBLE_DEVICES="1")
def run_one(path,backend):
    off=os.path.getsize(res_csv) if os.path.exists(res_csv) else 0
    try:
        p=subprocess.run(["./test","-d","0","-aat","0","-tau","0.7","-csr2tile",backend,path],
                         cwd=SRC,env=env,capture_output=True,text=True,timeout=1500)
    except subprocess.TimeoutExpired:
        return None,"TIMEOUT"
    err=p.stdout+p.stderr
    if "CUDA error" in err or p.returncode!=0:
        return None,"CUDA-ERR:"+(err.split("CUDA error")[1][:40].strip().replace("\n"," ") if "CUDA error" in err else str(p.returncode))
    try:
        with open(res_csv) as fh:
            fh.seek(off); new=fh.read().strip().splitlines()
        if not new: return None,"NOCSV"
        cols=new[-1].split(",")
        return (float(cols[7]),int(cols[5]),backend),""
    except Exception as e: return None,f"PARSE:{e}"
for p in mats:
    m=os.path.basename(p)[:-4]
    if m in done:
        w.writerow([done[m]["mat"],done[m]["status"],done[m]["time_tile_ms"],done[m]["nnzC"],done[m]["backend"],done[m].get("note","")]); f.flush(); continue
    r,err=run_one(p,"gpu"); backend="gpu"
    if r is None and ("CUDA-ERR" in err or "TIMEOUT" in err):
        r2,err2=run_one(p,"cpu"); backend="cpu"
        if r2: r=r2
        else: err=err+";cpu:"+err2
    if r: w.writerow([m,"ok",f"{r[0]:.3f}",r[1],backend,""]); f.flush()
    else: w.writerow([m,"FAIL",backend,err[:80]]); f.flush()
print("FLEX456_DONE",flush=True)
