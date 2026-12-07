#!/usr/bin/env python3
"""pred_check.py —— 答(八):S2+T 预测表的核对(只读库内 csv;不运行项目程序)。
用法:python3 -I pred_check.py <repo_root> <v1_csv(e71f755)>
1. v2(297907d = HEAD)的 T̂ 能否由表内 grid/Sc/MXc/B_own 用答七的式子重算出来;
2. v1(e71f755,两种子平均、无下界)的 Sc/MXc 是否等于 v2 两个种子行的平均(.rt 没有换过);
3. v1→v2 的 T̂ 变化落在哪些行;
4. 分档计数、下界起作用的行、κ 解的选取条件、塌陷格;
5. 42 格的 avg_product = 总 flop ÷ 行数(K:5726 的门)。
"""
import csv, collections, math, sys

root, v1p = sys.argv[1], sys.argv[2]
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BROKEN = {'synv3_S2_b4_64', 'synv3_S2_b4_512', 'synv3_S2_b5_64', 'synv3_S2_b7_64'}

def that(grid, sc, mx, B, floor=True):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    x = sc / (NSM * B) + KAP * mx
    if floor:
        x = max(x, mx)
    return T0 + x / F0 / 1e3

v2 = list(csv.DictReader(open(f'{root}/compare/batch437/s2_predict.csv')))
v1 = list(csv.DictReader(open(v1p)))
for r in v2 + v1:
    for k in ('bin', 'n', 'grid', 'Sc', 'MXc', 'B_own', 'B_hash'):
        r[k] = int(r[k])
    for k in ('That_post_norm_us', 'That_post_raw_us'):
        r[k] = float(r[k])

# 1. v2 自洽
bad = 0; mxd = 0.0
for r in v2:
    a = that(r['grid'], r['Sc'], r['MXc'], r['B_own']); b = that(r['grid'], r['Sc'], r['MXc'], r['B_hash'])
    d = max(abs(a - r['That_post_norm_us']), abs(b - r['That_post_raw_us'])); mxd = max(mxd, d)
    if d > 0.0051: bad += 1
print(f'[1] v2 {len(v2)} 行:T̂ 由表内列重算,最大差 {mxd:.4f} µs,超过舍入(0.005)的 {bad} 行;legacy 行 {sum(int(r["leg"]) for r in v2)}')

# 2. v1 输入 = v2 两种子平均
K2 = {(r['mat'], r['arm'], r['bin'], r['kern']): r for r in v2}
miss = 0; neq = 0; that_same = 0; that_diff = []
for r in v1:
    a = K2.get((r['mat'] + '.s0', r['arm'], r['bin'], r['kern'])); b = K2.get((r['mat'] + '.s1', r['arm'], r['bin'], r['kern']))
    if not a or not b:
        miss += 1; continue
    ok = (abs((a['Sc'] + b['Sc']) / 2 - r['Sc']) <= 1 and abs((a['MXc'] + b['MXc']) / 2 - r['MXc']) <= 1
          and a['grid'] == b['grid'] == r['grid'])
    if not ok: neq += 1
    # v1 的 T̂ 是无下界的式子?
    t_nf = that(r['grid'], r['Sc'], r['MXc'], r['B_own'], floor=False)
    t_f = that(r['grid'], r['Sc'], r['MXc'], r['B_own'], floor=True)
    if abs(t_nf - r['That_post_norm_us']) > 0.0051:
        print('   v1 行不是无下界式:', r['mat'], r['arm'], r['bin'], r['kern'], r['That_post_norm_us'], round(t_nf, 2))
    if abs(t_f - t_nf) > 0.0051:
        that_diff.append((r['mat'], r['arm'], r['bin'], r['kern'], r['grid'], round(t_nf, 2), round(t_f, 2)))
print(f'[2] v1 {len(v1)} 行:在 v2 里找不到两个种子行的 {miss};Sc/MXc/grid 不等于两种子平均的 {neq}')
dl = sorted(abs(math.log(K2[(r['mat'] + s_, r['arm'], r['bin'], r['kern'])]['That_post_norm_us'] / r['That_post_norm_us'])) for r in v1 for s_ in ('.s0', '.s1'))
print(f'    v2 的逐种子 T̂ 对 v1 的两种子平均 T̂:|ln| 中位 {dl[len(dl)//2]:.4f},最大 {dl[-1]:.4f},超过 0.01 的 {sum(x > 0.01 for x in dl)} 行(共 {len(dl)})')
ds = sorted(abs(math.log(K2[(r['mat'] + '.s0', r['arm'], r['bin'], r['kern'])]['That_post_norm_us'] / K2[(r['mat'] + '.s1', r['arm'], r['bin'], r['kern'])]['That_post_norm_us'])) for r in v1)
print(f'    两个种子之间 T̂ 的 |ln|:中位 {ds[len(ds)//2]:.4f},最大 {ds[-1]:.4f}')
print(f'[3] 同一份输入上,加下界改变 T̂ 的 v1 行 {len(that_diff)} 个:')
for x in that_diff: print('    ', x, f'ln {math.log(x[6]/x[5]):+.3f}')

# 4. 分档
def tier(d): return '≤1' if d <= 1 else ('1-2' if d < 2 else ('2-4' if d < 4 else '≥4'))
for lab, rows in (('全部', v2), ('去掉 4 个塌陷格', [r for r in v2 if r['mat'].rsplit('.', 1)[0] not in BROKEN])):
    c = collections.Counter((r['kern'], tier(r['grid'] / (NSM * r['B_own']))) for r in rows)
    print(f'[4] {lab} {len(rows)} 行:' + ';'.join(f'{k} ' + ' '.join(f'{t}:{c[(k, t)]}' for t in ('≤1', '1-2', '2-4', '≥4')) + f' (≥2 合计 {c[(k,"2-4")]+c[(k,"≥4")]})' for k in ('hash', 'bm2')))
ok = [r for r in v2 if r['mat'].rsplit('.', 1)[0] not in BROKEN]
fl_true = [r for r in ok if r['grid'] > NSM * r['B_own'] and r['Sc'] / (NSM * r['B_own']) + KAP * r['MXc'] < r['MXc']]
fl_b = [r for r in ok if r['Sc'] / (NSM * r['B_own']) + KAP * r['MXc'] < r['MXc']]
print(f'[4] 下界起作用(grid>槽数 且 Σc/槽+0.5max<max):{len(fl_true)} 行;s2_judge 的 floor_hit(不看 grid):{len(fl_b)} 行,其中 grid≤槽数 {sum(1 for r in fl_b if r["grid"] <= NSM*r["B_own"])}')
for r in fl_true: print('     ', r['mat'], r['arm'], r['kern'], f"b{r['bin']} 深度 {r['grid']/(NSM*r['B_own']):.2f} 偏斜 {r['MXc']/(r['Sc']/r['n']):.2f}")
kv = [r for r in ok if NSM * r['B_own'] < r['grid'] <= 4 * NSM * r['B_own'] and r['MXc'] >= 0.5 * r['Sc'] / (NSM * r['B_own'])]
print(f'[4] κ 解的选取(1<深度≤4 且 max c ≥ 0.5·Σc/槽):{len(kv)} 行;按深度:' + str(sorted(collections.Counter(round(r["grid"]/(NSM*r["B_own"]), 2) for r in kv).items())))
h24 = [r for r in ok if r['kern'] == 'hash' and 2 <= r['grid'] / (NSM * r['B_own']) < 4]
print(f'[4] 哈希 2–4 档 {len(h24)} 行的格与深度:' + str(sorted(collections.Counter((r["mat"].rsplit(".", 1)[0].replace("synv3_", ""), round(r["grid"]/(NSM*r["B_own"]), 2)) for r in h24).items())))
# 整波读法下的预期:行等长、整数倍深度时发射 = ⌈d⌉ 波
print('[4] 哈希 2–4 档各行:偏斜 s = max c ÷ 平均 c;现式 ÷ "⌈深度⌉ 波×平均 c" 的 ln(只是算术,不是实测)')
exp = []
for r in h24:
    d = r['grid'] / (NSM * r['B_own']); cb = r['Sc'] / r['n']; s = r['MXc'] / cb
    wave = T0 + math.ceil(d - 1e-9) * cb / F0 / 1e3
    exp.append(math.log(r['That_post_norm_us'] / wave))
exp.sort(); print(f'     n={len(exp)} 中位 {(exp[23]+exp[24])/2:+.3f} 范围 {exp[0]:+.3f}~{exp[-1]:+.3f}')
sk = sorted(r['MXc'] / (r['Sc'] / r['n']) for r in h24)
print(f'     偏斜 max c ÷ 平均 c:{sk[0]:.2f}~{sk[-1]:.2f},中位 {(sk[23]+sk[24])/2:.2f};整数倍深度(2.00 / 3.00)的 {sum(1 for r in h24 if abs(r["grid"]/(NSM*r["B_own"]) - round(r["grid"]/(NSM*r["B_own"]))) < 1e-9)} 行')
byd = collections.defaultdict(list)
for r in h24:
    d = r['grid'] / (NSM * r['B_own']); cb = r['Sc'] / r['n']
    byd[round(d, 2)].append(math.log(r['That_post_norm_us'] / (T0 + math.ceil(d - 1e-9) * cb / F0 / 1e3)))
print('     按深度:' + ';'.join(f'{d}: n={len(v)} 中位 {sorted(v)[len(v)//2]:+.3f}' for d, v in sorted(byd.items())))
# 旧 S 对照用的 S2_b{b}_512 靶行平均周期(off 臂,s0)
for b in (4, 5, 7, 8, 9):
    for r in v2:
        if r['mat'] == f'synv3_S2_b{b}_512.s0' and r['arm'] == 'off':
            print(f"     旧 S 对照的 S2 一侧 S2_b{b}_512 off s0:行在 bin{r['bin']} 的 {r['kern']} 核,{r['Sc']/r['n']:.0f} 周期/行")
for t in ('synv3_T_b4_1995.s0', 'synv3_S2_b4_4096.s0'):
    r = K2[(t, 'off', 4, 'hash')]; print(f"     对照:{t} off bin4 hash {r['Sc']/r['n']:.0f} 周期/行")

# 5. avg_product
print('[5] avg_product = naggr×32×L ÷ (span + 1024 + naggr);门:≤ 64 → est = flop(K:5726)')
for r in csv.DictReader(open(f'{root}/data/synth_v3/cells.csv')):
    if not (r['tag'].startswith('S2_') or r['tag'].startswith('T_b')): continue
    na, L, w, al = int(r['naggr']), int(r['L']), int(r['span']), int(r['a_len'])
    n = w + max(2 * al, 1024) + na
    ap = na * al * L / n
    flag = 'est=flop' if ap <= 64 else ''
    if ap <= 130 or flag: print(f'     {r["tag"]:<12} 行数 {n:>6} 总 flop {na*al*L:>10} avg {ap:7.1f} {flag}')
