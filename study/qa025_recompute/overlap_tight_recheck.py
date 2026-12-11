#!/usr/bin/env python3
"""overlap_tight_recheck.py —— 独立复算 qa-027 四节的"占满剔除"紧界(库内件,零 GPU)。
输入:compare/batch437/n1_launches.csv(N1 单流 nsys,def 臂,cyc≥2 的热乘法)、reference/n2f4/<阵>.def.p*.log(compute-only)。
口径(都是算术上界,不是读数):
  serial = 一次乘法里累加核时长之和;rr4 = 按发射次序轮转 4 流,各流和的最大值;
  thr1    = B 的第一档:grid ≥ 114 的发射算占满;
  thrB    = B 脚本第二档的原式(SMEM 子句写成 smem_exec > 233472 才生效,恒不成立 → 只有线程限);
  thrS    = 把 SMEM 限写对:每 SM 块数 ≤ 233472 // (smem_static + smem_dynamic);
  area    = 面积界:每发按占用率 u = min(1, grid / (114 × 每 SM 可驻块数)) 折算,T ≥ max(rr4, Σ u·dur)。
用法:python3 overlap_tight_recheck.py <repo>
"""
import csv, re, sys, os, collections, statistics as st
repo = sys.argv[1]
ACC = ('hash_spa', 'hash_esc', 'hash_heavy', 'hash_bm2', 'hash_global', 'hash_sspan', 'hash_dense', 'hash_lht', 'hash_tiny')
SM, SMEM_SM = 114, 233472
R = collections.defaultdict(list)
for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')):
    if int(r['cyc']) >= 2 and r['arm'] == 'def':
        R[r['mat']].append(dict(t=int(r['start_ns']), d=int(r['dur_ns']), name=r['name'], grid=int(r['grid']), block=int(r['block']),
                                sx=int(r['smem_exec'] or 0), ss=int(r['smem_static'] or 0), sd=int(r['smem_dynamic'] or 0)))
pat = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
def lim_thread(x): return min(32, 2048 // max(1, x['block']))
def lim_B(x):      # B 脚本原式
    smem = x['sx']
    return min(32, 2048 // max(1, x['block']), (SMEM_SM // smem) if smem > SMEM_SM else 32)
def lim_S(x):
    per = x['ss'] + x['sd']
    return max(1, min(32, 2048 // max(1, x['block']), (SMEM_SM // per) if per > 0 else 32))
res = collections.defaultdict(list); tab = []
dead = tot_k = 0
for m, L in sorted(R.items()):
    L.sort(key=lambda x: x['t']); segs = []; seg = []
    for x in L:
        if x['name'] == 'b_interleave_kernel' and seg: segs.append(seg); seg = []
        seg.append(x)
    if seg: segs.append(seg)
    acc = collections.defaultdict(list)
    for s in segs:
        k = [x for x in s if x['name'].startswith(ACC) and not x['name'].startswith('hash_compact')]
        if not k: continue
        streams = [0] * 4
        for i, x in enumerate(k): streams[i % 4] += x['d']
        ser = sum(x['d'] for x in k); rr = max(streams)
        acc['ser'].append(ser); acc['rr'].append(rr); acc['n'].append(len(k))
        acc['thr1'].append(max(rr, sum(x['d'] for x in k if x['grid'] >= SM)))
        acc['thrB'].append(max(rr, sum(x['d'] for x in k if x['grid'] >= SM * lim_B(x))))
        acc['thrS'].append(max(rr, sum(x['d'] for x in k if x['grid'] >= SM * lim_S(x))))
        acc['area'].append(max(rr, sum(x['d'] * min(1.0, x['grid'] / (SM * lim_S(x))) for x in k)))
        for x in k:
            tot_k += 1; dead += (lim_B(x) != lim_thread(x))
    rounds = []
    for ps in ('p1', 'p2'):
        f = f'{repo}/reference/n2f4/{m}.def.{ps}.log'
        if not os.path.exists(f): continue
        cur = {}
        for line in open(f, errors='ignore'):
            mm = pat.search(line)
            if not mm: continue
            if mm.group(1).startswith('TOTAL'): rounds.append(cur); cur = {}
            else: cur[mm.group(1)] = cur.get(mm.group(1), 0) + float(mm.group(2)) * 1e3
    hot = [r for i, r in enumerate(rounds) if i % 7 != 0 and r]
    if not hot or not acc['ser']: continue
    comp = st.median(sum(v for k, v in r.items() if k not in ('h2d', 'd2h')) for r in hot)
    med = {k: st.median(v) / 1e3 for k, v in acc.items() if k != 'n'}
    row = dict(mat=m, n=st.median(acc['n']), comp=comp, **med)
    for k in ('rr', 'thr1', 'thrB', 'thrS', 'area'):
        row['g_' + k] = (med['ser'] - med[k]) / comp; res[k].append(row['g_' + k])
    tab.append(row)
print('%-12s %4s %7s %7s %7s | 可省占 compute-only:rr4 / thr1 / thrB(B 原式) / thrS(SMEM 写对) / area' % ('mat', 'n', 'serial', 'rr4', 'comp'))
for r in tab:
    print('%-12s %4d %7.0f %7.0f %7.0f | %5.1f%% %5.1f%% %5.1f%% %5.1f%% %5.1f%%' % (r['mat'], r['n'], r['ser'], r['rr'], r['comp'],
          100 * r['g_rr'], 100 * r['g_thr1'], 100 * r['g_thrB'], 100 * r['g_thrS'], 100 * r['g_area']))
def q(o, p): s = sorted(o); return s[min(len(s) - 1, p * len(s) // 10)]
for k, nm in (('rr', '朴素 rr4'), ('thr1', 'thr1(grid≥114)'), ('thrB', 'thrB(B 原式)'), ('thrS', 'thrS(SMEM 写对)'), ('area', '面积界')):
    o = res[k]
    print('%-16s 中位 %.1f%%  p10 %.1f%%  p90 %.1f%%  (n=%d)' % (nm, 100 * st.median(o), 100 * q(o, 1), 100 * q(o, 9), len(o)))
print(f'B 原式的 SMEM 子句改变了每 SM 块数的发射:{dead} / {tot_k}')
