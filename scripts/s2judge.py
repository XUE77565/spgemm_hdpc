#!/usr/bin/env python3
"""s2judge.py —— S2 计时的记录检查与判法(协议 dialog/qa-041-protocol.md;规则先于数据)。只读 csv,只用标准库。

  python3 scripts/s2judge.py check <run.csv> <list.csv>
  python3 scripts/s2judge.py dev   <run.csv> <list.csv> [NUM DEN]        # 默认 new old
  python3 scripts/s2judge.py final <b.csv> <c.csv> <list.csv> [NUM DEN]  # 默认 new ocn
  python3 scripts/s2judge.py screen <run.csv> <list.csv> NUM DEN         # 初筛(协议修订 2026-12-14b),NUM DEN 必填

csv 由 scripts/s2run.py 写:run_id,drv_blob,card_blob,row,mat,start_ts,order,再每臂 <臂>_status,<臂>_ms,<臂>_nproc,<臂>_r1,…
名单(dialog/qa-041-*-list.csv):mat,mtx_path,role(sample|watch),ocn_1015_ms,band(0–6 或空),band_pop,subset。
带的定义只有一个:名单里的 band 一列(10-15 批 Ocean 读数分七档,数据之前入库)。
d = ln(NUM ÷ DEN);有效行 = 两臂状态都是 OK 且读数 > 0;不事后剔阵。
dev  :role=sample 的行按带求 mean(d)±2se,全集按 band_pop 分层加权。
       采纳 ADOPT = 全集 mean+2se<0 且没有哪个带 mean−2se>0;WORSE = 全集 mean−2se>0;其余 NODIFF。(答三十一四节第 5 条)
final:两场各自按带与全集(全集对全部有效行、不加权)求 mean(d)±2se。
       赢 = 两场都 mean+2se<0;输 = 两场都 mean−2se>0;其余持平。(答二十五四节)
       互证 = 两场全集 mean(d) 之差 ≤ 2×合并标准误;不成立则不出判词。
       不稳(协议修订 2026-12-24,qa-048 二节):NUM 或 DEN 臂在某阵上两场都是 OK、两个 _ms 大 ÷ 小 > 2,这个阵两场都按排除行计(UNSTABLE 行)。
       判词与互证按去掉之后的数;全部有效行的数照九节原来的写法照打,每行以 ALLROWS 开头。不稳的阵多于 4 个不出判词。
       不出判词时退出码 2,末行是 NOVERDICT reason=<原因>:RECORD(记录不合格)、UNSTABLE_OVER_MAX(不稳的阵超上限)、
       MISSING_BAND(缺带)、CROSSCHECK(两场不互证)。四个原因按这个次序判,先不过的那一个就是原因。
screen:只淘汰明显变差的刀,不出采纳。全集估计同 dev。
       DROP = NUM 臂失败而 DEN 臂正常的行至少一行,或全集 mean−2se>0;其余 PASS-TO-CONFIRM(进确认轮)。
缺带不出数:某带没有有效行,或被排除的行超过该带名单行数的一成 → 该带与全集都不出数。
任何一条 CHECK 是 FAIL → 不出数,退出码 2。
"""
import contextlib, csv, io, math, sys

BANDS = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']
META = ['run_id', 'drv_blob', 'card_blob']
UNSTABLE_K = 2.0     # qa-048 二节第 1 条:同一个臂两场的读数,大 ÷ 小 超过它记"不稳"
UNSTABLE_MAX = 4     # qa-048 二节第 3 条:一对比较里不稳的阵多于它,这一对不出判词


def load_list(path):
    rows = list(csv.DictReader(open(path, newline='')))
    for r in rows:
        r['band'] = int(r['band']) if r.get('band', '') != '' else None
        r['band_pop'] = int(r['band_pop']) if r.get('band_pop', '') != '' else None
        r['role'] = r.get('role') or 'sample'
    return rows


def load_run(path):
    return list(csv.DictReader(open(path, newline='')))


def arms_of(rows):
    return [k[:-7] for k in rows[0].keys() if k.endswith('_status')] if rows else []


def fnum(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def check(rows, lst, label):
    """记录的机械检查。返回 (全部通过?, 臂名列表)。"""
    res = []

    def add(name, ok, detail=''):
        res.append(ok)
        print(f'CHECK {label} {name}: {"PASS" if ok else "FAIL"} {detail}')

    add('rows', len(rows) == len(lst), f'csv {len(rows)} 行,名单 {len(lst)} 行')
    mats = [r.get('mat') for r in rows]
    add('order', mats == [r['mat'] for r in lst], '次序与名单逐行相同' if mats == [r['mat'] for r in lst] else '次序或成员与名单不同')
    add('unique', len(set(mats)) == len(mats), f'不重复 {len(set(mats))}')
    for k in META:
        vals = {r.get(k, '') for r in rows}
        add(k, len(vals) == 1 and '' not in vals, f'{sorted(vals)[:3]}')
    add('rowidx', [r.get('row') for r in rows] == [str(i) for i in range(len(rows))], '')
    ts = [r.get('start_ts', '') for r in rows]
    add('start_ts', all(ts[i] < ts[i + 1] for i in range(len(ts) - 1)) and '' not in ts, f'{ts[0] if ts else ""} … {ts[-1] if ts else ""}')
    arms = arms_of(rows)
    add('arms', len(arms) >= 2, f'{arms}')
    for a in arms:
        st = {}
        bad5 = 0
        badn = 0
        for r in rows:
            s = r.get(a + '_status', '')
            st[s] = st.get(s, 0) + 1
            if s != 'OK':
                continue
            r1 = fnum(r.get(a + '_r1'))
            ms = fnum(r.get(a + '_ms'))
            npr = r.get(a + '_nproc', '')
            if r1 is None or ms is None or ms <= 0:
                bad5 += 1
            elif (r1 < 1.0) != (npr == '5') or (r1 >= 1.0 and npr != '1'):
                bad5 += 1                      # 小阵规则:首个进程读数 < 1 ms ⇔ 5 个进程取中位
            if (a + '_N') in r and r[a + '_N'] != '10':
                badn += 1                      # Ocean:Average 行必须是 over 10 iters
        add(f'{a}.status', True, f'{st}')
        add(f'{a}.5proc', bad5 == 0, f'不合小阵规则的行 {bad5}')
        if (a + '_N') in rows[0]:
            add(f'{a}.N10', badn == 0, f'N≠10 的行 {badn}')
    return all(res), arms


def valid_d(r, num, den):
    if r.get(num + '_status') != 'OK' or r.get(den + '_status') != 'OK':
        return None
    a, b = fnum(r.get(num + '_ms')), fnum(r.get(den + '_ms'))
    if a is None or b is None or a <= 0 or b <= 0:
        return None
    return math.log(a / b)


def stats(ds):
    n = len(ds)
    if n == 0:
        return 0, None, None
    m = sum(ds) / n
    se = math.sqrt(sum((x - m) ** 2 for x in ds) / (n - 1) / n) if n > 1 else float('inf')
    return n, m, se


def fmt(n, m, se):
    if not n:
        return 'n=  0  不出数'
    if not math.isfinite(se):
        return f'n={n:3d}  GM={math.exp(m):.4f}  (单阵,无区间)'
    return f'n={n:3d}  GM={math.exp(m):.4f}  ({math.exp(m - 2 * se):.4f},{math.exp(m + 2 * se):.4f})  mean(d)={m:+.4f} 2se={2 * se:.4f}'


def band_table(rows, lst, num, den, use):
    """按名单的带分组。返回 {band: (名单行数, 有效 d 列表)},以及没有带的行的 d 列表。"""
    L = {r['mat']: r for r in lst}
    per = {b: [0, []] for b in range(7)}
    nob = [0, []]
    for r in rows:
        e = L[r['mat']]
        if not use(e):
            continue
        slot = per[e['band']] if e['band'] is not None else nob
        slot[0] += 1
        d = valid_d(r, num, den)
        if d is not None:
            slot[1].append(d)
    return per, nob


def band_ok(nlist, ds):
    return len(ds) > 0 and (nlist - len(ds)) <= 0.1 * nlist


def dev(run_path, list_path, num, den):
    lst, rows = load_list(list_path), load_run(run_path)
    ok, arms = check(rows, lst, 'run')
    if not ok or num not in arms or den not in arms:
        print('REFUSE 记录不合格或臂名不在 csv 里,不出数')
        return 2
    pop = {}
    for e in lst:
        if e['band'] is not None:
            pop[e['band']] = e['band_pop']
    refuse = False

    def table(n_, d_, title):
        nonlocal refuse
        per, _ = band_table(rows, lst, n_, d_, lambda e: e['role'] == 'sample')
        print(f'\n== {title}: d = ln({n_} ÷ {d_}),role=sample,按名单的带')
        strat = []
        missing = False
        for b in range(7):
            nl, ds = per[b]
            if nl == 0:
                continue
            if not band_ok(nl, ds):
                print(f'  带 {BANDS[b]:7s} 名单 {nl:3d} 有效 {len(ds):3d}  不出数(缺带或排除超过一成)')
                missing = True
                continue
            n, m, se = stats(ds)
            strat.append((b, pop[b], m, se))
            print(f'  带 {BANDS[b]:7s} 名单 {nl:3d} 排除 {nl - n:2d}  {fmt(n, m, se)}')
        if missing or not strat:
            refuse = True
            print('  全集 不出数(有带不出数)')
            return None
        P = sum(p for _, p, _, _ in strat)
        wm = sum(p * m for _, p, m, _ in strat) / P
        wse = math.sqrt(sum(p * p * se * se for _, p, _, se in strat)) / P
        print(f'  全集(按 band_pop 分层加权,ΣP={P})  GM={math.exp(wm):.4f}  ({math.exp(wm - 2 * wse):.4f},{math.exp(wm + 2 * wse):.4f})  mean(d)={wm:+.4f} 2se={2 * wse:.4f}')
        return wm, wse, strat

    r = table(num, den, '配对判定')
    if r is None:
        print(f'DECISION {num}/{den}: REFUSE')
    else:
        wm, wse, strat = r
        worse_bands = [BANDS[b] for b, _, m, se in strat if m - 2 * se > 0]
        if wm + 2 * wse < 0 and not worse_bands:
            dec = 'ADOPT'
        elif wm - 2 * wse > 0:
            dec = 'WORSE'
        else:
            dec = 'NODIFF'
        print(f'DECISION {num}/{den}: {dec}  全集 mean(d)={wm:+.4f} 2se={2 * wse:.4f}  mean−2se>0 的带={worse_bands}')
    # 逐阵:|d| 超过 5% 的行与 watch 行(只列出,不进判定)
    L = {e['mat']: e for e in lst}
    big = []
    for x in rows:
        d = valid_d(x, num, den)
        if d is not None and (abs(d) > math.log(1.05) or L[x['mat']]['role'] != 'sample'):
            big.append((d, x['mat'], L[x['mat']]['role']))
    print(f'\n== 逐阵 |d| > 5% 的行与 watch 行({len(big)} 行;只列出,不进判定)')
    for d, m, role in sorted(big, reverse=True):
        print(f'  {m:24s} {role:6s} {num}÷{den} = {math.exp(d):.4f}')
    # 位置读数:各臂 ÷ ocn(不是判词)
    if 'ocn' in arms:
        for a in arms:
            if a != 'ocn':
                table(a, 'ocn', '位置读数(不是判词)')
    return 2 if refuse else 0


def screen(run_path, list_path, num, den):
    """初筛:两臂、L4 名单。只淘汰明显变差的刀;不出采纳。"""
    lst, rows = load_list(list_path), load_run(run_path)
    ok, arms = check(rows, lst, 'run')
    if not ok or num not in arms or den not in arms:
        print('REFUSE 记录不合格或臂名不在 csv 里,不出数')
        print(f'SCREEN {num}/{den}: REFUSE')
        return 2
    broke = [r['mat'] for r in rows if r.get(den + '_status') == 'OK' and r.get(num + '_status') != 'OK']
    pop = {e['band']: e['band_pop'] for e in lst if e['band'] is not None}
    per, _ = band_table(rows, lst, num, den, lambda e: e['role'] == 'sample')
    print(f'\n== 初筛: d = ln({num} ÷ {den}),role=sample,按名单的带')
    strat, missing = [], False
    for b in range(7):
        nl, ds = per[b]
        if nl == 0:
            continue
        if not band_ok(nl, ds):
            print(f'  带 {BANDS[b]:7s} 名单 {nl:3d} 有效 {len(ds):3d}  不出数(缺带或排除超过一成)')
            missing = True
            continue
        n, m, se = stats(ds)
        strat.append((pop[b], m, se))
        print(f'  带 {BANDS[b]:7s} 名单 {nl:3d} 排除 {nl - n:2d}  {fmt(n, m, se)}')
    wm = wse = None
    if strat and not missing:
        P = sum(p for p, _, _ in strat)
        wm = sum(p * m for p, m, _ in strat) / P
        wse = math.sqrt(sum(p * p * se * se for p, _, se in strat)) / P
        print(f'  全集(按 band_pop 分层加权,ΣP={P})  GM={math.exp(wm):.4f}  ({math.exp(wm - 2 * wse):.4f},{math.exp(wm + 2 * wse):.4f})  mean(d)={wm:+.4f} 2se={2 * wse:.4f}')
    L = {e['mat']: e for e in lst}
    big = []
    for x in rows:
        d = valid_d(x, num, den)
        if d is not None and (abs(d) > math.log(1.05) or L[x['mat']]['role'] != 'sample'):
            big.append((d, x['mat'], L[x['mat']]['role']))
    print(f'\n== 逐阵 |d| > 5% 的行与 watch 行({len(big)} 行;只列出,不进判定)')
    for d, m, role in sorted(big, reverse=True):
        print(f'  {m:24s} {role:6s} {num}÷{den} = {math.exp(d):.4f}')
    print('\n初筛不出采纳;PASS-TO-CONFIRM 只表示这把刀进确认轮')
    if broke:
        print(f'SCREEN {num}/{den}: DROP  {num} 臂失败而 {den} 臂正常的行 {len(broke)}: {broke}')
        return 0
    if wm is None:
        print(f'SCREEN {num}/{den}: REFUSE  有带不出数')
        return 2
    dec = 'DROP' if wm - 2 * wse > 0 else 'PASS-TO-CONFIRM'
    print(f'SCREEN {num}/{den}: {dec}  全集 mean(d)={wm:+.4f} 2se={2 * wse:.4f}')
    return 0


def unstable(B, C, arm):
    """qa-048 二节第 1 条:某臂在某阵上两场都是 OK、_ms 都大于 0,大 ÷ 小 > UNSTABLE_K 记不稳。只拿这个臂自己的两个读数比。
    返回 [(阵, b 的 ms, b 的 nproc, c 的 ms, c 的 nproc, 大 ÷ 小)],按 b 的行序。"""
    cm = {r['mat']: r for r in C}
    out = []
    for r in B:
        q = cm.get(r['mat'], {})
        if r.get(arm + '_status') != 'OK' or q.get(arm + '_status') != 'OK':
            continue
        x, y = fnum(r.get(arm + '_ms')), fnum(q.get(arm + '_ms'))
        if x is None or y is None or x <= 0 or y <= 0:
            continue
        if max(x, y) > UNSTABLE_K * min(x, y):
            out.append((r['mat'], x, r.get(arm + '_nproc', ''), y, q.get(arm + '_nproc', ''), max(x, y) / min(x, y)))
    return out


def final(b_path, c_path, list_path, num, den):
    lst = load_list(list_path)
    B, C = load_run(b_path), load_run(c_path)
    okb, arms_b = check(B, lst, 'b')
    okc, arms_c = check(C, lst, 'c')
    ok = okb and okc
    ob, oc = {r.get('order') for r in B}, {r.get('order') for r in C}
    rev = len(ob) == 1 and len(oc) == 1 and list(ob)[0].split('>') == list(oc)[0].split('>')[::-1]
    print(f'CHECK pair order: {"PASS" if rev else "FAIL"} b={sorted(ob)} c={sorted(oc)}(两场臂序应相反)')
    idb, idc = {r.get('run_id') for r in B}, {r.get('run_id') for r in C}
    dist = idb.isdisjoint(idc)
    print(f'CHECK pair run_id: {"PASS" if dist else "FAIL"} {sorted(idb)} {sorted(idc)}')
    same = all({r.get(k) for r in B} == {r.get(k) for r in C} for k in ('drv_blob',)) and sorted(arms_b) == sorted(arms_c)
    print(f'CHECK pair driver: {"PASS" if same else "FAIL"} 两场的 drv_blob 与臂名相同')
    if not (ok and rev and dist and same) or num not in arms_b or den not in arms_b:
        print('REFUSE 记录不合格,不出判词')
        print('NOVERDICT reason=RECORD')
        return 2
    # 协议修订 2026-12-24(qa-048 二节):不稳的阵两场都去掉;判词与互证按去掉之后的数,全部有效行的数照打
    band = {e['mat']: 'none' if e['band'] is None else BANDS[e['band']] for e in lst}
    drop = {}            # 阵 → 在哪几个臂上不稳
    print(f'\n== 不稳读数: 同一个臂两场的 _ms 大 ÷ 小 > {UNSTABLE_K:g};判 {num} ÷ {den} 时这些阵两场都去掉,按排除行计')
    for a in (num, den):
        for m, x, xn, y, yn, rho in unstable(B, C, a):
            drop.setdefault(m, []).append(a)
            print(f'UNSTABLE {a} {m} band={band[m]} b={x:.4f}/np{xn} c={y:.4f}/np{yn} ratio={rho:.4f}')
    if not drop:
        print('UNSTABLE none')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        final_tables(B, C, lst, num, den, set())
    print('\n== 全部有效行(九节原来的写法,不稳的阵不去掉;不是判词)。每行以 ALLROWS 开头')
    for line in buf.getvalue().splitlines():
        if line:
            print('ALLROWS ' + line)
    if len(drop) > UNSTABLE_MAX:
        print(f'\nVERDICT REFUSE 不稳的阵 {len(drop)} 个,多于 {UNSTABLE_MAX} 个,不出判词')
        print('NOVERDICT reason=UNSTABLE_OVER_MAX')
        return 2
    print(f'\n== 去掉不稳的阵 {len(drop)} 个之后(判词与互证按这一张)')
    why = final_tables(B, C, lst, num, den, set(drop))
    if why:
        print(f'NOVERDICT reason={why}')
        return 2
    return 0


def final_tables(B, C, lst, num, den, drop):
    """终场的分组表、互证与判词。drop 里的阵两场都当无效行,进排除计数。出了判词返回 None,否则返回不出判词的原因。"""
    allrows = lambda e: True
    groups = []          # (名字, 名单行数, 筛选)
    for b in range(7):
        groups.append((f'带 {BANDS[b]}', lambda e, b=b: e['band'] == b))
    groups.append(('无 10-15 读数', lambda e: e['band'] is None))
    groups.append(('ocean337', lambda e: e.get('subset') == 'ocean337'))
    groups.append(('其余', lambda e: e.get('subset') != 'ocean337'))
    groups.append(('全集', allrows))
    L = {e['mat']: e for e in lst}
    out = {}
    print(f'\n== 终场: d = ln({num} ÷ {den});全集对全部有效行,不加权')
    refuse_all = False
    for name, sel in groups:
        line = [name]
        cell = []
        for tag, rows in (('b', B), ('c', C)):
            sub = [r for r in rows if sel(L[r['mat']])]
            ds = [d for d in (valid_d(r, num, den) for r in sub if r['mat'] not in drop) if d is not None]
            if not sub:
                cell.append(None)
                line.append(f'{tag}: 名单 0')
            elif not band_ok(len(sub), ds):
                cell.append('X')
                line.append(f'{tag}: 名单 {len(sub)} 有效 {len(ds)} 不出数')
            else:
                n, m, se = stats(ds)
                cell.append((n, m, se))
                line.append(f'{tag}: 排除 {len(sub) - n} {fmt(n, m, se)}')
        out[name] = cell
        print('  ' + ' | '.join(line))
        if 'X' in cell and (name.startswith('带') or name == '全集'):
            refuse_all = True
    full = out['全集']
    if refuse_all or 'X' in full or None in full:
        print('VERDICT REFUSE 有带不出数')
        return 'MISSING_BAND'
    (nb, mb, sb), (nc, mc, sc) = full
    cross = abs(mb - mc) <= 2 * math.sqrt(sb * sb + sc * sc)
    print(f'\n互证(全集):|mean_b − mean_c| = {abs(mb - mc):.4f},2×合并标准误 = {2 * math.sqrt(sb * sb + sc * sc):.4f} → {"成立" if cross else "不成立"}')
    cb = {r['mat']: valid_d(r, num, den) for r in B if r['mat'] not in drop}
    cc = {r['mat']: valid_d(r, num, den) for r in C if r['mat'] not in drop}
    pd = [cb[m] - cc[m] for m in cb if cb[m] is not None and cc.get(m) is not None]
    n, m, se = stats(pd)
    print(f'逐阵配对 d_b − d_c(只作描述):n={n} mean={m:+.4f} 2se={2 * se:.4f}')
    if not cross:
        print('VERDICT REFUSE 两场不互证,不出判词')
        return 'CROSSCHECK'
    print('\n== 判词(赢 = 两场都 mean+2se<0;输 = 两场都 mean−2se>0;其余持平)')
    for name, _ in groups:
        cell = out[name]
        if None in cell or 'X' in cell:
            print(f'VERDICT {name}: 不出数')
            continue
        (n1, m1, s1), (n2, m2, s2) = cell
        if not (math.isfinite(s1) and math.isfinite(s2)):
            v = '不出数(单阵)'
        elif m1 + 2 * s1 < 0 and m2 + 2 * s2 < 0:
            v = '赢'
        elif m1 - 2 * s1 > 0 and m2 - 2 * s2 > 0:
            v = '输'
        else:
            v = '持平'
        print(f'VERDICT {name}: {v}  b GM={math.exp(m1):.4f} c GM={math.exp(m2):.4f}')
    return None


def main(argv):
    if len(argv) >= 4 and argv[1] == 'check':
        ok, _ = check(load_run(argv[2]), load_list(argv[3]), 'run')
        return 0 if ok else 2
    if len(argv) >= 4 and argv[1] == 'dev':
        num, den = (argv[4], argv[5]) if len(argv) >= 6 else ('new', 'old')
        return dev(argv[2], argv[3], num, den)
    if len(argv) >= 5 and argv[1] == 'final':
        num, den = (argv[5], argv[6]) if len(argv) >= 7 else ('new', 'ocn')
        return final(argv[2], argv[3], argv[4], num, den)
    if len(argv) >= 6 and argv[1] == 'screen':
        return screen(argv[2], argv[3], argv[4], argv[5])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
