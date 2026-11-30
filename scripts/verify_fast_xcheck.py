#!/usr/bin/env python3
"""verify_fast_xcheck.py —— B 层等价件对拍(qa-021):A 层抽 N 阵(双修复件转储)→ ocean convert 转 csr → 官方正本(mtx)与 verify_fast(csr)
四个数 + 判定逐项比。benign 计数口径两边本就不同(官方只算抵消零,fast 算所有零值条目),只比 L1/L2/L3/判定/max_rel。"""
import csv, os, re, subprocess, sys, shutil
REPO=os.path.expanduser('~/spgemm-challenge'); WT='/tmp/mainwt'; W=os.path.expanduser('~/truth_X'); OC=f'{REPO}/ocean'
def find(m):
    for s in ('ocean/square','first100'):
        if os.path.exists(f'{REPO}/data/{s}/{m}.mtx'): return f'{REPO}/data/{s}/{m}.mtx'
def grab(o):
    g=lambda pat:(re.search(pat,o).group(1) if re.search(pat,o) else '')
    v='PASS' if '判定: PASS' in o and '(nerr)' not in o else ('PASS(nerr)' if '判定: PASS(nerr)' in o else ('FAIL' if '判定: FAIL' in o else 'ERROR'))
    return g(r'L1 集合错行:\s*(\d+)'),g(r'L2 乱序行:\s*(\d+)'),g(r'L3 数值错行:\s*(\d+)'),g(r'全局最大相对误差:\s*([\d.e+-]+)'),v
mats=sys.argv[1].split(',') if len(sys.argv)>1 else None
if mats is None:
    rows=[r['mat'] for r in csv.DictReader(open(f'{WT}/compare/batch437/truth_A_layer.csv')) if r['verdict'].startswith('PASS')]
    import random; random.seed(11); mats=random.sample(rows,20)
os.makedirs(f'{W}/results',exist_ok=True); agree=0; n=0
for m in mats:
    p=find(m); os.makedirs(f'{W}/results/matrices/{m}',exist_ok=True)
    subprocess.run(['/tmp/mainwt/spgemm_fxw',p],capture_output=True,text=True,cwd=W,env=dict(os.environ,USE_MEMPOOL='1',MP_HOST_MB='8192',D6EXP='0',METHOD='adaptive',WARMUP_N='0',CUDA_VISIBLE_DEVICES=os.environ.get('XC_GPU','0')),timeout=1800)
    src=f'{W}/results/matrices/{m}/self_product_adaptive.mtx'
    if not os.path.exists(src): print(f'{m}: NODUMP'); continue
    off=grab(subprocess.run(['python3',f'{WT}/scripts/verify_sorted_truth.py',p,src],capture_output=True,text=True,env=dict(os.environ,PYTHONWARNINGS='ignore')).stdout)
    if off[4]=='FAIL' and off[0]=='0' and off[1]=='0' and off[2] not in ('','0'):   # 官方不内嵌归一口径:L1=L2=0 且 L3>0 → l3_diag NERR_MAX ≤ 1e-10 过
        d=subprocess.run(['python3',f'{WT}/scripts/l3_diag.py',p,f'def={src}','--list','1'],capture_output=True,text=True,env=dict(os.environ,PYTHONWARNINGS='ignore')).stdout
        nm=re.search(r'NERR_MAX def ([\d.e+-]+)',d); off=off[:4]+('PASS(nerr)' if nm and float(nm.group(1))<=1e-10 else 'FAIL',)
    csr=f'{W}/{m}.csr'; rc=subprocess.run([f'{OC}/convert',src,csr],capture_output=True)
    if rc.returncode!=0: print(f'{m}: CONVERTFAIL {rc.stderr[-120:]}'); os.remove(src); continue
    fast=grab(subprocess.run(['python3',f'{WT}/scripts/verify_fast.py',p,csr],capture_output=True,text=True,env=dict(os.environ,PYTHONWARNINGS='ignore')).stdout)
    os.remove(src); os.remove(csr); shutil.rmtree(f'{W}/results/matrices/{m}',ignore_errors=True)
    ok = off[:3]==fast[:3] and off[4]==fast[4] and abs(float(off[3] or 0)-float(fast[3] or 0))<=1e-3*max(float(off[3] or 0),1e-300)   # L3 行数允许个别差:官方按 dict 配对含 benign 行,fast 只在配对条目上算
    n+=1; agree+=ok; print(f'{m:<22} 官方 {off}  fast {fast}  {"✓" if ok else "✗"}',flush=True)
print(f'# 对拍 {n} 阵,全同 {agree}/{n}'); print('XCHECK_DONE')
