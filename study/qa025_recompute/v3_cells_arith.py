#!/usr/bin/env python3
"""v3_cells_arith.py -- 从 gen_synthv3.py@f3ff621 的公式和源码常数,手算 v3 各格的期望行特征与落点。
不运行生成器,不读 .mtx(data/ 不在库)。期望值算术:
  聚合(靶)行: flop = a_len*L; distinct = P*(1-(1-L/P)^a_len); est = min(1.8*distinct, flop)
  重行自己也是 A 的行: 它的 L 个列号是池位(在 [0,w) 里随机),列号 c 指向 A 的第 c 行:
    c<h 重行; h<=c<h+nx 另一批重行; 其后 naggr 行是聚合行; 再后是空行。
  落点 = est 梯(target = 1.5*est (est<=4096) 否则 est; ht 从 32 翻倍; K:3487 一段,RTABLE/diter 不计)。
  est 梯在 R1/R1V2 的 off.1 件上逐行复现 bkid(bin_rule_check.py: 290,895 行同,0 行不同)。
"""
import math
EST_EDGES = {4: (172, 341), 5: (342, 683), 7: (1366, 2731), 8: (2732, 8191), 9: (8193, 16374)}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
HTS = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
ALEN = [32, 128, 512, 2048]
SLOT_H = {4: 132*14, 5: 132*6, 7: 132*3, 8: 132*2, 9: 132*1}
SLOT_B = {4: 132*16, 5: 132*8, 7: 132*4, 8: 132*2, 9: 132*2}
def ladder(e):
    if e > 16384: return 13
    t = int(e * 1.5) if e <= 4096 else int(e)
    ht, bi = 32, 0
    while ht < t and ht < 16384: ht <<= 1; bi += 1
    return bi
def uni(P, L, k):               # k 个 L-子集(取自 P 个位置)的并集期望大小
    if k <= 0 or P <= 0: return 0.0
    return P * (1 - (1 - min(L / P, 1.0)) ** k)
def est_of(d, flop): return min(1.8 * d, flop)
def cells():
    C = []
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5))
        for dup in (1.5, 4, 16, 64):
            for sr, ts in ((0.5, 'h'), (0.98, 'e')):
                flop = int(est_t * dup); w = int(BMW[b] * 32 * sr); P = int(est_t / 1.8)
                for al in ALEN:
                    L = flop // al
                    if 4 <= L <= P:
                        C.append((f"R_b{b}d{dup:g}{ts}", b, al, L, w, P, 8192, None, True)); break
    for b in (7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        for r in (1, 1.5, 2, 3, 5, 8):
            flop = int(HTS[b] * r); w = int(BMW[b] * 32 * 0.5)
            for al in ALEN:
                L = flop // al
                if 4 <= L <= P:
                    C.append((f"Q_b{b}r{r:g}", b, al, L, w, P, 8192, None, True)); break
    lo, hi = EST_EDGES[8]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
    flop = int(est_t * 16); w = int(BMW[8] * 32 * 0.5); al = 512; L = flop // al
    C += [("P0_b8", 8, al, L, w, P, 8192, None, True),
          ("P1_b8", 8, al, L, w, P, 8192, (L * 4, 4096), True),
          ("P2_b8", 8, al, L, w, P, 8192, (L * 4, 4096), False)]
    for b in (4, 5, 7, 8, 9):
        lo, hi = EST_EDGES[b]; est_t = int(round((lo * hi) ** 0.5)); P = int(est_t / 1.8)
        flop = int(est_t * 16); w = int(BMW[b] * 32 * 0.5)
        for al in ALEN:
            L = flop // al
            if 4 <= L <= P:
                for nr, tn in ((512, 's'), (32768, 'l')):
                    C.append((f"S_b{b}{tn}", b, al, L, w, P, nr, None, True))
                break
    return C
def analyse(tag, b, al, L, w, P, naggr, extra, xpool):
    h = max(2 * al, 1024)
    nx, Lh = (extra[1], extra[0]) if extra else (0, 0)
    ph, px = h / w, nx / w
    pa = max(0, min(naggr, w - h - nx)) / w
    # 靶行
    t_flop = al * L; t_d = uni(P, L, al); t_est = est_of(t_d, t_flop)
    # 重行
    def as_target(Lrow):
        k1, k2, k3 = Lrow * ph, Lrow * px, Lrow * pa
        fl = k1 * L + k2 * Lh + k3 * al
        d = uni(P, L, k1) + (uni(P, Lh, k2) if xpool else uni(w, Lh, k2)) + uni(h, al, k3)
        return fl, est_of(d, fl)
    h_flop, h_est = as_target(L)
    x = as_target(Lh) if extra else None
    return dict(tag=tag, b=b, al=al, L=L, w=w, P=P, naggr=naggr, h=h,
                t_flop=t_flop, t_est=t_est, t_bin=ladder(t_est), t_fht=t_flop / HTS[b],
                h_flop=h_flop, h_est=h_est, h_bin=ladder(h_est),
                x=(nx, Lh, x[0], x[1], ladder(x[1])) if x else None)
def main():
    C = cells()
    print(f'格数 {len(C)}(R {sum(c[0][0]=="R" for c in C)} / Q {sum(c[0][0]=="Q" for c in C)} / P {sum(c[0][0]=="P" for c in C)} / S {sum(c[0][0]=="S" for c in C)}) x 2 种子 = {2*len(C)}')
    R = [analyse(*c) for c in C]
    print('各轴取到的水平:')
    print('  span/位图预算: 0.5, 0.98(代码 101 行;没有 1/8)')
    for b in (4, 5, 7, 8, 9):
        rb = [r for r in R if r['b'] == b]
        print(f'  bin{b}: 靶行 est 期望 {sorted(set(round(r["t_est"]) for r in rb))}; a_len {sorted(set(r["al"] for r in rb))};'
              f' (dup档→a_len) {sorted(set((r["tag"].split("d")[1][:-1], r["al"]) for r in rb if r["tag"][0]=="R"))}')
    print('\n靶行落点不等于目标 bin 的格:', [(r['tag'], r['t_bin'], round(r['t_est'])) for r in R if r['t_bin'] != r['b']])
    print('\n逐格(靶行 | 1024 行重行自己作为 A 行的期望落点):')
    print(f'{"tag":12} {"a_len":>5} {"L":>5} {"naggr":>6} | {"flop":>7} {"est":>6} bin {"f/HT":>5} | 重行 {"flop":>8} {"est":>7} bin | 同 bin 发射行数(靶+重) 哈希槽/两遍式槽')
    same = 0
    for r in R:
        sb = r['h_bin'] == r['t_bin']
        same += sb
        n_em = r['naggr'] + (r['h'] if sb else 0) + (r['x'][0] if (r['x'] and r['x'][4] == r['t_bin']) else 0)
        xs = f" | 另一批 {r['x'][0]} 行 a_len {r['x'][1]} flop {r['x'][2]:.0f} est {r['x'][3]:.0f} bin {r['x'][4]}" if r['x'] else ''
        print(f'{r["tag"]:12} {r["al"]:5d} {r["L"]:5d} {r["naggr"]:6d} | {r["t_flop"]:7d} {r["t_est"]:6.0f} {r["t_bin"]:3d} {r["t_fht"]:5.2f} |'
              f'      {r["h_flop"]:8.0f} {r["h_est"]:7.0f} {r["h_bin"]:3d} | {n_em:6d}  {SLOT_H[r["b"]]}/{SLOT_B[r["b"]]}{xs}')
    print(f'\n重行与靶行同 bin 的格: {same}/{len(R)}')
    # 混合阵(build_multi):第 2 格聚合行的列号没有加行偏移,指向 [0,h) = 第 1 格的重行
    print('\n混合阵 build_multi(第 2 格聚合行实际乘的是第 1 格的重行;indptr 起点是 1):')
    EST = {b: int(round(lo * hi) ** .5) for b, (lo, hi) in EST_EDGES.items()}
    Pm = {b: int(EST[b] / 1.8) for b in EST}
    def cell(b, dup=16, sr=.5):
        flop = int(EST[b] * dup); w = int(BMW[b] * 32 * sr)
        for al in ALEN:
            L = flop // al
            if 4 <= L <= Pm[b]: return (b, al, L, w, Pm[b])
    specs = {'MX1_b4b8': [cell(4), cell(8)], 'MX2_b7b9': [cell(7), cell(9)], 'MX3_b5b8': [cell(5, sr=.98), cell(8, dup=64)],
             'MX4_split': [(8, 512, int(HTS[8] * 0.9 / 512), 65536, Pm[8]), (8, 512, int(HTS[8] * 4.7 / 512), 65536, Pm[8])]}
    for tag, cs in specs.items():
        b1, al1, L1, w1, P1 = cs[0]
        for j, (b, al, L, w, P) in enumerate(cs):
            want_flop = al * L; want_est = est_of(uni(P, L, al), want_flop)
            got_flop = al * L1; got_est = est_of(uni(P1, L1, al), got_flop)    # 实际乘第 1 格的重行
            print(f'  {tag} 第{j+1}格: 设计 bin{b} a_len {al} flop {want_flop} est {want_est:.0f} (f/HT {want_flop/HTS[b]:.2f})'
                  f' -> 按代码 flop {got_flop} est {got_est:.0f} bin {ladder(got_est)} (f/HT(bin8) {got_flop/8192:.2f});'
                  f' 行内重复列概率约 {(al-1)/max(2*al,1024):.2f}')
main()
