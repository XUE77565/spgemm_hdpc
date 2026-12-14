"""make_lists.py -- 生成 qa-041 的三份名单(开发名单 130 阵、终场名单 448 阵、冒烟名单 4 阵),带的定义写进名单本身。
只读库内文件:compare/s2field/a_list.csv、bc_list.csv、compare/batch437/ocn_stats/*.json。不运行任何项目程序。
带 = 10-15 批 Ocean 读数(ocn_stats 的 total_time,取 3 位小数,与 a_list.csv 的 ocn_1015_ms 同)按 0.3/1/3/10/30/100 ms 分七档。
用法: python3 -I make_lists.py <repo 根> <输出目录>
"""
import csv, json, os, sys
repo, out = sys.argv[1], sys.argv[2]
EDGES = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
POP = [34, 55, 87, 144, 61, 37, 9]          # 427 个有 10-15 批读数的阵按带的个数(下面重数一遍核对)

def band_of(ms):
    b = 0
    for i, e in enumerate(EDGES):
        if ms >= e:
            b = i
    return b

bc = list(csv.DictReader(open(f'{repo}/compare/s2field/bc_list.csv')))
al = list(csv.DictReader(open(f'{repo}/compare/s2field/a_list.csv')))
o = {}
for r in bc:
    j = f'{repo}/compare/batch437/ocn_stats/{r["mat"]}.json'
    if os.path.exists(j):
        o[r['mat']] = round(float(json.load(open(j))['total_time']), 3)
cnt = [0] * 7
for m, t in o.items():
    cnt[band_of(t)] += 1
assert cnt == POP, cnt
path = {r['mat']: r['mtx_path'] for r in bc}
# a_list 的带与这里的带逐阵相同
for r in al:
    assert abs(o[r['mat']] - float(r['ocn_1015_ms'])) < 1e-9, r['mat']
    assert EDGES[band_of(o[r['mat']])] == float(r['band_lo']), r['mat']
    assert path[r['mat']] == r['mtx_path'], r['mat']

hdr = ['mat', 'mtx_path', 'role', 'ocn_1015_ms', 'band', 'band_pop', 'subset']
def row(m, role):
    t = o.get(m)
    b = '' if t is None else band_of(t)
    sub = 'ocean337' if '/data/ocean/square/' in path[m] else 'other'
    return [m, path[m], role, '' if t is None else f'{t:.3f}', b, '' if b == '' else POP[b], sub]

with open(f'{out}/qa-041-dev-list.csv', 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(hdr)
    for r in al:                       # (a) 的 124 阵,次序同 a_list.csv(按 10-15 批 Ocean 耗时升序)
        w.writerow(row(r['mat'], 'sample'))
    assert 'c-58' in {r['mat'] for r in al}
    # 只看不进统计的阵:brainpc2(答三十一四节点名,8-28 的回归阵;c-58 已在 124 里),
    # 加 B 在 qa-041-proposal 里提的、不在 124 里的五个(333SP、3Dspectralwave 相位之外开销大;1138_bus 小阵;bcsstk12、bcsstk15 多 bin)
    WATCH = ['brainpc2', '333SP', '3Dspectralwave', '1138_bus', 'bcsstk12', 'bcsstk15']
    assert not set(WATCH) & {r['mat'] for r in al}
    for m in WATCH:
        w.writerow(row(m, 'watch'))
with open(f'{out}/qa-041-final-list.csv', 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(hdr)
    for r in bc:                       # 448 阵,次序同 bc_list.csv(按名字升序)
        w.writerow(row(r['mat'], 'sample'))
nob = [r['mat'] for r in bc if r['mat'] not in o]
import collections
with open(f'{out}/qa-041-smoke-list.csv', 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(hdr)
    for m in ['bcsstm24', 'nemeth18', 'sme3Da', 'Ga41As41H72']:      # 冒烟:小阵(两臂都 5 进程)、1 ms 上下、几毫秒、几十毫秒各一个
        w.writerow(row(m, 'sample'))
print('dev list:', len(al) + len(WATCH), 'rows; final list:', len(bc), 'rows; no 10-15 reading:', len(nob))
print('no-band dirs:', collections.Counter(path[m].split('/data/')[1].rsplit('/', 1)[0] for m in nob))
print('subset counts:', collections.Counter('ocean337' if '/data/ocean/square/' in path[r['mat']] else 'other' for r in bc))
print('brainpc2:', o.get('brainpc2'), 'band', band_of(o['brainpc2']))
da = collections.Counter(band_of(o[r['mat']]) for r in al)
print('dev sample per band:', [da[i] for i in range(7)])
