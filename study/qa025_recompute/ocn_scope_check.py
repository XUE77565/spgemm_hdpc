"""ocn_scope_check.py -- qa-040 答(三十四) 复算:Ocean 的 stdout "Average SpGEMM time over N iters" 与
stats.json 的 total_time 是不是同一个数(用 (a) 场入库的原始 log 与 csv 实测核对)。
只读 a_run1.csv 与解包后的 a_run1_rawlogs.tar.gz(s2a 目录),不运行任何项目程序。
用法: python3 -I ocn_scope_check.py <repo 根> <s2a 目录>
"""
import csv, math, os, re, sys

repo, raw = sys.argv[1], sys.argv[2]
AVG = re.compile(r'Average SpGEMM time over (\d+) iters:\s*([\d.eE+-]+)\s*ms')
ITER = re.compile(r'^Iteration (\d+) done\. Time: ([\d.eE+-]+) ms', re.M)

rows = list(csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv')))
n_single = n_eq = n_multi = 0
worst = 0.0
iters_bad = []
navg_bad = []
multi = []
recompute_bad = 0
for r in rows:
    m = r['mat']
    p = os.path.join(raw, f'{m}.ocn.log')
    s = open(p, errors='replace').read()
    mo = AVG.search(s)
    if not mo:
        navg_bad.append(m)
        continue
    nit, avg = int(mo.group(1)), float(mo.group(2))
    its = [(int(a), float(b)) for a, b in ITER.findall(s)]
    if nit != 10 or len(its) != 20 or [i for i, _ in its] != list(range(20)):
        iters_bad.append((m, nit, len(its)))
    # Average 行 = 后 10 次迭代的均值?(迭代行各 6 位有效数字)
    if len(its) == 20:
        mean10 = sum(t for _, t in its[10:]) / 10
        if abs(mean10 / avg - 1) > 2e-5:
            recompute_bad += 1
    csvv = float(r['ocn_ms'])
    if csvv >= 1.0:                       # 驱动只跑一个进程:csv = 这份 log 的 stats.json
        n_single += 1
        rel = abs(avg / csvv - 1)
        # csv 四位小数,Average 行六位有效数字
        tol = 0.5e-4 / csvv + 5e-6
        if rel <= tol:
            n_eq += 1
        worst = max(worst, rel)
    else:                                 # 5 进程取中位,库里只留最后一个进程的 log
        n_multi += 1
        multi.append((m, csvv, avg, math.log(avg / csvv)))

print(f'(a) 的 Ocean 原始 log: {len(rows)} 份;没有 Average 行的 {len(navg_bad)} 份 {navg_bad}')
print(f'N≠10 或 迭代行不是 0..19 共 20 条的: {len(iters_bad)} 份 {iters_bad[:5]}')
print(f'Average 行 ≠ 后 10 次迭代行的均值(容差 2e-5)的: {recompute_bad} 份')
print(f'单进程的阵(csv 的 ocn_ms ≥ 1 ms): {n_single} 个;Average 行与 csv(= stats.json 的 total_time,四位小数)在舍入内相等的 {n_eq} 个;最大相对差 {worst:.2e}')
ds = [x[3] for x in multi]
ads = sorted(abs(x) for x in ds)
print(f'5 进程取中位的阵(csv < 1 ms): {n_multi} 个;最后一个进程的 Average ÷ csv 的中位数:'
      f' GM={math.exp(sum(ds)/len(ds)):.4f}  |ln| 中位 {ads[len(ads)//2]:.4f}  最大 {ads[-1]:.4f}  相等(舍入内) {sum(1 for x in multi if abs(x[2]/x[1]-1) <= 0.5e-4/x[1]+5e-6)} 个')
