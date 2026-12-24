# ref_final.py —— 外部模型一方的一次性代码,只为留档:照协议九节与 qa-048 二节的文字另写的一份终场判法,
# 用来算 expect/ 里的期望输出。不导入、不调用库里任何脚本;不是协议里的工具,不进清单,不用于任何计时或判词。
# 它打出打了补丁的 scripts/s2judge.py 在 final 一档应当打出的各行(以 "CHECK " 开头的行除外)。
#   python3 ref_final.py <b.csv> <c.csv> <list.csv> <NUM> <DEN>          输出到 stdout;退出码 = 应有的退出码
import csv, math, statistics, sys
from fractions import Fraction as F

BAND_NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']
K, MAXU = 2, 4
SEEN = []          # 每个按 4 位小数打出的数都记下,供进位边界的自查用


def f4(x):
    SEEN.append((x, False)); return f'{x:.4f}'


def s4(x):
    SEEN.append((x, True)); return f'{x:+.4f}'


def read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def reading(row, arm):
    """可用的读数(状态 OK、大于 0),取成有理数;否则 None。"""
    if row.get(arm + '_status') != 'OK':
        return None
    try:
        v = F(row[arm + '_ms'])
    except (ValueError, KeyError, ZeroDivisionError):
        return None
    return v if v > 0 else None


def record_ok(rows, lst):
    """记录检查(协议二节的 J):只凭 csv 与名单看得出的那几条,照规则的文字写的。"""
    arms = [k[:-len('_status')] for k in rows[0] if k.endswith('_status')]
    ok = len(rows) == len(lst) and [r['mat'] for r in rows] == [e['mat'] for e in lst]
    ok &= len({r['mat'] for r in rows}) == len(rows)
    for k in ('run_id', 'drv_blob', 'card_blob'):
        ok &= len({r[k] for r in rows}) == 1 and rows[0][k] != ''
    ok &= [r['row'] for r in rows] == [str(i) for i in range(len(rows))]
    ts = [r['start_ts'] for r in rows]
    ok &= all(a < b for a, b in zip(ts, ts[1:])) and '' not in ts
    ok &= len(arms) >= 2
    for a in arms:
        for r in rows:
            if r[a + '_status'] != 'OK':
                continue
            ms, r1, n = reading(r, a), F(r[a + '_r1']), r[a + '_nproc']
            ok &= ms is not None and ((r1 < 1 and n == '5') or (r1 >= 1 and n == '1'))
            if a + '_N' in r:
                ok &= r[a + '_N'] == '10'
    return bool(ok), arms


def mean_se(v):
    n = len(v)
    m = statistics.fmean(v)
    se = statistics.stdev(v) / math.sqrt(n) if n > 1 else math.inf
    return n, m, se


def cell_text(n, m, se):
    if not math.isfinite(se):
        return f'n={n:3d}  GM={f4(math.exp(m))}  (单阵,无区间)'
    return f'n={n:3d}  GM={f4(math.exp(m))}  ({f4(math.exp(m - 2 * se))},{f4(math.exp(m + 2 * se))})  mean(d)={s4(m)} 2se={f4(2 * se)}'


def tables(runs, lst, num, den, drop, emit):
    """算一张表。出了判词返回 None,否则返回不出判词的原因。"""
    groups = [(f'带 {BAND_NAMES[k]}', [e['mat'] for e in lst if e['band'] == str(k)]) for k in range(7)]
    groups.append(('无 10-15 读数', [e['mat'] for e in lst if e['band'] == '']))
    groups.append(('ocean337', [e['mat'] for e in lst if e['subset'] == 'ocean337']))
    groups.append(('其余', [e['mat'] for e in lst if e['subset'] != 'ocean337']))
    groups.append(('全集', [e['mat'] for e in lst]))
    d = {}
    for tag, rows in runs:
        for r in rows:
            a, b = reading(r, num), reading(r, den)
            if a is not None and b is not None and r['mat'] not in drop:
                d[tag, r['mat']] = math.log(float(a)) - math.log(float(b))
    emit(f'\n== 终场: d = ln({num} ÷ {den});全集对全部有效行,不加权')
    res, missing = {}, False
    for name, mats in groups:
        parts, cells = [name], []
        for tag, _ in runs:
            v = [d[tag, m] for m in mats if (tag, m) in d]
            if not mats:
                cells.append(None); parts.append(f'{tag}: 名单 0')
            elif not v or 10 * (len(mats) - len(v)) > len(mats):          # 没有有效行,或排除超过一成(整数算)
                cells.append('X'); parts.append(f'{tag}: 名单 {len(mats)} 有效 {len(v)} 不出数')
            else:
                c = mean_se(v); cells.append(c); parts.append(f'{tag}: 排除 {len(mats) - c[0]} {cell_text(*c)}')
        res[name] = cells
        emit('  ' + ' | '.join(parts))
        if 'X' in cells and (name.startswith('带') or name == '全集'):
            missing = True
    if missing or 'X' in res['全集'] or None in res['全集']:
        emit('VERDICT REFUSE 有带不出数')
        return 'MISSING_BAND'
    (nb, mb, sb), (nc, mc, sc) = res['全集']
    pooled2 = 2 * math.sqrt(sb ** 2 + sc ** 2)
    agree = abs(mb - mc) <= pooled2
    emit(f'\n互证(全集):|mean_b − mean_c| = {f4(abs(mb - mc))},2×合并标准误 = {f4(pooled2)} → {"成立" if agree else "不成立"}')
    both = [d['b', e['mat']] - d['c', e['mat']] for e in lst if ('b', e['mat']) in d and ('c', e['mat']) in d]
    n, m, se = mean_se(both)
    emit(f'逐阵配对 d_b − d_c(只作描述):n={n} mean={s4(m)} 2se={f4(2 * se)}')
    if not agree:
        emit('VERDICT REFUSE 两场不互证,不出判词')
        return 'CROSSCHECK'
    emit('\n== 判词(赢 = 两场都 mean+2se<0;输 = 两场都 mean−2se>0;其余持平)')
    for name, _ in groups:
        cells = res[name]
        if None in cells or 'X' in cells:
            emit(f'VERDICT {name}: 不出数')
            continue
        (n1, m1, s1), (n2, m2, s2) = cells
        if not (math.isfinite(s1) and math.isfinite(s2)):
            word = '不出数(单阵)'
        elif m1 + 2 * s1 < 0 and m2 + 2 * s2 < 0:
            word = '赢'
        elif m1 - 2 * s1 > 0 and m2 - 2 * s2 > 0:
            word = '输'
        else:
            word = '持平'
        emit(f'VERDICT {name}: {word}  b GM={f4(math.exp(m1))} c GM={f4(math.exp(m2))}')
    return None


def main(b_path, c_path, list_path, num, den):
    out = []
    emit = out.append
    lst, B, C = read(list_path), read(b_path), read(c_path)
    okb, arms_b = record_ok(B, lst)
    okc, arms_c = record_ok(C, lst)
    ob, oc = {r['order'] for r in B}, {r['order'] for r in C}
    pair = len(ob) == 1 and len(oc) == 1 and next(iter(ob)).split('>') == next(iter(oc)).split('>')[::-1]
    pair &= {r['run_id'] for r in B}.isdisjoint({r['run_id'] for r in C})
    pair &= {r['drv_blob'] for r in B} == {r['drv_blob'] for r in C} and sorted(arms_b) == sorted(arms_c)
    if not (okb and okc and pair and num in arms_b and den in arms_b):
        return ['REFUSE 记录不合格,不出判词', 'NOVERDICT reason=RECORD'], 2
    band = {e['mat']: BAND_NAMES[int(e['band'])] if e['band'] != '' else 'none' for e in lst}
    cm = {r['mat']: r for r in C}
    drop = []                                               # 不稳的阵,每阵只记一次
    emit(f'\n== 不稳读数: 同一个臂两场的 _ms 大 ÷ 小 > {K};判 {num} ÷ {den} 时这些阵两场都去掉,按排除行计')
    for arm in (num, den):
        for r in B:
            x, y = reading(r, arm), reading(cm[r['mat']], arm)
            if x is None or y is None:
                continue
            hi, lo = max(x, y), min(x, y)
            if hi > K * lo:                                 # 有理数比较,没有舍入
                if r['mat'] not in drop:
                    drop.append(r['mat'])
                emit(f'UNSTABLE {arm} {r["mat"]} band={band[r["mat"]]} b={f4(float(x))}/np{r[arm + "_nproc"]} '
                     f'c={f4(float(y))}/np{cm[r["mat"]][arm + "_nproc"]} ratio={f4(float(hi / lo))}')
    if not drop:
        emit('UNSTABLE none')
    allrows = []
    tables((('b', B), ('c', C)), lst, num, den, set(), allrows.append)
    emit('\n== 全部有效行(九节原来的写法,不稳的阵不去掉;不是判词)。每行以 ALLROWS 开头')
    for chunk in allrows:
        for line in chunk.split('\n'):
            if line:
                emit('ALLROWS ' + line)
    if len(drop) > MAXU:
        emit(f'\nVERDICT REFUSE 不稳的阵 {len(drop)} 个,多于 {MAXU} 个,不出判词')
        emit('NOVERDICT reason=UNSTABLE_OVER_MAX')
        return out, 2
    emit(f'\n== 去掉不稳的阵 {len(drop)} 个之后(判词与互证按这一张)')
    why = tables((('b', B), ('c', C)), lst, num, den, set(drop), emit)
    if why:
        emit(f'NOVERDICT reason={why}')
        return out, 2
    return out, 0


if __name__ == '__main__':
    lines, rc = main(*sys.argv[1:6])
    sys.stdout.write('\n'.join(lines) + '\n')
    sys.exit(rc)
