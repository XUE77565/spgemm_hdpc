#!/usr/bin/env python3
"""launch_streams.py -- 审码(src_review_2026-12-08.md §三.1)用:库内 nsys 发射表是单流还是多流;多流时相邻的
accumulate 发射在设备上是否重叠。只读 csv,不运行任何项目程序。

用法(仓库根):python3 -I study/qa025_recompute/launch_streams.py [csv ...]
默认读 compare/batch437/ 下的 n1_launches.csv mx_launches.csv mx1card_launches.csv s2_launches.csv。
应得(main@5dc32de):四个文件每个 (mat,arm,cyc) 的 stream 列都只有 1 个取值(84 / 24 / 12 / 252 组),
即库里没有默认 4 流的发射表;"K:5147 让 bin1-10 的发射互不重叠"这一条要等 4 流那一遍的表来判。
判法(对 4 流的表):把 hash_heavy / hash_bm2 / hash_spa 的发射按 start_ns 排序,数相邻两发射里
"后一发 start < 前一发 start+dur 且不同流"的对数。读源码的预测是 0 对(最后一个梯子 bin 与非梯子 bin 之间除外)。
"""
import collections
import csv
import sys

ACC = ('hash_heavy_kernel', 'hash_bm2_kernel', 'hash_spa_kernel', 'hash_spa_batched_kernel',
       'hash_ultra_kernel', 'hash_esc_kernel', 'esc_rank_kernel', 'hash_sspan2_kernel',
       'hash_global_kernel', 'dense_largest_numeric_kernel', 'hash_dense_window_kernel')
LADDER = ('hash_heavy_kernel', 'hash_bm2_kernel', 'hash_spa_kernel<')


def main():
    paths = sys.argv[1:] or ['compare/batch437/' + f for f in
                             ('n1_launches.csv', 'mx_launches.csv', 'mx1card_launches.csv', 's2_launches.csv')]
    for path in paths:
        with open(path, newline='') as fh:
            rows = list(csv.DictReader(fh))
        by = collections.defaultdict(list)
        for r in rows:
            by[(r['mat'], r['arm'], r.get('cyc', ''))].append(r)
        hist = collections.Counter(len(set(r['stream'] for r in rs)) for rs in by.values())
        print(f'== {path}: {len(rows)} 条发射, {len(by)} 组 (mat,arm,cyc); 每组 stream 取值个数的分布 {dict(hist)}')
        pairs = ov = lad_pairs = lad_ov = 0
        for rs in by.values():
            if len(set(r['stream'] for r in rs)) < 2:
                continue
            acc = sorted((r for r in rs if r['name'].startswith(ACC)), key=lambda r: int(r['start_ns']))
            for a, b in zip(acc, acc[1:]):
                if a['stream'] == b['stream']:
                    continue
                o = int(b['start_ns']) < int(a['start_ns']) + int(a['dur_ns'])
                pairs += 1
                ov += o
                if a['name'].startswith(LADDER) and b['name'].startswith(LADDER):
                    lad_pairs += 1
                    lad_ov += o
        if pairs:
            print(f'   多流组里相邻且不同流的 accumulate 发射对 {pairs},重叠 {ov};其中两边都是梯子 bin 的核 {lad_pairs},重叠 {lad_ov}')
        else:
            print('   没有多流的组,无重叠可数')


if __name__ == '__main__':
    main()
