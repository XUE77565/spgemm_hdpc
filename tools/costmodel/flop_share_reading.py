#!/usr/bin/env python3
"""flop_share_reading.py —— qa-024 半天项 2:读数① 的脚本与原始数据入库。

按乘积数的 bin 占比(而非行数占比)+ HH 行 B 行长分布(A-1 的中间因子)。
数据源:/tmp/sigdump 的 DUMP_ROUTING(行级 est/span/flop/bkid/a_len);
口径:用户给定的"中段"= confirm csv 里 ocean 耗时 2-30ms 的阵(读数① 原口径)。
输出:compare/batch437/flop_share_mid.csv(逐阵逐 bin 乘积)+ stdout 汇总。
用法:python3 -I tools/costmodel/flop_share_reading.py [confirm_csv]
"""
import csv, os, struct, sys, collections
import numpy as np

DUMP = '/tmp/sigdump'
CONF = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/spgemm-challenge/compare/batch437/confirm23.csv')
OUT = os.path.expanduser('~/spgemm-challenge/compare/batch437/flop_share_mid.csv')
HBINS = [4, 5, 7, 8, 9]
BL_BUCKETS = [(0, 4), (4, 8), (8, 16), (16, 32), (32, 64), (64, 10**12)]

def load(m):
    with open(f'{DUMP}/{m}.bin', 'rb') as f:
        n, _ = struct.unpack('<ii', f.read(8))
        a = [np.frombuffer(f.read(4 * n), dtype='<i4').copy() for _ in range(5)]
    return a

def main():
    oc = {r['mat']: float(r['ocn_ms']) for r in csv.DictReader(open(CONF)) if r['adpt_ms'] and r['ocn_ms']}
    mid = [m for m, o in oc.items() if 2 <= o < 30 and os.path.exists(f'{DUMP}/{m}.bin')]
    tot = 0; binf = collections.Counter(); bl_flop = collections.Counter(); bl_rows = collections.Counter()
    with open(OUT, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mat'] + [f'bin{b}_flop' for b in range(0, 10)] + ['hh_flop'] + [f'bl_{lo}_{hi if hi < 1e11 else "inf"}_flop' for lo, hi in BL_BUCKETS])
        for m in mid:
            est, span, flop, bk, al = load(m)
            F = flop.astype(np.int64); row = [int(F[bk == b].sum()) for b in range(0, 10)]
            tot += int(F.sum()); binf.update({b: v for b, v in zip(range(10), row) if v})
            hh = np.isin(bk, HBINS); Fh = F[hh]; bl = Fh / np.maximum(al[hh].astype(np.int64), 1)
            hrow = [int(Fh[(bl >= lo) & (bl < hi)].sum()) for lo, hi in BL_BUCKETS]
            for (lo, hi), v in zip(BL_BUCKETS, hrow): bl_flop[f'{lo}-{hi}'] += v; bl_rows[f'{lo}-{hi}'] += int(((bl >= lo) & (bl < hi)).sum())
            w.writerow([m] + row + [int(Fh.sum())] + hrow)
    print(f'中段 2-30ms:{len(mid)}/{sum(1 for o in oc.values() if 2 <= o < 30)} 阵有 dump;Σflop {tot/1e9:.2f}G')
    print('按乘积 bin 占比: ' + ' '.join(f'b{b}={v/tot*100:.1f}%' for b, v in sorted(binf.items()) if v / tot >= 0.005))
    hh = sum(binf[b] for b in HBINS)
    print(f'HH(bm2 人口)={hh/tot*100:.1f}%;HH 行 B 行长分布(乘积):' + ' '.join(f'{k}={v/hh*100:.1f}%' for k, v in sorted(bl_flop.items(), key=lambda x: int(x[0].split("-")[0]))))
    print(f'A-1 靶(B行长<8)占 HH 乘积 {(bl_flop["0-4"]+bl_flop["4-8"])/hh*100:.2f}%')

if __name__ == '__main__':
    main()
