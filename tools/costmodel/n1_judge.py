#!/usr/bin/env python3
"""n1_judge.py —— qa-025 N1 判定(定稿版,答六 fe0cc32→70bfaca 裁定后;读数脚本,须在 n1_predict_launch.csv 入库之后运行,铁序)。

常数写死(定稿后不再动):
  NSM=114(设备属性 12-06 实测)、f=1.77 GHz、T_launch=1.8 µs、κ=0.5;
  SMEM:R=reservedSharedMemPerBlock=1024 B(设备属性 12-07 实测);
  B 逐发射由 SMEM 算(答六):B = min(2048÷块宽, ⌊233472÷(static+dynamic+R)⌋),表只作回退;
  executed 是整 SM 档位,只旁核 B×(static+dynamic+R) ≤ executed。
口径(答六):
  (b) 正式比 = 事后式 T̂ 之比(吞吐项+尾项);原式(max 取大形)并排只作对照;
  正式子集 = 判定对象(深度≥2、去 bin8、两侧吞吐项定)里两侧自检1都过(6 对);
  107 个发射的结论行标"复现"(式子是看着这批写的);MX/新发射才叫过线。
"""
import collections, csv, glob, math, os, sqlite3, statistics as st, sys

NSM = 114
F0 = 1.77
T0 = 1.8
KAP = 0.5
R_SMEM = 1024
SMEM_SM = 233472            # 228 KB
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}    # 回退表(标准形态,ncu [occ])
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
RTLOG_DIR = '/tmp/n1/rt'
SQLITE_DIR = '/tmp/n1/sqlite'
LINE_A, LINE_B, LINE_C = 0.10, 0.05, 0.10


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3   # 答七:max c 硬下界


def that_orig(sc, mx, B):
    return T0 + max(sc / (NSM * B), mx) / F0 / 1e3


def lmed(xs):
    return st.median(map(abs, xs)) if xs else float('nan')


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    pred = {}
    for r in csv.DictReader(open(f'{root}/compare/batch437/n1_predict_launch.csv')):
        for k in ('bin', 'n', 'n_zero', 'grid', 'Sc', 'MXc', 'smem_need', 'B_own', 'B_hash'):
            r[k] = int(r[k])
        pred[(r['mat'], r['arm'], r['bin'], r['kern'])] = r

    # ---------- 簇 ----------
    L = list(csv.DictReader(open(f'{root}/compare/batch437/n1_launches.csv')))
    P = collections.defaultdict(list)
    for r in L:
        P[(r['mat'], r['arm'], int(r['cyc']))].append(r)
    C = collections.defaultdict(list)
    for (m, a, c), v in P.items():
        v.sort(key=lambda r: int(r['start_ns']))
        n = len(v) // 7
        for rd in range(1, 7):
            seen = collections.Counter()
            for r in v[rd * n:(rd + 1) * n]:
                if r['name'] not in KNAME:
                    continue
                k0 = (m, a, r['name'], int(r['grid']), int(r['block']))
                C[k0 + (seen[k0],)].append(r)
                seen[k0] += 1

    A = attribute(C, pred)
    print(f'== 常数(写死,定稿):NSM={NSM} f={F0} GHz T_launch={T0} µs κ={KAP} R={R_SMEM} B;'
          f'线:(a){LINE_A} (b){LINE_B} (c){LINE_C}')
    gridle8 = [(cl['MXc'] / 1e3, cl['dur']) for cl in A if cl['grid'] <= 8]
    x = [a for a, _ in gridle8]; y = [b for _, b in gridle8]; n = len(x)
    mx_, my_ = sum(x) / n, sum(y) / n
    k = sum((a - mx_) * (b - my_) for a, b in zip(x, y)) / sum((a - mx_) ** 2 for a in x)
    t0 = my_ - k * mx_
    print(f'== 0. 预检(grid≤8 的 {n} 簇重拟):f̂={1/k:.3f} GHz T̂0={t0:.1f} µs(只报)')

    # ---------- [bm2-stat] ----------
    bm2ok = bm2bad = 0
    for (m, a, b, k_), pr in sorted(pred.items()):
        if a not in ('def', 'nogate') or k_ != 'bm2':
            continue
        fnd = False
        for rep in (1, 2):
            p = f'{RTLOG_DIR}/{m}.{a}.{rep}.log'
            if not os.path.exists(p):
                continue
            for line in open(p, errors='replace'):
                if line.startswith('[bm2-stat]'):
                    kv = dict(s.split('=') for s in line.split()[1:])
                    if int(kv['bin']) == b:
                        if int(kv['taken_rows']) == pr['grid']:
                            bm2ok += 1
                        else:
                            bm2bad += 1
                        fnd = True
        if not fnd:
            pass
    print(f'\n== 1. 归 bin:HH 簇 {len(C)},唯一归上 {len(A)};[bm2-stat] 对行数(库外 log):符 {bm2ok} / 不符 {bm2bad}')

    # ---------- 2. SMEM:B 逐发射算 ----------
    smem = {}
    for f in sorted(glob.glob(f'{SQLITE_DIR}/*.sqlite')):
        if '.rt_' in f:
            continue
        m, a, c = os.path.basename(f)[:-7].rsplit('.', 2)
        db = sqlite3.connect(f)
        for st_, sex, sst, sdy in db.execute(
                'SELECT start, sharedMemoryExecuted, staticSharedMemory, dynamicSharedMemory '
                'FROM CUPTI_ACTIVITY_KIND_KERNEL'):
            smem[(m, a, int(c), int(st_))] = tuple(-1 if v is None else int(v) for v in (sex, sst, sdy))
        db.close()
    for cl in A:
        vals = [smem.get((cl['mat'], cl['arm'], cl['cyc'], int(r['start_ns']))) for r in cl['rows']]
        sd = [v[1] + v[2] for v in vals if v and v[1] >= 0 and v[2] >= 0]
        ex = [v[0] for v in vals if v and v[0] >= 0]
        cl['sd'] = st.median(sd) if sd else None
        cl['ex'] = st.median(ex) if ex else None
        if cl['sd']:
            cl['B_l'] = min(2048 // cl['block'], SMEM_SM // (cl['sd'] + R_SMEM))
            cl['B_src'] = 'SMEM'
        else:
            cl['B_l'] = cl['B_own']; cl['B_src'] = '表回退'
        cl['That'] = that_post(cl['grid'], cl['Sc'], cl['MXc'], cl['B_l'])
        cl['ThatO'] = that_orig(cl['Sc'], cl['MXc'], cl['B_l'])
    n_join = sum(1 for cl in A if cl['sd'] is not None)
    diff = [cl for cl in A if cl['B_src'] == 'SMEM' and cl['B_l'] != cl['B_own']]
    viol = [cl for cl in A if cl['ex'] and cl['B_l'] * (cl['sd'] + R_SMEM) > cl['ex']]
    print(f'\n== 2. SMEM:join {n_join}/{len(A)};B= min(2048÷块宽, ⌊{SMEM_SM}÷(s+d+{R_SMEM})⌋);'
          f'与表不同的 {len(diff)} 个(单列):')
    for cl in diff:
        print(f"   {cl['mat']}.{cl['arm']} {cl['kern']} bin{cl['bin']} grid {cl['grid']}: "
              f"s+d={cl['sd']} B → B={cl['B_l']}(表 {cl['B_own']})")
    print(f'   executed 旁核(B×(s+d+R) ≤ executed)违例 {len(viol)} 个'
          + (';'.join(f" {c['mat']}.{c['arm']}" for c in viol) if viol else ''))

    # ---------- 3. (a) 复现 ----------
    print(f'\n== 3. (a) grid≥2×槽数 |ln(T̂÷时长)| 中位 ≤{LINE_A}——本批 107 发射为**复现**'
          f'(式子看着这批写;过线与否由 MX/规模格等新发射判)')
    for kern in ('hash', 'bm2'):
        big = [cl for cl in A if cl['kern'] == kern and cl['grid'] >= 2 * NSM * cl['B_l']]
        mid = [cl for cl in A if cl['kern'] == kern and NSM * cl['B_l'] < cl['grid'] < 2 * NSM * cl['B_l']]
        for lab, xs in (('grid≥2×', big), ('过渡区1–2×(单列)', mid)):
            if not xs:
                continue
            post = lmed([math.log(cl['That'] / cl['dur']) for cl in xs])
            orig = lmed([math.log(cl['ThatO'] / cl['dur']) for cl in xs])
            cln = [cl for cl in xs if cl['ok1']]
            post_c = lmed([math.log(cl['That'] / cl['dur']) for cl in cln]) if cln else float('nan')
            print(f'   {kern:4s} {lab}:n={len(xs)} 事后式 {post:.3f}(自检1过 {len(cln)} 个 {post_c:.3f});原式(取大) {orig:.3f}')
    vall = [math.log(cl['That'] / cl['dur']) for cl in A]
    print(f'   全部 {len(A)}:ln 中位 {st.median(vall):+.3f},|ln| 中位 {lmed(vall):.3f},|ln|>{LINE_A} 的 {sum(abs(x) > LINE_A for x in vall)} 个:'
          + ';'.join(f"{cl['mat']}/{cl['arm']}/{cl['kern']}/b{cl['bin']}/{math.log(cl['That'] / cl['dur']):+.3f}"
                      for cl in sorted(A, key=lambda c: -abs(math.log(c['That'] / c['dur'])))[:7] if abs(math.log(cl['That'] / cl['dur'])) > LINE_A))

    # ---------- 4. (b) ----------
    print(f'\n== 4. (b) 两遍式(nogate)÷哈希(off) 同阵同 bin 同 grid;正式比=事后式 T̂ 之比,线 {LINE_B}')
    idx = {(cl['mat'], cl['arm'], cl['kern'], cl['bin']): cl for cl in A}
    pairs = []
    for (m, a, k, b), cl in sorted(idx.items()):
        if a != 'nogate' or k != 'bm2':
            continue
        h = idx.get((m, 'off', 'hash', b))
        if not h or h['grid'] != cl['grid']:
            continue
        meas = cl['dur'] / h['dur']
        thr = cl['MXc'] < cl['Sc'] / (NSM * cl['B_l']) and h['MXc'] < h['Sc'] / (NSM * h['B_l'])
        pairs.append(dict(mat=m, bin=b, big=cl['grid'] >= 2 * NSM * cl['B_l'], thr=thr,
                          ok1=cl['ok1'] and h['ok1'], meas=meas,
                          lp=math.log((cl['That'] / h['That']) / meas),
                          lo=math.log((cl['ThatO'] / h['ThatO']) / meas)))
    formal = [p for p in pairs if p['big'] and p['bin'] != 8 and p['thr']]
    formok = [p for p in formal if p['ok1']]
    print(f'   判定对象(深度≥2、去bin8、吞吐定){len(formal)} 对:事后式 ln 中位 {st.median(p["lp"] for p in formal):+.3f}、'
          f'|ln| 中位 {lmed(p["lp"] for p in formal):.3f}、最大 {max(abs(p["lp"]) for p in formal):.3f}')
    if formok:
        print(f'   **正式子集(判定对象内两侧自检1都过){len(formok)} 对:|ln| 中位 {lmed(p["lp"] for p in formok):.3f}**'
              f'(答六:6 对 0.017)')
    print(f'   全部同 grid 对 {len(pairs)}:事后式 |ln| 中位 {lmed(p["lp"] for p in pairs):.3f};'
          f'原式(取大形,并排对照不作判定){lmed(p["lo"] for p in pairs):.3f}')
    for b in (4, 5, 7):
        xs = [p['lp'] for p in formal if p['bin'] == b]
        if xs:
            print(f'   bin{b}:{len(xs)} 对 ln 中位 {st.median(xs):+.3f}')

    # ---------- 5. (c) ----------
    rest = [cl for cl in A if cl['grid'] < NSM * cl['B_l'] and cl['grid'] > 8]
    v = [abs(math.log((T0 + cl['MXc'] / F0 / 1e3) / cl['dur'])) for cl in rest]
    print(f'\n== 5. (c) grid>8 小发射 {len(rest)} 个:|ln| 中位 {lmed(v):.3f}(复现;线 {LINE_C})')

    out = f'{root}/compare/batch437/n1_judge_clusters.csv'
    fields = ['mat', 'arm', 'kern', 'bin', 'grid', 'block', 'dur', 'spread', 'ok1', 'Sc', 'MXc',
              'B_l', 'B_src', 'B_own', 'sd', 'ex', 'That', 'ThatO', 'ln_post', 'ln_orig']
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for cl in sorted(A, key=lambda c: (c['kern'], c['bin'], c['mat'], c['arm'])):
            cl = dict(cl, ln_post=round(math.log(cl['That'] / cl['dur']), 4),
                      ln_orig=round(math.log(cl['ThatO'] / cl['dur']), 4))
            cl.pop('rows', None)
            w.writerow({k: (round(cl[k], 4) if isinstance(cl[k], float) else cl[k]) for k in fields})
    print(f'\n对账表 {len(A)} 簇 → {out}(含 B_l/B_src/sd/ex 逐发射 SMEM)')


def attribute(C, pred):
    A, unm = [], []
    for (m, a, name, grid, blk, j), rows in sorted(C.items()):
        kern = KNAME[name]
        cand = [b for b in BW2BINS.get(blk, ())
                if (m, a, b, kern) in pred and pred[(m, a, b, kern)]['grid'] == grid]
        if len(cand) != 1 or len(rows) != 12:
            unm.append((m, a, name, grid, blk, j, cand, len(rows)))
            continue
        pr = pred[(m, a, cand[0], kern)]
        ds = sorted(int(r['dur_ns']) for r in rows)
        med_ns = st.median(ds)
        spread = (ds[-1] - ds[0]) / med_ns
        A.append(dict(mat=m, arm=a, kern=kern, bin=cand[0], grid=grid, block=blk, dur=med_ns / 1e3,
                      spread=spread, ok1=spread <= 0.05 and med_ns / 1e3 >= 50,
                      Sc=pr['Sc'], MXc=pr['MXc'], B_own=pr['B_own'], B_hash=pr['B_hash'],
                      smem_need=pr['smem_need'], rows=rows, cyc=int(rows[0]['cyc'])))
    for u in unm:
        print(f'   没归上:{u}', file=sys.stderr)
    return A


if __name__ == '__main__':
    main()
