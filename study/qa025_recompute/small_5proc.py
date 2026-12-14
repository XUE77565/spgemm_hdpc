"""small_5proc.py -- qa-040 答(三十四) 复算:小阵"每臂 5 个进程取中位"去掉以后读数会差多少。
用 (a) 场入库的原始 log(我方臂 r1..r5 各一份):单进程读数 = r1 的 SUMMARY mean;登记的读数 = 5 个 mean 的中位。
另数 448 名单里有多少阵会落在 1 ms 以下(用 10-15 批的 Ocean 读数与 prevconf 的我方读数估)。
只读入库数据与解包后的原始 log,不运行任何项目程序。
用法: python3 -I small_5proc.py <repo 根> <s2a 目录>
"""
import csv, glob, json, math, os, re, sys

repo, raw = sys.argv[1], sys.argv[2]
SUM = re.compile(r'\[SCOPE2\] adaptive SUMMARY N=10 mean=([\d.]+)')
rows = list(csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv')))
out = []
for r in rows:
    m = r['mat']
    ms = []
    for k in range(1, 6):
        p = os.path.join(raw, f'{m}.our.r{k}.log')
        if not os.path.exists(p):
            break
        mo = SUM.search(open(p, errors='replace').read())
        if mo:
            ms.append(float(mo.group(1)))
    if len(ms) == 5:
        med = sorted(ms)[2]
        out.append((m, ms, med, float(r['our_mean']), float(r['ocn_ms'])))
print(f'(a) 里我方臂跑了 5 个进程的阵: {len(out)} 个')
bad = [o[0] for o in out if abs(o[2] - o[3]) > 6e-5]
print(f'5 个 mean 的中位与 csv 的 our_mean 不符的: {bad}')
d1 = [math.log(o[1][0] / o[2]) for o in out]                      # r1 ÷ 中位
dk = {k: [math.log(o[1][k] / o[2]) for o in out] for k in range(5)}
print('各进程 ÷ 5 进程中位(GM): ' + '  '.join(f'r{k+1}={math.exp(sum(dk[k])/len(dk[k])):.4f}' for k in range(5)))
a = sorted(abs(x) for x in d1)
print(f'r1 ÷ 中位: GM={math.exp(sum(d1)/len(d1)):.4f}  |偏差| 中位 {math.exp(a[len(a)//2])-1:.1%}  '
      f'超过 5% 的 {sum(1 for x in a if x > math.log(1.05))} 个  超过 10% 的 {sum(1 for x in a if x > math.log(1.10))} 个  最大 {math.exp(a[-1])-1:.1%}')
sp = sorted(math.log(max(o[1]) / min(o[1])) for o in out)
print(f'5 个进程的 max ÷ min: 中位 {math.exp(sp[len(sp)//2]):.3f}  最大 {math.exp(sp[-1]):.3f}')
print('逐阵(r1..r5 的 mean,ms):')
for o in sorted(out, key=lambda o: -abs(math.log(o[1][0] / o[2])))[:8]:
    print(f'  {o[0]:14s} ' + ' '.join(f'{x:.4f}' for x in o[1]) + f'  中位 {o[2]:.4f}  r1÷中位 {o[1][0]/o[2]:.3f}')

# 带读数的影响:若我方臂只用 r1(Ocean 臂不动,仍是 csv 里的 5 进程中位)
def gmd(xs):
    return math.exp(sum(xs) / len(xs))
EDGES = [0.0, 0.3, 1.0]
for lo, hi in ((0.0, 0.3), (0.3, 1.0)):
    sel = [o for o in out if lo <= o[4] < hi]
    if not sel:
        continue
    g5 = gmd([math.log(o[2] / o[4]) for o in sel])
    g1 = gmd([math.log(o[1][0] / o[4]) for o in sel])
    print(f'带 [{lo},{hi}) 里跑了 5 进程的 {len(sel)} 阵:按中位 {g5:.3f};我方臂只取 r1 {g1:.3f};差 {g1/g5-1:+.1%}')

# 448 名单里有多少阵在 1 ms 以下
bc = [r['mat'] for r in csv.DictReader(open(f'{repo}/compare/s2field/bc_list.csv'))]
print(f'\nbc_list.csv: {len(bc)} 行,不重复 {len(set(bc))};按名字升序 = {bc == sorted(bc)} / 不分大小写升序 = {bc == sorted(bc, key=str.lower)}')
al = [r['mat'] for r in csv.DictReader(open(f'{repo}/compare/s2field/a_list.csv'))]
print(f'(a) 名单 124 阵都在 448 里: {set(al) <= set(bc)};40 阵对照名单都在 448 里: '
      f'{set(r["mat"] for r in csv.DictReader(open(repo + "/compare/s2field/variants40_list.csv"))) <= set(bc)}')
print(f'名单头 4 行: {bc[:4]}')
oc = {}
for m in bc:
    j = f'{repo}/compare/batch437/ocn_stats/{m}.json'
    if os.path.exists(j):
        try:
            oc[m] = float(json.load(open(j))['total_time'])
        except Exception:
            pass
P = {}
pp = f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'
for r in csv.DictReader(open(pp)):
    try:
        P[r['mat']] = float(r['c23_us']) / 1000
    except ValueError:
        pass
n_o = sum(1 for m in bc if m in oc and oc[m] < 1.0)
n_p = sum(1 for m in bc if m in P and P[m] < 1.0)
n_any = sum(1 for m in bc if (m in oc and oc[m] < 1.0) or (m in P and P[m] < 1.0))
print(f'448 里有 10-15 批 Ocean 读数的 {sum(1 for m in bc if m in oc)} 个,其中 < 1 ms 的 {n_o} 个;'
      f'有预演我方读数(c23)的 {sum(1 for m in bc if m in P)} 个,其中 < 1 ms 的 {n_p} 个;任一臂 < 1 ms 的 {n_any} 个')
