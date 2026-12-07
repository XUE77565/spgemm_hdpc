#!/usr/bin/env python3
"""s2_judge.py —— qa-025 S2+T 读数(答六§五.2/答七§五.3 的读数规格;读数件,报外部模型审)。

分档(答七§五.3):深度 ≥2 再拆 2–4 与 ≥4 两列,线压在整档(≥2)中位上;哈希/两遍式分开;
自检1 标注;下界起作用的发射单列;过渡区格逐格解尾项系数 κ̂ = [(时长−T0)·f − Σc÷槽数] ÷ max c;
旧 S 对 S2 的靶行周期对照(同臂,靶行=聚合行;旧 S .rt 在 /tmp/v3,重行旧语义)。
输入:s2_predict.csv(预测表 B 为正式,SMEM 只核)、/tmp/s2col/sqlite、/tmp/s2col/rt、/tmp/v3。
用法:python3 -I tools/costmodel/s2_judge.py [repo_root=.]
"""
import collections, csv, glob, math, os, statistics as st, sys

NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
MASK = (1 << 63) - 1
LINE = 0.10
BROKEN = {'synv3_S2_b4_64', 'synv3_S2_b4_512', 'synv3_S2_b5_64', 'synv3_S2_b7_64'}
# est 估计器塌陷格(靶行 est≈flop,总 flop∈[2^18,2^21] 窗口;详见序报⑤B)——读数排除,单列上报


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def load_rt(p):
    out = []
    for line in open(p):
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
    A = []
    for (m, a, name, grid, blk), ds in sorted(C.items()):
        kern = KNAME[name]
        cand = [b for b in BW2BINS.get(blk, ())
                if (m, a, b, kern) in pred and pred[(m, a, b, kern)]['grid'] == grid]
        if len(cand) != 1 or len(ds) != 6 or m.rsplit('.', 1)[0] in BROKEN:
            continue
        pr = pred[(m, a, cand[0], kern)]
        ds2 = sorted(ds)                     # 已是 µs(簇循环里除过 1e3)
        med_u = st.median(ds2)
        A.append(dict(mat=m, arm=a, kern=kern, bin=cand[0], grid=grid, dur=med_u,
                      spread=(ds2[-1] - ds2[0]) / med_u,
                      ok1=(ds2[-1] - ds2[0]) / med_u <= 0.05 and med_u >= 50, pr=pr,
                      floor_hit=(pr['Sc'] / (NSM * pr['B_own']) + KAP * pr['MXc'] < pr['MXc']) if pr['B_own'] else None))
    print(f'== 归 bin:簇 {len(C)},唯一归上 {len(A)}')

    # 分档读数
    print(f'\n== 逐发射 |ln(T̂÷时长)|(事后式含下界;预测表 B 为正式)分档,线 {LINE} 压在深度≥2 整档中位:')
    for kern in ('hash', 'bm2'):
        xs = [cl for cl in A if cl['kern'] == kern and cl['pr']['That_post_norm_us']]
        for lab, sel in (('深度≥2(整档,压线)', lambda d: d >= 2), ('  2–4', lambda d: 2 <= d < 4),
                         ('  ≥4', lambda d: d >= 4), ('过渡区 1–2(单列)', lambda d: 1 < d < 2),
                         ('≤1(小发射,单列)', lambda d: d <= 1)):
            v = [math.log(cl['pr']['That_post_norm_us'] / cl['dur']) for cl in xs
                 if sel(cl['grid'] / (NSM * cl['pr']['B_own']))]
            if v:
                print(f'   {kern:4s} {lab}:n={len(v)} ln 中位 {st.median(v):+.4f}、|ln| 中位 {st.median(map(abs, v)):.4f}、'
                      f'超线 {sum(abs(x) > LINE for x in v)}')
    fh = [cl for cl in A if cl['floor_hit']]
    print(f'   下界起作用的发射 {len(fh)} 个(单列):'
          + (';'.join(f"{c['mat']}/{c['arm']}/{c['kern']}/b{c['bin']} {math.log(c['pr']['That_post_norm_us']/c['dur']):+.3f}" for c in fh) if fh else ''))
    nok1 = [cl for cl in A if not cl['ok1'] and cl['dur'] >= 50]
    print(f'   自检1超线 {len(nok1)} 个:' + ';'.join(f"{c['mat']}/{c['arm']}/{c['kern']}/b{c['bin']} {c['spread']*100:.1f}%" for c in nok1))

    # 过渡区逐格 κ 解
    print('\n== 过渡区格(1<深度≤4)逐格 κ̂ = [(时长−T0)·f − Σc÷槽数] ÷ max c(答七§五.3;系数出数后不动):')
    kvs = []
    for cl in A:
        pr = cl['pr']
        if not pr['B_own'] or cl['grid'] <= NSM * pr['B_own']:
            continue
        d = cl['grid'] / (NSM * pr['B_own'])
        if d > 4 or pr['MXc'] < pr['Sc'] / (NSM * pr['B_own']) * 0.5:
            continue
        kap = ((cl['dur'] - T0) * F0 * 1e3 - pr['Sc'] / (NSM * pr['B_own'])) / pr['MXc']
        if 0 < d <= 4:
            kvs.append((cl, kap))
    for cl, kap in kvs:
        print(f"   {cl['mat']:<22} {cl['arm']:<7} {cl['kern']:<4} b{cl['bin']} 深度 {cl['grid']/(NSM*cl['pr']['B_own']):.2f}:κ̂ {kap:+.3f}")
    if kvs:
        v = [k for _, k in kvs]
        print(f'   κ̂ 中位 {st.median(v):+.3f},范围 {min(v):+.3f}~{max(v):+.3f},n={len(v)}')

    # 旧 S 对 S2 靶行周期对照(同臂;靶行 = 聚合行,bin 内 Σ周期÷行数)
    print('\n== 旧 S(重行旧语义,/tmp/v3)对 S2(纯 B 行)靶行平均周期对照(同臂 off):')
    def tgt_cycles(path, lo=None):
        rows = load_rt(path)
        if lo is not None:                     # 旧 S:靶行 = 行号 [1024, 1024+512)(h=max(2·a_len,1024))
            rows = rows[lo:lo + 512]
        cs = [c for bk, k, c in rows if c > 0]
        return sum(cs) / max(1, len(cs)), len(cs)
    for b in (4, 5, 7, 8, 9):
        old_p = f'/tmp/v3/synv3_S_b{b}s.off.1.rt'
        new_p = f'/tmp/s2col/rt/synv3_S2_b{b}_512.off.1.rt'
        if os.path.exists(old_p) and os.path.exists(new_p):
            o_, on = tgt_cycles(old_p, 1024)
            n_, nn = tgt_cycles(new_p)
            print(f'   bin{b}:旧S 靶行{n_ and ""}{o_:.0f} cyc/行(n={on}) 对 S2_512(纯B) {n_:.0f} cyc/行(n={nn}),比 {o_/n_:.3f}')


if __name__ == '__main__':
    main()
