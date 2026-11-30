#!/usr/bin/env python3
"""traindump.py —— 给 train_disp(213 阵)做 DUMP_ROUTING 行签名转储(非计时,GPU 可共卡),供 qa-019 三个数在训练集上定值。

每阵:BIN <mtx> 并设 DUMP_ROUTING=<out>/<mat>.bin(METHOD=adaptive,WARMUP_N=0,USE_MEMPOOL=1,MP_HOST_MB=8192,D6EXP=0)。
二进制默认 = fx2_v2 构建的 main@1d7f79e 件(分 bin 与现役同源);只读路由决策,不改任何默认。
用法:python3 -I tools/costmodel/traindump.py [--gpu 1] [--bin PATH] [--out /tmp/sigdump_train]
"""
import os, subprocess, sys, struct, time, argparse

REPO = os.path.expanduser('~/spgemm-challenge')
BIN = os.path.expanduser('~/exp-runs/fx2_v2/code/spgemm_y1')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--gpu', default='1'); ap.add_argument('--bin', default=BIN); ap.add_argument('--out', default='/tmp/sigdump_train')
    ap.add_argument('--limit', type=int, default=0); ap.add_argument('--set', default='train_disp')
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    src = f'{REPO}/data/{a.set}'
    mats = sorted(os.path.relpath(os.path.join(dp, f)[:-4], src) for dp, _, fs in os.walk(src) for f in fs if f.endswith('.mtx'))
    if a.limit:
        mats = mats[:a.limit]
    ok = bad = 0; t0 = time.time()
    for i, m in enumerate(mats):
        dst = f'{a.out}/{os.path.basename(m)}.bin'
        if os.path.exists(dst) and os.path.getsize(dst) > 8:
            ok += 1; continue
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=a.gpu, METHOD='adaptive', WARMUP_N='0', USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', DUMP_ROUTING=dst)
        try:
            dst = dst; r = subprocess.run([a.bin, f'{src}/{m}.mtx'], capture_output=True, text=True, env=env, timeout=900)
            with open(dst, 'rb') as f:
                n, _ = struct.unpack('<ii', f.read(8))
            assert os.path.getsize(dst) == 8 + 20 * n
            ok += 1
        except Exception as e:
            bad += 1; print(f'{m}: FAIL {type(e).__name__} {e}', flush=True)
            if os.path.exists(dst):
                os.remove(dst)
        if (i + 1) % 20 == 0:
            print(f'[{i+1}/{len(mats)}] ok={ok} bad={bad} {time.time()-t0:.0f}s', flush=True)
    print(f'DUMP_DONE ok={ok} bad={bad} {time.time()-t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
