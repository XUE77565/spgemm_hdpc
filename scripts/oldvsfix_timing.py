#!/usr/bin/env python3
"""oldvsfix_timing.py —— qa-021 第 3 步:旧件(带 FLATB 跳过漏洞)对修复件的计时偏差,回答"旧分数偏了多少"。

名单 = 全部触发阵(dump 扫出的 11 个)+ 20 个不触发的对照(按 confirm21 读数取最小的,tiny 阵多放)。
臂:old = /tmp/spgemm_c21(main@c301559,带病)  new = /tmp/mainwt/spgemm_fx(main HEAD,只多修复;两件默认 env 相同:FX=131)。
口径同 confirm21(compute-only = TOTAL − h2d − d2h;WARMUP_N=3;adaptive;USE_MEMPOOL)。ROUNDS 轮交错(old,new / new,old 交替)。
安静门同 reverify_fx371;吵段照跑但记录 load。用法:python3 -I scripts/oldvsfix_timing.py [--dry]
"""
import csv, os, re, subprocess, statistics, datetime, argparse

REPO = os.path.expanduser('~/spgemm-challenge')
OLD = '/tmp/spgemm_c21'; NEW = '/tmp/mainwt/spgemm_fx'
OUT = '/tmp/mainwt/compare/batch437/oldvsfix_timing.csv'
ROUNDS = 9
TRIG = ['333SP', 'AS365', 'NLR', 'bcspwr10', 'thermal2', 'delaunay_n21', 'delaunay_n22', 'delaunay_n23', 'delaunay_n24', 'Freescale1', 'patents']
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)'); H2D = re.compile(r'\[hash-prof\] h2d\s+([\d.]+)'); D2H = re.compile(r'\[hash-prof\] d2h\s+([\d.]+)')
M3_H = re.compile(r'\[mrg3-prof\] h2d\s+([\d.]+)'); M3_D = re.compile(r'\[mrg3-prof\] d2h\s+([\d.]+)')


def find_mtx(m):
    for sub in ('ocean/square', 'first100', 'flex142', 'train_disp'):
        p = f'{REPO}/data/{sub}/{m}.mtx'
        if os.path.exists(p):
            return p
    return None


def controls(n=20):
    rows = []
    for r in csv.DictReader(open(f'{REPO}/compare/batch437/confirm21_1128.csv')):
        if r['mat'] not in TRIG and r['adpt1124_ms'] and find_mtx(r['mat']):
            rows.append((float(r['adpt1124_ms']), r['mat']))
    rows.sort()
    return [m for _, m in rows[:n]]


def load1(): return float(open('/proc/loadavg').read().split()[0])
def foreign_hot(): return int(subprocess.run("ps -eo user:20=,pcpu= | awk '$1!=\"xueyizhou\" && $2>50' | wc -l", shell=True, capture_output=True, text=True).stdout.strip() or 0)
def poller_busy():
    base = os.path.expanduser('~/.exp-poller/state/jobs')
    return any(open(f'{base}/{d}/state').read().strip() == 'running' for d in os.listdir(base) if os.path.exists(f'{base}/{d}/state')) if os.path.isdir(base) else False
def gpu_apps(g):
    uuid = subprocess.run(['nvidia-smi', '-i', str(g), '--query-gpu=uuid', '--format=csv,noheader'], capture_output=True, text=True).stdout.strip()
    return sum(1 for l in subprocess.run(['nvidia-smi', '--query-compute-apps=gpu_uuid', '--format=csv,noheader'], capture_output=True, text=True).stdout.splitlines() if l.strip() == uuid)
def pick_gpu():
    for g in (0, 1):
        if gpu_apps(g) == 0:
            return g
    return None
def quiet(g): return load1() <= 5 and foreign_hot() == 0 and not poller_busy() and gpu_apps(g) == 0


def run_one(binary, p, gpu):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), WARMUP_N='3', USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', METHOD='adaptive')
    try:
        r = subprocess.run([binary, p], capture_output=True, text=True, env=env, timeout=1500)
    except subprocess.TimeoutExpired:
        return None
    t = TOT.findall(r.stderr)
    if not t:
        return None
    h = H2D.findall(r.stderr); d = D2H.findall(r.stderr); h3 = M3_H.findall(r.stderr); d3 = M3_D.findall(r.stderr)
    hh = float(h[-1]) if h else (float(h3[-1]) if h3 else 0.0); dd = float(d[-1]) if d else (float(d3[-1]) if d3 else 0.0)
    return float(t[-1]) - hh - dd


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); ap.add_argument('--rounds', type=int, default=ROUNDS); a = ap.parse_args()
    mats = TRIG + controls(20); gpu = pick_gpu()
    print(f'# oldvsfix_timing {datetime.datetime.now():%m-%d %H:%M}  old={OLD} new={NEW}  名单 {len(mats)} 阵 × {a.rounds} 轮 × 2 臂')
    print(f'# 安静门: load1={load1():.2f} 外来>50%={foreign_hot()} poller忙={poller_busy()} 空卡={gpu}')
    if a.dry:
        print('# 名单:', ' '.join(mats)); return
    if gpu is None or not quiet(gpu):
        print('# 不安静或无空卡:不启动'); raise SystemExit(2)
    rows = {m: {'old': [], 'new': []} for m in mats}; noisy = 0
    with open(OUT, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mat', 'round', 'arm', 'ms', 'load1'])
        for rd in range(a.rounds):
            if not quiet(gpu):
                noisy += 1; print(f'# 轮 {rd}: 不安静,标吵段', flush=True)
            order = [('old', OLD), ('new', NEW)] if rd % 2 == 0 else [('new', NEW), ('old', OLD)]
            for m in mats:
                p = find_mtx(m)
                for arm, b in order:
                    ms = run_one(b, p, gpu)
                    if ms is None:
                        print(f'# 失败 {m} {arm}', flush=True); continue
                    rows[m][arm].append(ms); w.writerow([m, rd, arm, f'{ms:.4f}', f'{load1():.2f}'])
            f.flush(); print(f'# 轮 {rd+1}/{a.rounds} 完成 {datetime.datetime.now():%H:%M:%S} load1={load1():.2f}', flush=True)
    res = []
    for m, d in rows.items():
        if d['old'] and d['new']:
            o = statistics.median(d['old']); n = statistics.median(d['new']); res.append((m, o, n, n / o, m in TRIG))
    print(f'\n=== 结果(吵段轮 {noisy})==="旧分数偏了多少" = new/old:>1 表示旧件偏乐观 ===')
    print(f"{'mat':<16}{'触发':>4}{'old(ms)':>10}{'new(ms)':>10}{'new/old':>9}")
    for m, o, n, q, t in sorted(res, key=lambda x: -x[3]):
        print(f'{m:<16}{"是" if t else "":>4}{o:>10.3f}{n:>10.3f}{q:>9.3f}')
    gm = lambda v: statistics.geometric_mean(v) if v else float('nan')
    print(f"触发阵 GM(new/old)={gm([q for *_, q, t in res if t]):.4f}(n={sum(1 for *_, t in res if t)})  对照 GM={gm([q for *_, q, t in res if not t]):.4f}(n={sum(1 for *_, t in res if not t)})")
    print('OLDVSFIX_DONE')


if __name__ == '__main__':
    main()
