#!/usr/bin/env python3
"""l0_margin_runtime.py -- 答二十三的 L0 余量(第二十四批 l0_margin.py)用的是 features.csv 的离线特征。这里换成运行时日志里的特征重算同样几行。
两条路的读数不变:batch_437.csv 的 A 臂(强制哈希,扣了传输)与 mrg3_labels.csv(merge3,扣了传输)。用法: python3 l0_margin_runtime.py <repo>
"""
import csv, re, sys, math, os
repo = sys.argv[1]
W = (-1.8680, -1.4486, -0.1625, 0.0472, 15.6170)
def score(n, nnz, mr):
    avg = nnz / n if n else 0; skew = mr / avg if avg > 0 else 0
    return W[0] * math.log10(max(nnz * nnz / max(n, 1), 1)) + W[1] * math.log10(n) + W[2] * math.log10(max(mr, 1)) + W[3] * math.log10(max(skew, 1)) + W[4]
def fl(x):
    try: return float(x)
    except Exception: return None
A = {r['mat']: fl(r['ms']) for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')) if r['arm'] == 'A' and fl(r['ms'])}
M = {r['mat']: fl(r['ms']) for r in csv.DictReader(open(f'{repo}/compare/batch437/mrg3_labels.csv')) if fl(r['ms'])}
F = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
RD = re.compile(r'read done: (\d+) x (\d+), nnz=(\d+)'); AD = re.compile(r'\[adapt\] n=(\d+) maxrow=(\d+)')
RT = {}
for m in F:
    p = f'{repo}/compare/batch437/prof/{m}__ADPT.log'
    if os.path.exists(p):
        s = open(p, errors='replace').read(); a = RD.search(s); b = AD.search(s)
        if a and b: RT[m] = (int(a.group(1)), int(a.group(3)), int(b.group(2)))
gm = lambda xs: math.exp(sum(xs) / len(xs))
dec = sorted(m for m in M if m in A and m in F and m in RT and int(F[m]['n']) < 5000)
for tag, feat in (('features.csv(离线)', lambda m: (int(F[m]['n']), int(F[m]['nnz']), int(float(F[m]['max_row'])))), ('运行时日志', lambda m: RT[m])):
    pick = {m: ('hash' if score(*feat(m)) < 0 else 'merge3') for m in dec}
    t_rule = [A[m] if pick[m] == 'hash' else M[m] for m in dec]; t_orc = [min(A[m], M[m]) for m in dec]
    wrong = [m for m in dec if (pick[m] == 'hash') != (A[m] < M[m])]
    print(f'{tag}: n<5000 且两条路都有读数的 {len(dec)} 阵;判 merge3 {sum(1 for m in dec if pick[m] == "merge3")} / 判 hash {sum(1 for m in dec if pick[m] == "hash")};'
          f'选了慢的 {len(wrong)} 阵 {wrong};GM(规则÷逐阵取快) {gm([math.log(a / b) for a, b in zip(t_rule, t_orc)]):.4f}')
print(f'全走 merge3 ÷ 取快 {gm([math.log(M[m] / min(A[m], M[m])) for m in dec]):.4f};全走 hash ÷ 取快 {gm([math.log(A[m] / min(A[m], M[m])) for m in dec]):.4f}')
