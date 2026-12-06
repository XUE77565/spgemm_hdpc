#!/usr/bin/env python3
"""n1_judge.py —— qa-025 N1 正式判定(答五 fe0cc32;读数脚本,须在 n1_predict_launch.csv 入库之后运行,铁序)。

常数写死(答五:判定脚本把这两个数写死之后再出读数):
  NSM = 114(设备属性 multiProcessorCount 实测确认 12-06,H100 PCIe;132 是答一错值)
  f = 1.77 GHz、T_launch = 1.8 µs(grid ≤ 8 的 HH 发射"时长对 max c"最小二乘)
  κ = 0.5;B:哈希 14/6/3/2/1(bin4/5/7/8/9)、两遍式 16/8/4/2/2(ncu [occ])。

节:
  0. 预检:由本批数据重拟 f、T_launch(只报数,不回填;两次采数相差 >3% 照报——安静窗重采条款)。
  1. 发射归 bin(答五规则):核名 + 块宽(128/256/512/1024 → bin4/5/6-7/8-9)+ grid == 预测表该
     (bin,核) 行数,须唯一;def/nogate 臂对 [bm2-stat] 行数交叉核对(log 在 /tmp/n1/rt,库外件,只报不卡)。
  2. SMEM 逐发射核对:sqlite 的 sharedMemoryExecuted → SMEM 块数帽(228 KB/SM),与 B 表并排;超帽的列出。
  3. 判据 (a):grid ≥ 2 倍槽数的发射 |ln(T̂÷时长)| 中位 ≤ 0.10;哈希/两遍式分开,事后式与原式并排,
     1–2 倍槽数过渡区单列。
  4. 判据 (b):两遍式(nogate)÷ 哈希(off),同阵同 bin、grid 相同;归一 |ln(预测比÷实测比)| ≤ 0.05
     (f 约掉;事后式含 T0 为主判,无 T0 的 max 形并排)。
  5. 判据 (c):grid > 8 的小发射 |ln((T_launch+max c/f) ÷ 时长)| 中位。
自检 1(簇内 (max−min)÷中位 ≤ 5% 且中位 ≥ 50 µs)作分层标记。
输出:stdout + compare/batch437/n1_judge_clusters.csv(逐簇对账表)。
用法:python3 -I tools/costmodel/n1_judge.py [repo_root=.]
"""
import collections, csv, glob, math, os, sqlite3, statistics as st, sys

NSM = 114
F0 = 1.77
T0 = 1.8
KAP = 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
BW2BINS = {128: (4,), 256: (5,), 512: (6, 7), 1024: (8, 9)}
KNAME = {'hash_heavy_kernel': 'hash', 'hash_bm2_kernel': 'bm2'}
SMEM_PER_SM = 228 * 1024          # H100 PCIe 每 SM SMEM(与 K:5428 hhsm 的 ~228 KB 口径一致)
LINE_A, LINE_B, LINE_C = 0.10, 0.05, 0.10
RTLOG_DIR = '/tmp/n1/rt'          # [bm2-stat] 交叉核对用(库外件;缺了只计数不卡)
SQLITE_DIR = '/tmp/n1/sqlite'     # SMEM 核对用(库外件)


def that_post(grid, sc, mx, B):
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + (sc / (NSM * B) + KAP * mx) / F0 / 1e3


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
        for k in ('That_post_norm_us', 'That_post_raw_us', 'That_orig_norm_us'):
            r[k] = float(r[k])
        pred[(r['mat'], r['arm'], r['bin'], r['kern'])] = r

    # ---------- 簇(相位 B,弃首轮,两进程 12 个热轮) ----------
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

    # ---------- 0. 预检:重拟 f / T_launch ----------
    print(f'== 常数(写死):NSM={NSM} f={F0} GHz T_launch={T0} µs κ={KAP};'
          f'线:(a){LINE_A} (b){LINE_B} (c){LINE_C}')
    A = attribute(C, pred, quiet=True)
    gridle8 = [(cl['MXc'] / 1e3, cl['dur']) for cl in A if cl['grid'] <= 8]
    if len(gridle8) >= 4:
        x = [a for a, _ in gridle8]
        y = [b for _, b in gridle8]
        n = len(x)
        mx_, my_ = sum(x) / n, sum(y) / n
        k = sum((a - mx_) * (b - my_) for a, b in zip(x, y)) / sum((a - mx_) ** 2 for a in x)
        t0 = my_ - k * mx_
        rms = math.sqrt(sum((b - t0 - k * a) ** 2 for a, b in zip(x, y)) / n)
        print(f'== 0. 预检(grid≤8 的 {n} 个 HH 簇重拟):f̂ = {1/k:.3f} GHz,T̂0 = {t0:.1f} µs,'
              f'残差 RMS {rms:.1f} µs(与写死值差 {"%.1f" % (abs(1/k - F0) / F0 * 100)}% / {"%.1f" % (abs(t0 - T0) / T0 * 100)}%;只报不回填)')

    # ---------- 1. 归 bin + [bm2-stat] 交叉核对 ----------
    print(f'\n== 1. 发射归 bin(核名+块宽+grid==预测表行数):HH 簇 {len(C)},唯一归上且有 12 热轮的 {len(A)}')
    bm2ok = bm2bad = bm2skip = 0
    for (m, a, b, k), pr in sorted(pred.items()):
        if a not in ('def', 'nogate') or k != 'bm2':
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
                        exp = int(kv['taken_rows'])
                        if exp == pr['grid']:
                            bm2ok += 1
                        else:
                            bm2bad += 1
                            print(f'   [bm2-stat] 不符:{m}.{a} bin{b} taken={exp} 对 .rt grid={pr["grid"]}')
                        fnd = True
        if not fnd:
            bm2skip += 1
    print(f'   [bm2-stat] 对行数(库外 log):符 {bm2ok} / 不符 {bm2bad} / 无 log {bm2skip}')

    # ---------- 2. SMEM 逐发射核对(列口径待外部模型裁) ----------
    smem = {}
    for f in sorted(glob.glob(f'{SQLITE_DIR}/*.sqlite')):
        if '.rt_' in f:
            continue
        b = os.path.basename(f)[:-7]
        m, a, c = b.rsplit('.', 2)
        db = sqlite3.connect(f)
        for st_, sex, sst, sdy in db.execute(
                'SELECT start, sharedMemoryExecuted, staticSharedMemory, dynamicSharedMemory '
                'FROM CUPTI_ACTIVITY_KIND_KERNEL'):
            smem[(m, a, int(c), int(st_))] = tuple(-1 if v is None else int(v) for v in (sex, sst, sdy))
        db.close()
    for cl in A:
        vals = [smem.get((cl['mat'], cl['arm'], cl['cyc'], int(r['start_ns']))) for r in cl['rows']]
        ex = [v[0] for v in vals if v and v[0] >= 0]
        sd = [v[1] + v[2] for v in vals if v and v[1] >= 0 and v[2] >= 0]
        cl['smem_B'] = st.median(ex) if ex else None                      # sharedMemoryExecuted 中位
        cl['smem_sd'] = st.median(sd) if sd else None                     # static+dynamic 中位
        cl['B_smem'] = math.floor(SMEM_PER_SM / cl['smem_sd']) if cl['smem_sd'] else None
    n_s = sum(1 for cl in A if cl['smem_B'] is not None)
    over = [cl for cl in A if cl['B_smem'] and cl['B_smem'] < cl['B_own']]
    print(f'\n== 2. SMEM 逐发射(sqlite join {n_s}/{len(A)} 簇;executed 与 static+dynamic 两列并排,'
          f'帽按 static+dynamic 算)')
    print('   观察:哈希侧 executed 恒读 233472 B(=228 KB 整 SM,疑为 carveout 上限而非逐块分配),'
          '两遍式侧 executed 读 32–135 KB;static+dynamic 才像逐块需求。列口径问外部模型。')
    dist = collections.defaultdict(list)
    for cl in A:
        if cl['smem_B'] is not None:
            dist[(cl['kern'], cl['bin'], cl['B_own'])].append((cl['smem_B'], cl['smem_sd'], cl['B_smem']))
    for (kern, b, bown), v in sorted(dist.items()):
        exs = sorted({x[0] for x in v})
        sds = sorted({x[1] for x in v})
        caps = sorted({x[2] for x in v})
        print(f'   {kern:4s} bin{b}(B表{bown}):executed {"/".join(f"{x:.0f}" for x in exs)} B;'
              f' static+dyn {"/".join(f"{x:.0f}" for x in sds)} B → 帽 {"/".join(str(c) for c in caps)}'
              + ('  <- 帽<B表' if any(c < bown for c in caps if c) else ''))

    # ---------- 3. (a) ----------
    print(f'\n== 3. 判据 (a):grid ≥ 2 倍槽数,|ln(T̂÷时长)| 中位 ≤ {LINE_A}(事后式 vs 原式并排;归一)')
    for kern in ('hash', 'bm2'):
        big = [cl for cl in A if cl['kern'] == kern and cl['grid'] >= 2 * NSM * cl['B_own']]
        mid = [cl for cl in A if cl['kern'] == kern and NSM * cl['B_own'] < cl['grid'] < 2 * NSM * cl['B_own']]
        for lab, xs in (('grid≥2×槽数', big), ('过渡区 1–2×(单列,不计线)', mid)):
            if not xs:
                continue
            post = lmed([math.log(cl['That_post'] / cl['dur']) for cl in xs])
            orig = lmed([math.log(cl['That_orig'] / cl['dur']) for cl in xs])
            cln = [cl for cl in xs if cl['ok1']]
            post_c = lmed([math.log(cl['That_post'] / cl['dur']) for cl in cln]) if cln else float('nan')
            print(f'   {kern:4s} {lab}:n={len(xs)} 事后式 |ln|中位 {post:.3f}'
                  f"{' ≤ 线,过' if lab.startswith('grid') and post <= LINE_A else ''}"
                  f' / 自检1过 {len(cln)} 个 {post_c:.3f};原式 {orig:.3f}')
    worst = sorted(A, key=lambda cl: -abs(math.log(cl['That_post'] / cl['dur'])))[:5]
    vall = [math.log(cl['That_post'] / cl['dur']) for cl in A]
    print(f'   全部 {len(A)} 簇:ln 中位 {st.median(vall):+.3f},|ln| 中位 {lmed(vall):.3f},|ln|>{LINE_A} 的 '
          f'{sum(abs(x) > LINE_A for x in vall)} 个;|ln| 最大的 5 个:' + '; '.join(
              f"{cl['mat']}/{cl['arm']}/{cl['kern']}/b{cl['bin']} {math.log(cl['That_post'] / cl['dur']):+.3f}" for cl in worst))

    # ---------- 4. (b) ----------
    print(f'\n== 4. 判据 (b):两遍式(nogate)÷哈希(off),同阵同 bin、grid 相同;|ln(预测比÷实测比)| ≤ {LINE_B}')
    idx = {(cl['mat'], cl['arm'], cl['kern'], cl['bin']): cl for cl in A}
    pairs = []
    for (m, a, k, b), cl in sorted(idx.items()):
        if a != 'nogate' or k != 'bm2':
            continue
        h = idx.get((m, 'off', 'hash', b))
        if not h or h['grid'] != cl['grid']:
            continue
        meas = cl['dur'] / h['dur']
        pr_post = cl['That_post'] / h['That_post']
        # 无 T0 的 max 形比(外部模型 §6 口径,f 约掉,T0 也约掉)
        pr_max = max(cl['Sc'] / (NSM * cl['B_own']), cl['MXc']) / max(h['Sc'] / (NSM * h['B_own']), h['MXc'])
        thr = cl['MXc'] < cl['Sc'] / (NSM * cl['B_own']) and h['MXc'] < h['Sc'] / (NSM * h['B_own'])
        pairs.append(dict(mat=m, bin=b, grid=cl['grid'], meas=meas, pr_post=pr_post, pr_max=pr_max,
                          big=cl['grid'] >= 2 * NSM * cl['B_own'], thr=thr,
                          ok1=cl['ok1'] and h['ok1'],
                          lp=math.log(pr_post / meas), lm=math.log(pr_max / meas)))
    for lab, sels in (('全部同 grid 对', lambda p: True),
                      ('grid≥2×槽数(去 bin8)', lambda p: p['big'] and p['bin'] != 8),
                      ('grid≥2× 且两侧吞吐项定', lambda p: p['big'] and p['bin'] != 8 and p['thr']),
                      ('两侧自检1都过', lambda p: p['ok1'])):
        xs = [p for p in pairs if sels(p)]
        if not xs:
            continue
        v = [p['lp'] for p in xs]
        print(f"   {lab}:n={len(xs)} 事后式(含T0)归一 ln 中位 {st.median(v):+.3f}、|ln| 中位 {lmed(v):.3f}、"
              f"最大 {max(map(abs, v)):.3f};无T0 max 形 |ln| 中位 {lmed(p['lm'] for p in xs):.3f}"
              f"{'  ≤ 线,过' if lab.startswith('grid≥2× 且') and lmed(v) <= LINE_B else ''}")

    # ---------- 5. (c) ----------
    print(f'\n== 5. 判据 (c):grid > 8 的小发射,|ln((T_launch+max c/f) ÷ 时长)| 中位(线 {LINE_C})')
    rest = [cl for cl in A if cl['grid'] < NSM * cl['B_own'] and cl['grid'] > 8]
    v = [abs(math.log((T0 + cl['MXc'] / F0 / 1e3) / cl['dur'])) for cl in rest]
    print(f'   n={len(rest)},|ln| 中位 {lmed(v):.3f}'
          f"{' ≤ 线,过' if lmed(v) <= LINE_C else ' 超线'}")

    # ---------- 对账表 ----------
    out = f'{root}/compare/batch437/n1_judge_clusters.csv'
    fields = ['mat', 'arm', 'kern', 'bin', 'grid', 'dur', 'spread', 'ok1',
              'Sc', 'MXc', 'B_own', 'smem_B', 'B_smem', 'That_post', 'That_orig',
              'ln_post', 'ln_orig']
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for cl in sorted(A, key=lambda c: (c['kern'], c['bin'], c['mat'], c['arm'])):
            cl = dict(cl, ln_post=round(math.log(cl['That_post'] / cl['dur']), 4),
                      ln_orig=round(math.log(cl['That_orig'] / cl['dur']), 4))
            w.writerow({k: (round(cl[k], 4) if isinstance(cl[k], float) else cl[k]) for k in fields})
    print(f'\n对账表 {len(A)} 簇 → {out}')


def attribute(C, pred, quiet=False):
    """核名 + 块宽 + grid==行数 唯一归 bin;12 热轮取中位。"""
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
        med = med_ns / 1e3
        spread = (ds[-1] - ds[0]) / med_ns
        A.append(dict(mat=m, arm=a, kern=kern, bin=cand[0], grid=grid, dur=med,
                      spread=spread, ok1=spread <= 0.05 and med >= 50,
                      Sc=pr['Sc'], MXc=pr['MXc'], B_own=pr['B_own'], B_hash=pr['B_hash'],
                      smem_need=pr['smem_need'],
                      That_post=pr['That_post_norm_us'], That_orig=pr['That_orig_norm_us'],
                      rows=rows, cyc=int(rows[0]['cyc'])))
    for u in unm:
        print(f'   没归上:{u}', file=sys.stderr)
    if not quiet:
        print(f'   归 bin:{len(A)} 簇;没归上 {len(unm)}(详见 stderr)')
    return A


if __name__ == '__main__':
    main()
