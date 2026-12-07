#!/usr/bin/env python3
"""n4_table.py —— qa-025 N4 表(答六 §五.4):逐行门劈 vs 整 bin 裁决,三臂实测的发射时长对账。

裁决候选(只取三臂实测过的,答六:'按模型劈'没有周期,不出):
  全哈希 = off 臂该 bin 的 hash 发射(12 热轮中位);
  全两遍式 = nogate 臂该 bin 的 bm2 发射;
  按门劈 = def 臂该 bin 的发射之和(hash 腿 + bm2 腿)。
输入:n1_launches.csv + mx_launches.csv;n1_predict_launch.csv + mx_predict.csv(归 bin 用 grid)。
输出:compare/batch437/n4_table.csv + stdout 汇总。A/A 底噪:同臂两循环 |ln| 中位 ~0.0035(答六)。
用法:python3 -I tools/costmodel/n4_table.py [repo_root=.]
"""
import collections, csv, sys

BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}


def clusters(root, launches_csv, pred_pairs):
    """pred_pairs: {(mat,arm,bin,kern): grid};返回 {(mat,arm,bin,kern): 中位时长 µs}。"""
    preds = {}
    for pc in pred_pairs:
        for r in csv.DictReader(open(f'{root}/compare/batch437/{pc}')):
            preds[(r['mat'].replace('synv3_', ''), r['arm'], int(r['bin']), r['kern'])] = int(r['grid'])
    P = collections.defaultdict(list)
    for r in csv.DictReader(open(f'{root}/compare/batch437/{launches_csv}')):
        P[(r['mat'].replace('synv3_', ''), r['arm'], int(r['cyc']))].append(r)
    C = collections.defaultdict(list)
    import statistics as st
    for (m, a, c), v in P.items():
        v.sort(key=lambda r: int(r['start_ns']))
        n = len(v) // 7
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] not in KNAME:
                    continue
                k0 = (m, a, r['name'], int(r['grid']), int(r['block']))
                C[k0 + (seen[k0],)].append(int(r['dur_ns']) / 1e3)
                seen[k0] += 1
    out = {}
    for (m, a, name, grid, blk, j), ds in C.items():
        if len(ds) != 12:
            continue
        kern = KNAME[name]
        cand = [b for b in BW2BINS.get(blk, ())
                if preds.get((m, a, b, kern)) == grid]
        if len(cand) == 1:
            out[(m, a, cand[0], kern)] = st.median(ds)
    return out


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    n1 = clusters(root, 'n1_launches.csv', ['n1_predict_launch.csv'])
    mx = clusters(root, 'mx_launches.csv', ['mx_predict.csv'])
    D = {**n1, **mx}
    src = {}
    D_ = {}
    for k, v in n1.items():
        D_[k] = v; src[k] = 'N1'
    for k, v in mx.items():
        D_[k] = v; src[k] = 'MX'
    rows = []
    for (m, a, b, kern) in sorted(set(D_)):
        if a != 'off' or kern != 'hash':
            continue
        ho = D_.get((m, 'off', b, 'hash'))
        gn = D_.get((m, 'nogate', b, 'bm2'))
        dh = D_.get((m, 'def', b, 'hash'))
        db = D_.get((m, 'def', b, 'bm2'))
        if not ho or not gn:
            continue
        split = (dh or 0) + (db or 0)
        best = min(('全哈希', ho), ('全两遍式', gn), ('按门劈', split), key=lambda x: x[1])
        rows.append(dict(mat=m, src=src[(m, 'off', b, 'hash')], bin=b,
                         hash_us=round(ho, 1), bm2_us=round(gn, 1), split_us=round(split, 1),
                         split_vs_best=round(split / best[1], 4), winner=best[0],
                         split_margin=round(min(ho, gn) / split, 4) if split < min(ho, gn) else '',
                         bm2_hash=round(gn / ho, 4)))
    with open(f'{root}/compare/batch437/n4_table.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'{len(rows)} 个 (阵,bin) 三臂实测对账 → compare/batch437/n4_table.csv')
    cnt = collections.Counter(r['winner'] for r in rows)
    print('裁决胜出分布:', dict(cnt))
    for s in ('N1', 'MX'):
        xs = [r for r in rows if r['src'] == s]
        if not xs:
            continue
        print(f'-- {s}:{len(xs)} 个 (阵,bin)')
        for r in xs:
            print(f"   {r['mat']:<13} b{r['bin']}:全哈希 {r['hash_us']:>9.1f} / "
                  f"全两遍式 {r['bm2_us']:>9.1f} / 门劈 {r['split_us']:>9.1f} → {r['winner']}"
                  + (f"(次优÷劈 {r['split_margin']:.3f})" if r['split_margin'] else ""))
    wins = [r for r in rows if r['winner'] == '按门劈']
    if wins:
        import statistics as st
        print(f"门劈胜出 {len(wins)} 个,margin(次优÷劈)范围 "
              f"{min(r['split_margin'] for r in wins):.3f}-{max(r['split_margin'] for r in wins):.3f}")


if __name__ == '__main__':
    main()
