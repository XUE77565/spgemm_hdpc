"""a_offphase.py -- (a) 场 124 阵:主口径 = 相位和(预演夜 m3 臂) + 相位之外;相位之外里宿主扫描是直接量到的(our_scan)。
按名单的带(band_lo)分组。只读库内文件与解包的原始 log。用法:python3 -I k2_a_offphase.py <repo> <raw s2a dir> <输出的 a_rows.json>;随后 k2_memset_model.py <repo> <a_rows.json 所在目录>、k2_predict.py <同一目录>"""
import csv, math, os, re, sys, statistics as st
repo, raw = sys.argv[1], sys.argv[2]
EDGES = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]; NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']; POP = [34, 55, 87, 144, 61, 37, 9]
L = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_list.csv'))}
P = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/prevconf/prevconf_permat.csv'))}
V = {}
for r in csv.DictReader(open(f'{repo}/compare/s2field/variants40.csv')): V[r.get('mat') or r.get('name')] = r
rows = []
ADAPT = re.compile(r'\[adapt\] n=(\d+) maxrow=(\d+) .*→ (\w+)')
for r in csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv')):
    m = r['mat']; our = float(r['our_mean']); ocn = float(r['ocn_ms']); scan = float(r['our_scan'])
    path = '?'; n = 0
    f = f'{raw}/{m}.our.r1.log'
    if os.path.exists(f):
        for l in open(f, errors='replace'):
            a = ADAPT.search(l)
            if a: n = int(a.group(1)); path = a.group(3); break
    m3 = float(P[m]['m3_us']) / 1000 if m in P and P[m].get('m3_us') not in ('', None) else None
    rows.append(dict(mat=m, our=our, ocn=ocn, scan=scan, path=path, n=n, m3=m3, band=EDGES.index(float(L[m]['band_lo'])), cnnz=int(r['C_nnz'] or 0),
                     inn=float(r['our_in']), out=float(r['our_out'])))
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float('nan')
print('带 | n | 走 hash / merge3 | 我方÷Ocean GM | 我方主口径中位 ms | 相位和中位 | 相位之外中位 ms | 相位之外占主口径(GM) | 扫描中位 µs | 扫描占主口径:GM((our-scan)/our) | 扫描>5% 的阵数')
for b in range(7):
    R = [x for x in rows if x['band'] == b]; H = sum(1 for x in R if x['path'] == 'hash'); M3 = sum(1 for x in R if x['path'] == 'merge3')
    W = [x for x in R if x['m3'] and x['m3'] < x['our']]
    off = [x['our'] - x['m3'] for x in W]
    print('%s | %d | %d / %d | %.3f | %.3f | %.3f | %.3f (n=%d) | %.3f | %.0f | %.4f | %d' % (NAMES[b], len(R), H, M3, gm([x['our'] / x['ocn'] for x in R]), st.median(x['our'] for x in R),
          st.median(x['m3'] for x in R if x['m3']), st.median(off) if off else float('nan'), len(W), 1 - gm([x['m3'] / x['our'] for x in W]) if W else float('nan'),
          1e3 * st.median(x['scan'] for x in R), gm([(x['our'] - x['scan']) / x['our'] for x in R]), sum(1 for x in R if x['scan'] / x['our'] > 0.05)))
print()
# 全集按人口加权:扫描归零的上限
tot = 0; wsum = 0
for b in range(7):
    R = [x for x in rows if x['band'] == b]
    d = sum(math.log((x['our'] - x['scan']) / x['our']) for x in R) / len(R); tot += POP[b] * d; wsum += POP[b]
print('扫描整项归零,全集(按人口加权)ln 变化 = %.4f → 比值 ×%.4f' % (tot / wsum, math.exp(tot / wsum)))
print()
print('扫描占比最大的 15 阵:阵 | 带 | n | 路 | 我方 ms | 扫描 ms | 占比 | 我方÷Ocean | 去掉扫描后')
for x in sorted(rows, key=lambda x: -x['scan'] / x['our'])[:15]:
    print('%s | %s | %d | %s | %.3f | %.3f | %.1f%% | %.2f | %.2f' % (x['mat'], NAMES[x['band']], x['n'], x['path'], x['our'], x['scan'], 100 * x['scan'] / x['our'], x['our'] / x['ocn'], (x['our'] - x['scan']) / x['ocn']))
import json
json.dump(rows, open((sys.argv[3] if len(sys.argv) > 3 else 'a_rows.json'), 'w'))
