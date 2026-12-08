#!/usr/bin/env python3
"""n2f4_judge.py —— 4 流读数判定(FX 帽进 N8 的数据前置;答十二§三/答十五)。
读数:逐阵 def÷nogate(与 off÷nogate 并排)的 4 流 accumulate 热轮中位比;分两组——
  同组成(def 与 nogate 发射腿相同→噪声带) vs 劈开(离线门:fits 合格但被 FX 帽挡→FX 帽的价钱)。
线:劈开组超出同组成组噪声带(|ln| 中位+范围)→ FX 帽门进 N8 配对计时。
输入:/tmp/n2f4/logs/*.log;reference/r1/*.rt.gz(离线门分类)。
"""
import math, os, re, sys, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n3_eval import HTS, FX, fits_src, load_rt, legacy_bins

def acc_med(path):
    acc = [float(x) for x in re.findall(r'\[hash-prof\] accumulate\s+([\d.]+) ms', open(path, errors='replace').read())]
    return st.median(acc[1:]) if len(acc) > 1 else None

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rt = f'{root}/reference/r1'
    dense = set(open(f'{rt}/dense13.txt').read().split())
    mats = [l.strip() for l in open(f'{rt}/r1_mats.txt') if l.strip() not in dense]
    same, split, rows = [], [], []
    for m in mats:
        med = {}
        for arm in ('off', 'def', 'nogate'):
            ps = [acc_med(f'/tmp/n2f4/logs/{m}.{arm}.p{p}.log') for p in (1, 2)]
            ps = [x for x in ps if x]
            if len(ps) == 2:
                med[arm] = (ps[0] + ps[1]) / 2
        if not all(k in med for k in ('off', 'def', 'nogate')):
            continue
        # 劈开分类:任一 bin 存在 fits 合格但被 FX 帽挡的行
        try:
            O = load_rt(f'{rt}/{m}.off.1.rt.gz')
        except FileNotFoundError:
            continue
        leg = legacy_bins(O)
        is_split = False
        for b in HTS:
            for bk, fl, sp, k, c in O:
                if bk == b and fits_src(sp, b) and b not in leg and fl * 100 > FX[b] * HTS[b]:
                    is_split = True; break
            if is_split: break
        dn = math.log(med['def'] / med['nogate'])
        on = math.log(med['off'] / med['nogate'])
        (split if is_split else same).append((m, dn, on))
        rows.append((m, '劈开' if is_split else '同组成', med['off'], med['def'], med['nogate'], dn, on))
    print(f'4 流读数:{len(rows)} 阵(同组成 {len(same)} / 劈开 {len(split)})')
    for lab, grp in (('同组成(噪声带)', same), ('劈开(FX 帽的价钱)', split)):
        if not grp: continue
        dn = [x[1] for x in grp]
        print(f'  {lab}:def÷nogate |ln| 中位 {st.median(map(abs, dn)):.4f},ln 中位 {st.median(dn):+.4f},范围 {min(dn):+.3f}~{max(dn):+.3f}')
    print('  劈开组逐阵:')
    for m, dn, on in sorted(split, key=lambda x: -x[1]):
        print(f'    {m:<16} def÷nogate {math.exp(dn):.3f}  off÷nogate {math.exp(on):.3f}')
    band = st.median(map(abs, (x[1] for x in same))) if same else float('nan')
    over = sum(abs(x[1]) > max(3 * band, 0.05) for x in split)
    print(f'  判定:劈开组超同组成带(3×{band:.4f})的 {over}/{len(split)} 阵'
          f'——{"超出,FX 帽门进 N8 配对计时" if over and over >= len(split) * 0.6 else "待裁"}')

if __name__ == '__main__':
    main()
