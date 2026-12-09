#!/usr/bin/env python3
"""hbat_rt_judge.py —— H 批 .rt 行周期不变判定(对 h1check/n2hot/r1 基线)。
线(H1 先例):bkid 逐行相同 + 逐 bin Σ周期 |ln| ≤ 0.03。
"""
import glob, gzip, os, sys

M = (1 << 63) - 1
BASES = ['reference/h1check', 'reference/n2hot', 'reference/r1', 'reference/n1/rt']
MAT = 'off.1'


def load(p):
    rows = []
    op = gzip.open if p.endswith('.gz') else open
    with op(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            rows.append((int(q[8]), int(q[5]), int(q[6]) & M))
    return rows


def main():
    W = '/tmp/hbat/rt'
    bad = 0
    print(f'{"阵":<12}{"行数":>7}{"bkid":>6}{"最差bin |ln|":>12}{"总体|ln|":>9}  判')
    for p in sorted(glob.glob(f'{W}/*.off.1.rt')):
        m = os.path.basename(p).split('.')[0]
        base = None
        for d in BASES:
            for ext in ('.rt.gz', '.rt'):
                if os.path.exists(f'{d}/{m}.{MAT}{ext}'):
                    base = f'{d}/{m}.{MAT}{ext}'
                    break
            if base:
                break
        if not base:
            print(f'{m:<12}-      -     -          -        无基线')
            continue
        new = load(p)
        old = load(base)
        if len(new) != len(old):
            print(f'{m:<12}{len(new):>7}  行数不符(基线 {len(old)})✗')
            bad += 1
            continue
        bkid_same = all(a[0] == b[0] for a, b in zip(new, old))
        from collections import defaultdict
        sn, so = defaultdict(int), defaultdict(int)
        for a in new:
            sn[a[0]] += a[2]
        for b in old:
            so[b[0]] += b[2]
        worst = 0.0
        for bk in sn:
            if so.get(bk, 0) > 0 and sn[bk] > 0:
                import math
                worst = max(worst, abs(math.log(sn[bk] / so[bk])))
        import math
        tot = abs(math.log(sum(r[2] for r in new) / max(sum(r[2] for r in old), 1)))
        ok = bkid_same and worst <= 0.03
        if not ok:
            bad += 1
        print(f'{m:<12}{len(new):>7}{"同" if bkid_same else "✗":>6}{worst:>12.4f}{tot:>9.4f}  {"✓" if ok else "✗"}')
    print(f'\n{"全绿" if bad == 0 else f"{bad} 阵异常"}(线:bkid 同 + 逐 bin Σ|ln|≤0.03)')


if __name__ == '__main__':
    main()
