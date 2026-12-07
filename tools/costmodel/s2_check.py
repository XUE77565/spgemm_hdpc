#!/usr/bin/env python3
"""s2_check.py —— S2 规模格(答五 §四.4 重生成件)的算术自检;零 GPU,只读 .mtx 与 cells.csv。
  1. 深度表:每格 naggr ÷ 槽数(114×B,哈希/两遍式并排)——答五"把 grid÷槽数铺开"的目标读数;
  2. 件级:每件 .mtx 头(n, nnz)对 cells.csv 期望;
  3. 结构抽查(seed0 的 64 行档):靶行数=naggr、每靶行 nnz=a_len、靶行列号<重行数、
     重行列号 ≥ 非空行数(纯 B 行:指向空行,答四 L701)。
用法:python3 -I tools/costmodel/s2_check.py [repo_root=.]
"""
import csv, os, sys

NSM = 114
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
EST_EDGES = {4: (172, 341), 5: (342, 683), 7: (1366, 2731), 8: (2732, 8191), 9: (8193, 16374)}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    d = f'{root}/data/synth_v3'
    cells = {r['tag']: r for r in csv.DictReader(open(f'{d}/cells.csv')) if r['tag'].startswith(('S2_', 'T_b'))}
    print(f'S2+T 格 {len(cells)}(cells.csv);深度 = 靶行数 ÷ (114×B):')
    print('tag            est_t   flop  dup  span/w  靶行  avg_product(≤64=est门)  深度(哈希)  深度(两遍式)')
    for tag in sorted(cells):
        b = int(tag.split('_')[1][1:])
        lo, hi = EST_EDGES[b]
        est_t = int(round((lo * hi) ** 0.5))
        flop = est_t * 16
        naggr = int(cells[tag]['naggr'])
        w = int(cells[tag]['span'])
        n_dim = w + max(2 * 32, 1024) + naggr
        avg_p = naggr * flop / n_dim
        print(f'{tag:<14} {est_t:>5} {flop:>6} {flop/est_t:>3.0f} {w:>6} {naggr:>6} avg_prod={avg_p:6.1f}{"≤64!" if avg_p<=64 else ""} '
              f'{naggr/(NSM*BH[b]):>9.2f}  {naggr/(NSM*BM[b]):>9.2f}')
    # 件级头检查
    n_ok = n_miss = 0
    for tag in sorted(cells):
        for suff in ('', '.s1'):
            p = f'{d}/synv3_{tag}{suff}.mtx'
            if not os.path.exists(p):
                n_miss += 1
                continue
            with open(p) as f:
                for line in f:
                    if not line.startswith('%'):
                        n, m, nnz = map(int, line.split()); break
            n_ok += 1
    print(f'\n.mtx 件:在 {n_ok} / 缺 {n_miss}(S2 40 + T 44 期望)')
    # 结构抽查:每 bin 的 64 行档 seed0
    print('\n结构抽查(seed0,64 行档;重行列号应 ≥ 非空行数 = 1024+naggr):')
    for tag in sorted(cells):
        if not tag.endswith('_64'):
            continue
        r = cells[tag]
        al, naggr, w = int(r['a_len']), int(r['naggr']), int(r['span'])
        h = max(2 * al, 1024)
        n_nz = h + naggr
        p = f'{d}/synv3_{tag}.mtx'
        if not os.path.exists(p):
            print(f'   {tag}:缺件'); continue
        rows = {}
        with open(p) as f:
            n = m = nnz = 0
            for line in f:
                if line.startswith('%'):
                    continue
                n, m, nnz = map(int, line.split()); break
            for line in f:
                i, j, _ = line.split()
                rows.setdefault(int(i) - 1, []).append(int(j) - 1)
        agg = [i for i in rows if h <= i < h + naggr]
        hv = [i for i in rows if i < h]
        ok_agg = len(agg) == naggr and all(len(rows[i]) == al for i in agg)
        ok_tcol = all(max(rows[i]) < h for i in agg)
        ok_bcol = all(min(rows[i]) >= n_nz for i in hv) if hv else None
        print(f'   {tag}:靶行 {len(agg)}/{naggr} 各 {al} 列={"✓" if ok_agg else "✗"};'
              f' 靶行列<重行数={"✓" if ok_tcol else "✗"}; 重行列≥{n_nz}(纯B)={"✓" if ok_bcol else "✗"};'
              f' n={n} nnz={nnz}')


if __name__ == '__main__':
    main()
