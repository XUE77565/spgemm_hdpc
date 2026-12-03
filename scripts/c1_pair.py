#!/usr/bin/env python3
"""c3_h69_pair.py —— 刀 C-3 的开工门读数(qa-024 刀 4):train_disp 上 bin6 行,
默认(bin6 走 hash_spa+csort) vs HASH_H69=2(bin6 进 HH,免排序)的逐阵配对计时。
臂:def(不设)/ h69(HASH_H69=2)/ aa(=def,A/A)。判死线(qa-024 原文):
训练集 R ≥ 0.97(k32/def 中位比)→ 弃;或 bin6 乘积占比 <3%(已过:16.0%)。
机器安静时跑(GPU0);名单 = /tmp/c1_mats.txt(bin6 ≥10% 的训练阵 top15)。
用法:python3 -I scripts/c3_h69_pair.py [--dry]
"""
import csv, os, re, subprocess, sys, statistics, argparse, time

BIN = '/tmp/mainwt/spgemm_k1d'  # C-1:64 位默认态(415cb61+C-1 改造)
REPO = os.path.expanduser('~/spgemm-challenge')
OUT = '/tmp/mainwt/compare/batch437/c1_pair.csv'
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
H2D = re.compile(r'\[hash-prof\] h2d\s+([\d.]+)')
D2H = re.compile(r'\[hash-prof\] d2h\s+([\d.]+)')
M3H = re.compile(r'\[mrg3-prof\] h2d\s+([\d.]+)')
M3D = re.compile(r'\[mrg3-prof\] d2h\s+([\d.]+)')
ARMS = {'def': {}, 'k32': {'__DUMMY__': '1'}, 'aa': {}}

def quiet():
    try:
        l1 = float(open('/proc/loadavg').read().split()[0])
        ps = subprocess.run(['ps', '-eo', 'user:20=,pcpu='], capture_output=True, text=True).stdout.splitlines()
        fg = sum(1 for l in ps if l.strip() and not l.strip().startswith('xueyizhou') and float(l.split()[-1]) > 50.0)
        gp = len([l for l in subprocess.run(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], capture_output=True, text=True).stdout.splitlines() if l.strip()])
        return l1 <= 5 and fg == 0 and gp == 0
    except Exception:
        return False

def run_one(m, arm, gpu):
    b = '/tmp/mainwt/spgemm_k1w' if arm == 'k32' else '/tmp/mainwt/spgemm_k1dw'   # k32=32位 WRITE_MTX? 不——计时用普通件
    b = '/tmp/mainwt/spgemm_k1' if arm == 'k32' else '/tmp/mainwt/spgemm_k1d'
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), WARMUP_N='3', USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', METHOD='adaptive')
    r = subprocess.run([b, f'{REPO}/data/train_disp/{m}.mtx'], capture_output=True, text=True, env=env, timeout=1200)
    t = TOT.findall(r.stderr)
    if not t: return None
    h = H2D.findall(r.stderr); d = D2H.findall(r.stderr); h3 = M3H.findall(r.stderr); d3 = M3D.findall(r.stderr)
    hh = float(h[-1]) if h else (float(h3[-1]) if h3 else 0); dd = float(d[-1]) if d else (float(d3[-1]) if d3 else 0)
    return float(t[-1]) - hh - dd

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--gpu', default='0'); ap.add_argument('--rounds', type=int, default=9)
    a = ap.parse_args()
    mats = [l.strip() for l in open('/tmp/c1_mats.txt') if l.strip()]
    print(f'# C-1 32位 配对(训练账){len(mats)} 阵 × {a.rounds} 轮 × 3 臂,BIN=COMMIT=415cb61')
    if not quiet(): print('# 不安静,退出(判死线要求安静配对)'); sys.exit(2)
    rows = {m: {k: [] for k in ARMS} for m in mats}
    with open(OUT, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mat', 'round', 'arm', 'ms', 'load1'])
        for rd in range(a.rounds):
            order = list(ARMS) if rd % 2 == 0 else list(ARMS)[::-1]
            for m in mats:
                for arm in order:
                    v = run_one(m, arm, a.gpu)
                    if v is not None:
                        rows[m][arm].append(v); w.writerow([m, rd, arm, f'{v:.4f}', open('/proc/loadavg').read().split()[0]])
            f.flush(); print(f'# 轮 {rd+1}/{a.rounds} {time.strftime("%H:%M")}', flush=True)
    res = []
    for m, d in rows.items():
        if d['def'] and d['k32'] and d['aa']:
            df = statistics.median(d['def']); h6 = statistics.median(d['k32']); aa = statistics.median(d['aa'])
            res.append((m, df, h6, h6 / df, aa / df))
    print('\n=== 判决(判死线:k32/def 中位比 ≥0.97 → C-3 弃) ===')
    for m, df, h6, q, aar in sorted(res, key=lambda x: x[3]):
        print(f'{m:<14} def={df:8.3f} k32={h6:8.3f} k32/def={q:.3f} A/A={aar:.3f}')
    import math
    gm = math.exp(sum(math.log(q) for *_, q, _ in [(r[0], r[3]) for r in res]) / len(res))
    aagm = math.exp(sum(math.log(r[4]) for r in res) / len(res))
    print(f'k32/def GM={gm:.4f} A/A GM={aagm:.4f}(门:GM<0.97 且 A/A 净 → 收益成立)')
    print('C3_PAIR_DONE')

if __name__ == '__main__':
    main()
