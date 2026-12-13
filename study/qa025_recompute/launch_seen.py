#!/usr/bin/env python3
"""launch_seen.py -- 库内三份发射清单里,哈希 / merge3 / struct 的每个核在多少个阵(件)上出现过。
  compare/batch437/n1_launches.csv       训练电池,def 臂 14 阵(12-07 的件)
  compare/batch437/s2_launches.csv       合成件,def 臂 84 件(12-07)
  compare/batch437/nsys20/*.kern.csv     测试账 19 阵(nsys kern_sum)
出现过 = 当时的默认配置走得到。没出现不等于走不到:三份清单一共 117 个阵次,且都早于 12-10 之后的刀。
只读 csv 与源码文本。用法: python3 launch_seen.py <repo>
"""
import csv, sys, re, glob, collections, os
repo = sys.argv[1]
def base(n): return re.sub(r'<.*', '', n.replace('"', '')).strip().split('(')[0].split('::')[-1].split(' ')[-1]
seen = collections.defaultdict(lambda: collections.defaultdict(set))
tot = {}
for f in ['n1_launches.csv', 's2_launches.csv']:
    ms = set()
    for r in csv.DictReader(open(f'{repo}/compare/batch437/{f}')):
        if r['arm'] == 'def': seen[base(r['name'])][f].add(r['mat']); ms.add(r['mat'])
    tot[f] = len(ms)
ks = sorted(glob.glob(f'{repo}/compare/batch437/nsys20/*.kern.csv')); tot['nsys20'] = len(ks)
for p in ks:
    m = os.path.basename(p)[:-9]
    for l in open(p, errors='replace'):
        q = l.rstrip('\n').split(',')
        if len(q) >= 9 and q[0].replace('.', '').isdigit(): seen[base(','.join(q[8:]))]['nsys20'].add(m)
names = []
for f in ['src/spgemm_kernel_hash.cu', 'src/spgemm_merge.cu', 'src/spgemm_kernel_struct.cu', 'src/scan_common.cuh']:
    txt = re.sub(r'//[^\n]*', '', open(os.path.join(repo, f), encoding='utf-8', errors='replace').read())
    txt = re.sub(r'__launch_bounds__\s*\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)', ' ', txt)   # 去掉 __launch_bounds__(...)
    for m in re.finditer(r'__global__(?:(?!\bvoid\b)[\s\S]){0,120}?\bvoid\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\(', txt):
        if m.group(1) not in names: names.append(m.group(1))
print(f'核\tn1({tot["n1_launches.csv"]})\ts2({tot["s2_launches.csv"]})\tnsys20({tot["nsys20"]})')
never = []
for n in names:
    s = seen.get(n, {}); a, b, c = len(s.get('n1_launches.csv', ())), len(s.get('s2_launches.csv', ())), len(s.get('nsys20', ()))
    if a + b + c: print(f'{n}\t{a}\t{b}\t{c}')
    else: never.append(n)
print(f'\n出现过的核 {len(names) - len(never)} 个;三份清单里都没出现的 {len(never)} 个:')
print(' '.join(never))
