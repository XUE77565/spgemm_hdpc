#!/usr/bin/env python3
"""hotcold_sum.py -- 热(reference/n1/rt,单流热轮)对冷(reference/r1、r1v2,WARMUP_N=0、默认流数)的 Σ周期,按臂、按 (阵, bin)。
哈希臂:n1 off 对 r1 off;两遍式臂:n1 nogate 对 r1 m2(环境相同:HH_BM2=2 FX=0 FX2=0)。两次重复取平均;行集取两边都非零且核相同的行。
只读,标准库。用法:python3 -I hotcold_sum.py <repo>
"""
import sys, gzip, os, glob, math, statistics as st, collections
repo = sys.argv[1]; MASK = (1 << 63) - 1; HHB = (4, 5, 7, 8, 9)
def load(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6]); out.append((c >> 63, c & MASK, int(q[8])))
    return out
mats = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob(f'{repo}/reference/n1/rt/*.off.1.rt.gz')))
res = {'hash': [], 'bm2': []}
for m in mats:
    cold_dir = 'r1v2' if m.startswith('synv2_') else 'r1'
    for lab, ha, ca, want in (('hash', 'off', 'off', 0), ('bm2', 'nogate', 'm2', 1)):
        try:
            H = [load(f'{repo}/reference/n1/rt/{m}.{ha}.{r}.rt.gz') for r in (1, 2)]
            C = [load(f'{repo}/reference/{cold_dir}/{m}.{ca}.{r}.rt.gz') for r in (1, 2)]
        except FileNotFoundError:
            print('缺件', m, lab); continue
        n = min(map(len, H + C))
        S = collections.defaultdict(lambda: [0, 0, 0])
        for i in range(n):
            h1, h2, c1, c2 = H[0][i], H[1][i], C[0][i], C[1][i]
            if h1[2] not in HHB: continue
            if not all(x[0] == want and x[1] > 0 for x in (h1, h2, c1, c2)): continue
            s = S[h1[2]]; s[0] += 1; s[1] += h1[1] + h2[1]; s[2] += c1[1] + c2[1]
        for b, (k, sh, sc) in sorted(S.items()):
            res[lab].append((m, b, k, math.log(sh / sc)))
for lab in ('hash', 'bm2'):
    for nmin in (1, 20):
        v = [x for x in res[lab] if x[2] >= nmin]
        a = sorted(abs(x[3]) for x in v)
        print(f'{lab} 臂,行数 >= {nmin}: {len(v)} 个 (阵, bin);|ln(Σ热 ÷ Σ冷)| 中位 {st.median(a):.4f},p90 {a[int(0.9 * (len(a) - 1))]:.4f},最大 {a[-1]:.4f};超 0.03 的 {sum(x > 0.03 for x in a)} 个;带号中位 {st.median(x[3] for x in v):+.4f}')
    for x in sorted(res[lab], key=lambda x: -abs(x[3]))[:6]:
        print(f'     {x[0]:12s} bin{x[1]} 行 {x[2]:6d}  ln {x[3]:+.4f}')
