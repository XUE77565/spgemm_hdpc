#!/usr/bin/env python3
"""score_split.py —— 答(十二)问一用到的输入,只读库内 csv。用法:python3 -I score_split.py <repo_root>
1. confirm23 / confirm24:全体 GM;337 清单(compare/l0_337/b_337.csv)与其余阵分开的 GM;
   train_356.txt / heldout_72.txt(ee89087 的切分)对 428 清单,以及两部分各自的 GM;
2. nsys 的两个子集(compare/batch437/train_nsys19 = train_disp 的 19 阵;compare/batch437/nsys20 = 428 里 3–10 ms 档的 19 阵):按核名池化的时间占比。
"""
import csv, glob, math, os, re, statistics as st, sys, collections
root = sys.argv[1]
gm = lambda v: math.exp(sum(math.log(x) for x in v) / len(v))
l337 = {r['mat'] if 'mat' in r else list(r.values())[0] for r in csv.DictReader(open(f'{root}/compare/l0_337/b_337.csv'))}
for tag, p in (('confirm23', 'reference/confirm23.csv'), ('confirm24', 'reference/confirm24_replication.csv')):
    R = [(r['mat'], float(r['adpt_ms']), float(r['ocn_ms'])) for r in csv.DictReader(open(f'{root}/{p}')) if r['adpt_ms'] and r['ocn_ms'] and float(r['ocn_ms']) > 0 and float(r['adpt_ms']) > 0]
    a = [x[1] / x[2] for x in R]; i = [x[1] / x[2] for x in R if x[0] in l337]; o = [x[1] / x[2] for x in R if x[0] not in l337]
    big = [x[1] / x[2] for x in R if x[2] >= 1.0]; sm = [x[1] / x[2] for x in R if x[2] < 1.0]
    print(f'[1] {tag}:n={len(R)} GM {gm(a):.4f};337 清单内 n={len(i)} GM {gm(i):.4f};其余 n={len(o)} GM {gm(o):.4f};'
          f'按 ocean ≥ 1 ms 分:n={len(big)} GM {gm(big):.4f} / n={len(sm)} GM {gm(sm):.4f};337 清单每降 1% 全体 GM 降 {100 * len(i) / len(R) * 0.01:.2f}%')
t356 = {l.strip() for l in open(f'{root}/compare/batch437/train_356.txt') if l.strip()}
h72 = {l.strip() for l in open(f'{root}/compare/batch437/heldout_72.txt') if l.strip()}
m428 = {r[0] for r in list(csv.reader(open(f'{root}/reference/mats_428.csv')))[1:]}
print(f'    train_356 {len(t356)} 阵 / heldout_72 {len(h72)} 阵:两者相交 {len(t356 & h72)},并集 = 428 清单:{(t356 | h72) == m428};在 337 清单里 {len(t356 & l337)} / {len(h72 & l337)}')
for tag, p in (('confirm23', 'reference/confirm23.csv'), ('confirm24', 'reference/confirm24_replication.csv')):
    R = {r['mat']: float(r['adpt_ms']) / float(r['ocn_ms']) for r in csv.DictReader(open(f'{root}/{p}')) if r['adpt_ms'] and r['ocn_ms']}
    g = lambda S: (sum(k in S for k in R), gm([v for k, v in R.items() if k in S]))
    print(f'    {tag}:train_356 n={g(t356)[0]} GM {g(t356)[1]:.4f} / heldout_72 n={g(h72)[0]} GM {g(h72)[1]:.4f};337 清单内 {g(t356 & l337)[1]:.4f}(n={g(t356 & l337)[0]})/ {g(h72 & l337)[1]:.4f}(n={g(h72 & l337)[0]});其余 {g(t356 - l337)[1]:.4f}(n={g(t356 - l337)[0]})/ {g(h72 - l337)[1]:.4f}(n={g(h72 - l337)[0]})')
for sub in ('train_nsys19', 'nsys20'):
  tot = collections.Counter(); per = collections.defaultdict(collections.Counter); mats = []
  for p in sorted(glob.glob(f'{root}/compare/batch437/{sub}/*.kern.csv')):
      m = os.path.basename(p)[:-9]; mats.append(m)
      for r in csv.reader(open(p)):
          if len(r) >= 9 and r[1].isdigit():
              name = re.sub(r'^void ', '', r[8]).split('(')[0].split('<')[0]
              tot[name] += int(r[1]); per[m][name] += int(r[1])
  T = sum(tot.values())
  print(f'[2] {sub}:{len(mats)} 阵,池化核时间 {T / 1e6:.1f} ms;按核名:')
  for k, v in tot.most_common(14):
      print(f'      {100 * v / T:5.1f}%  {k}')
  fam = lambda n: ('HH两遍式' if 'bm2' in n else 'HH哈希' if 'heavy' in n else '拷贝' if 'compact_copy' in n or 'compact_flat' in n else '估计器' if n.startswith('mh_') or 'count_flop' in n or 'est_scan' in n else '其他')
  F = collections.Counter()
  for k, v in tot.items():
      F[fam(k)] += v
  print('    分族池化:' + ' / '.join(f'{k} {100 * v / T:.1f}%' for k, v in F.most_common()))
  hh = [100 * sum(v for k, v in per[m].items() if fam(k) in ('HH两遍式', 'HH哈希')) / sum(per[m].values()) for m in mats]
  print(f'    逐阵 HH(两遍式 + 哈希)占比:中位 {st.median(hh):.1f}%,范围 {min(hh):.1f}–{max(hh):.1f}%;> 0 的 {sum(h > 0 for h in hh)} 阵')
  print('    阵:' + ' '.join(mats))
