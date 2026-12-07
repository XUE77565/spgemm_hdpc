#!/usr/bin/env python3
"""s2_order.py —— 答(九):c7d5052 入库件的清点、采集顺序、种子与 .rt 的对应(只读库内文件;不运行项目程序)。
用法:python3 -I s2_order.py <repo_root>
1. reference/s2 的件数;
2. .rt 那一遍的 log:首行 T= 的范围,读入的是哪个 .mtx;
3. nsys 那一遍的 log:首行 T= 的范围、早于两个时刻的件数、次序是否就是链的循环次序,读入的是哪个 .mtx;
4. 同一 (格, 臂) 的 .1.rt 与 .2.rt:结构列(nnzA、flop、est、span、ov、nnzC、bkid)逐行是否相同;
5. 由 .rt.gz 重建预测表,对 s2_predict.csv(n、grid、Σc、max c、T̂)。
"""
import collections, csv, glob, gzip, os, re, sys

root = sys.argv[1]
S2 = f'{root}/reference/s2'
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
MASK = (1 << 63) - 1
ARMS = ('off', 'def', 'nogate')


def first_and_mtx(p):
    t = mtx = None
    with open(p, errors='replace') as f:
        head = f.readline()
        m = re.search(r'T=(\S+)', head)
        t = m.group(1) if m else None
        for line in f:
            if 'read_matrix_market:' in line:
                mtx = line.split('read_matrix_market:')[1].strip()
                break
    return t, mtx, head.strip()


# 1. 件数
rt = sorted(glob.glob(f'{S2}/*.rt.gz'))
rl = sorted(p for p in glob.glob(f'{S2}/*.log') if os.path.basename(p) != 'progress.log')
nl = sorted(glob.glob(f'{S2}/nsys/*.log'))
print(f'[1] reference/s2:.rt.gz {len(rt)},.rt 的 log {len(rl)},nsys 的 log {len(nl)},progress.log {os.path.exists(S2 + "/progress.log")}')
cells = sorted(set(os.path.basename(p).split('.')[0] for p in rt))
print(f'    格 {len(cells)};每格 3 臂 × 2 件齐全:{all(os.path.exists(f"{S2}/{c}.{a}.{i}.rt.gz") for c in cells for a in ARMS for i in (1, 2))}')

# 2/3. log
for lab, files in (('.rt 那一遍', rl), ('nsys 那一遍', nl)):
    T = []
    seed = collections.Counter()
    heads = collections.Counter()
    for p in files:
        b = os.path.basename(p)[:-4]
        cell, arm, idx = b.rsplit('.', 2)
        t, mtx, head = first_and_mtx(p)
        T.append((t, cell, arm, idx))
        seed[(idx, 'seed1(.s1.mtx)' if mtx.endswith('.s1.mtx') else 'seed0(.mtx)', os.path.basename(mtx).split('.')[0] == cell)] += 1
        heads[re.sub(r'T=\S+|load=\S+|ENV=.*?NS=', '', head)] += 1
    T.sort()
    print(f'[{2 if lab[0] == "." else 3}] {lab}:首行 T= 最早 {T[0][0]}({T[0][1]}.{T[0][2]}.{T[0][3]}),最晚 {T[-1][0]}')
    for k in sorted(seed):
        print(f'    文件名末位 {k[0]}:读入 {k[1]} 的 {seed[k]} 件(阵名与文件名一致 {k[2]})')
    print('    首行其余字段:', dict(heads))
    if lab[0] != '.':
        for cut in ('2026-12-07T16:15:36+08:00', '2026-12-07T16:19:12+08:00'):
            print(f'    早于 {cut[11:19]} 的 {sum(t[0] < cut for t in T)} 件')
        # 链的循环次序:for m in MATS(排序)/ for cyc in 1 2 / for arm in off def nogate
        want = [(c, a, str(i)) for c in cells for i in (1, 2) for a in ARMS]
        got = [(c, a, i) for _, c, a, i in T]
        print(f'    按 T= 排出的次序与链的循环次序(格 → 末位 1、2 → off、def、nogate)相同:{want == got}')
        import datetime
        ts = [datetime.datetime.fromisoformat(t[0]) for t in T]
        gaps = sorted((b - a).total_seconds() for a, b in zip(ts, ts[1:]))
        print(f'    相邻两发间隔:最小 {gaps[0]:.0f} s,中位 {gaps[len(gaps)//2]:.0f} s,最大 {gaps[-1]:.0f} s')

# 4. .1.rt 对 .2.rt 的结构列
def struct(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            out.append((q[1], q[2], q[3], q[4], q[5], q[7], q[8]))
    return out


same = diff = 0
for c in cells:
    for a in ARMS:
        if struct(f'{S2}/{c}.{a}.1.rt.gz') == struct(f'{S2}/{c}.{a}.2.rt.gz'):
            same += 1
        else:
            diff += 1
print(f'[4] (格, 臂) {same + diff} 对:.1.rt 与 .2.rt 的结构列逐行全同的 {same} 对,不同的 {diff} 对')

# 5. 由 .rt.gz 重建预测表
def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def groups(p):
    g = {}
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6]); bk = int(q[8])
            if bk not in BH:
                continue
            x = g.setdefault((bk, c >> 63), [0, 0, 0, 0])
            c &= MASK
            if c == 0:
                x[3] += 1
                continue
            x[0] += 1; x[1] += c; x[2] = max(x[2], c)
    return g


pred = {}
for r in csv.DictReader(open(f'{root}/compare/batch437/s2_predict.csv')):
    pred[(r['mat'], r['arm'], int(r['bin']), r['kern'])] = r
mine = {}
for c in cells:
    for a in ARMS:
        for i, s in ((1, 's0'), (2, 's1')):
            for (b, isb), (n, sc, mx, nz) in groups(f'{S2}/{c}.{a}.{i}.rt.gz').items():
                B = BM[b] if isb else BH[b]
                mine[(f'{c}.{s}', a, b, 'bm2' if isb else 'hash')] = (n, n + nz, sc, mx, B, round(that_post(n + nz, sc, mx, B), 2))
bad_in = bad_t = 0
for k, r in pred.items():
    m = mine.get(k)
    if m is None or (int(r['n']), int(r['grid']), int(r['Sc']), int(r['MXc']), int(r['B_own'])) != m[:5]:
        bad_in += 1
    elif abs(float(r['That_post_norm_us']) - m[5]) > 0.0101:
        bad_t += 1
print(f'[5] 预测表 {len(pred)} 行,由 .rt.gz 重建 {len(mine)} 行;键不相同的 {len(set(pred) ^ set(mine))};'
      f'n / grid / Σc / max c / 块数 不相同的 {bad_in} 行;T̂ 差超过 0.01 µs 的 {bad_t} 行;legacy 行 {sum(int(r["leg"]) for r in pred.values())}')
