"""nsys_timeline.py <sqlite> [t_lo_ms t_hi_ms] -- 第二次乘法窗口内的事件时间线(API 与 GPU 活动交错),相对 h2d 结束的毫秒。"""
import sqlite3, sys
p = sys.argv[1]
c = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
S = dict(c.execute('select id, value from StringIds'))
K = [(s, e, 'K  ' + S.get(n, '?') + ' st%d' % st) for s, e, n, st in c.execute('select start, end, shortName, streamId from CUPTI_ACTIVITY_KIND_KERNEL')]
M = [(s, e, 'M  memcpy kind=%d bytes=%d st%d' % (k, b, st)) for s, e, b, k, st in c.execute('select start, end, bytes, copyKind, streamId from CUPTI_ACTIVITY_KIND_MEMCPY')]
MS = [(s, e, 'M  memset bytes=%d st%d' % (b, st)) for s, e, b, st in c.execute('select start, end, bytes, streamId from CUPTI_ACTIVITY_KIND_MEMSET')]
R = [(s, e, 'api ' + S.get(n, '?').split('_v')[0]) for s, e, n in c.execute('select start, end, nameId from CUPTI_ACTIVITY_KIND_RUNTIME')]
SY = [(s, e, 'sync type=%d st%d' % (t, st)) for s, e, t, st in c.execute('select start, end, syncType, streamId from CUPTI_ACTIVITY_KIND_SYNCHRONIZATION')]
h = [(s, e, b) for s, e, b, k in c.execute('select start, end, bytes, copyKind from CUPTI_ACTIVITY_KIND_MEMCPY where copyKind=1')]
bm = max(b for _, _, b in h); w0 = [e for s, e, b in h if b == bm][-1]
lo = float(sys.argv[2]) if len(sys.argv) > 2 else -0.5; hi = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
ev = sorted(K + M + MS + R + SY)
for s, e, n in ev:
    t = (s - w0) / 1e6
    if lo <= t <= hi: print('%10.3f  +%8.3f  %s' % (t, (e - s) / 1e6, n))
