#!/usr/bin/env python3
"""q15_replies.py —— 答(十五):64b2844 三件事用到的数(只读库内件;不运行项目程序)。
用法:python3 -I q15_replies.py <repo_root>
[1] reference/aaprobe 的 3 个安静件(*.off.quiet1.log)对探针件、对 reference/n2s1 同阵 off 臂:accumulate 热轮中位、Time、一轮墙钟 − TOTAL(GPU);
[2] 两批之间的偏移:reference/r0c(12-04)对 reference/n2s1(12-08),11 阵 × off / def / nogate;
[3] compare/batch437/external_72.txt 与库内各名单的交集、同族、规模。
"""
import collections, csv, glob, math, os, re, statistics as st, sys

root = sys.argv[1]
A, D, R0C, B437, R1 = f'{root}/reference/aaprobe', f'{root}/reference/n2s1', f'{root}/reference/r0c', f'{root}/compare/batch437', f'{root}/reference/r1'
med = lambda v: st.median(list(v))
mean = lambda v: sum(v) / len(v)
PH = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash-prof\] (\S+)\s+([\d.]+) ms')
STT = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash\] start')


def parse(path):
    rounds, cur, time, head = [], None, None, ''
    with open(path, errors='replace') as f:
        for i, line in enumerate(f):
            if i == 0:
                head = line.strip(); continue
            m = STT.search(line)
            if m:
                cur = {'t0': float(m.group(1)), 'ph': {}}; rounds.append(cur); continue
            m = PH.search(line)
            if m and cur is not None:
                cur['ph'][m.group(2)] = float(m.group(3))
                if m.group(2) == 'TOTAL(GPU)':
                    cur['gap'] = float(m.group(1)) - cur['t0'] - float(m.group(3))
            elif line.startswith('Time:'):
                time = float(line.split()[1])
    hot = [r['ph']['accumulate'] * 1e3 for r in rounds[1:]]
    return dict(head=head, acc=med(hot), time=time, gap=med(r['gap'] for r in rounds[1:]), n=len(rounds))


print('[1] 安静件对探针件、对 N2 这一批(同阵 off 臂;accumulate 是每进程 6 个热轮的中位,µs)')
for m in ('bcsstk38', 'cavity14', 'af23560'):
    qd = parse(f'{A}/{m}.off.quiet1.log')
    hd = qd['head']
    print('    %s 安静件:%s;accumulate %.1f,Time %.3f ms,墙钟 − TOTAL %.2f ms;首行 SHA %s、load %s、T=%s' % (
        m, '7 轮' if qd['n'] == 7 else f'{qd["n"]} 轮', qd['acc'], qd['time'], qd['gap'], '有' if 'SHA=' in hd else '无', (re.search(r'load=(\S+)', hd) or [0, '未记'])[1], re.search(r'T=(\S+)', hd).group(1)))
    for tag, paths in (('探针', [f'{A}/{m}.off.{i}.log' for i in (1, 2)]), ('N2', [f'{D}/{m}.off.p{i}.log' for i in (1, 2, 3, 4)])):
        for p in paths:
            if os.path.exists(p):
                d = parse(p)
                print('        %-4s %-22s accumulate %.1f(对安静 ln %+.4f),Time %.3f(ln %+.4f),墙钟 − TOTAL %.2f ms' % (tag, os.path.basename(p), d['acc'], math.log(d['acc'] / qd['acc']), d['time'], math.log(d['time'] / qd['time']), d['gap']))

print('[2] r0c(12-04,流数未记)对 N2 这一批(12-08,NS=0):每 (阵, 臂) 两个进程热轮中位的均值;N2 的重采臂取新的一对')
m0 = [l.strip() for l in open(f'{R0C}/mats.txt') if l.strip() and os.path.exists(f'{R0C}/{l.strip()}.def.1.log')]
rows = []
for m in m0:
    for a in ('off', 'def', 'nogate'):
        ps = ('p3', 'p4') if os.path.exists(f'{D}/{m}.{a}.p3.log') else ('p1', 'p2')
        if not os.path.exists(f'{D}/{m}.{a}.{ps[0]}.log'):
            continue
        r = mean([parse(f'{R0C}/{m}.{a}.{i}.log')['acc'] for i in (1, 2)]); n = mean([parse(f'{D}/{m}.{a}.{p}.log')['acc'] for p in ps])
        rows.append((m, a, r, n, math.log(n / r), n - r))
v = [r[4] for r in rows]
by = collections.defaultdict(list)
for r in rows:
    by[r[0]].append(r)
sp_ln = {m: max(x[4] for x in rs) - min(x[4] for x in rs) for m, rs in by.items()}
sp_us = {m: max(x[5] for x in rs) - min(x[5] for x in rs) for m, rs in by.items()}
print('    %d 个 (阵, 臂):ln(N2 ÷ r0c)中位 %+.4f,范围 %+.4f 到 %+.4f,|ln| 中位 %.4f;差的 µs 数范围 %+.1f 到 %+.1f' % (len(v), med(v), min(v), max(v), med(abs(x) for x in v), min(r[5] for r in rows), max(r[5] for r in rows)))
print('    逐阵(%d 阵)三臂偏移的极差:按 ln 中位 %.4f、最大 %.4f(%s);按 µs 中位 %.1f、最大 %.1f(%s)' % (len(by), med(sp_ln.values()), max(sp_ln.values()), max(sp_ln, key=sp_ln.get), med(sp_us.values()), max(sp_us.values()), max(sp_us, key=sp_us.get)))
# 臂间比在两批之间变多少
dr = []
for m, rs in by.items():
    d = {x[1]: x for x in rs}
    for a, b in (('nogate', 'off'), ('def', 'off'), ('def', 'nogate')):
        dr.append((abs(math.log(d[a][3] / d[b][3]) - math.log(d[a][2] / d[b][2])), m, a, b))
print('    同阵两臂的 accumulate 之比在两批之间的变动 |Δln|:%d 个,中位 %.4f,最大 %.4f(%s %s÷%s)' % (len(dr), med(x[0] for x in dr), max(dr)[0], max(dr)[1], max(dr)[2], max(dr)[3]))
for m in ('af23560', 'circuit_3', 'hcircuit'):
    print('        %s:' % m + ';'.join('%s %.1f → %.1f(%+.1f µs,ln %+.3f)' % (x[1], x[2], x[3], x[5], x[4]) for x in by[m]))

print('[3] external_72')
E = {}
for l in open(f'{B437}/external_72.txt'):
    z = l.rstrip('\n').split('\t')
    if len(z) >= 3:
        E[z[0]] = (z[1], int(z[2]))
big = sorted(((v[1], k) for k, v in E.items() if v[1] > 5e7), reverse=True)
print('    名单 %d 阵,%d 个 SuiteSparse 组;nnz %.2fM–%.0fM;nnz > 5000 万的 %d 阵:%s' % (len(E), len({v[0] for v in E.values()}), min(v[1] for v in E.values()) / 1e6, max(v[1] for v in E.values()) / 1e6, len(big), '、'.join('%s %.0fM' % (k, n / 1e6) for n, k in big)))


def names(p):
    if p.endswith('.csv'):
        rd = csv.DictReader(open(p, errors='replace')); c = rd.fieldnames[0]
        return {os.path.splitext(os.path.basename(r[c]))[0] for r in rd if r.get(c)}
    return {os.path.splitext(os.path.basename(l.split()[0]))[0] for l in open(p, errors='replace') if l.strip() and not l.startswith('#')}


LST = [('428(reference/mats_428.csv)', names(f'{root}/reference/mats_428.csv')), ('train_356', names(f'{B437}/train_356.txt')), ('heldout_72', names(f'{B437}/heldout_72.txt')),
       ('calibration_data.csv 的 509', names(f'{B437}/calibration_data.csv')), ('r1_mats(训练池里 HH 行 ≥ 20 的 67 阵)', names(f'{R1}/r1_mats.txt')), ('r0c', names(f'{R0C}/mats.txt')),
       ('N1 的 14', {r['mat'] for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv'))}), ('N2 这一批的 54', {os.path.basename(p).split('.')[0] for p in glob.glob(f'{D}/*.p1.log')})]
for k, s in LST:
    print('    %-40s %4d 阵,与 external_72 同名 %d %s' % (k, len(s), len(s & set(E)), sorted(s & set(E)) or ''))
qa020 = ['bcsstk37', 'c-52', 'c-56', 'c-60', 'c-61', 'c-65', 'net25', 'struct3']
print('    qa-020 留下的 8 阵(答十三叫先 dump 的)里在 external_72 的:%s' % [x for x in qa020 if x in E])
fam = lambda n: re.sub(r'[\d]+[a-z]*$', '', re.sub(r'(_[A-Za-z]*\d.*)$', '', n)).rstrip('_')
pool = collections.defaultdict(list)
for n in names(f'{R1}/r1_mats.txt') | set(qa020):
    pool[fam(n)].append(n)
hit = {n: sorted(pool[fam(n)]) for n in E if fam(n) in pool and len(fam(n)) >= 2 and n not in pool[fam(n)]}
print('    名字去掉末尾编号后与 r1_mats ∪ qa-020 的 8 阵同前缀的(同族,不同阵):')
for k, vv in sorted(hit.items()):
    print('        %s(%s)← %s' % (k, E[k][0], ' '.join(vv[:8]) + (' …' if len(vv) > 8 else '')))
print('    train_disp 的完整名单(213 阵)不在库里:suitesparse_crawl/train_disp_meta.csv 只有表头,%d 行' % sum(1 for _ in open(f'{root}/suitesparse_crawl/train_disp_meta.csv')))

print('[4] flex142(compare/flexbench142/pair.csv 与 ocean.csv,11-16;csv 不记二进制)')
FP = {r['mat']: r for r in csv.DictReader(open(f'{root}/compare/flexbench142/pair.csv'))}
FO = {r['mat']: r for r in csv.DictReader(open(f'{root}/compare/flexbench142/ocean.csv'))}
M428 = names(f'{root}/reference/mats_428.csv')
gm = lambda v: math.exp(mean([math.log(x) for x in v]))


def ratio(flt):
    out = []
    for m in FP:
        if flt(m) and FP[m]['ours_ms'] and FO.get(m, {}).get('ocean_ms'):
            out.append(float(FP[m]['ours_ms']) / float(FO[m]['ocean_ms']))
    return out


print('    名单 %d 阵;在 428 里的 %d;在 external_72 里的 %d:%s;在 r1_mats 里的 %d' % (len(FP), len(set(FP) & M428), len(set(FP) & set(E)), sorted(set(FP) & set(E)), len(set(FP) & names(f'{R1}/r1_mats.txt'))))
for tag, flt in (('两边都有时间的全部', lambda m: True), ('pair.csv 的 note 为 "/" 的(0432f19 的口径)', lambda m: FP[m]['note'] == '/'), ('在 428 里的', lambda m: m in M428), ('不在 428 里的', lambda m: m not in M428)):
    v = ratio(flt)
    print('    我方 ÷ Ocean,%s:%d 阵,GM %.4f,我方快的 %d' % (tag, len(v), gm(v), sum(x < 1 for x in v)))
for m in sorted(set(FP) & set(E)):
    print('        %s:我方 %s ms,Flex %s ms,Ocean %s ms' % (m, FP[m]['ours_ms'], FP[m]['flex_ms'], FO[m]['ocean_ms']))
