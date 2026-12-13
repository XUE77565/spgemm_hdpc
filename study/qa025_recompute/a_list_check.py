#!/usr/bin/env python3
"""a_list_check.py -- 只读库内 csv,核 (a) 名单:compare/s2field/a_list.csv 对 compare/batch437/batch_437.csv 的 OCN 臂。
(1) 名单里每个阵的 ocn_1015_ms 是否等于 batch_437 的 OCN 读数、是否落在它标的带里;
(2) 照 scripts/s2a_sample.py 的写法(七带、seed=20261213、quota=max(8, round(120×带占比))、sorted 后 rng.sample)自己重抽一遍:
    池 = batch_437 里 OCN 有读数的全部阵时,能不能复现名单;不能的话差在哪些阵(B 的池还要求 mtx 在它的两个目录里,那一步库里核不了)。
不运行任何项目程序。用法: python3 a_list_check.py <repo>
"""
import csv, random, sys, collections
repo = sys.argv[1]
L = list(csv.DictReader(open(f'{repo}/compare/s2field/a_list.csv')))
arms = collections.Counter(); ocn = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    arms[r['arm']] += 1
    if r['arm'] == 'OCN' and r['ms']:
        try: ocn[r['mat']] = float(r['ms'])
        except ValueError: pass
print('batch_437 的臂:', dict(arms)); print('OCN 有读数的阵:', len(ocn))
print('名单:', len(L), '阵; 不同的阵', len({r['mat'] for r in L}))
bad = [r['mat'] for r in L if r['mat'] not in ocn or f"{ocn[r['mat']]:.3f}" != r['ocn_1015_ms']]
print('读数与 batch_437 OCN 不一致的:', bad)
INF = float('inf')
BANDS = [(0.0, 0.3), (0.3, 1.0), (1.0, 3.0), (3.0, 10.0), (10.0, 30.0), (30.0, 100.0), (100.0, INF)]
wrong = [r['mat'] for r in L if not (float(r['band_lo']) <= float(r['ocn_1015_ms']) < (float(r['band_hi']) if r['band_hi'] else INF))]
print('带标错的:', wrong)
dirs = collections.Counter(r['mtx_path'].rsplit('/', 2)[-2] for r in L); print('mtx 目录:', dict(dirs))
def draw(rows):
    rng = random.Random(20261213); out = []; info = []
    for lo, hi in BANDS:
        band = sorted(m for m, t in rows.items() if lo <= t < hi)
        q = min(max(8, round(120 * len(band) / len(rows))), len(band))
        out += rng.sample(band, q); info.append((lo, hi, len(band), q))
    return out, info
mine, info = draw(ocn)
got = collections.Counter((float(r['band_lo'])) for r in L)
print('\n带\t池内阵数(全池)\t我重抽的配额\t名单里的阵数')
for lo, hi, n, q in info: print(f'[{lo},{hi})\t{n}\t{q}\t{got[lo]}')
A, B = set(mine), {r['mat'] for r in L}
print(f'\n全池重抽 = 名单? {A == B};  只在我重抽里 {len(A - B)},只在名单里 {len(B - A)}')
if A != B:
    # 逐个试:去掉哪些阵之后能复现(名单外、且去掉后复现的最小集合不好穷举;先报非方阵候选)
    print('  只在名单里的:', sorted(B - A)[:20])
    print('  只在我重抽里的:', sorted(A - B)[:20])
