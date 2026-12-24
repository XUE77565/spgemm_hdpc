"""test_s2judge.py -- 用 (a) 场入库的 a_run1.csv 造几份符合 s2run.py 列格式的 csv,检验 s2judge.py。
只读入库 csv;造出来的文件放在 scratch 目录。用法: python3 -I test_s2judge.py <repo 根> <scratch 目录> <s2judge.py> <dev-list.csv>
"""
import csv, math, os, subprocess, sys
repo, scr, judge, devlist = sys.argv[1:5]
os.makedirs(scr, exist_ok=True)
A = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv'))}
L = list(csv.DictReader(open(devlist)))
HDR = ['run_id', 'drv_blob', 'card_blob', 'row', 'mat', 'start_ts', 'order']
ARMS = ['old', 'new', 'ocn']
for a in ARMS:
    HDR += [f'{a}_status', f'{a}_ms', f'{a}_nproc', f'{a}_r1', f'{a}_min']
HDR += ['ocn_N', 'ocn_iterlines']

def make(path, run_id, order, f_new, mutate=None, lst=None, hdr=None):
    rows = []
    for i, e in enumerate(lst or L):
        m = e['mat']
        if m in A:
            old = float(A[m]['our_mean']); ocn = float(A[m]['ocn_ms'])
        else:                      # brainpc2 不在 (a) 里:造一行
            old, ocn = 20.0, 10.0
        new = old * f_new(i)
        r = dict(run_id=run_id, drv_blob='d' * 16, card_blob='c' * 16, row=i, mat=m,
                 start_ts=f'2026-12-15 00:{i // 60:02d}:{i % 60:02d}', order=order, ocn_N=10, ocn_iterlines=20)
        for a, v in (('old', old), ('new', new), ('ocn', ocn)):
            r[f'{a}_status'] = 'OK'; r[f'{a}_ms'] = f'{v:.4f}'; r[f'{a}_r1'] = f'{v:.4f}'
            r[f'{a}_nproc'] = 5 if float(f'{v:.4f}') < 1.0 else 1; r[f'{a}_min'] = f'{v:.4f}'
        rows.append(r)
    if mutate:
        mutate(rows)
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=hdr or HDR); w.writeheader(); w.writerows(rows)

def run(*args):
    p = subprocess.run([sys.executable, '-I', judge, *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr

noise = lambda i: math.exp(0.01 * math.sin(i * 1.7))           # ±1% 的确定性"噪声"
t = lambda n: os.path.join(scr, n)
make(t('aa.csv'), 'devAA', 'old>new>ocn', noise)
make(t('k5.csv'), 'devK5', 'old>new>ocn', lambda i: 0.95 * noise(i))
make(t('w5.csv'), 'devW5', 'old>new>ocn', lambda i: 1.05 * noise(i))
make(t('b.csv'), 'finb', 'new>ocn', lambda i: 1.0)
make(t('c.csv'), 'finc', 'ocn>new', noise)
def dup(rows): rows[3] = dict(rows[2], row=3)
make(t('dup.csv'), 'bad1', 'old>new>ocn', noise, dup)
def kill_band(rows):
    for r in rows[:10]: r['new_status'] = 'TIMEOUT'; r['new_ms'] = ''
make(t('nob.csv'), 'bad2', 'old>new>ocn', noise, kill_band)
def bad5(rows): rows[0]['old_nproc'] = 1
make(t('bad5.csv'), 'bad3', 'old>new>ocn', noise, bad5)
def badn(rows): rows[7]['ocn_N'] = 1
make(t('badn.csv'), 'bad4', 'old>new>ocn', noise, badn)
# 修订 2026-12-14b:终场两场的列序随臂序不同(s2run.py 按 order 写列);初筛 screen 用 L4 名单
HDR_REV = HDR[:7]
for a in ['ocn', 'new', 'old']:
    HDR_REV += [f'{a}_status', f'{a}_ms', f'{a}_nproc', f'{a}_r1', f'{a}_min']
HDR_REV += ['ocn_N', 'ocn_iterlines']
make(t('c_rev.csv'), 'fincr', 'ocn>new', noise, hdr=HDR_REV)
screenlist = f'{repo}/dialog/qa-041-screen-list.csv'
SL = list(csv.DictReader(open(screenlist)))
make(t('s_aa.csv'), 'scrAA', 'old>new', noise, lst=SL)
make(t('s_w5.csv'), 'scrW5', 'old>new', lambda i: 1.05 * noise(i), lst=SL)
make(t('s_k5.csv'), 'scrK5', 'old>new', lambda i: 0.95 * noise(i), lst=SL)
def brk(rows): rows[1]['new_status'] = 'TIMEOUT'; rows[1]['new_ms'] = ''
make(t('s_brk.csv'), 'scrBRK', 'old>new', noise, brk, lst=SL)

res = []
rc, o = run('dev', t('aa.csv'), devlist, 'old', 'ocn'); print(o)
import re
mm = re.search(r'全集\(按 band_pop 分层加权,ΣP=427\)  GM=([\d.]+)  \(([\d.]+),([\d.]+)\)', o)
res.append(('(a) 复现 1.249 (1.164–1.339)', bool(mm) and abs(float(mm.group(1)) - 1.249) < 6e-4 and abs(float(mm.group(2)) - 1.164) < 6e-4 and abs(float(mm.group(3)) - 1.339) < 6e-4))
rc, o = run('dev', t('aa.csv'), devlist); res.append(('A/A → NODIFF', rc == 0 and 'DECISION new/old: NODIFF' in o)); print('\n'.join(l for l in o.splitlines() if 'DECISION' in l or '全集' in l))
rc, o = run('dev', t('k5.csv'), devlist); res.append(('−5% → ADOPT', rc == 0 and 'DECISION new/old: ADOPT' in o)); print('\n'.join(l for l in o.splitlines() if 'DECISION' in l))
rc, o = run('dev', t('w5.csv'), devlist); res.append(('+5% → WORSE', rc == 0 and 'DECISION new/old: WORSE' in o)); print('\n'.join(l for l in o.splitlines() if 'DECISION' in l))
rc, o = run('dev', t('dup.csv'), devlist); res.append(('重复行 → REFUSE', rc == 2 and 'REFUSE' in o and 'unique: FAIL' in o))
rc, o = run('dev', t('nob.csv'), devlist); res.append(('缺带 → REFUSE', rc == 2 and 'DECISION new/old: REFUSE' in o)); print('\n'.join(l for l in o.splitlines() if '不出数' in l or 'DECISION' in l))
rc, o = run('check', t('bad5.csv'), devlist); res.append(('小阵规则不合 → FAIL', rc == 2 and 'old.5proc: FAIL' in o))
rc, o = run('check', t('badn.csv'), devlist); res.append(('Ocean N≠10 → FAIL', rc == 2 and 'ocn.N10: FAIL' in o))
rc, o = run('check', t('aa.csv'), devlist); res.append(('合格记录 check → 0', rc == 0 and 'FAIL' not in o))
rc, o = run('final', t('b.csv'), t('c.csv'), devlist); print(o); res.append(('终场 → 判词', rc == 0 and 'VERDICT 全集: 输' in o and '互证' in o))
rc, o = run('final', t('b.csv'), t('b.csv'), devlist); res.append(('同一场当两场 → REFUSE', rc == 2 and 'pair run_id: FAIL' in o))
rc, o = run('final', t('b.csv'), t('k5.csv'), devlist); res.append(('臂序不相反 → REFUSE', rc == 2 and 'pair order: FAIL' in o))
rc, o = run('final', t('b.csv'), t('c_rev.csv'), devlist); res.append(('两场列序不同 → 照常出判词', rc == 0 and 'pair driver: PASS' in o and 'VERDICT 全集: 输' in o))
rc, o = run('screen', t('s_aa.csv'), screenlist, 'new', 'old'); res.append(('初筛 A/A → PASS-TO-CONFIRM', rc == 0 and 'SCREEN new/old: PASS-TO-CONFIRM' in o)); print('\n'.join(l for l in o.splitlines() if 'SCREEN' in l or '全集' in l))
rc, o = run('screen', t('s_w5.csv'), screenlist, 'new', 'old'); res.append(('初筛 +5% → DROP', rc == 0 and 'SCREEN new/old: DROP' in o))
rc, o = run('screen', t('s_k5.csv'), screenlist, 'new', 'old'); res.append(('初筛 −5% → PASS-TO-CONFIRM,不出 ADOPT', rc == 0 and 'SCREEN new/old: PASS-TO-CONFIRM' in o and 'ADOPT' not in o))
rc, o = run('screen', t('s_brk.csv'), screenlist, 'new', 'old'); res.append(('初筛 改之后一臂失败 → DROP', rc == 0 and 'SCREEN new/old: DROP' in o))
# 修订 2026-12-24(qa-048):终场的不稳读数。输入是 dialog/qa-048-selftest/ 下的合成小样(82 阵,三臂;b.csv 对 c0…c7.csv),
# 期望输出在它的 expect/ 下。比的是 final 一档去掉 CHECK 行之后的全部输出与退出码,逐行相同才算过
st = f'{repo}/dialog/qa-048-selftest'
fx = {}
for name, want_rc, c, num, den, what in (
        ('c0', 0, 'c0', 'new', 'ocn', '没有不稳的阵 → 出判词'),
        ('c1', 0, 'c1', 'new', 'ocn', 'NUM 臂一阵 589 倍 → 去掉,出判词;旧件臂上不稳的阵不影响这一对'),
        ('c1-new-old', 0, 'c1', 'new', 'old', '两臂各一阵不稳 → 都去掉'),
        ('c1-old-ocn', 0, 'c1', 'old', 'ocn', '各对各算各的'),
        ('c2', 0, 'c2', 'new', 'ocn', 'DEN 臂同一阵 589 倍 → 去掉'),
        ('c3', 2, 'c3', 'new', 'ocn', '9 行的带里一阵不稳 → MISSING_BAND'),
        ('c4', 0, 'c4', 'new', 'ocn', '不稳的阵恰 4 个(一阵两臂都不稳只算一个)→ 出判词'),
        ('c5', 2, 'c5', 'new', 'ocn', '不稳的阵 5 个 → UNSTABLE_OVER_MAX'),
        ('c6', 0, 'c6', 'new', 'ocn', '恰 2 倍不标、略过 2 倍标;一场失败的不标、照失败行计'),
        ('c7', 2, 'c7', 'new', 'ocn', '两场不互证 → CROSSCHECK'),
        ('rec', 2, 'b', 'new', 'ocn', '同一场当两场 → RECORD')):
    rc, o = run('final', f'{st}/b.csv', f'{st}/{c}.csv', f'{st}/list.csv', num, den)
    got = [l for l in o.splitlines() if not l.startswith('CHECK ')]
    want = open(f'{st}/expect/{name}.txt', encoding='utf-8').read().splitlines()
    if rc != want_rc or got != want:
        print(f'--- qa-048 {name}: rc={rc}(应为 {want_rc}),输出与 expect/{name}.txt 不同,原样如下'); print(o)
    fx[name] = got
    res.append((f'qa-048 {name}: {what}', rc == want_rc and got == want))
# 下面两项不靠 expect/:只拿脚本自己的输出互相比
def tail(g):                       # 判词那一张:"== 去掉不稳的阵 …" 一行之后的非空行
    k = [i for i, l in enumerate(g) if l.startswith('== 去掉不稳的阵')]
    return [l for l in g[k[0] + 1:] if l] if k else []
res.append(('qa-048 没有不稳的阵时,ALLROWS 各行与判词那一张逐行相同', tail(fx['c0']) != [] and [l[8:] for l in fx['c0'] if l.startswith('ALLROWS ')] == tail(fx['c0'])))
res.append(('qa-048 同一阵不稳在 NUM 臂还是 DEN 臂,去掉之后的数相同', tail(fx['c1']) != [] and tail(fx['c1']) == tail(fx['c2']) and fx['c1'] != fx['c2']))
print()
for name, ok in res:
    print('TEST', 'PASS' if ok else 'FAIL', name)
sys.exit(0 if all(ok for _, ok in res) else 1)
