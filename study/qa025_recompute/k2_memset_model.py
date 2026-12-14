"""memset_model.py -- (1) 用入库的 nsys20 标定大块 memset 的带宽(字节÷时长),并核"最大的一块 = est × 8 B";
(2) 用 10-15 批 ADPT log 的 est 与 (a) 场的主口径,估 d_tmp_val 整块清零(spgemm_kernel_hash.cu:7048)占我方时间的份额,按带。
只读库内文件。用法:python3 -I memset_model.py <repo> <knife2 dir>"""
import sqlite3, sys, glob, os, re, json, math, statistics as st
repo, kd = sys.argv[1], sys.argv[2]
EST = re.compile(r'C_nnz=(\d+) \(est=(\d+)')
def est_of(log):
    v = None
    try:
        for l in open(log, errors='replace'):
            m = EST.search(l)
            if m: v = (int(m.group(1)), int(m.group(2)))
    except OSError: pass
    return v
print('(1) nsys20:第二次乘法里 ≥1MB 的 memset')
print('阵 | est(run.log) | 最大一块字节 | ÷est | 时长 ms | 带宽 TB/s | 其余 ≥1MB 的 memset 合计 ms(块数)')
bws = []
for p in sorted(glob.glob(f'{repo}/compare/batch437/nsys20/*.sqlite')):
    nm = os.path.basename(p)[:-7]; e = est_of(p[:-7] + '.run.log')
    c = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
    M = list(c.execute('select start, end, bytes, copyKind from CUPTI_ACTIVITY_KIND_MEMCPY where copyKind=1 order by start'))
    bm = max(m[2] for m in M); w0 = [m[1] for m in M if m[2] == bm][-1]
    MS = [(s, e_, b) for s, e_, b in c.execute('select start, end, bytes from CUPTI_ACTIVITY_KIND_MEMSET order by start') if s > w0 and b >= 1 << 20]
    if not MS: print(nm, '| 无'); continue
    big = max(MS, key=lambda x: x[2]); dur = (big[1] - big[0]) / 1e6; bw = big[2] / (dur / 1e3) / 1e12
    rest = [x for x in MS if x is not big]
    bws.append(bw)
    print('%s | %s | %d | %.3f | %.3f | %.2f | %.3f(%d)' % (nm, e[1] if e else '?', big[2], big[2] / e[1] if e else float('nan'), dur, bw, sum((x[1] - x[0]) for x in rest) / 1e6, len(rest)))
BW = st.median(bws); print('带宽中位 %.2f TB/s(最小 %.2f,最大 %.2f)' % (BW, min(bws), max(bws)))
rows = json.load(open(f'{kd}/a_rows.json'))
EDGES = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]; NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']; POP = [34, 55, 87, 144, 61, 37, 9]
print()
print('(2) (a) 的 124 阵:清零时间 = est × 8 B ÷ %.2f TB/s;份额 = 清零 ÷ 我方主口径' % BW)
for x in rows:
    e = est_of(f"{repo}/compare/batch437/prof/{x['mat']}__ADPT.log")
    x['est'] = e[1] if (e and x['path'] == 'hash') else None
    x['ms0'] = (x['est'] * 8 / (BW * 1e12) * 1e3) if x['est'] else 0.0
print('带 | n | 走 hash 且有 est 的阵数 | 清零中位 ms | 份额中位 | 份额 GM 口径:exp(mean ln(1-份额)) | 最大份额(阵)')
tot = 0
for b in range(7):
    R = [x for x in rows if x['band'] == b]; H = [x for x in R if x['est']]
    sh = [x['ms0'] / x['our'] for x in R]
    d = sum(math.log(max(1e-9, 1 - s)) for s in sh) / len(R); tot += POP[b] * d
    mx = max(R, key=lambda x: x['ms0'] / x['our'])
    print('%s | %d | %d | %.3f | %.1f%% | %.4f | %.1f%%(%s)' % (NAMES[b], len(R), len(H), st.median(x['ms0'] for x in R), 100 * st.median(sh), math.exp(d), 100 * mx['ms0'] / mx['our'], mx['mat']))
print('全集(按人口加权):×%.4f' % math.exp(tot / sum(POP)))
print()
print('份额最大的 12 阵:阵 | 带 | est 槽数 | 清零 ms | 我方 ms | 份额 | est÷C_nnz')
for x in sorted(rows, key=lambda x: -x['ms0'] / x['our'])[:12]:
    print('%s | %s | %d | %.3f | %.3f | %.1f%% | %.2f' % (x['mat'], NAMES[x['band']], x['est'], x['ms0'], x['our'], 100 * x['ms0'] / x['our'], x['est'] / max(1, x['cnnz'])))
json.dump(rows, open(f'{kd}/a_rows2.json', 'w'))
