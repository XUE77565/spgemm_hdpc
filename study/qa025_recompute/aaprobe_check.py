#!/usr/bin/env python3
"""qa-025 答(十四):A/A 探针(051518a)的核对。只读 log,不运行任何项目程序。
用法:python3 -I aaprobe_check.py <仓库根>
读:reference/aaprobe/*.off.{1,2}.log(3 阵 × 2 进程,WN=6)、reference/r0c/*.log(11 阵 × 7 臂 × 2 进程)。
每个进程的第 1 轮是冷启动轮,弃掉;其余是热轮(探针 6 个,r0c 3 个)。
span = 一轮里 "[hash] start" 到 "TOTAL(GPU)" 两行时间戳之差;resid = span − TOTAL(GPU),即相位计时器之外的部分。
"""
import re, sys, os, math, statistics as st

root = sys.argv[1]
PH = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash-prof\] (\S+)\s+([\d.]+) ms')
ST = re.compile(r'\[dbg\s+([\d.]+) ms\] \[hash\] start')
TM = re.compile(r'^Time:\s*([\d.]+) ms')
med = st.median
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]      # 与 q345_inputs.py 同一种取法
ln = lambda a, b: abs(math.log(a / b))


def parse(path):
    rounds, cur, time, head = [], None, None, ''
    with open(path, errors='replace') as f:
        for i, line in enumerate(f):
            if i == 0:
                head = line.strip()
            m = ST.search(line)
            if m:
                cur = {'t0': float(m.group(1))}
                rounds.append(cur)
                continue
            m = PH.search(line)
            if m and cur is not None:
                cur[m.group(2)] = float(m.group(3))
                if m.group(2) == 'TOTAL(GPU)':
                    cur['span'] = float(m.group(1)) - cur['t0']
                    cur['t1'] = float(m.group(1))
                continue
            m = TM.match(line)
            if m:
                time = float(m.group(1))
    return head, rounds, time


def proc(path):
    head, rounds, time = parse(path)
    hot = rounds[1:]
    col = lambda k: [r[k] for r in hot]
    return dict(head=head, time=time, n=len(rounds), acc=col('accumulate'), tot=col('TOTAL(GPU)'), d2h=col('d2h'),
                resid=[r['span'] - r['TOTAL(GPU)'] for r in hot], last=rounds[-1], win=hot[-1]['t1'] - hot[0]['t0'])


P, R = f'{root}/reference/aaprobe', f'{root}/reference/r0c'
print('[1] 探针 reference/aaprobe(每进程弃第 1 轮,余 6 个热轮;单位 ms)')
probe = {}
for m in ('bcsstk38', 'cavity14', 'af23560'):
    A, B = (proc(f'{P}/{m}.off.{r}.log') for r in (1, 2))
    probe[m] = (A, B)
    for r, X in ((1, A), (2, B)):
        ld = re.search(r'load=([\d.]+)', X['head']); sha = re.search(r'SHA=(\w+)', X['head'])
        print(f'    {m} 进程 {r}: 轮数 {X["n"]},load {ld.group(1)},SHA {sha.group(1)};Time {X["time"]:.3f};accumulate 热轮 '
              + ' '.join(f'{v:.3f}' for v in X['acc']) + f',中位 {med(X["acc"]):.4f},最小 {min(X["acc"]):.3f},(最大−最小)÷中位 {(max(X["acc"]) - min(X["acc"])) / med(X["acc"]):.3f};'
              f'd2h 中位 {med(X["d2h"]):.4f};resid 热轮 {min(X["resid"]):.3f}–{max(X["resid"]):.3f};计时轮 accumulate {X["last"]["accumulate"]:.3f}、TOTAL {X["last"]["TOTAL(GPU)"]:.3f}、Time − TOTAL {X["time"] - X["last"]["TOTAL(GPU)"]:.3f};'
              f'6 个热轮首尾相距 {X["win"]:.1f} ms;accumulate ÷ Time {med(X["acc"]) / X["time"]:.3f},d2h ÷ Time {med(X["d2h"]) / X["time"]:.3f}')
    print(f'      同臂两进程 |ln|:Time {ln(A["time"], B["time"]):.4f};accumulate 中位 {ln(med(A["acc"]), med(B["acc"])):.4f}(最小值 {ln(min(A["acc"]), min(B["acc"])):.4f},只取前 3 个热轮的中位 {ln(med(A["acc"][:3]), med(B["acc"][:3])):.4f});'
          f'd2h 中位 {ln(med(A["d2h"]), med(B["d2h"])):.4f};TOTAL 中位 {ln(med(A["tot"]), med(B["tot"])):.4f}')
A, B = probe['af23560']
dT = B['time'] - A['time']; dR = (B['time'] - B['last']['TOTAL(GPU)']) - (A['time'] - A['last']['TOTAL(GPU)'])
print(f'    af23560 进程 2 − 进程 1(计时轮):Time +{dT:.3f},其中 Time − TOTAL +{dR:.3f}({dR / dT:.0%}),accumulate +{B["last"]["accumulate"] - A["last"]["accumulate"]:.3f},d2h +{B["last"]["d2h"] - A["last"]["d2h"]:.3f}')
print('    报里"对安静 cyc1"一列反推出的安静 Time(安静件不在库里,无法复算):'
      + ';'.join(f'{m} {probe[m][0]["time"] * math.exp(x):.2f}' for m, x in (('bcsstk38', 0.237), ('cavity14', 0.175)))
      + f';af23560 {A["time"] * math.exp(0.107):.2f}(进程 1 × e^0.107)/ {B["time"] / math.exp(0.289):.2f}(进程 2 ÷ e^0.289)')

print('[2] r0c(12-04,同臂两进程,每进程 3 个热轮;log 不记 load、流数、二进制)')
mats = sorted({f.split('.')[0] for f in os.listdir(R) if f.endswith('.log')})
arms = sorted({f.split('.')[1] for f in os.listdir(R) if f.endswith('.log')})
rows = []
for m in mats:
    for a in arms:
        if not all(os.path.exists(f'{R}/{m}.{a}.{r}.log') for r in (1, 2)):
            continue
        X, Y = (proc(f'{R}/{m}.{a}.{r}.log') for r in (1, 2))
        rows.append((m, a, ln(X['time'], Y['time']), ln(med(X['acc']), med(Y['acc'])), ln(med(X['d2h']), med(Y['d2h'])), ln(med(X['resid']), med(Y['resid'])),
                     med(X['acc']) / X['time'], med(X['d2h']) / X['time']))
print(f'    {len(mats)} 阵 × {len(arms)} 臂 = {len(rows)} 个 (阵, 臂)')
for name, i in (('Time(单个计时轮)', 2), ('accumulate(热轮中位)', 3), ('d2h(热轮中位)', 4), ('resid(热轮中位)', 5)):
    v = [r[i] for r in rows]
    print(f'    同臂两进程 |ln|,{name}:中位 {med(v):.4f},90% 分位 {q(v, .9):.4f},最大 {max(v):.4f};≤ 0.03 的 {sum(x <= .03 for x in v)} 个,> 0.10 的 {sum(x > .10 for x in v)} 个')
big = [r for r in rows if r[2] > .10]
print(f'    accumulate ÷ Time 中位 {med(r[6] for r in rows):.3f}(范围 {min(r[6] for r in rows):.3f}–{max(r[6] for r in rows):.3f});d2h ÷ Time 中位 {med(r[7] for r in rows):.3f};'
      f'Time 的 |ln| > 0.10 的 {len(big)} 个里,accumulate 的 |ln| ≤ 0.03 的 {sum(r[3] <= .03 for r in big)} 个,d2h 的 |ln| > 0.10 的 {sum(r[4] > .10 for r in big)} 个')

print('[3] 探针对 r0c,同阵 off 臂(探针 NS=0 有记录;r0c 没有)')
for m in ('bcsstk38', 'af23560'):
    X, Y = (proc(f'{R}/{m}.off.{r}.log') for r in (1, 2))
    pa = med(probe[m][0]['acc'] + probe[m][1]['acc']); ra = med(X['acc'] + Y['acc'])
    print(f'    {m}: accumulate 两进程热轮合并的中位 探针 {pa:.4f} 对 r0c {ra:.4f},ln {math.log(pa / ra):+.4f};Time 探针 {probe[m][0]["time"]:.3f} / {probe[m][1]["time"]:.3f} 对 r0c {X["time"]:.3f} / {Y["time"]:.3f};'
          f'd2h 中位 探针 {med(probe[m][0]["d2h"]):.3f} / {med(probe[m][1]["d2h"]):.3f} 对 r0c {med(X["d2h"]):.3f} / {med(Y["d2h"]):.3f}')
