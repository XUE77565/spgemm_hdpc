# mkfix.py —— 外部模型一方的一次性代码,只为留档:造 qa-048 判法补丁自测用的合成小样(list.csv、b.csv、c0…c7.csv)。
# 全部按下面的公式造,不是测量,不涉及任何项目程序;不是协议里的工具,不进清单,不用于任何计时或判词。
#   python3 mkfix.py <输出目录>
import csv, math, os, sys
from decimal import Decimal as D

out = sys.argv[1]
os.makedirs(out, exist_ok=True)

SIZES = [10, 10, 10, 20, 10, 10, 9]                 # 七个带各几行
POP = [34, 55, 87, 144, 61, 37, 9]                  # band_pop 一列(final 一档不读)
RANGE = [(0.10, 0.29), (0.32, 0.95), (1.05, 2.9), (3.1, 9.8), (10.5, 29.0), (31.0, 97.0), (105.0, 900.0)]
OFFS = [-0.30, -0.22, -0.02, +0.16, +0.02, -0.12, -0.40]     # 各带 ln(new ÷ ocn) 的中心
NONE = [0.45, 6.5, 240.0]                           # 没有带的三行的 ocn 读数

rows = []                                           # (阵, 带或 None, 带内序号, 带的行数)
for k, n in enumerate(SIZES):
    for j in range(1, n + 1):
        rows.append((f's{k}_{j:02d}', k, j, n))
for j in range(1, 4):
    rows.append((f'sn_{j:02d}', None, j, 3))

q4 = lambda x: f'{x:.4f}'
base = {}                                           # 阵 → {臂: {'b': 读数, 'c': 读数}},读数是 4 位小数的字符串
lst = []
for i, (m, k, j, n) in enumerate(rows):
    if k is None:
        ocn = NONE[j - 1]; off = -0.05
    else:
        lo, hi = RANGE[k]
        ocn = lo * (hi / lo) ** ((j - 0.5) / n); off = OFFS[k]
    new = ocn * math.exp(off + 0.18 * math.sin(1.7 * i + 0.3))
    old = ocn * math.exp(0.22 + 0.10 * math.sin(0.9 * i + 1.1))
    base[m] = {}
    for arm, v, ph, sh in (('new', new, 0.5, 0.010), ('ocn', ocn, 2.0, 0.0), ('old', old, 3.5, -0.006)):
        base[m][arm] = {'b': q4(v), 'c': q4(v * math.exp(sh + 0.012 * math.sin(2.3 * i + ph)))}
    lst.append(dict(mat=m, mtx_path=f'selftest/{m}.mtx', role='sample', ocn_1015_ms='' if k is None else f'{ocn:.3f}',
                    band='' if k is None else k, band_pop='' if k is None else POP[k],
                    subset='other' if j % 3 == 0 else 'ocean337'))

with open(f'{out}/list.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['mat', 'mtx_path', 'role', 'ocn_1015_ms', 'band', 'band_pop', 'subset'], lineterminator='\n')
    w.writeheader(); w.writerows(lst)


def write(name, run, order, edits=None):
    """edits: {(阵, 臂): 新的读数字符串,或 'FAIL'},改的是这一场的读数。"""
    edits = edits or {}
    arms = order.split('>')
    hdr = ['run_id', 'drv_blob', 'card_blob', 'row', 'mat', 'start_ts', 'order']
    for a in arms:
        hdr += [f'{a}_status', f'{a}_ms', f'{a}_nproc', f'{a}_r1']
        if a == 'ocn':
            hdr += ['ocn_N']
    with open(f'{out}/{name}.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=hdr, lineterminator='\n')
        w.writeheader()
        for i, (m, k, j, n) in enumerate(rows):
            r = dict(run_id=f'selftest-{name}', drv_blob='selftest00000000', card_blob=f'selftest-card-{run}', row=i, mat=m,
                     start_ts=f'2000-01-0{1 if run == "b" else 2} 00:{i // 60:02d}:{i % 60:02d}', order=order)
            for a in arms:
                v = edits.get((m, a), base[m][a][run])
                if v == 'FAIL':
                    r.update({f'{a}_status': 'TIMEOUT', f'{a}_ms': '', f'{a}_nproc': '', f'{a}_r1': ''})
                else:
                    r.update({f'{a}_status': 'OK', f'{a}_ms': v, f'{a}_nproc': 5 if D(v) < 1 else 1, f'{a}_r1': f'{D(v):.6f}'})
                if a == 'ocn':
                    r.update(ocn_N=10)
            w.writerow(r)


def mul(m, arm, k):       # c 场的读数 = c 场原来的读数 × k
    return q4(float(base[m][arm]['c']) * k)


def twice_b(m, arm, extra='0'):   # c 场的读数 = b 场读数的恰 2 倍(再加 extra),按十进制算
    return f'{D(base[m][arm]["b"]) * 2 + D(extra):.4f}'


B, C = 'new>ocn>old', 'old>ocn>new'
write('b', 'b', B)
write('c0', 'c', C)
write('c1', 'c', C, {('s1_04', 'new'): mul('s1_04', 'new', 589), ('s3_07', 'old'): mul('s3_07', 'old', 3)})
write('c2', 'c', C, {('s1_04', 'ocn'): mul('s1_04', 'ocn', 589)})
write('c3', 'c', C, {('s6_03', 'ocn'): mul('s6_03', 'ocn', 2.5)})
four = {('s0_02', 'new'): mul('s0_02', 'new', 2.6), ('s3_05', 'ocn'): mul('s3_05', 'ocn', 1 / 3),
        ('s3_15', 'new'): mul('s3_15', 'new', 4), ('s3_15', 'ocn'): mul('s3_15', 'ocn', 4),
        ('s5_08', 'new'): twice_b('s5_08', 'new', '0.0001')}
write('c4', 'c', C, four)
write('c5', 'c', C, {**four, ('sn_02', 'ocn'): mul('sn_02', 'ocn', 3)})
write('c6', 'c', C, {('s2_03', 'new'): twice_b('s2_03', 'new'), ('s4_06', 'ocn'): twice_b('s4_06', 'ocn', '0.0001'),
                     ('s0_07', 'new'): 'FAIL'})
write('c7', 'c', C, {(m, 'new'): mul(m, 'new', 1.25) for m, _, _, _ in rows})
print('wrote', sorted(os.listdir(out)))
