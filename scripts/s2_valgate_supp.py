#!/usr/bin/env python3
"""s2_valgate_supp.py —— 值级门的补充判(协议 dialog/qa-041-protocol.md 三节;判据 = 答三十一五节 + 答三十二四节)。

在 close_table.csv(L1 = L2 = 0、NERR_MAX ≤ 1e-10)之上再加,不放宽任何一条。一份转储 PASS 当且仅当:
  1 转储、真值 T、乘积绝对值之和 S 里没有非有限值;
  2 转储按行主序、行内列号严格递增(不许重复键);
  3 nerr 的最大值是有限数且 ≤ 1e-10。nerr 在三类条目上算:
      转储与真值都有的:|got − want| ÷ S
      转储有而真值没有的:|got| ÷ S(S 的结构之外:got ≠ 0 即 inf)
      真值有而转储缺的:|want| ÷ S        ← close_table.csv 没有判的那一类
T = A@A,S = |A|@|A|,A 的读法与 l3_diag.py 相同(verify_sorted_truth.load_A_full,再 sum_duplicates)。
scipy 的乘法会丢掉恰好为 0 的和,所以条目"个数"只记录;判的是值(S 的结构之外的非零条目 → inf)。

  python3 scripts/s2_valgate_supp.py --selftest
  python3 scripts/s2_valgate_supp.py pair <A.mtx> <dump.mtx>
  python3 scripts/s2_valgate_supp.py table <close_table.csv> [--out supp.csv] [--expect 183]
          [--repo DIR] [--dump DIR] [--st2 DIR]
table:逐行(mat, arm)判;arm = base|new → <dump>/<arm>/<mat>.mtx;arm = s2rK → <st2>/<mat>.rK.mtx(同 s2_valgate_close.py)。
终行 VALGATE_SUPP_DONE expect=N judged=M pass=K;三个数相等退出码才是 0。先跑自检,自检有一例判错就退出、不出表。
"""
import csv, os, sys

import numpy as np

LINE = 1e-10
COLS = ['n_dump', 'hdr_nnz', 'n_truth', 'n_S', 'n_extra', 'n_outside_S', 'n_missing',
        'nonfinite_dump', 'nonfinite_truth', 'nonfinite_S', 'order_ok',
        'nerr_present_max', 'nerr_missing_max', 'nerr_max']


def keys_of(M):
    M = M.tocsr()
    M.sort_indices()
    n, ncol = M.shape
    rows = np.repeat(np.arange(n, dtype=np.int64), np.diff(M.indptr))
    return rows * np.int64(ncol) + M.indices.astype(np.int64), np.asarray(M.data, dtype=np.float64)


def lookup(keys_sorted, data, q):
    if keys_sorted.size == 0:
        return np.zeros(q.shape, dtype=np.float64), np.zeros(q.shape, dtype=bool)
    idx = np.minimum(np.searchsorted(keys_sorted, q), keys_sorted.size - 1)
    hit = keys_sorted[idx] == q
    return np.where(hit, data[idx], 0.0), hit


def nerr_of(diff, scale):
    with np.errstate(divide='ignore', invalid='ignore'):
        e = np.where(scale > 0, diff / np.where(scale > 0, scale, 1.0), np.where(diff > 0, np.inf, 0.0))
    return np.where(np.isfinite(diff) & np.isfinite(scale), e, np.inf)


def judge(T, S, di, dj, dv, hdr_nnz=-1):
    """T、S:scipy 稀疏阵;转储三元组 0 基。返回 (PASS?, 各列的值)。"""
    ncol = np.int64(T.shape[1])
    tk, td = keys_of(T)
    sk, sd = keys_of(S)
    di = np.asarray(di, dtype=np.int64)
    dj = np.asarray(dj, dtype=np.int64)
    dv = np.asarray(dv, dtype=np.float64)
    dk = di * ncol + dj
    order_ok = bool(np.all(dk[1:] > dk[:-1])) if dk.size > 1 else True
    if not order_ok:
        o = np.argsort(dk, kind='stable')
        dk, dv = dk[o], dv[o]
    want, hit = lookup(tk, td, dk)
    scale, in_s = lookup(sk, sd, dk)
    with np.errstate(invalid='ignore'):
        e_present = nerr_of(np.abs(dv - want), scale)
    _, hit_rev = lookup(dk, dv, tk)
    miss = ~hit_rev
    s_m, _ = lookup(sk, sd, tk[miss])
    e_missing = nerr_of(np.abs(td[miss]), s_m)
    r = {
        'n_dump': int(dk.size), 'hdr_nnz': int(hdr_nnz), 'n_truth': int(tk.size), 'n_S': int(sk.size),
        'n_extra': int(np.count_nonzero(~hit)), 'n_outside_S': int(np.count_nonzero(~in_s)),
        'n_missing': int(np.count_nonzero(miss)),
        'nonfinite_dump': int(np.count_nonzero(~np.isfinite(dv))),
        'nonfinite_truth': int(np.count_nonzero(~np.isfinite(td))),
        'nonfinite_S': int(np.count_nonzero(~np.isfinite(sd))),
        'order_ok': int(order_ok),
        'nerr_present_max': float(e_present.max()) if e_present.size else 0.0,
        'nerr_missing_max': float(e_missing.max()) if e_missing.size else 0.0,
    }
    r['nerr_max'] = max(r['nerr_present_max'], r['nerr_missing_max'])
    ok = (r['nonfinite_dump'] == 0 and r['nonfinite_truth'] == 0 and r['nonfinite_S'] == 0
          and order_ok and bool(np.isfinite(r['nerr_max'])) and r['nerr_max'] <= LINE)
    return ok, r


def selftest():
    import scipy.sparse as sp

    def case(name, A, dump, expect):
        A = sp.csr_matrix(np.array(A, dtype=np.float64))
        with np.errstate(over='ignore', invalid='ignore'):
            T = (A @ A).tocsr()
            S = (abs(A) @ abs(A)).tocsr()
        d = np.array(dump, dtype=np.float64).reshape(-1, 3)
        ok, r = judge(T, S, d[:, 0], d[:, 1], d[:, 2])
        good = ok == expect
        print(f'SELFTEST {"ok  " if good else "WRONG"} {name}: 判 {"PASS" if ok else "FAIL"},应 {"PASS" if expect else "FAIL"}'
              f'  nerr_max={r["nerr_max"]:.3e} missing={r["n_missing"]} extra={r["n_extra"]} order_ok={r["order_ok"]}')
        return good

    nan = float('nan')
    I2 = [[1, 0], [0, 1]]
    c = []
    c.append(case('1x1 对', [[1]], [[0, 0, 1.0]], True))
    c.append(case('1x1 nan', [[1]], [[0, 0, nan]], False))
    c.append(case('1x1 -nan', [[1]], [[0, 0, float('-nan')]], False))
    c.append(case('1x1 inf', [[1]], [[0, 0, float('inf')]], False))
    c.append(case('1x1 值错(3)', [[1]], [[0, 0, 3.0]], False))
    c.append(case('结构之外多一个 NaN(行首)', I2, [[0, 0, 1.0], [0, 1, nan], [1, 1, 1.0]], False))
    c.append(case('结构之外多一个 NaN(不在行首)', [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                  [[0, 0, 1.0], [0, 2, nan], [1, 1, 1.0], [2, 2, 1.0]], False))
    c.append(case('结构之外多一个很小的非零', I2, [[0, 0, 1.0], [0, 1, 1e-30], [1, 1, 1.0]], False))
    c.append(case('空转储对非空真值', [[1]], [], False))
    c.append(case('漏掉一个比行最大值小 13 个量级的真条目', [[1, 1e-13], [0, 1]], [[0, 0, 1.0], [1, 1, 1.0]], False))
    c.append(case('数值都在 1e-14 量级,输出少一整行', [[1e-7, 0], [0, 1e-7]], [[0, 0, 1e-14]], False))
    c.append(case('相消留下的 2^-52 条目缺了', [[1, 1], [-1, -1 + 2.0 ** -52]],
                  [[1, 0, -2.0 ** -52], [1, 1, -1.0 + (1 - 2.0 ** -52) ** 2]], True))
    c.append(case('恰好相消为 0 的位置转储留着 0', [[1, 1], [-1, -1]],
                  [[0, 0, 0.0], [0, 1, 0.0], [1, 0, 0.0], [1, 1, 0.0]], True))
    c.append(case('重复键', [[1]], [[0, 0, 0.5], [0, 0, 0.5]], False))
    c.append(case('行内列号乱序', [[1, 1], [0, 1]], [[0, 1, 2.0], [0, 0, 1.0], [1, 1, 1.0]], False))
    c.append(case('相对差 1e-9', [[1]], [[0, 0, 1.0 + 1e-9]], False))
    c.append(case('相对差 1e-13', [[1]], [[0, 0, 1.0 + 1e-13]], True))
    c.append(case('真值溢出成 inf', [[1e200, 0], [0, 1]], [[0, 0, float('inf')], [1, 1, 1.0]], False))
    c.append(case('2x2 一般阵对', [[1, 2], [3, 4]], [[0, 0, 7.0], [0, 1, 10.0], [1, 0, 15.0], [1, 1, 22.0]], True))
    bad = c.count(False)
    print(f'SELFTEST_DONE cases={len(c)} wrong={bad}')
    return bad == 0


def judge_files(a_path, dump_path):
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    from verify_sorted_truth import load_A_full      # 与 l3_diag.py 同一个 A 口径
    from l3_diag import load_dump
    A = load_A_full(a_path)
    A.sum_duplicates()
    with np.errstate(over='ignore', invalid='ignore'):
        T = (A @ A).tocsr()
        S = (abs(A) @ abs(A)).tocsr()
    r, c, nnz, di, dj, dv = load_dump(dump_path)
    if (r, c) != T.shape:
        raise ValueError(f'shape {r}x{c} != {T.shape}')
    return judge(T, S, di, dj, dv, nnz)


def find_mtx(repo, m):
    for d in ('data/ocean/square', 'data/first100', 'data/train_disp', 'data/test_428', '/tmp/mainwt/data/synth_v2'):
        p = os.path.join(repo, d, m + '.mtx')
        if os.path.exists(p):
            return p
    return None


def opt(argv, name, default):
    return argv[argv.index(name) + 1] if name in argv else default


def table(argv):
    close = argv[2]
    repo = opt(argv, '--repo', '/home/xueyizhou/spgemm-challenge')
    dump = opt(argv, '--dump', '/tmp/s2valgate/dump')
    st2 = opt(argv, '--st2', '/tmp/s2valgate/stage2')
    expect = int(opt(argv, '--expect', '183'))
    out = opt(argv, '--out', os.path.join(os.path.dirname(os.path.abspath(close)), 'close_supp.csv'))
    import scipy
    print(f'# s2_valgate_supp table close={close} expect={expect} numpy={np.__version__} scipy={scipy.__version__} line={LINE}', flush=True)
    rows = list(csv.DictReader(open(close, newline='')))
    res = []
    npass = 0
    for x in rows:
        m, arm = x['mat'], x['arm']
        if arm in ('base', 'new'):
            dp = os.path.join(dump, arm, m + '.mtx')
        elif arm.startswith('s2r'):
            dp = os.path.join(st2, f'{m}.r{arm[3:]}.mtx')
        else:
            dp = None
        ap = find_mtx(repo, m)
        verdict, r, note = 'FAIL', {}, ''
        if ap is None:
            verdict = 'A_NOT_FOUND'
        elif dp is None or not os.path.exists(dp):
            verdict = 'DUMP_MISSING'
        else:
            try:
                ok, r = judge_files(ap, dp)
                verdict = 'PASS' if ok else 'FAIL'
                old = x.get('NERR_MAX', '')
                try:                               # 与 close_table.csv 的 NERR_MAX(只含转储有的条目)对账
                    o = float(old)
                    if abs(o - r['nerr_present_max']) > 1e-6 * max(o, r['nerr_present_max'], 1e-300):
                        note = f'present_max 与 close_table 的 {old} 不符'
                        verdict = 'FAIL'
                except ValueError:
                    note = 'close_table 无 NERR_MAX'
                    verdict = 'FAIL'
                if x.get('verdict') != 'PASS':
                    note = (note + ';' if note else '') + f'close_table 判 {x.get("verdict")}'
                    verdict = 'FAIL'
            except Exception as e:                  # 读不了、形状不符:记 ERROR,不让脚本崩在半路
                verdict, note = 'ERROR', f'{type(e).__name__}: {e}'
        npass += verdict == 'PASS'
        res.append([m, arm, verdict] + [r.get(k, '') for k in COLS] + [note])
        print(f'[{m}/{arm}] {verdict} ' + ' '.join(f'{k}={r.get(k, "")}' for k in ('n_missing', 'n_extra', 'nerr_missing_max', 'nerr_max')) + (f' # {note}' if note else ''), flush=True)
    with open(out, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['mat', 'arm', 'verdict'] + COLS + ['note'])
        w.writerows(res)
    print(f'VALGATE_SUPP_DONE expect={expect} judged={len(res)} pass={npass}', flush=True)
    return 0 if (len(res) == expect and npass == expect) else 1


def main(argv):
    if len(argv) >= 2 and argv[1] == '--selftest':
        return 0 if selftest() else 1
    if len(argv) >= 4 and argv[1] == 'pair':
        if not selftest():
            return 1
        ok, r = judge_files(argv[2], argv[3])
        print('SUPP ' + ' '.join(f'{k}={r[k]}' for k in COLS))
        print(f'SUPP_VERDICT {"PASS" if ok else "FAIL"}')
        return 0 if ok else 1
    if len(argv) >= 3 and argv[1] == 'table':
        if not selftest():
            return 1
        return table(argv)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
