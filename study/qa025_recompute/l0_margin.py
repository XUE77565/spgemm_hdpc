#!/usr/bin/env python3
"""l0_margin.py —— L0(hash 对 merge3)这道门的人口与余量,用库内 10-15 批的强制臂读数(零 GPU)。
输入:compare/batch437/batch_437.csv 的 A 臂(强制哈希)与 ADPT 臂、compare/batch437/mrg3_labels.csv(merge3,91 阵)、
      compare/batch437/features.csv(复刻 src/spgemm_adaptive.cu:49-97 的规则)。
这些是 10-15 的件,绝对值已过时;这里只看 (a) 模型说了算的阵有多少、(b) 两条路的比值分布、
(c) 两条路各自提速之后胜者换边的阵数对"提速是按比例还是按固定量"有多敏感。
用法:python3 l0_margin.py <repo>
"""
import csv, sys, math
repo = sys.argv[1]
def fl(x):
    try: return float(x)
    except Exception: return None
A, AD = {}, {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/batch_437.csv')):
    v = fl(r['ms'])
    if v is None: continue
    if r['arm'] == 'A': A[r['mat']] = v
    if r['arm'] == 'ADPT': AD[r['mat']] = v
M = {r['mat']: fl(r['ms']) for r in csv.DictReader(open(f'{repo}/compare/batch437/mrg3_labels.csv')) if fl(r['ms'])}
F = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/features.csv'))}
T = set(l.strip() for l in open(f'{repo}/compare/batch437/train_356.txt') if l.strip())
W = (-1.8680, -1.4486, -0.1625, 0.0472, 15.6170)
def rule(m):
    f = F[m]; n = int(f['n']); nnz = int(f['nnz']); mr = int(float(f['max_row']))
    avg = nnz / n; skew = mr / avg if avg > 0 else 0
    s = W[0]*math.log10(max(nnz*nnz/max(n, 1), 1)) + W[1]*math.log10(n) + W[2]*math.log10(max(mr, 1)) + W[3]*math.log10(max(skew, 1)) + W[4]
    return n, s
both = sorted(m for m in M if m in A and m in F)
print(f'两条路都有读数的阵:{len(both)}(mrg3_labels {len(M)},A 臂 {len(A)})')
dec = [m for m in both if rule(m)[0] < 5000]
print(f'  其中 n<5000(模型说了算)的 {len(dec)} 阵;n≥5000(预门强制 hash)的 {len(both)-len(dec)} 阵')
print(f'  全部 428 里 n<5000 的阵 {sum(1 for m in F if int(F[m]["n"]) < 5000)};其中有 merge3 标签的 {sum(1 for m in F if int(F[m]["n"]) < 5000 and m in M)}')
gm = lambda xs: math.exp(sum(xs)/len(xs))
r = {m: A[m]/M[m] for m in dec}
x = sorted(r.values())
print(f'  A÷mrg3 的分布:最小 {x[0]:.2f},一成位 {x[len(x)//10]:.2f},中位 {x[len(x)//2]:.2f},九成位 {x[int(len(x)*0.9)]:.2f},最大 {x[-1]:.2f}')
print(f'  merge3 更快的 {sum(1 for v in x if v > 1)} 阵,hash 更快的 {sum(1 for v in x if v < 1)} 阵;|ln| < 0.10 的 {sum(1 for v in x if abs(math.log(v)) < 0.10)} 阵,< 0.20 的 {sum(1 for v in x if abs(math.log(v)) < 0.20)} 阵')
# 现役规则在这批读数上的后悔值
pick = {m: ('hash' if rule(m)[1] < 0 else 'merge3') for m in dec}
t_rule = [A[m] if pick[m] == 'hash' else M[m] for m in dec]
t_orc = [min(A[m], M[m]) for m in dec]
print(f'  现役规则:判 merge3 {sum(1 for m in dec if pick[m]=="merge3")} 阵 / 判 hash {sum(1 for m in dec if pick[m]=="hash")} 阵;判错(选了慢的)的 {sum(1 for m in dec if (pick[m]=="hash") != (A[m] < M[m]))} 阵')
print(f'  GM(规则÷逐阵取快) = {gm([math.log(a/b) for a, b in zip(t_rule, t_orc)]):.4f};全走 merge3 ÷ 取快 = {gm([math.log(M[m]/min(A[m], M[m])) for m in dec]):.4f};全走 hash ÷ 取快 = {gm([math.log(A[m]/min(A[m], M[m])) for m in dec]):.4f}')
# 两条路各自提速后的换边数:两种假设
print('  提速后的换边数(对 10-15 读数做两种外推,都只是算术):')
for tag, fh, fm in (('按比例:hash ×0.7924,merge3 ×0.7425', lambda t: t*0.7924, lambda t: t*0.7425),
                    ('按固定量:hash −0.107 ms(封顶三成),merge3 −0.047 ms(封顶三成)', lambda t: max(t-0.107, 0.7*t), lambda t: max(t-0.047, 0.7*t))):
    flip_m = [m for m in dec if A[m] < M[m] and fh(A[m]) > fm(M[m])]
    flip_h = [m for m in dec if A[m] > M[m] and fh(A[m]) < fm(M[m])]
    print(f'    {tag}:hash→merge3 {len(flip_m)} 阵,merge3→hash {len(flip_h)} 阵')
print(f'  这 {len(dec)} 阵在 train_356.txt(RTABLE 标定用过的名单)里的 {sum(1 for m in dec if m in T)} 阵')
