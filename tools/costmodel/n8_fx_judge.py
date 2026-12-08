#!/usr/bin/env python3
"""n8_fx_judge.py —— N8 FX 帽配对计时判定。
线:nogate÷def 逐阵 accumulate 热轮中位比;A/A=同臂两进程差;赢≥80% 才翻(答十二§三)。
分组:劈开 19 阵(4流超带) vs 同组成 5 对照(噪声带)。
"""
import math, os, re, statistics as st, sys
def acc_med(p):
    acc = [float(x) for x in re.findall(r'\[hash-prof\] accumulate\s+([\d.]+) ms', open(p, errors='replace').read())]
    return st.median(acc[1:]) if len(acc) > 1 else None
SPLIT = {'cavity10','cavity13','cavity14','cavity17','cavity20','cavity21','cavity24','cavity25',
         'memplus','bcsstk38','bcsstm36','G63','ex20','ex31','vibrobox','G58','graham1','meg4','circuit_3'}
CTRL = {'af23560','crystm02','synv2_N2','synv2_N5','synv2_N3'}
def main():
    split_r, ctrl_r, rows = [], [], []
    for m in sorted(SPLIT | CTRL):
        med = {}
        for arm in ('def', 'nogate'):
            ps = [acc_med(f'/tmp/n8fx/logs/{m}.{arm}.p{p}.log') for p in (1, 2)]
            ps = [x for x in ps if x]
            if len(ps) == 2: med[arm] = (ps[0] + ps[1]) / 2
            # A/A
            if len(ps) == 2:
                med[f'{arm}_aa'] = abs(math.log(ps[0] / ps[1]))
        if 'def' not in med or 'nogate' not in med: continue
        r = math.log(med['nogate'] / med['def'])   # <0 = nogate 快 = 刀赢
        grp = '劈开' if m in SPLIT else '对照'
        (split_r if grp == '劈开' else ctrl_r).append((m, r))
        aa = max(med.get('def_aa', 0), med.get('nogate_aa', 0))
        rows.append(dict(mat=m, grp=grp, def_ms=round(med['def'], 4), nogate_ms=round(med['nogate'], 4),
                         ln=round(r, 4), aa=round(aa, 4), win='刀赢' if r < -aa else ('平' if abs(r) <= aa else '现役赢')))
    import csv
    with open('compare/batch437/n8_fx_pair.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} 阵(劈开 {len(split_r)} / 对照 {len(ctrl_r)})')
    for lab, grp in (('劈开(刀的靶)', split_r), ('对照(噪声带)', ctrl_r)):
        if not grp: continue
        v = [x[1] for x in grp]
        print(f'  {lab}:ln 中位 {st.median(v):+.4f},|ln| 中位 {st.median(map(abs, v)):.4f},'
              f'范围 {min(v):+.3f}~{max(v):+.3f},刀赢 {sum(1 for x in v if x < 0)}/{len(v)}')
    wins = sum(1 for m, r in split_r if r < 0)
    total = len(split_r)
    print(f'\n判定:劈开阵刀赢 {wins}/{total}({wins/total:.0%}),线 ≥80% → '
          + ('过,可翻' if total and wins / total >= 0.8 else '不过'))
    for m, r in sorted(split_r, key=lambda x: x[1]):
        print(f'  {m:<16} ln {r:+.4f} ({"刀赢" if r < 0 else "现役赢"})')
if __name__ == '__main__': main()
