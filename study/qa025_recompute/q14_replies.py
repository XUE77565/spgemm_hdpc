#!/usr/bin/env python3
"""qa-025 答(十四):1794bfc 两个回话的核对。只读库内 csv / txt;不 import、不运行 scripts/gen_routing_table.py,只照它的规则重数一遍。
用法:python3 -I q14_replies.py <仓库根>
[1] compare/batch437/calibration_data.csv 里 470 与 509 各是什么(N8-a #16)。
[2] heldout_72 的族构成;337 清单内 356 对 72 的差,按阵和按族各算一遍标准误。
"""
import csv, sys, os, re, math, collections, statistics as st

root = sys.argv[1]; B = f'{root}/compare/batch437'
rows = [r for r in csv.DictReader(open(f'{B}/calibration_data.csv')) if r['mat'] != 'mat']
train = {l.strip() for l in open(f'{B}/train_356.txt') if l.strip()}
names = list(dict.fromkeys(r['mat'] for r in rows))
cal = collections.defaultdict(dict)
for r in rows:
    try:
        if float(r['co_ms']) > 0:
            cal[r['mat']][r['variant']] = float(r['co_ms'])
    except ValueError:
        pass
neg = [m for m in names if m not in cal]
print(f'[1] calibration_data.csv:{len(rows)} 行,{len(names)} 个阵 × 变体 {sorted(collections.Counter(r["variant"] for r in rows).items())};'
      f'在 train_356 里的 {sum(m in train for m in names)},不在的 {sum(m not in train for m in names)}(名字都是合成格:{sorted({m.split("_")[0] for m in names if m not in train})})')
print(f'    co_ms > 0 的阵 {len(cal)} = 真实 {sum(m in train for m in cal)} + 合成 {sum(m not in train for m in cal)};三个变体全不为正的 {len(neg)} 个(真实 {sum(m in train for m in neg)},合成 {len(neg) - sum(m in train for m in neg)})')
conf = {r['mat']: r for r in csv.DictReader(open(f'{B}/confirm16_428.csv'))}
for m in train:
    if m in cal and m in conf:
        try:
            if float(conf[m]['adpt13_ms']) > 0:
                cal[m]['baseline'] = float(conf[m]['adpt13_ms'])
        except ValueError:
            pass
bins = {}
for r in rows:
    if r['mat'] not in bins and r.get('bins_summary'):
        bins[r['mat']] = r['bins_summary']


def parse(s):
    d = {}
    for tok in s.split():
        p = tok.split(':')
        if len(p) == 2 and p[0].strip() and p[1].strip():
            try:
                d[int(p[0])] = int(p[1])
            except ValueError:
                pass
    return d


CFG = {'baseline': 'H69=1,H45=1', 'no_h69': 'H69=0,H45=1', 'no_h4555': 'H69=1,H45=0', 'no_all': 'H69=0,H45=0'}
cells = collections.defaultdict(collections.Counter); voters, nosig = [], []
for m, v in cal.items():
    if len(v) < 2:
        continue
    b = parse(bins.get(m, '')); tot = sum(b.values())
    if tot == 0:
        nosig.append(m); continue
    f9, f45 = b.get(9, 0) / tot, (b.get(4, 0) + b.get(5, 0)) / tot
    lev = lambda f: 'none' if f < .01 else 'low' if f < .3 else 'high'
    key = f'{lev(f9)}_{lev(f45)}_' + ('small' if tot < 10000 else 'medium' if tot < 1000000 else 'large')
    cells[key][CFG[min(v, key=v.get)]] += 1; voters.append(m)
route = collections.Counter(next(r['route'] for r in rows if r['mat'] == m) for m in nosig)
print(f'    没有 bins 签名、不进表的 {len(nosig)} 个(真实 {sum(m in train for m in nosig)};route {dict(route)});进表投票的 {len(voters)} = 真实 {sum(m in train for m in voters)} + 合成 {sum(m not in train for m in voters)},{len(cells)} 格')
c = cells['none_high_medium']; n = sum(c.values())
print(f'    none_high_medium 一格 {n} 阵,H69=1,H45=1 {c["H69=1,H45=1"]} 票({c["H69=1,H45=1"] / n:.0%});b49ce33 的提交说明是"470阵18格""144阵70%"')

ho = [l.strip() for l in open(f'{B}/heldout_72.txt') if l.strip()]
l337 = {r['mat'] for r in csv.DictReader(open(f'{root}/compare/l0_337/b_337.csv'))}
ALIAS = {'atmosmodj': 'atmosmod', 'atmosmodm': 'atmosmod', 'atmosmodd': 'atmosmod', 'atmosmodl': 'atmosmod', 'bloweybl': 'blowey', 'bloweya': 'blowey',
         'bcsstk': 'bcs', 'bcsstm': 'bcs', 'bcspwr': 'bcs', 'soc': 'snap', 'web': 'snap', 'webbase': 'snap', 'email': 'snap'}


def fam(m):                                   # 粗的族键:名字开头的字母串,小写;上面几组手工并族
    k = re.match(r'[A-Za-z]+', m); k = k.group(0).lower() if k else m
    return ALIAS.get(k, k)


fc = collections.Counter(fam(m) for m in ho)
print(f'[2] heldout_72.txt:{len(set(ho))} 阵,在 337 清单里的 {len(set(ho) & l337)};在 calibration_data.csv 里的 {len(set(ho) & set(names))};粗族键 {len(fc)} 个,≥ 3 阵的族 {dict((k, v) for k, v in fc.items() if v >= 3)}')
se = lambda v: math.sqrt(st.variance(v) / len(v))
for f in ('reference/confirm23.csv', 'reference/confirm24_replication.csv'):
    R = {r['mat']: r for r in csv.DictReader(open(f'{root}/{f}'))}
    ks = list(next(iter(R.values())))
    a, o = [k for k in ks if k.startswith('adpt')][0], [k for k in ks if k.startswith('ocn')][0]

    def lr(m):
        try:
            x, y = float(R[m][a]), float(R[m][o])
            return math.log(x / y) if x > 0 and y > 0 else None
        except (KeyError, ValueError):
            return None
    H = {m: lr(m) for m in set(ho) & l337 if lr(m) is not None}; T = {m: lr(m) for m in train & l337 if lr(m) is not None}
    d = st.mean(H.values()) - st.mean(T.values()); s = math.hypot(se(list(H.values())), se(list(T.values())))
    fh, ft = collections.defaultdict(list), collections.defaultdict(list)
    for m, v in H.items():
        fh[fam(m)].append(v)
    for m, v in T.items():
        ft[fam(m)].append(v)
    mh, mt = [st.mean(v) for v in fh.values()], [st.mean(v) for v in ft.values()]
    d2 = st.mean(mh) - st.mean(mt); s2 = math.hypot(se(mh), se(mt))
    top = sorted(H.items(), key=lambda kv: -kv[1])[:6]
    print(f'    {os.path.basename(f)}:按阵 {len(H)} 对 {len(T)},ln(我方 ÷ Ocean) 均值差 {d:.4f},标准误 {s:.4f}({d / s:.1f} 倍);按族均值 {len(mh)} 对 {len(mt)},差 {d2:.4f},标准误 {s2:.4f}({d2 / s2:.1f} 倍);72 阵一侧比值最大的:' + '、'.join(f'{m} {v:.2f}' for m, v in top))
