#!/usr/bin/env python3
"""verify_a_layer.py —— qa-021 官方校验 A 层:C 的 nnz ≤ 1e8 的 338 阵,修复件 WRITE_MTX 转储 → scripts/verify_sorted_truth.py 三层(L1 集合/L2 行内序/L3 数值)
→ L3>0 且 L1=L2=0 时跑 scripts/l3_diag.py 归一口径(NERR_MAX ≤ 1e-10 过)→ 删转储。一次只转储一阵(GPU 串行),校验 CPU 并行(N 进程)。
**校验期间主机不安静,不得与计时重叠**(链 v3 的 --stop-on-noise 会自动等)。
用法:python3 verify_a_layer.py [--workers 6] [--gpu 1] [--bin /tmp/mainwt/spgemm_fix] [--limit N] [--only mat,mat,...]
输出:compare/batch437/truth_A_layer.csv(mat, nnz, L1, L2, L3, max_rel, verdict, note);stdout 每阵一行。
"""
import csv, os, re, subprocess, sys, time, argparse, shutil
from concurrent.futures import ProcessPoolExecutor

REPO = os.path.expanduser('~/spgemm-challenge')
WT = '/tmp/mainwt'
SHADOW = os.path.expanduser('~/exp-runs/prof_p1/p1/shadow.csv')
OUT = f'{WT}/compare/batch437/truth_A_layer.csv'
DUMPDIR = os.path.expanduser('~/truth_dumps')
RUNENV = dict(USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', METHOD='adaptive', WARMUP_N='0')


def find_mtx(m):
    for sub in ('ocean/square', 'first100'):
        p = f'{REPO}/data/{sub}/{m}.mtx'
        if os.path.exists(p):
            return p
    return None


def dump_one(m, p, binary, gpu, outmtx):
    """转储一阵(串行):运行 → 把 results/matrices/<m>/self_product_adaptive.mtx 移到 outmtx。返回 (ok, nnz_str)。"""
    work = DUMPDIR
    os.makedirs(f'{work}/results/matrices/{m}', exist_ok=True)
    env = dict(os.environ, **RUNENV, CUDA_VISIBLE_DEVICES=str(gpu))
    try:
        r = subprocess.run([binary, p], capture_output=True, text=True, env=env, cwd=work, timeout=1800)
    except subprocess.TimeoutExpired:
        return False, 'TIMEOUT'
    src = f'{work}/results/matrices/{m}/self_product_adaptive.mtx'
    if not os.path.exists(src) or os.path.getsize(src) < 100:
        return False, 'NODUMP:' + r.stderr[-200:].replace('\n', ' ')
    shutil.move(src, outmtx); shutil.rmtree(f'{work}/results/matrices/{m}', ignore_errors=True)
    mm = re.search(r'nnz = (\d+)', r.stderr)
    return True, (mm.group(1) if mm else '')


def verify_one(args):
    """CPU 并行:官方三层 + 必要时 l3_diag 归一口径;删转储。"""
    m, p, outmtx, nerr_max = args
    try:
        r = subprocess.run(['python3', f'{WT}/scripts/verify_sorted_truth.py', p, outmtx], capture_output=True, text=True, timeout=7200)
        o = r.stdout + r.stderr
        g = lambda pat: (re.search(pat, o) or [None, ''])[1] if re.search(pat, o) else ''
        L1 = g(r'L1 集合错行:\s*(\d+)'); L2 = g(r'L2 乱序行:\s*(\d+)'); L3 = g(r'L3 数值错行:\s*(\d+)'); mr = g(r'全局最大相对误差:\s*([\d.e+-]+)')
        verdict = 'PASS' if '判定: PASS' in o else ('FAIL' if '判定: FAIL' in o else 'ERROR')
        note = ''
        if verdict == 'FAIL' and L1 == '0' and L2 == '0' and L3 not in ('', '0'):
            d = subprocess.run(['python3', f'{WT}/scripts/l3_diag.py', p, f'def={outmtx}', '--list', '30'], capture_output=True, text=True, timeout=7200)
            nm = re.search(r'NERR_MAX def ([\d.e+-]+)', d.stdout)
            nmax = float(nm.group(1)) if nm else float('nan')
            verdict = 'PASS(nerr)' if nmax <= nerr_max else 'FAIL'
            note = f'NERR_MAX={nmax:.3e}'
        elif verdict == 'ERROR':
            note = o[-200:].replace('\n', ' ')
        return dict(mat=m, L1=L1, L2=L2, L3=L3, max_rel=mr, verdict=verdict, note=note)
    finally:
        try:
            os.remove(outmtx)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--workers', type=int, default=6); ap.add_argument('--gpu', default='1')
    ap.add_argument('--bin', default='/tmp/mainwt/spgemm_fix'); ap.add_argument('--limit', type=int, default=0); ap.add_argument('--only', default='')
    a = ap.parse_args(); os.makedirs(DUMPDIR, exist_ok=True)
    nnz = {}
    for r in csv.DictReader(open(SHADOW)):
        try:
            nnz[r['mat']] = int(r['nnz'])
        except (ValueError, KeyError):
            pass
    mats = [m for m, n in nnz.items() if n <= 1e8 and find_mtx(m)]
    mats.sort(key=lambda m: nnz[m])                      # 小的先出
    if a.only:
        want = set(a.only.split(',')); mats = [m for m in mats if m in want]
    if a.limit:
        mats = mats[:a.limit]
    done = {}
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT)):
            done[r['mat']] = r
    todo = [m for m in mats if m not in done]
    print(f'# A 层:{len(mats)} 阵(≤1e8),已完成 {len(mats)-len(todo)},待做 {len(todo)};workers={a.workers} gpu={a.gpu} bin={a.bin}', flush=True)
    res = [done[m] for m in mats if m in done]
    t0 = time.time(); i = 0
    with ProcessPoolExecutor(max_workers=a.workers) as ex, open(OUT, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['mat', 'nnz', 'L1', 'L2', 'L3', 'max_rel', 'verdict', 'note']); w.writeheader()
        for r in res:
            w.writerow(r)
        futs = set()
        while todo or futs:
            while todo and len(futs) < a.workers:
                m = todo.pop(0); p = find_mtx(m); outmtx = f'{DUMPDIR}/{m}.mtx'
                ok, info = dump_one(m, p, a.bin, a.gpu, outmtx); i += 1
                if not ok:
                    row = dict(mat=m, nnz=nnz[m], L1='', L2='', L3='', max_rel='', verdict='DUMPFAIL', note=info[:150]); res.append(row); w.writerow(row); f.flush()
                    print(f'[{i}/{len(mats)}] {m}: DUMPFAIL {info[:80]}', flush=True); continue
                futs.add(ex.submit(verify_one, (m, p, outmtx, 1e-10)))
            done1, futs = wait_one(futs)
            for fu in done1:
                row = fu.result(); row['nnz'] = nnz[row['mat']]; res.append(row); w.writerow(row); f.flush()
                print(f"[{i}/{len(mats)}] {row['mat']}: {row['verdict']} L1={row['L1']} L2={row['L2']} L3={row['L3']} max_rel={row['max_rel']} {row['note']} ({time.time()-t0:.0f}s)", flush=True)
    bad = [r for r in res if not str(r['verdict']).startswith('PASS')]
    print(f'# A 层完成:{len(res)} 阵,PASS {len(res)-len(bad)},非 PASS {len(bad)}:{[r["mat"] for r in bad][:20]}', flush=True)
    print('ALAYER_DONE', flush=True)


def wait_one(futs):
    """等到任一 future 完成(不导入 concurrent.futures.wait 的常量也行)。"""
    from concurrent.futures import FIRST_COMPLETED, wait
    d, rest = wait(futs, return_when=FIRST_COMPLETED)
    return d, rest


if __name__ == '__main__':
    main()
