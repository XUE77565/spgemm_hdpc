"""nsys_gap.py -- 读入库的 nsys sqlite(compare/batch437/nsys20、train_nsys19),对第二次(计时)乘法:
窗口 = 大 H2D 结束 → 大 D2H 开始;GPU 忙 = 核/拷贝/清零区间的并;GPU 闲的每一刻归给宿主当时所在的 API。
只读库内文件,不运行任何项目程序。用法:python3 -I nsys_gap.py <sqlite>... """
import sqlite3, sys, os, collections
def union(iv):
    iv = sorted(iv); out = []
    for a, b in iv:
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out
def analyze(p, verbose=False):
    c = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
    S = dict(c.execute('select id, value from StringIds'))
    K = [(s, e, S.get(n, '?')) for s, e, n in c.execute('select start, end, shortName from CUPTI_ACTIVITY_KIND_KERNEL order by start')]
    M = list(c.execute('select start, end, bytes, copyKind from CUPTI_ACTIVITY_KIND_MEMCPY order by start'))
    MS = list(c.execute('select start, end, bytes from CUPTI_ACTIVITY_KIND_MEMSET order by start'))
    R = [(s, e, S.get(n, '?').split('_v')[0]) for s, e, n in c.execute('select start, end, nameId from CUPTI_ACTIVITY_KIND_RUNTIME order by start')]
    # 大 H2D:copyKind=1(HtoD),取字节数最大的那一档;每次乘法一次
    h2d = [m for m in M if m[3] == 1]
    if not h2d: return None
    bmax = max(m[2] for m in h2d); big = [m for m in h2d if m[2] == bmax]
    d2h = [m for m in M if m[3] == 2]
    if len(big) < 2: return None
    w0 = big[-1][1]                      # 第二次乘法的 h2d 结束
    # 大 D2H:w0 之后字节数最大的 DtoH 的开始(回传 C 的第一段)
    after = [m for m in d2h if m[0] > w0]
    if not after: return None
    dmax = max(m[2] for m in after); w1 = min(m[0] for m in after if m[2] >= 0.5 * dmax)
    busy = [(s, e) for s, e, _ in K if e > w0 and s < w1] + [(m[0], m[1]) for m in M if m[1] > w0 and m[0] < w1] + [(s, e) for s, e, _ in MS if e > w0 and s < w1]
    busy = union([(max(a, w0), min(b, w1)) for a, b in busy])
    tb = sum(b - a for a, b in busy)
    idle = []; cur = w0
    for a, b in busy:
        if a > cur: idle.append((cur, a))
        cur = max(cur, b)
    if cur < w1: idle.append((cur, w1))
    # 宿主 API 区间(可能嵌套:取最外层;thrust 内部的 cudaMalloc 也是 cudaMalloc)
    api = [(s, e, n) for s, e, n in R if e > w0 and s < w1]
    att = collections.Counter(); cnt = collections.Counter(n for _, _, n in api); dur = collections.Counter()
    for s, e, n in api: dur[n] += e - s
    for a, b in idle:
        t = a
        for s, e, n in api:
            if e <= t: continue
            if s >= b: break
            if s > t: att['(宿主代码)'] += min(s, b) - t; t = min(s, b)
            if t >= b: break
            x = min(e, b)
            if x > t: att[n] += x - t; t = x
            if t >= b: break
        if t < b: att['(宿主代码)'] += b - t
    nk = sum(1 for s, e, _ in K if w0 <= s < w1)
    small_rb = sum(1 for m in M if m[3] == 2 and w0 < m[0] < w1 and m[2] <= 64)
    res = dict(name=os.path.basename(p).replace('.sqlite', ''), win=(w1 - w0) / 1e6, busy=tb / 1e6, idle=(w1 - w0 - tb) / 1e6,
               nk=nk, nidle=len(idle), att={k: v / 1e6 for k, v in att.items()}, cnt=dict(cnt), dur={k: v / 1e6 for k, v in dur.items()}, small_rb=small_rb,
               nmemcpy=sum(1 for m in M if w0 < m[0] < w1), nmemset=sum(1 for m in MS if w0 < m[0] < w1))
    # 释放段:D2H 结束之后到最后一个 cudaFree 结束
    lastd = max(m[1] for m in after)
    fr = [(s, e) for s, e, n in R if n == 'cudaFree' and s > lastd]
    res['free_after'] = sum(e - s for s, e in fr) / 1e6; res['nfree_after'] = len(fr)
    return res
if __name__ == '__main__':
    rows = []
    for p in sys.argv[1:]:
        try: r = analyze(p)
        except Exception as ex: print('ERR', p, ex); continue
        if r: rows.append(r)
    keys = collections.Counter()
    for r in rows:
        for k, v in r['att'].items(): keys[k] += v
    order = [k for k, _ in keys.most_common()]
    print('阵 | 窗口 ms | GPU 忙 | GPU 闲 | 闲占比 | 核数 | 闲段数 | ' + ' | '.join(order) + ' | D2H 后释放 ms(次)')
    for r in rows:
        print('%s | %.3f | %.3f | %.3f | %.0f%% | %d | %d | ' % (r['name'], r['win'], r['busy'], r['idle'], 100 * r['idle'] / r['win'], r['nk'], r['nidle'])
              + ' | '.join('%.3f' % r['att'].get(k, 0) for k in order) + ' | %.3f(%d)' % (r['free_after'], r['nfree_after']))
    print()
    print('窗口内 API 次数与总时长(ms):')
    allk = collections.Counter()
    for r in rows:
        for k, v in r['dur'].items(): allk[k] += v
    ok = [k for k, _ in allk.most_common()]
    print('阵 | ' + ' | '.join(ok) + ' | ≤64B 的 D2H 回读 | memcpy 数 | memset 数')
    for r in rows:
        print(r['name'] + ' | ' + ' | '.join('%d/%.3f' % (r['cnt'].get(k, 0), r['dur'].get(k, 0)) for k in ok) + ' | %d | %d | %d' % (r['small_rb'], r['nmemcpy'], r['nmemset']))
