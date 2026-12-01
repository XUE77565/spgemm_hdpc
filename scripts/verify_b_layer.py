#!/usr/bin/env python3
"""verify_b_layer.py —— qa-021 B 层:C 的 nnz > 1e8 的 90 阵,双修复件 WRITE_MTX 转储 → ocean/convert 转 csr(C++ 解析)→ scripts/verify_fast.py
→ 删转储与 csr。GPU 转储串行,校验(CPU)与下一个转储重叠(线程)。L3>0 且 L1=L2=0 时按 NERR_MAX ≤ 1e-10 放行(verify_fast 内已算)。
用法:python3 verify_b_layer.py [--bin /tmp/mainwt/spgemm_fxw] [--gpu 1] [--limit N] [--only a,b]
输出 compare/batch437/truth_B_layer.csv;stdout 每阵一行;B LAYER_DONE。
"""
import csv, os, re, subprocess, sys, time, argparse, shutil, threading, queue, signal, faulthandler
faulthandler.register(signal.SIGUSR1)   # kill -USR1 <pid> 打印所有线程栈(挂住时用)
REPO = os.path.expanduser('~/spgemm-challenge'); WT = '/tmp/mainwt'; OC = f'{REPO}/ocean'
SHADOW = os.path.expanduser('~/exp-runs/prof_p1/p1/shadow.csv')
OUT = f'{WT}/compare/batch437/truth_B_layer.csv'; WORK = os.path.expanduser('~/truth_B')
RUNENV = dict(USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', METHOD='adaptive', WARMUP_N='0', HH_CHECK_SORTED='1')   # qa-022 §B3:转储时设备侧行内序检查
def find_mtx(m):
    for sub in ('ocean/square', 'first100'):
        p = f'{REPO}/data/{sub}/{m}.mtx'
        if os.path.exists(p): return p
def dump_one(m, p, binary, gpu):
    os.makedirs(f'{WORK}/results/matrices/{m}', exist_ok=True)
    env = dict(os.environ, **RUNENV, CUDA_VISIBLE_DEVICES=str(gpu))
    src0 = f'{WORK}/results/matrices/{m}/self_product_adaptive.mtx'
    chk = ''; r = None
    if os.path.exists(src0) and os.path.getsize(src0) > 100:
        pass
    else:
      try: r = subprocess.run([binary, p], capture_output=True, text=True, env=env, cwd=WORK, timeout=3600)
      except subprocess.TimeoutExpired: return None, 'TIMEOUT'
      cm = re.search(r'\[check-sorted\] \S+ violations=(\d+) (PASS|FAIL)', r.stderr)
      chk = f'v={cm.group(1)},{cm.group(2)}' if cm else 'NOCHK'   # NOCHK=merge3/溢出回退,qa-022 裁决 1 → 直读补 L2
    src = src0
    if not os.path.exists(src) or os.path.getsize(src) < 100: return None, 'NODUMP:' + (r.stderr[-150:].replace('\n', ' ') if r is not None else 'reuse 无日志')
    if r is not None:
        mm = re.search(r'Result C:.*?nnz = (\d+)', r.stderr); printed = int(mm.group(1)) if mm else -1
    else:
        printed = -1
    if chk and chk != 'NOCHK':   # 有 [check-sorted](非 merge3):convert 转 csr(秒级),L2 依据 = 设备侧
        csr = f'{WORK}/{m}.csr'
        try: subprocess.run([f'{OC}/convert', src, csr], check=True, capture_output=True, timeout=3600)
        except Exception as e: os.remove(src); return None, f'CONVERT:{type(e).__name__}'
        os.remove(src); shutil.rmtree(f'{WORK}/results/matrices/{m}', ignore_errors=True)
        return csr, chk, printed
    else:     # 无 [check-sorted](merge3/溢出回退,qa-022 裁决 1):保留 .mtx,直读文件序补 L2
        keep = f'{WORK}/{m}_ordered.mtx'
        shutil.move(src, keep); shutil.rmtree(f'{WORK}/results/matrices/{m}', ignore_errors=True)
        return keep, chk, printed
def verify_one(m, p, path, chk='', printed=-1):
    try:
        argv = ['python3', f'{WT}/scripts/verify_fast.py', p, path] + ([str(printed)] if printed > 0 else []) + (['--chunk-mb=1024'] if path.endswith('.mtx') else [])
        r = subprocess.run(argv, capture_output=True, text=True, timeout=14400, env=dict(os.environ, PYTHONWARNINGS='ignore'))
        o = r.stdout + r.stderr
        g = lambda pat: (re.search(pat, o).group(1) if re.search(pat, o) else '')
        L1 = g(r'L1 集合错行:\s*(\d+)'); L2 = g(r'L2 乱序行:\s*(\d+)'); L3 = g(r'L3 数值错行:\s*(\d+)'); mr = g(r'全局最大相对误差:\s*([\d.e+-]+)'); ne = g(r'NERR_MAX:\s*([\d.e+-]+)')
        verdict = 'PASS' if '判定: PASS' in o and '(nerr)' not in o else ('PASS(nerr)' if '判定: PASS(nerr)' in o else ('FAIL' if '判定: FAIL' in o else 'ERROR'))
        if chk == 'NOCHK':
            note2 = 'L2=直读转储(裁决1)'
            if verdict.startswith('PASS') and L2 == '0': verdict = 'PASS(直读L2)'   # 直读 L2=0 才放行
            elif verdict.startswith('PASS'): verdict = 'FAIL'                        # 直读 L2≠0 → FAIL
        elif chk and ',FAIL' in chk:
            verdict = 'FAIL'; note2 = '设备侧行内序 FAIL'                             # 设备侧红 → 判定 FAIL(裁决:chk FAIL 不许写 PASS)
        else: note2 = '' ''
        return dict(mat=m, L1=L1, L2=L2, L3=L3, max_rel=mr, nerr=ne, chk=chk, verdict=verdict, note=(note2 + ' ') if note2 else '' + ('' if verdict != 'ERROR' else o[-200:].replace('\n', ' ')))
    finally:
        try: os.remove(path)
        except OSError: pass
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--bin', default='/tmp/mainwt/spgemm_chk'); ap.add_argument('--gpu', default='1'); ap.add_argument('--limit', type=int, default=0); ap.add_argument('--only', default='')
    a = ap.parse_args(); os.makedirs(WORK, exist_ok=True)
    nnz = {}
    for r in csv.DictReader(open(SHADOW)):
        try: nnz[r['mat']] = int(r['nnz'])
        except (ValueError, KeyError): pass
    mats = [m for m, n in nnz.items() if n > 1e8 and find_mtx(m)]; mats.sort(key=lambda m: nnz[m])
    if a.only: want = set(a.only.split(',')); mats = [m for m in mats if m in want]
    if a.limit: mats = mats[:a.limit]
    done = {}
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT)): done[r['mat']] = r
    todo = [m for m in mats if m not in done]
    print(f'# B 层:{len(mats)} 阵(>1e8),已完成 {len(mats)-len(todo)},待做 {len(todo)};bin={a.bin} gpu={a.gpu}', flush=True)
    res = [done[m] for m in mats if m in done]; jobs = queue.Queue(maxsize=2); results = queue.Queue(); t0 = time.time(); i = 0
    def worker():
        while True:
            item = jobs.get()
            if item is None: jobs.task_done(); return
            results.put(verify_one(*item)); jobs.task_done()
    threading.Thread(target=worker, daemon=True).start()
    with open(OUT, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['mat', 'nnz', 'L1', 'L2', 'L3', 'max_rel', 'nerr', 'chk', 'verdict', 'note']); w.writeheader()
        for r in res: w.writerow(r)
        def collect(block):
            while True:
                try: row = results.get(block=block)
                except queue.Empty: return
                row['nnz'] = nnz[row['mat']]; res.append(row); w.writerow(row); f.flush()
                print(f"[{row['mat']}] {row['verdict']} L1={row['L1']} L2={row['L2']} L3={row['L3']} max_rel={row['max_rel']} nerr={row['nerr']} ({time.time()-t0:.0f}s)", flush=True); results.task_done()
        for m in todo:
            p = find_mtx(m); i += 1
            got = dump_one(m, p, a.bin, a.gpu)
            if len(got) == 2:
                row = dict(mat=m, nnz=nnz[m], L1='', L2='', L3='', max_rel='', nerr='', chk='', verdict='DUMPFAIL', note=got[1][:150]); res.append(row); w.writerow(row); f.flush()
                print(f'[{i}/{len(todo)}] {m}: DUMPFAIL {got[1][:80]}', flush=True); continue
            path, chk, printed = got
            while True:
                try: jobs.put((m, p, path, chk, printed)); break
                except queue.Full: collect(block=True)
            collect(block=False)
        jobs.put(None); jobs.join()
        collect(block=False)   # 收尾:join 返回后 worker 已退出,剩下的结果非阻塞取完(阻塞 get 会永远等)
    bad = [r for r in res if not str(r['verdict']).startswith('PASS')]
    print(f'# B 层完成:{len(res)} 阵,PASS {len(res)-len(bad)},非 PASS {len(bad)}:{[r["mat"] for r in bad][:20]}', flush=True); print('BLAYER_DONE', flush=True)
if __name__ == '__main__': main()
