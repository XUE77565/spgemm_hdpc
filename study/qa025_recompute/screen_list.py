"""screen_list.py -- qa-041 修订(2026-12-14b):初筛名单 L4 与两层的时间估计。
只读库内文件:dialog/qa-041-dev-list.csv(L1)、compare/s2field/a_run1.csv(A1)、a_run1.v4.log、
b_run_PARTIAL_stopped4opt.csv 与 b_run_PARTIAL_rawlogs.tar.gz(只列 tar 目录,不解包)。不运行任何项目程序。
用法: python3 -I screen_list.py <repo 根> <输出的名单 csv>

选法(数据之前,只用 L1 的列):
  每带名额 Q;先放点名的阵(三个多峰阵、c-58;brainpc2 作 watch 行);
  该带余下的名额在其余 sample 阵里按 L1 的次序(即 ocn_1015_ms 升序)等距取:第 floor((j+0.5)·M/k) 个。
  输出的行次序 = L1 的次序,列与 L1 逐字相同。
"""
import csv, datetime as dt, math, re, statistics as st, subprocess, sys
repo, out = sys.argv[1], sys.argv[2]
Q = [4, 4, 5, 6, 5, 4, 4]
NAMED = ['c-58', 'audikw_1', 'Flan_1565', 'dielFilterV3real']
WATCH = ['brainpc2']

hdr = open(f'{repo}/dialog/qa-041-dev-list.csv').readline().rstrip('\n').split(',')
L1 = list(csv.DictReader(open(f'{repo}/dialog/qa-041-dev-list.csv')))
pick = set(NAMED) | set(WATCH)
for b in range(7):
    named = [e['mat'] for e in L1 if e['role'] == 'sample' and int(e['band']) == b and e['mat'] in NAMED]
    rest = [e['mat'] for e in L1 if e['role'] == 'sample' and int(e['band']) == b and e['mat'] not in NAMED]
    k = Q[b] - len(named)
    pick |= {rest[math.floor((j + 0.5) * len(rest) / k)] for j in range(k)}
S = [e for e in L1 if e['mat'] in pick]
with open(out, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=hdr, lineterminator='\n')
    w.writeheader()
    w.writerows(S)
print('L4 行数', len(S), ' sample', sum(e['role'] == 'sample' for e in S), ' watch', sum(e['role'] == 'watch' for e in S))
for b in range(7):
    print(f'  带 {b}:', ' '.join(e['mat'] for e in S if e['band'] == str(b) and e['role'] == 'sample'))
print('  watch:', ' '.join(e['mat'] for e in S if e['role'] == 'watch'))

# ---- (a) 的逐行间隔:第 i 行的间隔 = 第 i+1 行的 start_ts − 第 i 行的 start_ts(三臂 ours/ocn/speck)
A = list(csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv')))
band = {e['mat']: int(e['band']) for e in L1}
T = lambda s: dt.datetime.strptime(s, '%Y-%m-%d %H:%M:%S')
iv = {A[i]['mat']: (T(A[i + 1]['start_ts']) - T(A[i]['start_ts'])).total_seconds() for i in range(len(A) - 1)}
# 间隔里含安静门等待的行:v4 log 里下一行之前有 quiet-wait;log 缺行(P29)处间隔 > 300 s 的两行同样算
log = open(f'{repo}/compare/s2field/a_run1.v4.log').read()
waited_next = set(re.findall(r'\[quiet-wait (\S+)\]', log))
nxt = {A[i]['mat']: A[i + 1]['mat'] for i in range(len(A) - 1)}
wait = {m for m in iv if nxt[m] in waited_next or iv[m] > 300}
med = {b: st.median([v for m, v in iv.items() if band[m] == b and m not in wait]) for b in range(7)}
last = A[-1]['mat']                      # mouse_gene:最后一行没有下一行;取到 0efd8e6 提交(11:48:52)为止,作上界
iv[last] = (T('2026-12-14 11:48:52') - T(A[-1]['start_ts'])).total_seconds()
print('\n(a) 间隔含等待、改用本带中位数的行:', sorted((m, iv[m]) for m in wait))
print('各带中位数(去掉等待行,秒):', med, ' 末行', last, iv[last], '秒(上界)')
use = lambda m: med[band[m]] if (m in wait or m not in iv) else iv[m]   # 不在 (a) 的 watch 行用本带中位数

# ---- 我方一臂占 (a) 一行的份额 f,取自 (b) 残场(两臂 ours→ocn):各进程 log 在 tar 里的写入时刻
B = list(csv.DictReader(open(f'{repo}/compare/s2field/b_run_PARTIAL_stopped4opt.csv')))
lst = subprocess.run(['tar', 'tzvf', f'{repo}/compare/s2field/b_run_PARTIAL_rawlogs.tar.gz', '--full-time'],
                     capture_output=True, text=True, check=True, env={'TZ': 'UTC', 'PATH': '/usr/bin:/bin'}).stdout
ev = {}
for l in lst.splitlines():
    p = l.split()
    mm = re.match(r's2b/(.+)\.(our)\.r\d\.log$', p[5]) or re.match(r's2b/(.+)\.(ocn)\.log$', p[5])
    if mm:
        ev.setdefault(mm.group(1), {}).setdefault(mm.group(2), []).append(T(p[3] + ' ' + p[4]))
CST = dt.timedelta(hours=8)              # csv 的 start_ts 是 +0800;tar 在 TZ=UTC 下列出
ours, ocn, n5 = {}, {}, {}
for r in B:
    e = ev[r['mat']]
    ours[r['mat']] = (max(e['our']) - (T(r['start_ts']) - CST)).total_seconds()
    ocn[r['mat']] = (max(e['ocn']) - max(e['our'])).total_seconds()
    n5[r['mat']] = len(e['our'])
sh = sum(ours.values()) / (sum(ours.values()) + sum(ocn.values()))
print(f'\n(b) 残场 {len(B)} 行:我方臂合计 {sum(ours.values()):.0f} s,Ocean 臂合计 {sum(ocn.values()):.0f} s,我方份额 {sh:.3f};Ocean ÷ 我方 = {sum(ocn.values()) / sum(ours.values()):.3f}')
small_b = [ours[m] for m in ours if n5[m] == 5]
print('  (b) 5 进程行我方臂(秒):', small_b, ' 对照 (a) 带 0 整行间隔中位数', med[0])
both = sorted(m for m in ours if m in iv and m not in wait and n5[m] == 1 and m != last)
rat = [ours[m] / iv[m] for m in both]
fbig = st.median(rat)
print(f'  两场都有的单进程行 {len(both)} 个:(b) 我方臂 ÷ (a) 整行,中位数 {fbig:.2f}(范围 {min(rat):.2f}–{max(rat):.2f})')

def small(m):                            # (a) 里我方臂首个读数 < 1 ms → 5 个进程
    return m in {a['mat'] for a in A if float(a['our_mean']) < 1.0} or (m not in iv and band[m] <= 1)

floor1 = min(v for m, v in ours.items() if n5[m] == 1)
print(f'  (b) 单进程行我方臂最快 {floor1:.0f} s(进程起停与读矩阵的底)')

def arm(m):                              # 我方一臂在这一行的中估:(b) 量到的就用 (b),否则 f × (a) 间隔
    if m in ours and n5[m] == (5 if small(m) else 1):
        return ours[m]
    if small(m):
        return use(m)
    return min(use(m), max(floor1, fbig * use(m)))     # 单进程的一臂不少于 (b) 里最快的单进程行

def est(mats, arms):
    s = sum(use(m) for m in mats)
    return s, arms * sum(arm(m) for m in mats), arms * s

s, mid, up = est([e['mat'] for e in S], 2)
print(f'\n初筛(两臂,{len(S)} 行):Σ(a) 间隔 = {s:.0f} s;上界 2 × Σ = {up / 60:.1f} min;我方一臂中估合计 {mid / 2:.0f} s;'
      f'中估 2 × Σ我方一臂(有 (b) 读数的行用 (b);其余:5 进程行 = 间隔,单进程行 = min(间隔, max({floor1:.0f} s, {fbig:.2f} × 间隔))) = {mid / 60:.1f} min')
for b in range(7):
    ms_ = [e['mat'] for e in S if e['band'] == str(b)]
    print(f'  带 {b}(含 watch 行): {len(ms_)} 行 Σ间隔 {sum(use(m) for m in ms_):.0f} s  Σ我方一臂(中估) {sum(arm(m) for m in ms_):.0f} s  ', ' '.join(f'{m}={use(m):.0f}/{arm(m):.0f}' for m in ms_))
s, mid, up = est([e['mat'] for e in L1], 1)
print(f'确认轮(L1 {len(L1)} 行)每多一个我方臂:Σ(a) 间隔 = {s:.0f} s;中估 {mid / 60:.0f} min,上界 {up / 60:.0f} min;'
      f'Ocean 臂按 (b) 的比值 {sum(ocn.values()) / sum(ours.values()):.2f} × 我方臂 ≈ {mid * sum(ocn.values()) / sum(ours.values()) / 60:.0f}–{up * sum(ocn.values()) / sum(ours.values()) / 60:.0f} min')
print(f'终场每场加旧件一臂:4.4 h × (1 + {sh:.2f}) = {4.4 * (1 + sh):.1f} h;两场 {2 * 4.4 * (1 + sh):.1f} h')
