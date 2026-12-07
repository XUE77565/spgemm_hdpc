#!/usr/bin/env python3
"""bin_reach.py -- 审码(src_review_2026-12-08.md 一.G1)用:哪些 bin 号在库内的运行记录里真的出现过;
满足 compute_bucket_kernel 第一条链里 14 号(小跨度 dense,K:3359)/ 11 号(ultra,K:3376)条件的行最后落在哪个 bin。
只读 reference/ 下的 log 与 .rt.gz,不运行任何项目程序。

用法:python3 -I study/qa025_recompute/bin_reach.py [仓库根,默认 ../..]
应得(main@5dc32de):
  log:reference/ 下递归的 *.log 里 "[..] bins: b:n ..." 行,出现过的 bin 号只有 0 2 3 4 5 6 7 8 9 12 13 19 21 22 23;
       没有 1、10、11、14-18、20、24、25。
  .rt:reference/n1/rt/*.off.1.rt.gz(14 件)+ reference/r1/*.rt.gz 按文件名排序的前 40 件,共 54 件:
       满足 14 号条件(非 ESC ∧ est>64 ∧ 0<span<=256 ∧ 2*est>=span)的 916 行,bkid 全在 2/3/4;
       满足 11 号条件(非 ESC、非 14 号 ∧ est<=16)的 11431 行,bkid 全是 19。
.rt 的列(K:8313):行号 a_len flop est span ovf 周期 C行nnz bkid;est 是分桶时的快照(d_est_save)。
ESC 条件照 K:3345:0 < flop <= 32 且 flop <= 2*est(ESC_K 默认 1,ESC64/ESC128 默认关)。
"""
import collections
import glob
import gzip
import os
import re
import sys


def main():
    repo = sys.argv[1] if len(sys.argv) > 1 else os.path.join('..', '..')
    ref = os.path.join(repo, 'reference')

    seen = collections.Counter()
    nfile = nline = 0
    for f in sorted(glob.glob(os.path.join(ref, '**', '*.log'), recursive=True)):
        try:
            with open(f, errors='replace') as fh:
                txt = fh.read()
        except OSError:
            continue
        nfile += 1
        for m in re.finditer(r'\] bins: ([0-9: ]+)', txt):
            nline += 1
            for tok in m.group(1).split():
                seen[int(tok.split(':')[0])] += 1
    print(f'log 文件 {nfile} 个,bins 行 {nline} 条;出现过的 bin 号 -> 非空的行数:')
    print('  ' + ' '.join(f'{b}:{seen[b]}' for b in sorted(seen)))
    print('  从未出现:' + ' '.join(str(b) for b in range(26) if b not in seen))

    rts = sorted(glob.glob(os.path.join(ref, 'n1', 'rt', '*.off.1.rt.gz'))) \
        + sorted(glob.glob(os.path.join(ref, 'r1', '*.rt.gz')))[:40]
    hist = collections.Counter()
    c14 = collections.Counter()
    c11 = collections.Counter()
    for f in rts:
        with gzip.open(f, 'rt') as fh:
            for line in fh:
                p = line.split()
                if len(p) < 9:
                    continue
                flop, est, span, bk = int(p[2]), int(p[3]), int(p[4]), int(p[8])
                hist[bk] += 1
                if 0 < flop <= 32 and flop <= 2 * est:
                    continue
                if est > 64 and 0 < span <= 256 and 2 * est >= span:
                    c14[bk] += 1
                elif est <= 16:
                    c11[bk] += 1
    print(f'.rt 文件 {len(rts)} 件;bkid 直方图 {dict(sorted(hist.items()))}')
    print(f'  满足 14 号条件的行 {sum(c14.values())},按最终 bkid:{dict(sorted(c14.items()))}')
    print(f'  满足 11 号条件的行 {sum(c11.values())},按最终 bkid:{dict(sorted(c11.items()))}')


if __name__ == '__main__':
    main()
