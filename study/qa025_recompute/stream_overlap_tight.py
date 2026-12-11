#!/usr/bin/env python3
"""stream_overlap_tight.py —— K:5326(原 K:5147)流重叠预账的"占满剔除"紧界(答 qa-026 请回②)。
在 stream_overlap_bound.py 的 rr4 朴素上界上加两把刀:
  ① 饱和发射(grid ≥ SM 数 × 每 SM 常驻块)独占全部 SM,重叠对其零收益 → 其时长是不可约项;
  ② 紧界 T_tight = max(Σ饱和时长, rr4 各流和之最大)。增益 = serial − T_tight。
阈值两档:thr1 = grid ≥ 114(≥1 块/SM,保守);thr_full = grid ≥ 114 × min(8, 2048/block)(线程限满占用)。
"""
import csv, re, sys, os, collections, statistics as st
repo = sys.argv[1]
ACC = ('hash_spa', 'hash_esc', 'hash_heavy', 'hash_bm2', 'hash_global', 'hash_sspan', 'hash_dense', 'hash_lht', 'hash_tiny')
SM = 114
R = collections.defaultdict(list)
for r in csv.DictReader(open(f'{repo}/compare/batch437/n1_launches.csv')):
    if int(r['cyc']) >= 2 and r['arm'] == 'def': R[r['mat']].append((int(r['start_ns']), int(r['dur_ns']), r['name'], int(r['grid']), int(r['block']), int(r['smem_exec'] or 0)))
pat = re.compile(r'\[hash-prof\] (\S+)\s+([\d.]+) ms')
print('%-12s %5s %8s %8s %8s %8s %8s | 增益占 compute-only' % ('mat','nacc','serial','rr4','Σsat1','T_tight1','comp'))
o_naive, o_t1, o_tf = [], [], []
for m, L in sorted(R.items()):
    L.sort(); segs = []; seg = []
    for x in L:
        if x[2] == 'b_interleave_kernel' and seg: segs.append(seg); seg = []
        seg.append(x)
    if seg: segs.append(seg)
    ser, rr, sat1, satf, nacc = [], [], [], [], []
    for s in segs:
        k = [x for x in s if x[2].startswith(ACC) and not x[2].startswith('hash_compact')]
        if not k: continue
        streams = [0,0,0,0]
        for i, x in enumerate(k): streams[i % 4] += x[1]
        ser.append(sum(x[1] for x in k)); rr.append(max(streams))
        for thr_list, occ in ((sat1, 1), (satf, None)):
            tot = 0
            for x in k:
                if occ: lim = occ
                else:
                    smem = x[5] if len(x) > 5 else 0
                    lim = min(32, 2048 // max(1, x[4]), (233472 // smem) if smem > 233472 else 32)
                if x[3] >= SM * lim: tot += x[1]
            thr_list.append(tot)
        nacc.append(len(k))
    rounds = []
    for ps in ('p1','p2'):
        f = f'{repo}/reference/n2f4/{m}.def.{ps}.log'
        if not os.path.exists(f): continue
        cur = {}
        for line in open(f, errors='ignore'):
            mm = pat.search(line)
            if not mm: continue
            if mm.group(1).startswith('TOTAL'): rounds.append(cur); cur = {}
            else: cur[mm.group(1)] = cur.get(mm.group(1), 0) + float(mm.group(2)) * 1e3
    hot = [r for i, r in enumerate(rounds) if i % 7 != 0 and r]
    if not hot or not ser: continue
    comp = st.median(sum(v for k, v in r.items() if k not in ('h2d','d2h')) for r in hot)
    S = st.median(ser)/1e3; RR = st.median(rr)/1e3; A1 = st.median(sat1)/1e3; AF = st.median(satf)/1e3
    T1 = max(A1, RR); TF = max(AF, RR)
    o_naive.append((S-RR)/comp); o_t1.append((S-T1)/comp); o_tf.append((S-TF)/comp)
    print('%-12s %5d %8.0f %8.0f %8.0f %8.0f %8.0f | %5.1f%%→%5.1f%%(满占)' % (m, st.median(nacc), S, RR, A1, T1, comp, 100*(S-RR)/comp, 100*(S-T1)/comp))
for nm, o in (('朴素 rr4 上界', o_naive), ('紧界 thr1(grid≥114)', o_t1), ('紧界 thr_full(线程满占)', o_tf)):
    if o: print('%s:中位 %.1f%% p10 %.1f%% p90 %.1f%% (n=%d)' % (nm, 100*st.median(o), 100*sorted(o)[len(o)//10], 100*sorted(o)[9*len(o)//10], len(o)))
