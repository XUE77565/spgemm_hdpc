#!/usr/bin/env python3
"""v3_spec_arith.py —— docs/qa025-v3-regen-spec.md(39da040)三条轴的算术核对。
只照 tools/train_synth/gen_synthv3.py 里写明的常数和公式重算,不 import、不运行生成器。无输入文件。"""
import math
EST_EDGES = {4: (172, 341), 5: (342, 683), 7: (1366, 2731), 8: (2732, 8191), 9: (8193, 16374)}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
ALEN = [32, 128, 512, 2048]
DUP = (1.5, 4, 16, 64)
print('[1] 规格书的 est 三档"桶下沿×2、几何中点、桶上沿÷2"对桶边界:')
for b, (lo, hi) in EST_EDGES.items():
    mid = round(math.sqrt(lo * hi))
    pos = lambda x: math.log(x / lo) / math.log(hi / lo)
    print('    bin%d 桶 [%d, %d](宽 %.2f 倍):下沿×2 = %d(%s,对数位置 %.2f);中点 %d;上沿÷2 = %.1f(%s,对数位置 %.2f)' % (
        b, lo, hi, hi / lo, 2 * lo, '在桶内' if lo <= 2 * lo <= hi else '出桶', pos(2 * lo), mid, hi / 2, '在桶内' if lo <= hi / 2 <= hi else '出桶', pos(hi / 2)))
print('[2] 答四要的桶内对数位置 1/4、1/2、3/4:est = lo × (hi/lo)^p;P = int(est/1.8);实际 est = min(1.8P, flop)')
LV = {}
for b, (lo, hi) in EST_EDGES.items():
    LV[b] = [int(round(lo * (hi / lo) ** p)) for p in (.25, .5, .75)]
    print('    bin%d: %s;1.8×P = %s' % (b, LV[b], [round(1.8 * int(e / 1.8), 1) for e in LV[b]]))
print('[3] 每格"取最小有效 a_len"(4 ≤ L ≤ P,L = flop // a_len,flop = int(est×dup))在 est 三档下取到的 a_len,和最大可行的 a_len:')
n_two = 0
for b in EST_EDGES:
    row = []
    for dup in DUP:
        mins, maxs = [], []
        for e in LV[b]:
            P = int(e / 1.8); flop = int(e * dup)
            ok = [al for al in ALEN if 4 <= flop // al <= P]
            mins.append(ok[0] if ok else None); maxs.append(ok[-1] if ok else None)
        row.append('dup%g 最小 %s 最大 %s' % (dup, mins, maxs))
        n_two += (maxs[1] is not None and maxs[1] != mins[1])
    print('    bin%d: %s' % (b, ';'.join(row)))
print('    最小有效 a_len 的条件是 a_len ≥ 1.8×dup(L ≤ P 化简得到),与 est 无关:dup 1.5/4/16 → 32,dup 64 → 128')
print('    est 取中点时,最大可行 a_len 与最小的不同的 (bin, dup):%d 个(共 20)' % n_two)
print('[4] span 1/8 档:w = BMW×32÷8,要 ≥ 列池 P(否则列池取不满)')
for b in EST_EDGES:
    w = BMW[b] * 32 // 8
    print('    bin%d: w = %d,P(三档)= %s,%s' % (b, w, [int(e / 1.8) for e in LV[b]], '够' if all(int(e / 1.8) <= w for e in LV[b]) else '不够'))
print('[5] 成对格的两个基格(bin8 的 est 中点 %d,w = 半预算 %d,列池 P = %d):靶行的列不取列池时一行的不同列数' % (LV[8][1], BMW[8] * 32 // 2, int(LV[8][1] / 1.8)))
for dup, al in ((1.5, 32), (16, 512), (16, 32)):
    e = LV[8][1]; flop = int(e * dup); L = flop // al; w = BMW[8] * 32 // 2
    d = w * (1 - math.exp(-al * L / w))
    print('    dup %g、a_len %d:L = %d,flop = %d;取列池时不同列数 ≤ P = %d;不取列池时约 %.0f(w × (1 − e^(−flop/w))),%s' % (dup, al, L, al * L, int(e / 1.8), d, '仍在 bin8 的桶内' if 2732 <= d <= 8191 else '出了 bin8 的桶 [2732, 8191]'))
print('[6] 格数:全交叉 5 bin × 4 dup × 3 span × 3 est × (1 或 2 个 a_len)')
full = 0
for b in EST_EDGES:
    for dup in DUP:
        for e in LV[b]:
            P = int(e / 1.8); flop = int(e * dup)
            ok = [al for al in ALEN if 4 <= flop // al <= P]
            full += 3 * (0 if not ok else (1 if ok[0] == ok[-1] else 2))
pair = 4 + 2
print('    全交叉 %d 格;一次只动一条轴(心 = est 中点 × span 1/2 × 最小 a_len 的纯 B 行格):心 20 + span 1/8 与贴边各 20 + est 1/4、3/4 各 20 + 最大 a_len %d + 成对 %d = %d 格' % (full, n_two, pair, 20 + 40 + 40 + n_two + pair))
print('    est 两档只加在 bin8、bin9(答四的原话):心 20 + span 40 + est 16 + 最大 a_len %d + 成对 %d = %d 格' % (n_two, pair, 20 + 40 + 16 + n_two + pair))
print('    现有 data/synth_v3/cells.csv:R 40、Q 18、P 3、S 10(合 71),S2 20、T 22(合 42)')
