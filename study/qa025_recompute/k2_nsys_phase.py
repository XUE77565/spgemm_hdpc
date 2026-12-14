"""nsys_phase.py -- 入库的 nsys sqlite(DBG 件):用 cudaEventRecord 的成对调用切出"相位内 / 相位间"。
窗口 = 大 H2D 结束 → 大 D2H 开始(第二次乘法)。相位间的每一段:GPU 在干什么(核名 / memset / memcpy)、宿主在哪个 API 里。
相位的 GPU 起点 = max(s 事件的 record 时刻, 此前同流上最后一个 GPU 活动的结束)。只读库内文件。"""
import sqlite3, sys, os, collections, statistics as st
def load(p):
    c = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
    S = dict(c.execute('select id, value from StringIds'))
    K = [(s, e, S.get(n, '?')) for s, e, n in c.execute('select start, end, shortName from CUPTI_ACTIVITY_KIND_KERNEL order by start')]
    M = list(c.execute('select start, end, bytes, copyKind from CUPTI_ACTIVITY_KIND_MEMCPY order by start'))
    MS = list(c.execute('select start, end, bytes from CUPTI_ACTIVITY_KIND_MEMSET order by start'))
    R = [(s, e, S.get(n, '?').split('_v')[0]) for s, e, n in c.execute('select start, end, nameId from CUPTI_ACTIVITY_KIND_RUNTIME order by start')]
    return K, M, MS, R
def analyze(p):
    K, M, MS, R = load(p)
    h2d = [m for m in M if m[3] == 1]; bmax = max(m[2] for m in h2d); big = [m for m in h2d if m[2] == bmax]
    if len(big) < 2: return None
    w0 = big[-1][1]
    after = [m for m in M if m[3] == 2 and m[0] > w0]; dmax = max(m[2] for m in after); w1 = min(m[0] for m in after if m[2] >= 0.5 * dmax)
    gpu = [(s, e, 'K:' + n) for s, e, n in K] + [(s, e, 'memset>=1MB' if b >= 1 << 20 else 'memset<1MB') for s, e, b in MS] + \
          [(m[0], m[1], 'memcpy:' + ('d2d' if m[3] == 8 else 'small')) for m in M if m[2] < bmax and m[2] < 0.5 * dmax]
    gpu = sorted(g for g in gpu if g[1] > w0 and g[0] < w1)
    rec = [r for r in R if r[2] == 'cudaEventRecord' and w0 <= r[0] <= w1 + 50000]
    # rec[0] = h2d 的 e;rec[-1] = d2h 的 s;中间成对
    mid = rec[1:-1]
    if len(mid) % 2: return None
    phases = []
    for i in range(0, len(mid), 2):
        s_host = mid[i][0]; e_host = mid[i + 1][1]
        phases.append([s_host, e_host])
    # 相位的 GPU 终点:e 之后的 EventSynchronize 的结束
    syncs = [r for r in R if r[2] == 'cudaEventSynchronize' and w0 <= r[0] <= w1]
    for ph in phases:
        ss = [r for r in syncs if r[0] >= ph[1] - 1000 and r[0] < ph[1] + 30000]
        ph.append(ss[0][1] if ss else ph[1])
    # 相位的 GPU 起点:s 事件要等此前排在流上的活做完
    for ph in phases:
        prior = [g for g in gpu if g[0] < ph[0] and g[1] > ph[0]]
        ph.append(max([ph[0]] + [g[1] for g in prior]))
    # 相位间的段:上一相位的 sync 结束 → 本相位的 GPU 起点。段 0 从 w0(h2d 结束)起;末段到 w1
    gaps = []; cur = w0
    # h2d 的 e 之后的 sync
    s0 = [r for r in syncs if r[0] >= rec[0][0] and r[0] < rec[0][1] + 30000]
    h2d_sync_end = s0[0][1] if s0 else rec[0][1]
    gaps.append((w0, phases[0][3], 'h2d后→相位1')) if phases else None
    for i in range(len(phases) - 1):
        gaps.append((phases[i][2], phases[i + 1][3], f'相位{i+1}→{i+2}'))
    gaps.append((phases[-1][2], w1, '末相位→d2h'))
    tot_gap = sum(b - a for a, b, _ in gaps); tot_ph = sum(ph[2] - ph[3] for ph in phases)
    cat = collections.Counter(); apic = collections.Counter(); kn = collections.Counter()
    for a, b, nm in gaps:
        if b <= a: continue
        # GPU 忙:按名字
        segs = []
        for s, e, n in gpu:
            x0, x1 = max(s, a), min(e, b)
            if x1 > x0: segs.append((x0, x1, n))
        # 并集长度按名字分摊(重叠时归先开始的)
        cur = a; busy = 0
        for x0, x1, n in sorted(segs):
            y0 = max(x0, cur)
            if x1 > y0:
                d = x1 - y0; busy += d; cur = x1
                key = 'GPU:' + ('事件等待后的核 ' if False else '') + (n if n.startswith('mem') else n)
                cat[key] += d; kn[n] += 1
        # GPU 闲:归给宿主 API
        idle = []; cur = a
        for x0, x1, n in sorted(segs):
            if x0 > cur: idle.append((cur, x0))
            cur = max(cur, x1)
        if cur < b: idle.append((cur, b))
        api = [r for r in R if r[1] > a and r[0] < b]
        for r in api:
            if a <= r[0] < b: apic[r[2]] += 1
        for i0, i1 in idle:
            t = i0
            for s, e, n in api:
                if e <= t: continue
                if s >= i1: break
                if s > t: cat['闲:宿主代码'] += min(s, i1) - t; t = min(s, i1)
                if t >= i1: break
                x = min(e, i1)
                if x > t: cat['闲:' + n] += x - t; t = x
                if t >= i1: break
            if t < i1: cat['闲:宿主代码'] += i1 - t
    return dict(name=os.path.basename(p).replace('.sqlite', ''), win=(w1 - w0) / 1e6, gap=tot_gap / 1e6, ph=tot_ph / 1e6, nph=len(phases),
                cat={k: v / 1e6 for k, v in cat.items()}, apic=dict(apic), kn=dict(kn),
                first_sync=(h2d_sync_end - w0) / 1e6)
if __name__ == '__main__':
    rows = []
    for p in sys.argv[1:]:
        try: r = analyze(p)
        except Exception as ex: print('ERR', p, repr(ex)); continue
        if r: rows.append(r)
        else: print('SKIP', p)
    keys = collections.Counter()
    for r in rows:
        for k, v in r['cat'].items(): keys[k] += v
    order = [k for k, _ in keys.most_common()]
    print('n =', len(rows))
    print('阵 | 窗口 | 相位内 | 相位间 | 相位数 | h2d 后首个事件同步')
    for r in rows: print('%s | %.3f | %.3f | %.3f | %d | %.3f' % (r['name'], r['win'], r['ph'], r['gap'], r['nph'], r['first_sync']))
    print()
    print('相位间时间的去向(ms):项 | 中位 | 最小 | 最大 | 合计占相位间总和的份额')
    G = sum(r['gap'] for r in rows)
    for k in order:
        v = [r['cat'].get(k, 0.0) for r in rows]
        print('%-40s | %.3f | %.3f | %.3f | %.1f%%' % (k, st.median(v), min(v), max(v), 100 * sum(v) / G))
    print()
    print('相位间的 API 次数(中位):', {k: st.median([r['apic'].get(k, 0) for r in rows]) for k in sorted({k for r in rows for k in r['apic']})})
