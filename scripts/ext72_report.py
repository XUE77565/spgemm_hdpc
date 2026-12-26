#!/usr/bin/env python3
"""ext72_report.py —— external_72 一场的报法(协议 dialog/qa-041-protocol.md 修订 2026-12-24 第四节第 5 条)。只读三个 csv,只用标准库。

  python3 -I scripts/ext72_report.py <run.csv> <list.csv> <truth.csv>

run.csv   scripts/s2run.py 写的那一场,order = new>ocn,rotate = true。
list.csv  清过的名单。列与 L2 逐字相同;role = sample,subset = external72,mtx_path 是绝对路径,
          ocn_1015_ms、band、band_pop 三列都空。下不到的阵留在名单里。
truth.csv 冻结件对真值的结果,名单里每阵恰一行,次序不限。表头见 TRUTH_COLS。
          verdict:PASS | FAIL | UNVERIFIED(验不动)| NOFILE(下不到)。
          tool:pair | verify_fast;NOFILE 留空,UNVERIFIED 可留空。UNVERIFIED、NOFILE 的 note 写原因。
          pair 填 n_dump…nerr_max(SUPP 行原样);verify_fast 填 n_dump、n_truth、L1…n_inf;不适用的格留空。
          verify_fast 判 PASS(nerr) 的,verdict 写 PASS,L3 与 NERR_MAX 照抄。

报什么:逐阵全表(两臂的读数与状态、真值判词);两臂各自的失败数;下不到、验不动的阵数;
        两臂都 OK 且真值 PASS 的阵上,d = ln(new ÷ ocn) 的不加权 mean(d) ± 2se。
不出赢输。只有一场,不判"不稳":两臂都 OK 且真值 PASS 的行全进平均数,不因读数大小去掉任何一行。
记录检查与 mean、se 的算法用同目录的 s2judge.py(check、valid_d、stats),不另写一份。

出了数:退出码 0,末行 EXT72_DONE …。任何一条 CHECK 是 FAIL:不出数,退出码 2,末行 EXT72_REFUSE reason=<原因>:
  LIST(名单格式)、RUN(csv 格式或记录检查)、TRUTH(真值表格式,或判词与它自己的数对不上)、
  MISMATCH(真值表写下不到、csv 里却有读数)、TRUTH_FAIL(有阵判 FAIL,协议:停下报)。
"""
import csv, math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2judge as J

LIST_COLS = ['mat', 'mtx_path', 'role', 'ocn_1015_ms', 'band', 'band_pop', 'subset']
RUN_COLS = ['run_id', 'drv_blob', 'card_blob', 'row', 'mat', 'start_ts', 'order',
            'new_status', 'new_ms', 'new_nproc', 'new_r1', 'new_min',
            'new_median', 'new_call', 'new_in', 'new_out', 'new_scan', 'new_uploads', 'new_C_nnz',
            'ocn_status', 'ocn_ms', 'ocn_nproc', 'ocn_r1', 'ocn_min', 'ocn_N', 'ocn_iterlines']
SUPP_COLS = ['n_dump', 'hdr_nnz', 'n_truth', 'n_S', 'n_extra', 'n_outside_S', 'n_missing',
             'nonfinite_dump', 'nonfinite_truth', 'nonfinite_S', 'order_ok',
             'nerr_present_max', 'nerr_missing_max', 'nerr_max']          # = s2_valgate_supp.py 的 COLS
FAST_COLS = ['L1', 'L2', 'L3', 'NERR_MAX', 'dup_rows', 'printed_nnz', 'n_nan', 'n_inf']
TRUTH_COLS = ['mat', 'tool', 'verdict', 'bin_sha256'] + SUPP_COLS + FAST_COLS + ['note']
VERDICTS = ['PASS', 'FAIL', 'UNVERIFIED', 'NOFILE']
LINE = 1e-10
ORDERS = ['new>ocn', 'ocn>new']     # s2run.py 的 rotate:两臂的两种次序按行号轮换


def chk(name, bad, detail=''):
    """bad:不合的说明(列表),空 = PASS。"""
    print(f'CHECK ext72 {name}: {"FAIL" if bad else "PASS"} {"; ".join(bad[:5]) if bad else detail}')
    return not bad


def refuse(reason):
    print(f'EXT72_REFUSE reason={reason}')
    return 2


def read(path, cols, name):
    """表头必须逐字相同,每行的格数必须与表头相同。不合返回 None。"""
    with open(path, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))
    head = rows[0] if rows else []
    bad = []
    if head != cols:
        bad.append(f'表头不符:应为 {",".join(cols)};实为 {",".join(head)}')
    else:
        bad = [f'第 {i} 行 {len(r)} 格,应为 {len(cols)}' for i, r in enumerate(rows[1:], 2) if len(r) != len(cols)]
        if len(rows) < 2:
            bad.append('没有数据行')
    if not chk(name, bad, f'{len(rows) - 1} 行'):
        return None
    return [dict(zip(cols, r)) for r in rows[1:]]


def list_bad(rows):
    bad = []
    seen = set()
    for e in rows:
        m = e['mat']
        if not m or m in seen:
            bad.append(f'{m or "(空名)"} 重复或为空')
        seen.add(m)
        if e['role'] != 'sample' or e['subset'] != 'external72':
            bad.append(f'{m} role={e["role"]} subset={e["subset"]}')
        if e['ocn_1015_ms'] or e['band'] or e['band_pop']:
            bad.append(f'{m} 的 ocn_1015_ms、band、band_pop 应为空')
        if not e['mtx_path'].startswith('/'):
            bad.append(f'{m} 的 mtx_path 不是绝对路径')
    return bad


def is0(t, keys):
    return all(t[k] == '0' for k in keys)


def pass_ok(t):
    """判 PASS 的一行,它自己的数撑不撑得住(线同 s2_valgate_supp.py 与 verify_fast.py,另要 nan、inf 都是 0)。"""
    if t['tool'] == 'pair':
        e = J.fnum(t['nerr_max'])
        return (is0(t, ['nonfinite_dump', 'nonfinite_truth', 'nonfinite_S']) and t['order_ok'] == '1'
                and e is not None and 0 <= e <= LINE and t['n_dump'].isdigit())
    e = J.fnum(t['NERR_MAX'])
    return (is0(t, ['L1', 'L2', 'dup_rows', 'n_nan', 'n_inf']) and t['n_dump'].isdigit() and t['printed_nnz'] == t['n_dump']
            and (t['L3'] == '0' or (t['L3'].isdigit() and e is not None and 0 <= e <= LINE)))


def truth_bad(rows, mats):
    bad = []
    names = [t['mat'] for t in rows]
    if len(set(names)) != len(names):
        bad.append('有重复的阵')
    if set(names) != set(mats):
        bad.append(f'缺 {sorted(set(mats) - set(names))[:5]} 多 {sorted(set(names) - set(mats))[:5]}')
    shas = {t['bin_sha256'] for t in rows if t['verdict'] in ('PASS', 'FAIL')}
    if len(shas) > 1:
        bad.append(f'判过的行出自不止一个件:{sorted(shas)[:3]}')
    for t in rows:
        m, v = t['mat'], t['verdict']
        if v not in VERDICTS:
            bad.append(f'{m} verdict={v}')
        elif v in ('PASS', 'FAIL'):
            if t['tool'] not in ('pair', 'verify_fast'):
                bad.append(f'{m} tool={t["tool"]}')
            elif not re.fullmatch(r'[0-9a-f]{64}', t['bin_sha256']):
                bad.append(f'{m} bin_sha256 不是 64 位')
            elif v == 'PASS' and not pass_ok(t):
                bad.append(f'{m} 判 PASS,但它的数不合判据')
        else:
            if not t['note']:
                bad.append(f'{m} {v} 没有写原因')
            if v == 'NOFILE' and t['tool']:
                bad.append(f'{m} NOFILE 却有 tool={t["tool"]}')
    return bad


def tally(vals):
    c = {}
    for v in vals:
        c[v] = c.get(v, 0) + 1
    return ', '.join(f'{k} ×{c[k]}' for k in sorted(c)) or '无'


def report(run_path, list_path, truth_path):
    raw = read(list_path, LIST_COLS, 'list_format')
    if raw is None or not chk('list_rows', list_bad(raw), f'{len(raw)} 阵'):
        return refuse('LIST')
    if read(run_path, RUN_COLS, 'run_format') is None:
        return refuse('RUN')
    lst, rows = J.load_list(list_path), J.load_run(run_path)
    ok, _ = J.check(rows, lst, 'run')
    ok = chk('rotate', [f'第 {i} 行 order={r["order"]}' for i, r in enumerate(rows) if r['order'] != ORDERS[i % 2]],
             '两种臂序按行号轮换') and ok
    if not ok:
        return refuse('RUN')
    tr = read(truth_path, TRUTH_COLS, 'truth_format')
    if tr is None or not chk('truth_rows', truth_bad(tr, [e['mat'] for e in lst]), f'{len(tr)} 阵'):
        return refuse('TRUTH')
    T = {t['mat']: t for t in tr}
    if not chk('nofile_vs_run', [f'{r["mat"]} 写下不到,csv 里却有 OK 的臂' for r in rows
                                 if T[r['mat']]['verdict'] == 'NOFILE' and 'OK' in (r['new_status'], r['ocn_status'])]):
        return refuse('MISMATCH')
    if not chk('truth_fail', [f'{t["mat"]} 判 FAIL({t["tool"]})' for t in tr if t['verdict'] == 'FAIL'], '没有判 FAIL 的阵'):
        return refuse('TRUTH_FAIL')

    print('\n== 逐阵全表(制表符分列;used = 进不进平均数;d = ln(new ÷ ocn),两臂都 OK 就写)')
    print('\t'.join(['ROW', 'row', 'mat', 'new_status', 'new_ms', 'new_nproc', 'ocn_status', 'ocn_ms', 'ocn_nproc',
                     'truth', 'tool', 'd', 'used']))
    ds, diff = [], []
    for r in rows:
        t = T[r['mat']]
        d = J.valid_d(r, 'new', 'ocn')
        used = d is not None and t['verdict'] == 'PASS'
        if used:
            ds.append(d)
        if r['new_status'] == 'OK' and t['verdict'] == 'PASS' and r['new_C_nnz'] != t['n_dump']:
            diff.append((r['mat'], r['new_C_nnz'], t['n_dump']))
        print('\t'.join(['ROW', r['row'], r['mat'], r['new_status'], r['new_ms'] or '-', r['new_nproc'],
                         r['ocn_status'], r['ocn_ms'] or '-', r['ocn_nproc'],
                         t['verdict'], t['tool'] or '-', '-' if d is None else f'{d:+.4f}', '1' if used else '0']))

    print('\n== 计数')
    print(f'COUNT 名单 {len(rows)} 阵')
    for a in ('new', 'ocn'):
        bad = [r for r in rows if r[a + '_status'] != 'OK']
        nof = sum(T[r['mat']]['verdict'] == 'NOFILE' for r in bad)
        print(f'COUNT {a} 臂失败 {len(bad)}(其中下不到的阵 {nof}):{tally(r[a + "_status"] for r in bad)}')
    print(f'COUNT 下不到 {sum(t["verdict"] == "NOFILE" for t in tr)}')
    print(f'COUNT 验不动 {sum(t["verdict"] == "UNVERIFIED" for t in tr)}')
    print(f'COUNT 真值 PASS {sum(t["verdict"] == "PASS" for t in tr)}(按工具:{tally(t["tool"] for t in tr if t["verdict"] == "PASS")})')
    print(f'COUNT 真值所用的件 {" ".join(sorted({t["bin_sha256"] for t in tr if t["verdict"] == "PASS"})) or "无"}')
    print(f'COUNT 条目数对不上 {len(diff)}(new 臂的 C_nnz 对真值转储的条目数;只列出,不去行)')
    for m, a, b in diff:
        print(f'WARN {m} C_nnz={a} n_dump={b}')

    print('\n== 平均数:两臂都 OK 且真值 PASS 的阵,不加权。一场,不出赢输')
    n, m, se = J.stats(ds)
    if n == 0:
        print('MEAN n=0 不出数')
    elif n == 1:
        print(f'MEAN n=1 mean(d)={m:+.4f} 只有一阵,没有 2se')
    else:
        print(f'MEAN n={n} mean(d)={m:+.4f} 2se={2 * se:.4f} 即 new÷ocn 的 GM={math.exp(m):.4f} '
              f'({math.exp(m - 2 * se):.4f},{math.exp(m + 2 * se):.4f})')
    print(f'EXT72_DONE rows={len(rows)} used={n}')
    return 0


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 1
    return report(argv[1], argv[2], argv[3])


if __name__ == '__main__':
    sys.exit(main(sys.argv))
