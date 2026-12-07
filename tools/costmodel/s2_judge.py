#!/usr/bin/env python3
"""s2_judge.py —— qa-025 S2+T 读数(答六§五.2/答七§五.3 的读数规格;读数件,报外部模型审)。

分档(答七§五.3):深度 ≥2 再拆 2–4 与 ≥4 两列,线压在整档(≥2)中位上;哈希/两遍式分开;
自检1 标注;下界起作用的发射单列;过渡区格逐格解尾项系数 κ̂ = [(时长−T0)·f − Σc÷槽数] ÷ max c;
旧 S 对 S2 的靶行周期对照(同臂,靶行=聚合行;旧 S .rt 在 /tmp/v3,重行旧语义)。
输入:s2_predict.csv(预测表 B 为正式,SMEM 只核)、/tmp/s2col/sqlite、/tmp/s2col/rt、/tmp/v3。
口径(答九§三):nsys 的 cyc2=seed1 成立;.rt 的 rep2 实为 seed0 第 2 遍(首链 39f158a 两遍都读 seed0,
ac3ee36 后 rt 段见文件即跳过未补采)——故 .s1 行=seed0 周期对 seed1 时长,读数按末位分两列,.s0 为正式。
用法:python3 -I tools/costmodel/s2_judge.py [repo_root=.]
"""
import collections, csv, glob, math, os, statistics as st, sys

NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
MASK = (1 << 63) - 1
LINE = 0.10


def collapsed_mats(root='.'):
    """est=flop 门(答九§四):K:5726 avg_product(总flop÷n)≤64 → 整阵 est=flop 不跑 MinHash。
    由 cells.csv 算:n = span + max(2·a_len,1024) + naggr(pure_b 列域);总 flop = naggr·a_len·L。"""
    import csv as _csv
    out = set()
    try:
        cells = _csv.DictReader(open(f'{root}/data/synth_v3/cells.csv'))
    except FileNotFoundError:
        return out
    for r in cells:
        if not r['tag'].startswith(('S2_', 'T_b')):
            continue
        al, L, w, naggr = int(r['a_len']), int(r['L']), int(r['span']), int(r['naggr'])
        n = w + max(2 * al, 1024) + naggr
        if naggr * al * L / n <= 64:
            out.add(f"synv3_{r['tag']}")
    return out


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def load_rt(p):
    import gzip
    op = gzip.open if p.endswith('.gz') else open
    out = []
    for line in op(p, 'rt'):
        q = line.split()
        if len(q) < 9:
            continue
        c = int(q[6])
        out.append((int(q[8]), c >> 63, c & MASK))
    return out


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    pred = {}
    for r in csv.DictReader(open(f'{root}/compare/batch437/s2_predict.csv')):
        for k in ('bin', 'n', 'grid', 'Sc', 'MXc'):
            r[k] = int(r[k])
        r['B_own'] = int(r['B_own']) if r['B_own'] else None
        for k in ('That_post_norm_us', 'That_post_raw_us'):
            r[k] = float(r[k]) if r[k] else None
        pred[(r['mat'], r['arm'], r['bin'], r['kern'])] = r

    # 簇与归 bin
    import sqlite3
    C = collections.defaultdict(list)
    for f in sorted(glob.glob('/tmp/s2col/sqlite/*.sqlite')):
        m, a, c = os.path.basename(f)[:-7].rsplit('.', 2)
        db = sqlite3.connect(f)
        strs = dict(db.execute('SELECT id, value FROM StringIds'))
        rows = sorted(db.execute('SELECT start,end,shortName,gridX,blockX FROM CUPTI_ACTIVITY_KIND_KERNEL'), key=lambda r: r[0])
        db.close()
        n = len(rows) // 7
        seed = 's0' if c == '1' else 's1'       # 文件名 cyc=种子(cyc1=seed0,cyc2=seed1);弃首轮后全取
        for r in rows[n:]:
            nm = strs.get(r[2], str(r[2]))
            if nm not in KNAME:
                continue
            C[(f'{m}.{seed}', a, nm, int(r[3]), int(r[4]))].append((int(r[1]) - int(r[0])) / 1e3)
    COLL = collapsed_mats(root)
    A = []
    for (m, a, name, grid, blk), ds in sorted(C.items()):
        kern = KNAME[name]
        cand = [b for b in BW2BINS.get(blk, ())
                if (m, a, b, kern) in pred and pred[(m, a, b, kern)]['grid'] == grid]
        if len(cand) != 1 or len(ds) != 6:
            continue
        cl_coll = m.rsplit('.', 1)[0] in COLL
        pr = pred[(m, a, cand[0], kern)]
        ds2 = sorted(ds)                     # 已是 µs(簇循环里除过 1e3)
        med_u = st.median(ds2)
        A.append(dict(mat=m, arm=a, kern=kern, bin=cand[0], grid=grid, dur=med_u, coll=cl_coll,
                      sfx=m.rsplit('.', 1)[1],
                      spread=(ds2[-1] - ds2[0]) / med_u,
                      ok1=(ds2[-1] - ds2[0]) / med_u <= 0.05 and med_u >= 50, pr=pr,
                      floor_hit=(pr['Sc'] / (NSM * pr['B_own']) + KAP * pr['MXc'] < pr['MXc']) if pr['B_own'] else None))
    print(f'== 归 bin:簇 {len(C)},唯一归上 {len(A)}')

    # 分档读数
    print(f'\n== 逐发射 |ln(T̂÷时长)|(事后式含下界;预测表 B 为正式)分档,线 {LINE} 压在深度≥2 整档中位:')
    def band(kern, sel, tag, pool):
        v = [math.log(cl['pr']['That_post_norm_us'] / cl['dur']) for cl in pool
             if cl['kern'] == kern and cl['pr']['That_post_norm_us'] and sel(cl['grid'] / (NSM * cl['pr']['B_own']))]
        if v:
            print(f'   {kern:4s} {tag}:n={len(v)} ln 中位 {st.median(v):+.4f}、|ln| 中位 {st.median(map(abs, v)):.4f}、'
                  f'超线 {sum(abs(x) > LINE for x in v)}')
        return v
    Ain = [cl for cl in A if not cl['coll']]        # 正式口径:不含塌陷格(答十§一)
    Aall = A
    print('   —— 不含塌陷格(avg_product>64;正式):五行分档 × 两核')
    for kern in ('hash', 'bm2'):
        band(kern, lambda d: d >= 2, '深度≥2(整档,压线)', Ain)
        band(kern, lambda d: 2 <= d < 4 and abs(d - round(d)) < .01, '  2–4 整数倍深度', Ain)
        band(kern, lambda d: 2 <= d < 4 and abs(d - round(d)) >= .01, '  2–4 非整数倍深度', Ain)
        band(kern, lambda d: d >= 4, '  ≥4', Ain)
        band(kern, lambda d: 1 < d < 2, '过渡区 1–2(单列)', Ain)
        band(kern, lambda d: d <= 1, '≤1(单列)', Ain)
    print('   —— 含塌陷格(并排):')
    for kern in ('hash', 'bm2'):
        band(kern, lambda d: d >= 2, '深度≥2(整档)', Aall)
    print('   —— 按末位分两列(答九§三;.s0=同阵=正式;.s1=seed0 周期对 seed1 时长):')
    for sfx, note in (('s0', '正式'), ('s1', 'seed0周期/seed1时长')):
        Ain2 = [cl for cl in Ain if cl['sfx'] == sfx]
        for kern in ('hash', 'bm2'):
            band(kern, lambda d: d >= 2, f'深度≥2 [{sfx}·{note}]', Ain2)
        band(kern, lambda d: 2 <= d < 4 and abs(d - round(d)) < .01, '  2–4 整数倍深度', Ain)
        band(kern, lambda d: 2 <= d < 4 and abs(d - round(d)) >= .01, '  2–4 非整数倍深度', Ain)
        band(kern, lambda d: d >= 4, '  ≥4', Ain)
        band(kern, lambda d: 1 < d < 2, '过渡区 1–2(单列)', Ain)
        band(kern, lambda d: d <= 1, '≤1(单列)', Ain)
    # 种子对:同(格,臂)两种子 ln 差的中位
    pair = collections.defaultdict(list)
    for cl in Ain:                                      # 正式=不含塌陷(答十)
        if cl['pr']['That_post_norm_us']:
            pair[(cl['mat'].rsplit('.', 1)[0], cl['arm'], cl['kern'], cl['bin'],
                  round(cl['grid'] / (NSM * cl['pr']['B_own']), 2))].append(
                math.log(cl['pr']['That_post_norm_us'] / cl['dur']))
    ds_ = [abs(v[0] - v[1]) for v in pair.values() if len(v) == 2]
    if ds_:
        print(f'   两件之差(不含塌陷,正式;同格同臂 .s0/.s1 两 ln 之差)|Δ| 中位 {st.median(ds_):.4f}(n={len(ds_)})'
              f'——答九拆解:T̂ 之比 0.002,时长之比 0.013/最大 0.100,差主要在时长(两种子本就不同阵)')
    fh_in = [cl for cl in Ain if cl['floor_hit']]
    print(f'   下界:grid≤槽数支 不含塌陷 {len(fh_in)} 个(正式)/含 {sum(1 for cl in A if cl["floor_hit"])}(并排);'
          f'grid>槽数且下界起作用 {sum(1 for cl in A if cl["floor_hit"] and cl["grid"] > NSM*cl["pr"]["B_own"])} 个(=答八"仍未验"支,S2 上 0)')
    fh = fh_in
    print(f'   下界起作用的发射 {len(fh)} 个(单列):'
          + (';'.join(f"{c['mat']}/{c['arm']}/{c['kern']}/b{c['bin']} {math.log(c['pr']['That_post_norm_us']/c['dur']):+.3f}" for c in fh) if fh else ''))
    nok1 = [cl for cl in A if not cl['ok1'] and cl['dur'] >= 50]
    print(f'   自检1超线 {len(nok1)} 个:' + ';'.join(f"{c['mat']}/{c['arm']}/{c['kern']}/b{c['bin']} {c['spread']*100:.1f}%" for c in nok1))

    # 过渡区逐格 κ 解
    print('\n== 过渡区格(1<深度≤4)逐格 κ̂ = [(时长−T0)·f − Σc÷槽数] ÷ max c(答七§五.3;系数出数后不动):')
    kvs = []

    by_depth = collections.defaultdict(list)
    for cl in Ain:                                     # κ̂ 正式=不含塌陷(答十§一)
        pr = cl['pr']
        if not pr['B_own'] or cl['grid'] <= NSM * pr['B_own']:
            continue
        d = cl['grid'] / (NSM * pr['B_own'])
        if d > 4:
            continue
        kap = ((cl['dur'] - T0) * F0 * 1e3 - pr['Sc'] / (NSM * pr['B_own'])) / pr['MXc']
        by_depth[round(d, 2)].append(kap)
    for d in sorted(by_depth):
        v = by_depth[d]
        print(f'   深度 {d:>4}:n={len(v):>3} κ̂ 中位 {st.median(v):+.3f}(范围 {min(v):+.3f}~{max(v):+.3f})')
    allk = [k for v in by_depth.values() for k in v]
    if allk:
        print(f'   合计 n={len(allk)} κ̂ 中位 {st.median(allk):+.3f};表述照答八:1.25/1.5 倍槽数上与 0.5 相符,整数倍上偏低')

    # 旧 S 对 S2 靶行周期对照(同臂;靶行 = 聚合行,bin 内 Σ周期÷行数)
    print('   [出处] COMMIT=timed-confirm428-527-g97079b9-dirty(12-04 20:28,无 SHA 字段;答十二:不重编,仅诊断)')
    print('\n== 旧 S(重行旧语义,/tmp/v3)对 S2(纯 B 行)靶行平均周期对照(同臂 off):')
    def tgt_cycles(path, lo=None):
        rows = load_rt(path)
        if lo is not None:                     # 旧 S:靶行 = 行号 [1024, 1024+512)(h=max(2·a_len,1024))
            rows = rows[lo:lo + 512]
        cs = [c for bk, k, c in rows if c > 0]
        return sum(cs) / max(1, len(cs)), len(cs)
    for b in (5, 7, 8, 9):        # bin4 撤(S2_b4_512 是塌陷格,答八§一)
        old_p = f'{root}/reference/s2/old_S/synv3_S_b{b}s.off.1.rt.gz'
        new_p = f'{root}/reference/s2/synv3_S2_b{b}_512.off.1.rt.gz'
        if os.path.exists(old_p) and os.path.exists(new_p):
            o_, on = tgt_cycles(old_p, 1024)
            n_, nn = tgt_cycles(new_p)
            print(f'   bin{b}:旧S 靶行{n_ and ""}{o_:.0f} cyc/行(n={on}) 对 S2_512(纯B) {n_:.0f} cyc/行(n={nn}),比 {o_/n_:.3f}')


if __name__ == '__main__':
    main()
