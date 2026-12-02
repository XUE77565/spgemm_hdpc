#!/usr/bin/env python3
"""phase_map.py —— qa-023 §2:中段相位图(阻塞所有动刀)。件 = spgemm_fx(766096e,与 confirm22 同二进制)。

名单:ocean 耗时 [3,10)ms 档全量 + 对照(<1ms 15 / [2,3) 10 / ≥30 15)。
每阵一次(confirm 口径 WARMUP_N=3,单轮,相位是 GPU 事件不怕 CPU 吵,怕共卡 → GPU0):
  ① 各 [hash-prof] 相位 ms + TOTAL(相位和);
  ② 整次调用墙钟(用程序 [dbg] 时间戳:read done → 末行)− TOTAL = 相位外;
  ③ 程序打印 nnz、结果 nnz;
  ④ bin 占比(有 dump 则算);
输出 compare/batch437/phase_map.csv + 分档汇总表(stdout)。
用法:python3 -I scripts/phase_map.py [--gpu 0] [--bin /tmp/mainwt/spgemm_fx] [--limit N]
"""
import csv, os, re, subprocess, sys, time, argparse, shutil, statistics

REPO = os.path.expanduser('~/spgemm-challenge'); WT = '/tmp/mainwt'
CONF = f'{REPO}/compare/batch437/confirm22_1130.csv'
OUT = f'{WT}/compare/batch437/phase_map.csv'
WORK = os.path.expanduser('~/phase_map')
RUNENV = dict(USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', METHOD='adaptive', WARMUP_N='3')
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
PH = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
DBG = re.compile(r'\[dbg\s+([\d.]+) ms\]')
NNZ = re.compile(r'nnz = (\d+)')

def find(m):
    for sub in ('ocean/square', 'first100'):
        p = f'{REPO}/data/{sub}/{m}.mtx'
        if os.path.exists(p): return p

def dump_bins(m):
    p = f'/tmp/sigdump/{m}.bin'
    if not os.path.exists(p): return {}
    import struct
    with open(p, 'rb') as f:
        n, _ = struct.unpack('<ii', f.read(8)); a = [np_from(f, n) for _ in range(5)]
    import collections
    bk = a[3]; tot = sum(len(np_nonzero(bk == b)) for b in set(bk.tolist())) or 1
    return {f'bin{b}': round(len(np_nonzero(bk == b)) / tot, 4) for b in sorted(set(bk.tolist()))}

def np_from(f, n):
    import numpy as np
    return np.frombuffer(f.read(4 * n), dtype='<i4').copy()
def np_nonzero(x):
    import numpy as np
    return np.nonzero(x)[0]

def run_one(m, p, binary, gpu):
    os.makedirs(f'{WORK}/results/matrices/{m}', exist_ok=True)
    env = dict(os.environ, **RUNENV, CUDA_VISIBLE_DEVICES=str(gpu))
    try: r = subprocess.run([binary, p], capture_output=True, text=True, env=env, cwd=WORK, timeout=1800)
    except subprocess.TimeoutExpired: return None
    o = r.stdout + r.stderr
    # 程序跑 WARMUP_N+1 轮,每轮末尾打一次 TOTAL;取最后一轮(计时轮)的相位
    rounds = re.split(r'\[hash-prof\] TOTAL\(GPU\)', o)
    segs = [x for x in rounds if 'hash-prof' in x]   # 每段含本轮的相位行
    if not segs: return None
    last = segs[-1]
    ph = dict((k, float(v)) for k, v in PH.findall(last))
    tot = TOT.findall(o); T_last = float(tot[-1])
    tl = re.findall(r'Time:\s+([\d.]+) ms', o)
    wall = float(tl[-1]) if tl else T_last   # 程序自计的单次调用墙钟(含相位外)
    nnz = NNZ.search(o); nnz = nnz.group(1) if nnz else ''
    shutil.rmtree(f'{WORK}/results/matrices/{m}', ignore_errors=True)
    row = dict(mat=m, confirm=round(T_last - ph.get('h2d', 0) - ph.get('d2h', 0), 3),
               TOTAL=round(T_last, 3), wall=round(wall, 3), phase_out=round(wall - T_last, 3),
               result_nnz=nnz)
    row.update({f'ph_{k}': v for k, v in sorted(ph.items()) if k not in ('h2d', 'd2h')})
    row.update(dump_bins(m))
    return row

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--gpu', default='0'); ap.add_argument('--bin', default='/tmp/mainwt/spgemm_fx'); ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args(); os.makedirs(WORK, exist_ok=True)
    rows = [(r['mat'], float(r['ocn_ms'])) for r in csv.DictReader(open(CONF)) if r['adpt_ms'] and r['ocn_ms']]
    band = lambda t: '<1' if t < 1 else ('1-2' if t < 2 else ('2-3' if t < 3 else ('3-5' if t < 5 else ('5-10' if t < 10 else ('10-30' if t < 30 else '>=30')))))
    todo = [m for m, t in rows if 3 <= t < 10]
    ctrl = []
    for lo, hi, k in ((0, 1, 15), (2, 3, 10), (30, 1e9, 15)):
        pool = [m for m, t in rows if lo <= t < hi][:k + 5]; ctrl += pool[:k]
    mats = todo + ctrl
    if a.limit: mats = mats[:a.limit]
    done = set(); prior = []
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT)): done.add(r['mat']); prior.append(r)
    mats = [m for m in mats if m not in done]
    print(f'# 相位图:{len(todo)} 中段 + {len(ctrl)} 对照;待做 {len(mats)};bin={a.bin} gpu={a.gpu}', flush=True)
    oc = dict(rows); allrows = []
    if os.path.exists(OUT): allrows = list(csv.DictReader(open(OUT)))
    t0 = time.time()
    allrows = list(prior)
    for i, m in enumerate(mats):
            p = find(m)
            if not p: continue
            r = run_one(m, p, a.bin, a.gpu)
            if r is None: print(f'[{i}/{len(mats)}] {m}: FAIL', flush=True); continue
            r['band'] = band(oc.get(m, -1)); r['ocean_ms'] = oc.get(m, -1); allrows.append(r)
            print(f"[{i}/{len(mats)}] {m} band={r['band']} confirm={r['confirm']} wall={r['wall']} phase_out={r['phase_out']} ({time.time()-t0:.0f}s", flush=True)
    allkeys = ['mat'] + sorted({k for rr in allrows for k in rr if k != 'mat'})   # 表头=所有行键的并集(qa-023 教训:截断丢过 mh 列)
    with open(OUT, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=allkeys, extrasaction='ignore'); w.writeheader(); w.writerows(allrows)
    # 分档汇总
    print('\n=== 分档汇总(相位中位占比 == 相位/confirm)===')
    ph_keys = sorted({k for r in allrows for k in r if k.startswith('ph_')})
    bands = {}
    for r in allrows: bands.setdefault(r.get('band', '?'), []).append(r)
    for b in ('<1', '1-2', '2-3', '3-5', '5-10', '10-30', '>=30'):
        rs = bands.get(b) or []
        if not rs: continue
        def med(k): return statistics.median([float(r.get(k, 0) or 0) for r in rs])
        n = len(rs)
        po = med('phase_out'); cf = med('confirm')
        print(f'  band {b:>5} n={n:>3} confirm={cf:8.2f}ms 相位外={po:8.2f}ms ({po/max(cf,1e-9)*100:5.1f}%)  ' +
              ' '.join(f'{k[3:]}={med(k)/max(cf,1e-9)*100:4.1f}%' for k in ph_keys if med(k) > 0.01 * cf))
    print('PHASEMAP_DONE', flush=True)

if __name__ == '__main__':
    main()
