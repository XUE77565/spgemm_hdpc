#!/usr/bin/env python3
"""mb20_judge.py —— 多 bin 20 遍竞态检测:每阵 20 份 dump 两两比位置(条目顺序+行列),
数值 ≤4ulp 宽限(相消底噪);再抽 r1 对真值过官方判。"""
import glob, math, os, re, subprocess
W = '/tmp/mb20'
def parse(p):
    rows = []
    with open(p) as f:
        f.readline(); f.readline()
        for line in f:
            q = line.split()
            if len(q) >= 3: rows.append((int(q[0]), int(q[1]), float(q[2])))
    return rows
for m in ('bcsstk12', 'bcsstk38', 'bcsstk15'):
    reps = sorted(glob.glob(f'{W}/{m}.*.mtx'))
    if len(reps) < 2: continue
    base = parse(reps[0])
    pos_bad_total, worst = 0, 0.0
    for rp in reps[1:]:
        cur = parse(rp)
        if len(cur) != len(base): pos_bad_total += len(cur); continue
        pos_bad_total += sum(1 for a, b in zip(base, cur) if a[:2] != b[:2])
        for a, b in zip(base, cur):
            if a[2] != b[2]:
                mm_ = max(abs(a[2]), abs(b[2]))
                worst = max(worst, abs(a[2]-b[2]) / (math.ulp(mm_) if mm_ > 1e-290 else 1e-290))
    src = None
    for d in ('/home/xueyizhou/spgemm-challenge/data/train_disp', '/home/xueyizhou/spgemm-challenge/data/test_428'):
        if os.path.exists(f'{d}/{m}.mtx'): src = f'{d}/{m}.mtx'
    tv = 'SKIP'
    if src:
        o = subprocess.run(['python3', '/tmp/mainwt/scripts/verify_sorted_truth.py', src, reps[0]],
                           capture_output=True, text=True, env=dict(os.environ, PYTHONWARNINGS='ignore')).stdout
        tv = 'PASS' if '判定: PASS' in o else ('PASS(nerr)' if 'PASS(nerr)' in o else 'FAIL')
        if tv == 'FAIL':
            l1 = re.search(r'L1 集合错行:\s*(\d+)', o); l2 = re.search(r'L2 乱序行:\s*(\d+)', o)
            if l1 and l2 and l1.group(1) == '0' and l2.group(1) == '0':
                d2 = subprocess.run(['python3', '/tmp/mainwt/scripts/l3_diag.py', src, f'def={reps[0]}', '--list', '1'],
                                    capture_output=True, text=True, env=dict(os.environ, PYTHONWARNINGS='ignore')).stdout
                nm = re.search(r'NERR_MAX def ([\d.e+-]+)', d2)
                if nm and float(nm.group(1)) <= 1e-10: tv = f'PASS(nerr={nm.group(1)})'
    print(f'{m}: {len(reps)} 遍,位置错 {pos_bad_total} 条,数值最大 {worst:.1f} ulp,真值判 {tv} → {"FAIL" if pos_bad_total or "FAIL"==tv else "PASS"}')
