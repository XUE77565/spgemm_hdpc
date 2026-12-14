#!/usr/bin/env python3
"""a_explain2.py -- (a) 场各带未命中的三处细查与 para 族的归因。只读库内文件与解包后的原始 log。
1) 1-3 ms 带:抽到的阵与带内人口(10-15 批 OCN 臂 87 阵)的相位和比值差多少;atmosmod 三个同族阵的分量。
2) 10 ms 以上三带:10-15 批 log 里相位之外 > 30 ms 的阵(登记的两个增量是从这些单次读数来的);去掉它们登记区间挪多少;
   (a) 里逐轮多峰的三个阵若各取最快一轮,带读数是多少(只作诊断,登记的统计量是 10 轮均值)。
3) para-5/7/10 与同带其余阵:相位和比值、相位之外的时间、Ocean 的 workflow 与分段。
用法: python3 -I a_explain2.py <repo> <rawlogs 解包目录/s2a>"""
import csv, glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a_common import *
repo, raw = sys.argv[1], sys.argv[2]
lst, rows, D = load(repo, raw)
X = [D[r['mat']] for r in rows]
# 人口:10-15 批 OCN 臂(名单的底)、预演夜 m3、confirm22 的 Ocean、10-15 的重切
OCN = {r['mat']: fl(r['ms']) for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')) if r['arm'] == 'OCN'}
OCN = {m: v for m, v in OCN.items() if v}
P = {r['mat']: fl(r['m3_us']) for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
C22 = {r['mat']: fl(r['ocn_ms']) for r in csv.DictReader(open(f'{repo}/reference/confirm22_1130.csv'))}
Q = {}
for p in glob.glob(f'{repo}/compare/batch437/prof/*__ADPT.log'):
    m = os.path.basename(p)[:-len('__ADPT.log')]
    if m in OCN:
        x = parse_1015(p)
        if x: Q[m] = x
pop = {b: [m for m in OCN if band_of(OCN[m]) == b] for b in range(7)}
print('人口(10-15 批 OCN 臂有读数的阵)各带:', [len(pop[b]) for b in range(7)], '合计', sum(len(v) for v in pop.values()))

print('\n== 1) 1-3 ms 带 ==')
b = 2; S = [x for x in X if x['cband'] == b]; names = set(x['mat'] for x in S)
Pm = [m for m in pop[b] if P.get(m) and C22.get(m)]
print(f'  带内人口 {len(pop[b])} 阵(其中 m3 与 o22 都有的 {len(Pm)});抽到 {len(S)} 阵')
print(f'  相位和比值 m3÷o22 的 GM:人口 {gm([P[m]/1000/C22[m] for m in Pm]):.3f};抽到的 {gm([x["m3"]/x["o22"] for x in S if x["m3"] and x["o22"]]):.3f}')
print(f'  同一比值换成 ÷o1015:人口 {gm([P[m]/1000/OCN[m] for m in Pm]):.3f};抽到的 {gm([x["m3"]/x["o1015"] for x in S if x["m3"]]):.3f}')
fam = sorted(m for m in OCN if m.startswith('atmosmod')); print(f'  atmosmod 族在 10-15 批里:' + ', '.join(f'{m}({OCN[m]:.3f} ms,带 {NAMES[band_of(OCN[m])]})' for m in fam) + f';抽到的:{sorted(n for n in names if n.startswith("atmosmod"))}')
ds = {x['mat']: x['d'] for x in S}; allm = sum(ds.values()) / len(ds)
rest = [v for k, v in ds.items() if not k.startswith('atmosmod')]; at = [v for k, v in ds.items() if k.startswith('atmosmod')]
print(f'  带读数 {math.exp(allm):.3f};去掉 atmosmod 三阵 {math.exp(sum(rest)/len(rest)):.3f}(n={len(rest)});三阵自身 GM {math.exp(sum(at)/len(at)):.3f}')
k = sum(1 for m in fam if band_of(OCN[m]) == b)
w = (sum(rest) / len(rest) * (len(pop[b]) - k) + sum(at) / len(at) * k) / len(pop[b])
print(f'  若三阵按它们在人口里的份额({k}/{len(pop[b])})而不是样本里的份额(3/{len(S)})计:{math.exp(w):.3f}')
big = sorted(S, key=lambda x: -x['d'])[:4]
print('  比值最高的四阵:' + '; '.join(f'{x["mat"]} {x["our_mean"]/x["ocn_ms"]:.2f}(m3÷ocn {x["m3"]/x["ocn_ms"]:.2f},our−m3 {x["our_mean"]-x["m3"]:.2f} ms,scan {x["our_scan"]:.2f} ms,n={x["n"]})' for x in big))
r4 = [x['d'] for x in S if x not in big]; print(f'  去掉这四阵:{math.exp(sum(r4)/len(r4)):.3f}(n={len(r4)})')

print('\n== 2) 10 ms 以上三带 ==')
print('  10-15 批 log 里相位之外(圈 A − 相位和)> 30 ms 或 释放 > 30 ms 的阵(人口):')
for bb in (4, 5, 6):
    for m in sorted(pop[bb]):
        q = Q.get(m)
        if q and (q['A'] - q['co'] > 30 or q['free'] > 30):
            x = D.get(m)
            now = f'(a) our−m3 = {x["our_mean"]-x["m3"]:.1f} ms,逐轮 min–max {min(x["rounds"]):.1f}–{max(x["rounds"]):.1f}' if x and x['m3'] else '(a) 没抽到'
            print(f'    {NAMES[bb]:>7s} {m:20s} 相位和 {q["co"]:8.1f} 圈A−相位和 {q["A"]-q["co"]:7.1f} 释放 {q["free"]:6.1f} ms | {now}')
print('  登记的算法在人口上重算,去掉上面这些阵前后(R 用 m3÷o22,带按 10-15 的 OCN 分;与答三十的表分带不完全相同,只看差值):')
def interval(ms):
    ms = [m for m in ms if m in Q and P.get(m) and C22.get(m)]
    R = gm([P[m]/1000/C22[m] for m in ms]); cur = gm([Q[m]['co']/OCN[m] for m in ms]); Ap = gm([Q[m]['Ap']/OCN[m] for m in ms])
    A = gm([Q[m]['A']/OCN[m] for m in ms]); B = gm([Q[m]['B']/OCN[m] for m in ms]); lo = R + Ap - cur
    return len(ms), R, cur, Ap, A, B, lo, lo + B - A
for bb in (4, 5, 6):
    out = [m for m in pop[bb] if m in Q and (Q[m]['A'] - Q[m]['co'] > 30 or Q[m]['free'] > 30)]
    n, R, cur, Ap, A, B, lo, hi = interval(pop[bb]); n2, R2, cur2, Ap2, A2, B2, lo2, hi2 = interval([m for m in pop[bb] if m not in out])
    print(f'    {NAMES[bb]:>7s} 全部 n={n}: 现行 {cur:.3f} A扣 {Ap:.3f} A {A:.3f} B {B:.3f} R {R:.3f} → {lo:.3f}–{hi:.3f} | 去掉 {len(out)} 阵 n={n2}: 现行 {cur2:.3f} A扣 {Ap2:.3f} A {A2:.3f} B {B2:.3f} R {R2:.3f} → {lo2:.3f}–{hi2:.3f}')
print('  抽到的阵与人口的相位和比值(m3÷o22 的 GM):')
for bb in (4, 5, 6):
    Pm = [m for m in pop[bb] if P.get(m) and C22.get(m)]; S = [x for x in X if x['cband'] == bb and x['m3'] and x['o22']]
    print(f'    {NAMES[bb]:>7s} 人口 n={len(Pm)} {gm([P[m]/1000/C22[m] for m in Pm]):.3f} | 抽到 n={len(S)} {gm([x["m3"]/x["o22"] for x in S]):.3f} | 人口里没抽到的:{sorted(set(pop[bb]) - set(x["mat"] for x in X))[:12] if bb == 6 else ""}')
print('  (a) 里逐轮多峰的三阵(audikw_1、Flan_1565、dielFilterV3real)各取最快一轮时的带读数(诊断):')
multi = {'audikw_1', 'Flan_1565', 'dielFilterV3real'}
for bb in (5, 6):
    S = [x for x in X if x['cband'] == bb]
    g0 = gm([x['our_mean']/x['ocn_ms'] for x in S]); g1 = gm([(min(x['rounds']) if x['mat'] in multi else x['our_mean'])/x['ocn_ms'] for x in S])
    print(f'    {NAMES[bb]:>7s} 按均值 {g0:.3f} → 三阵取最快一轮 {g1:.3f};带内这类阵:{[x["mat"] for x in S if x["mat"] in multi]}')

print('\n== 3) para 族与 3-10 ms 带 ==')
b = 3; S = sorted([x for x in X if x['cband'] == b], key=lambda x: -x['d'])
def ocn_report(m):
    try: s = open(f'{raw}/{m}.ocn.log', errors='replace').read()
    except OSError: return {}
    s = s[s.find('Timing Report'):]
    return {k.strip(): float(v) for k, v in re.findall(r'^([A-Za-z][^:\n]*): ([\d.eE+-]+)\s*$', s, re.M)}
print(f'  3-10 ms 带 n={len(S)},读数 {gm([x["our_mean"]/x["ocn_ms"] for x in S]):.3f};比值从高到低:')
print(f'   {"阵":18s} {"n(万行)":>8s} {"C_nnz(M)":>9s} {"our":>8s} {"m3":>8s} {"our−m3":>7s} {"scan":>6s} {"ocn":>7s} {"比值":>5s} {"m3÷ocn":>6s} {"wf":>2s} | 10-15 我方相位:累加 / 输出(compact+sort) / 估计(mh+est) | Ocean (a) 分段:numeric / symbolic / epilogue / estimation')
for x in S[:14] + S[-3:]:
    q = x['p']['ph'] if x['p'] else {}
    acc = q.get('accumulate', 0) + q.get('retry', 0) + q.get('dense_direct', 0) + q.get('dense_count', 0); out = q.get('compact+sort', 0); est = q.get('mh_construct', 0) + q.get('mh_merge', 0) + q.get('est_scan', 0) + q.get('count_flop', 0)
    o = ocn_report(x['mat']); g = lambda pre: sum(v for k, v in o.items() if k.startswith(pre))
    wf = x['oj'].get('decision', {}).get('workflow', '?') if x['oj'] else '?'
    print(f'   {x["mat"]:18s} {x["n"]/1e4:8.1f} {x["C_nnz"]/1e6:9.2f} {x["our_mean"]:8.3f} {x["m3"]:8.3f} {x["our_mean"]-x["m3"]:7.3f} {x["our_scan"]:6.3f} {x["ocn_ms"]:7.3f} {x["our_mean"]/x["ocn_ms"]:5.2f} {x["m3"]/x["ocn_ms"]:6.2f} {wf:>2} | {acc:7.3f} / {out:6.3f} / {est:6.3f} | {g("Numeric"):6.3f} / {g("Symbolic"):6.3f} / {g("Epilogue"):6.3f} / {g("Estimation"):6.3f}')
for m in ('para-5', 'para-7', 'para-10'):
    x = D[m]; o = ocn_report(m); q = x['p']
    print(f'  {m}: 我方 (a) 主口径 {x["our_mean"]:.3f} = 相位和 m3 {x["m3"]:.3f} + 相位之外 {x["our_mean"]-x["m3"]:.3f};Ocean {x["ocn_ms"]:.3f};比值 {x["our_mean"]/x["ocn_ms"]:.3f} = 相位和比值 {x["m3"]/x["ocn_ms"]:.3f} × {x["our_mean"]/x["m3"]:.3f}')
    print(f'      10-15 我方各相位(ms): ' + ', '.join(f'{k} {v:.3f}' for k, v in sorted(q['ph'].items(), key=lambda kv: -kv[1]) if k not in ('h2d', 'd2h')) + f';相位和 {q["co"]:.3f},圈A {q["A"]:.3f},释放 {q["free"]:.3f}')
    print(f'      Ocean (a) 分段(ms): ' + ', '.join(f'{k} {v:.3f}' for k, v in sorted(o.items(), key=lambda kv: -kv[1])[:8]))
    print(f'      逐轮 {" ".join(f"{v:.2f}" for v in x["rounds"])}')

print('\n== 4) 抽到的阵对带内人口:相位和比值(m3÷o22 的 GM),按名单的抽样带(= 10-15 批 OCN 的带)==')
print('   (解释"抽样构成"的可检验推论:(b) 全量里,(a) 抽到的这些阵的 GM ÷ 全带的 GM 应接近最后一列)')
NET = []
for bb in range(7):
    Pm = [m for m in pop[bb] if P.get(m) and C22.get(m)]; S = [x for x in X if x['sband'] == bb and x['m3'] and x['o22']]
    rp = gm([P[m]/1000/C22[m] for m in Pm]); rs = gm([x['m3']/x['o22'] for x in S])
    print(f'    {NAMES[bb]:>7s} 人口 n={len(Pm):3d} {rp:.3f} | 抽到 n={len(S):2d} {rs:.3f} | 抽到 ÷ 人口 {rs/rp:.3f}')
    NET.append((POP[bb], math.log(rs / rp)))
print(f'    按人口加权合计:exp(Σ 人口×ln(抽到÷人口) ÷ 427) = {math.exp(sum(p * v for p, v in NET) / sum(p for p, _ in NET)):.4f}  <- 抽样构成对全集读数的净影响')

print('\n== 5) (a) 的主口径时间直接对 10-15 批的圈(同一批阵;我方代码自 10-15 以来快了,release 去了剖析器,所以 < 1 是预期)==')
print(f'   {"带":>7s} {"n":>3s} | our÷相位和(10-15) | our÷圈A扣剖析器 | our÷圈A | our÷圈B | scan (a)÷10-15(中位) | (our−m3) 在 (Ap−co)…(B−co) 之间的位置(中位,0=下沿 1=上沿)')
for bb in range(7):
    S = [x for x in X if x['cband'] == bb and x['p'] and x['m3']]
    if bb == 4: S2 = [x for x in S if x['mat'] != 'mult_dcop_03']
    else: S2 = S
    pos = med([((x['our_mean'] - x['m3']) - (x['p']['Ap'] - x['p']['co'])) / max(x['p']['B'] - x['p']['Ap'], 1e-9) for x in S2])
    sr = med([x['our_scan'] / x['p']['scan'] for x in S if x['p']['scan'] > 0 and x['our_scan'] is not None])
    print(f'   {NAMES[bb]:>7s} {len(S):3d} | {gm([x["our_mean"]/x["p"]["co"] for x in S]):.3f} | {gm([x["our_mean"]/x["p"]["Ap"] for x in S]):.3f} | {gm([x["our_mean"]/x["p"]["A"] for x in S]):.3f} | {gm([x["our_mean"]/x["p"]["B"] for x in S]):.3f} | {sr:.2f} | {pos:.2f}')

print('\n== 6) 10 ms 以上三带:把单次读数异常的阵拿开之后的分解(同 a_explain.py 二节的记号)==')
tlo = lambda x: x['m3'] + (x['p']['Ap'] - x['p']['co']); thi = lambda x: tlo(x) + (x['p']['B'] - x['p']['A'])
def line(tag, S):
    S = [x for x in S if x['m3'] and x['p']]
    print(f'    {tag:<44s} n={len(S):2d} 读数 {gm([x["our_mean"]/x["ocn_ms"] for x in S]):.3f} | 逐阵预测 {gm([tlo(x)/x["o1015"] for x in S]):.3f}–{gm([thi(x)/x["o1015"] for x in S]):.3f} | our÷T_lo {gm([x["our_mean"]/tlo(x) for x in S]):.3f} our÷T_hi {gm([x["our_mean"]/thi(x) for x in S]):.3f} | T_hi÷T_lo {gm([thi(x)/tlo(x) for x in S]):.3f}')
for bb, drop in ((4, {'mult_dcop_03'}), (5, {'audikw_1'}), (5, {'audikw_1', 'bone010'}), (6, {'dielFilterV3real', 'Flan_1565'})):
    S = [x for x in X if x['cband'] == bb]
    line(f'{NAMES[bb]} 全部', S); line(f'{NAMES[bb]} 去掉 {sorted(drop)}', [x for x in S if x['mat'] not in drop])
