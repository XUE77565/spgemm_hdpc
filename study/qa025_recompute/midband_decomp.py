#!/usr/bin/env python3
"""midband_decomp.py —— 中带(Ocean 耗时 3–30 ms)我方慢在哪个阶段(零 GPU,库内件,跨场)。
输入:compare/batch437/hmerge_n1_phase_permat.csv(夜 1,c23 臂的逐相位 µs = base_us;只含走哈希管线的阵,只记了 11 个相位)、
      reference/confirm23.csv(同一个件 c23 的 compute-only 与同场的 Ocean total)、
      compare/batch437/ocn_stats/<阵>.json(10-15 批 Ocean 的逐相位 ms,只取各阶段占 total 的份额)。
相位 csv 不含 dense_count、dense_direct、k7_* 等相位。所以只留"九个计算相位之和 ÷ confirm23 的我方一栏"在 0.93–1.07 的阵(相位齐全),
带按 confirm23 的 ocn_ms 分,Ocean 各阶段 = 10-15 的份额 × confirm23 的 ocn_ms。
阶段对应(我方 ↔ Ocean):
  估计   mh_construct + mh_merge            ↔ estimation.*(hll_construct、hll_merge、sampling、malloc、binning)
  累加   accumulate + retry                 ↔ numeric.*(hash、dense、fat、overflow、usparse_*、binning、malloc)+ symbolic.*
  输出   compact+sort                       ↔ epilogue.*(copy、sort、scan)
  胶水   count_flop + est_scan + binning + cnnz_scan ↔ analysis.* + prologue
Ocean 圈内、相位之外的时间(total − Σ相位)单列。两边不同场、不同夜,只看哪个阶段占差额的大头。
用法:python3 midband_decomp.py <repo>
"""
import csv, json, sys, math, os
repo = sys.argv[1]
P = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/hmerge_n1_phase_permat.csv')):
    P.setdefault(r['mat'], {})[r['phase']] = float(r['base_us']) / 1000.0
def leaves(o):
    if isinstance(o, dict):
        for v in o.values(): yield from leaves(v)
    elif isinstance(o, (int, float)): yield float(o)
def fl(x):
    try: return float(x)
    except Exception: return None
C23 = {r['mat']: (fl(r['adpt_ms']), fl(r['ocn_ms'])) for r in csv.DictReader(open(f'{repo}/reference/confirm23.csv'))}
def ocn(m):
    p = f'{repo}/compare/batch437/ocn_stats/{m}.json'
    if not os.path.exists(p) or m not in C23 or not C23[m][1]: return None
    j = json.load(open(p)); t = j.get('timing')
    if not t or not j.get('total_time'): return None
    f = C23[m][1] / float(j['total_time'])      # 10-15 的逐阶段时间按 confirm23 的 total 等比缩放
    s = lambda k: sum(leaves(t.get(k, {}))) * f
    d = dict(est=s('estimation'), acc=s('numeric') + s('symbolic'), out=s('epilogue'), glue=s('analysis') + s('prologue') + s('sampling'))
    d['tot'] = C23[m][1]; d['gap'] = d['tot'] - sum(v for k, v in d.items() if k != 'tot')
    return d
def our(m):
    q = P[m]; g = lambda *ks: sum(q.get(k, 0.0) for k in ks)
    d = dict(est=g('mh_construct', 'mh_merge'), acc=g('accumulate', 'retry'), out=g('compact+sort'), glue=g('count_flop', 'est_scan', 'binning', 'cnnz_scan'))
    d['tot'] = sum(d.values()); return d
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
med = lambda xs: sorted(xs)[len(xs) // 2]
rows = []; inc = 0; allm = 0
for m in P:
    o = ocn(m)
    if not (o and o['tot'] > 0 and C23[m][0]): continue
    allm += 1
    a = our(m)
    if not (0.93 <= a['tot'] / C23[m][0] <= 1.07): inc += 1; continue
    rows.append((m, a, o))
print(f'两边都有逐相位读数的阵 {allm};相位齐全的 {len(rows)};相位不全(有 dense_count 等未记相位)剔掉 {inc}')
nb = lambda lo, hi: sum(1 for m in C23 if C23[m][1] and lo <= C23[m][1] < hi)
print(f'confirm23 里 Ocean 3–30 ms 的阵共 {nb(3, 30)};其中相位齐全、进下面表的 {sum(1 for r in rows if 3 <= r[2]["tot"] < 30)}')
def rep(tag, sel):
    if len(sel) < 5: return
    print(f'== {tag}:n={len(sel)};GM(我方相位和 ÷ Ocean total) = {gm([a["tot"]/o["tot"] for _, a, o in sel]):.3f};GM(÷ Ocean 相位和) = {gm([a["tot"]/(o["tot"]-o["gap"]) for _, a, o in sel]):.3f}')
    print(f'   {"阶段":<6}{"我方份额中位":>10}{"Ocean 份额中位":>14}{"(我方−Ocean)÷Ocean total 的均值":>30}{"我方更慢的阵":>10}')
    for k, nm in (('est', '估计'), ('acc', '累加'), ('out', '输出'), ('glue', '胶水')):
        sa = med([a[k]/a['tot'] for _, a, o in sel]); so = med([o[k]/o['tot'] for _, a, o in sel])
        dl = sum((a[k]-o[k])/o['tot'] for _, a, o in sel) / len(sel)
        print(f'   {nm:<6}{sa:>12.3f}{so:>16.3f}{dl:>+28.3f}{sum(1 for _, a, o in sel if a[k] > o[k]):>14}')
    print(f'   {"Ocean 相位之外":<10}{"":>4}{med([o["gap"]/o["tot"] for _, a, o in sel]):>16.3f}{-sum(o["gap"]/o["tot"] for _, a, o in sel)/len(sel):>+28.3f}')
    print(f'   合计(各行相加 = 均值(我方÷Ocean) − 1):{sum((a["tot"]-o["tot"])/o["tot"] for _, a, o in sel)/len(sel):+.3f}')
rep('全部(走哈希管线的阵)', rows)
rep('Ocean 3–10 ms', [r for r in rows if 3 <= r[2]['tot'] < 10])
rep('Ocean 10–30 ms', [r for r in rows if 10 <= r[2]['tot'] < 30])
rep('Ocean 3–30 ms(中带)', [r for r in rows if 3 <= r[2]['tot'] < 30])
rep('Ocean 1–3 ms', [r for r in rows if 1 <= r[2]['tot'] < 3])
rep('Ocean ≥ 30 ms', [r for r in rows if r[2]['tot'] >= 30])
mid = [r for r in rows if 3 <= r[2]['tot'] < 30]
# 中带里按"输出阶段的差"与"累加阶段的差"各自能解释多少阵
lose = [r for r in mid if r[1]['tot'] > r[2]['tot']]
print(f'中带 {len(mid)} 阵里我方更慢的 {len(lose)} 阵:其中去掉"输出"阶段的差额就不慢的 {sum(1 for _, a, o in lose if a["tot"] - max(a["out"]-o["out"], 0) <= o["tot"])} 阵,'
      f'去掉"估计"阶段的差额就不慢的 {sum(1 for _, a, o in lose if a["tot"] - max(a["est"]-o["est"], 0) <= o["tot"])} 阵,'
      f'去掉"累加"阶段的差额就不慢的 {sum(1 for _, a, o in lose if a["tot"] - max(a["acc"]-o["acc"], 0) <= o["tot"])} 阵')
