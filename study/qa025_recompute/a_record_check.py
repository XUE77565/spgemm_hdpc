#!/usr/bin/env python3
"""a_record_check.py -- (a) 场 v4 的记录核对(答三十二三节的四样),只读入库的 csv / log 与解包后的原始 log。
用法: python3 -I a_record_check.py <repo> <rawlogs 解包目录/s2a>"""
import csv, os, re, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_common import *
repo, raw = sys.argv[1], sys.argv[2]
lst, rows, D = load(repo, raw)
mats = [r['mat'] for r in rows]
print(f'csv: {len(rows)} 行,唯一 {len(set(mats))},次序同名单 = {mats == [r["mat"] for r in lst]}')
ts = [r['start_ts'] for r in rows]
print(f'  start_ts 严格递增 = {all(a < b for a, b in zip(ts, ts[1:]))};首行 {ts[0]},末行 {ts[-1]}')
st = {}
for r in rows:
    k = (r['our_status'], r['ocn_status'], r['speck_status']); st[k] = st.get(k, 0) + 1
print(f'  状态计数 {st}')
fa4 = open(f'{raw}/field_a4.log', errors='replace').read().splitlines()
metas = [l for l in fa4 if l.startswith('# S2A FIELD meta')]
m0 = re.search(r'start=(\S+ \S+) .*ours_sha=(\w+) .*ocn_bin_sha=(\w+) ocn_cfg_sha=(\w+)\S* speck_bin_sha=(\w+) speck_cfg_sha=(\w+)\S* .*drv_blob=(\w+)', metas[0])
print(f'field_a4.log(包内 v4 全文): {len(fa4)} 行,meta 行 {len(metas)} 条,start={m0.group(1)} ours_sha={m0.group(2)[:8]}… ocn_bin={m0.group(3)} ocn_cfg={m0.group(4)} drv_blob={m0.group(7)}')
ml = [l for l in fa4 if re.match(r'^\[[^\]]+\] our=', l)]
qw = [l for l in fa4 if l.startswith('[quiet-wait')]
print(f'  逐阵行 {len(ml)},quiet-wait 行 {len(qw)},首行 start 不晚于 csv 首行 = {m0.group(1) <= ts[0]}')
ok = 0
for l, r in zip(ml, rows):
    mm = re.match(r'^\[([^\]]+)\] our=([\d.]+) ocn=([\d.]+) speck=([\d.]+)', l)
    if mm and mm.group(1) == r['mat'] and abs(float(mm.group(2)) - float(r['our_mean'])) < 5e-5 and abs(float(mm.group(3)) - float(r['ocn_ms'])) < 5e-5 and abs(float(mm.group(4)) - float(r['speck_ms'])) < 5e-5: ok += 1
print(f'  逐阵行与 csv 三臂读数相同的 {ok} / {len(rows)}')
cm = open(f'{repo}/compare/s2field/a_run1.v4.log', errors='replace').read().splitlines()
print(f'入库的 a_run1.v4.log: {len(cm)} 行,逐阵行 {sum(1 for l in cm if re.match(r"^\[[^\]]+\] our=", l))},quiet-wait {sum(1 for l in cm if l.startswith("[quiet-wait"))}(不全;全文在包内 field_a4.log)')
# 原始 log 的首行时刻落在各阵窗口内
bad = []; nlog = 0; stale = []
for i, r in enumerate(rows):
    m = r['mat']; lo = r['start_ts']; hi = rows[i + 1]['start_ts'] if i + 1 < len(rows) else '9999'
    seq = []
    for suf in ['our.r1', 'our.r2', 'our.r3', 'our.r4', 'our.r5', 'ocn', 'speck']:
        p = f'{raw}/{m}.{suf}.log'
        if not os.path.exists(p): continue
        t = meta_time(p); nlog += 1
        if t is None or not (lo <= t <= hi): (stale if (t and t < ts[0]) else bad).append((m, suf, t, lo, hi))
        else: seq.append((suf, t))
    tt = [t for _, t in seq]
    if tt != sorted(tt): bad.append((m, 'order', seq))
print(f'原始 log: 名单内 {nlog} 份;首行时刻在本阵窗口之外的 {len(bad)} 份,早于 v4 起跑的旧件 {len(stale)} 份')
for b in (bad + stale)[:12]: print('   ', b)
extra = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob(f'{raw}/*.our.r1.log')) - set(mats))
print(f'  名单之外的阵的 log: {extra}')
small = [r['mat'] for r in rows if float(r['our_mean']) < 1.0]
n5 = [m for m in mats if os.path.exists(f'{raw}/{m}.our.r5.log')]
print(f'  我方 mean < 1 ms 的阵 {len(small)};有 r5 的阵 {len(n5)};两者差集 {sorted(set(small) ^ set(n5))}')
# load_watch:v4 各阵窗口内另一张卡与 load
W = []
for l in open(f'{raw}/load_watch.log', errors='replace'):
    mm = re.match(r'^(\S+ \S+) load=([\d.]+) ([\d.]+) ([\d.]+)\s*(?:gpu=(\d+) %, (\d+) MiB;(\d+) %, (\d+) MiB;)?', l)
    if mm: W.append((mm.group(1), float(mm.group(2)), *(int(x) if x else None for x in mm.groups()[4:])))
print(f'load_watch.log: {len(W)} 个采样,{W[0][0]} 到 {W[-1][0]}')
def dur_end(i):   # 本阵三臂跑完的时刻:取它最后一份原始 log 的首行时刻
    m = rows[i]['mat']; t = [meta_time(f'{raw}/{m}.{s}.log') for s in ('speck', 'ocn', 'our.r1')]
    return max(x for x in t if x)
inwin = []; g1busy = 0; hiload = []
for i, r in enumerate(rows):
    lo, hi = r['start_ts'], dur_end(i)
    for w in W:
        if lo <= w[0] <= hi:
            inwin.append(w)
            if w[4] is not None and (w[4] > 0 or w[5] > 20): g1busy += 1
            if w[1] > 5: hiload.append((r['mat'], w[0], w[1]))
print(f'  落在某阵测量窗口内的采样 {len(inwin)} 个;另一张卡(第二个 gpu 字段)非空闲的 {g1busy} 个;load1 > 5 的 {len(hiload)} 个')
for h in hiload[:15]: print('   ', h)
# kill 后 3 分钟内的行
print('起跑后 3 分钟内测的行(答三十二记疑的那一段):')
for r in rows:
    if r['start_ts'] < '2026-12-14 00:30:04':
        x = D[r['mat']]
        print(f'    {r["mat"]:10s} {r["start_ts"][11:]} our mean/median/min {x["our_mean"]:.4f}/{x["our_median"]:.4f}/{x["our_min"]:.4f} ocn {x["ocn_ms"]:.4f} 比值 {x["our_mean"]/x["ocn_ms"]:.3f}')
# mean ÷ min 筛查(单进程的阵用 10 轮;小阵的 our_min 是 5 个进程 mean 的最小)
print('mean ÷ min > 1.15 的行:')
for r in rows:
    x = D[r['mat']]
    if x['our_mean'] / x['our_min'] > 1.15:
        print(f'    {r["mat"]:16s} {r["start_ts"][11:]} mean {x["our_mean"]:.4f} median {x["our_median"]:.4f} min {x["our_min"]:.4f} mean/min {x["our_mean"]/x["our_min"]:.2f} ocn {x["ocn_ms"]:.4f}')
