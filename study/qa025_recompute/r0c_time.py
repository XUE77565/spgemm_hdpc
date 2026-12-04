#!/usr/bin/env python3
"""r0c_time.py —— 从 reference/r0c/*.log 读各臂各轮的相位时间(只读文本,不跑项目程序)。
每个 log 有 4 轮(3 热身 + 1 计分),每轮一组 [hash-prof] 行。第 1 轮是冷启动(accumulate ~10 ms),弃。
口径:acc = accumulate 相位;co = TOTAL(GPU) − h2d − d2h(confirm 口径)。每臂取 2 重复 × 第 2-4 轮 = 6 个值的中位。
末尾另按"只取每个 log 的计分轮(每臂 2 个值)"复现 6e1b9ce 的 0.9604 / 1.0402,并列出 reference/r0b 那批 log 的冷轮 accumulate。
用法:python3 -I r0c_time.py [repo_root](默认 ../..)
"""
import re, sys, os, math, statistics as st
root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
d = os.path.join(root, 'reference/r0c')
mats = [l.strip() for l in open(os.path.join(d, 'mats.txt')) if l.strip()]
arms = ['off', 'def', 'nogate', 'b4', 'b5', 'b7', 'b89']
pat = re.compile(r'\[hash-prof\]\s+(\S+)\s+([\d.]+) ms')

def rounds(path):
    out, cur = [], {}
    for line in open(path, errors='replace'):
        m = pat.search(line)
        if not m: continue
        k, v = m.group(1), float(m.group(2))
        cur[k] = v
        if k == 'TOTAL(GPU)':
            out.append(cur); cur = {}
    return out

def vals(m, arm, rep, key):
    p = os.path.join(d, f'{m}.{arm}.{rep}.log')
    if not os.path.exists(p): return []
    rs = rounds(p)[1:]                      # 弃冷启动轮
    if key == 'acc': return [r['accumulate'] for r in rs if 'accumulate' in r]
    return [r['TOTAL(GPU)'] - r.get('h2d', 0) - r.get('d2h', 0) for r in rs]

gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
for key in ('acc', 'co'):
    print(f'\n== {key}(ms,中位;每臂 2 重复 × 3 热轮)==')
    print(f"{'mat':<12}" + ''.join(f'{a:>8}' for a in arms) + f"{'def1/def2':>10}{'off1/off2':>10}{'ng/def':>8}{'off/def':>8}{'ng/off':>8}")
    T = {}
    for m in mats:
        t = {a: st.median(vals(m, a, 1, key) + vals(m, a, 2, key)) for a in arms if vals(m, a, 1, key)}
        if len(t) < len(arms): print(m, '缺臂', sorted(t)); continue
        aa = st.median(vals(m, 'def', 1, key)) / st.median(vals(m, 'def', 2, key))
        ao = st.median(vals(m, 'off', 1, key)) / st.median(vals(m, 'off', 2, key))
        T[m] = dict(t, aa=aa, ao=ao)
        print(f'{m:<12}' + ''.join(f'{t[a]:8.3f}' for a in arms) + f"{aa:10.3f}{ao:10.3f}{t['nogate']/t['def']:8.3f}{t['off']/t['def']:8.3f}{t['nogate']/t['off']:8.3f}")
    ms = list(T)
    print(f'n={len(ms)}  GM nogate/def={gm([T[m]["nogate"]/T[m]["def"] for m in ms]):.4f}  off/def={gm([T[m]["off"]/T[m]["def"] for m in ms]):.4f}  '
          f'nogate/off={gm([T[m]["nogate"]/T[m]["off"] for m in ms]):.4f}  A/A def1/def2={gm([T[m]["aa"] for m in ms]):.4f}  off1/off2={gm([T[m]["ao"] for m in ms]):.4f}')
    for a in ('b4', 'b5', 'b7', 'b89'):
        r_off = [T[m][a] / T[m]['off'] for m in ms]; r_def = [T[m][a] / T[m]['def'] for m in ms]
        print(f'  {a}: GM 对 off={gm(r_off):.4f}(逐阵 {min(r_off):.3f}–{max(r_off):.3f})  GM 对 def={gm(r_def):.4f}')

# ---- 复现 6e1b9ce 的口径:co,只取每个 log 的最后一轮(计分轮),每臂 2 个值 ----
def last_co(m, arm):
    v = []
    for rep in (1, 2):
        r = rounds(os.path.join(d, f'{m}.{arm}.{rep}.log'))[-1]
        v.append(r['TOTAL(GPU)'] - r.get('h2d', 0) - r.get('d2h', 0))
    return st.median(v)
ms = [m for m in mats if os.path.exists(os.path.join(d, f'{m}.off.1.log'))]
print(f"\n只取计分轮(每臂 2 个值),co:GM nogate/def={gm([last_co(m,'nogate')/last_co(m,'def') for m in ms]):.4f}  off/def={gm([last_co(m,'off')/last_co(m,'def') for m in ms]):.4f}")

# ---- reference/r0b 的 log:每个只有 1 轮,accumulate 是冷启动读数 ----
db = os.path.join(root, 'reference/r0b')
print("\nreference/r0b 的 accumulate(ms,每个 log 只有 1 轮):off1 off2 m2_1 m2_2 | T=mean(m2)/mean(off) | 同臂两次之比 off、m2")
sp, Ts = [], []
for m in ms:
    v = [rounds(os.path.join(db, f'{m}.{a}.{r}.log')) for a in ('off', 'm2') for r in (1, 2)]
    if not all(len(x) == 1 for x in v): print(m, '轮数', [len(x) for x in v]); continue
    o1, o2, a1, a2 = [x[0]['accumulate'] for x in v]
    T = (a1 + a2) / (o1 + o2); Ts.append(T); sp += [abs(math.log(o1 / o2)), abs(math.log(a1 / a2))]
    print(f"  {m:<12}{o1:7.2f}{o2:7.2f}{a1:7.2f}{a2:7.2f} | {T:.3f} | {o1/o2:.3f} {a1/a2:.3f}")
print(f"  同臂两次 |ln 比|:中位 {st.median(sp):.3f},最大 {max(sp):.3f};T 范围 {min(Ts):.3f}–{max(Ts):.3f}")
