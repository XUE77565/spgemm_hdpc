#!/usr/bin/env python3
"""qa-025 复算 4/4:10 月逐行真值表上,三种策略在四种"对齐"口径下的读数(只读 tsv / json,不运行任何项目程序)。

输入(main 分支):compare/d1_oracle/<truth|truth_v2>/*.truth.tsv(逐行实测块周期:hash / dense / k7)
                 compare/d1_oracle/truth/costlaws_v3b.json(库内 10 月拟的成本律)
判行口径照 scripts/fit_d1_costlaws.py:≥2 个核有测度;search 态(dclass=0)不算 dense 候选。本脚本另要求哈希有测度、
默认路由的核有测度,使三种策略在同一批行上比较。
三种策略:model = 库内成本律的 argmin;default = 当时的默认路由(bkid_def);always_hash。
四种口径:全行对齐率 / 乘积加权 / 成本加权 / 遗憾(Σ所选核周期 ÷ Σ逐行最优周期)。
限定:10 月的旧核;hash / dense / k7 块形不同,原始周期跨核族不等于时间;study/36 已判这张表漏了相位成本;
      阵集含 428 的阵。只演示口径的数学性质,不取任何常数。
用法:python3 -I d1_policies.py [--repo 仓库根] [--truth truth|truth_v2]
"""
import argparse, glob, json, math, os

HASH_ALPHA, HASH_CAP, PB2_W, TIER = 1.5, 65536, 5400, 7277


def ht_slots(est):
    if est <= 0:
        return 32
    t = int(est * HASH_ALPHA); s = 32
    while s < t and s < HASH_CAP:
        s <<= 1
    return s


def dclass(a_len, flop, span):
    if span <= TIER:
        return 2
    return 1 if (a_len > 0 and flop / a_len >= 64) else 0


def defw(b):
    if 0 <= b <= 10 or b in (18, 19):
        return 'hash'
    if b in (13, 14):
        return 'dense'
    if b == 15:
        return 'k7'
    return None


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.normpath(os.path.join(here, '..', '..')))
    ap.add_argument('--truth', default='truth')
    a = ap.parse_args()
    laws = json.load(open(os.path.join(a.repo, 'compare', 'd1_oracle', 'truth', 'costlaws_v3b.json')))['laws']
    P = ('model', 'default', 'always_hash')
    new = lambda: {**{p: dict(ag=0, agfl=0.0, agoc=0.0, cp=0.0) for p in P}, 'n': 0, 'fl': 0.0, 'oc': 0.0}
    tot = new(); per = {}
    for path in sorted(glob.glob(os.path.join(a.repo, 'compare', 'd1_oracle', a.truth, '*.truth.tsv'))):
        m = os.path.basename(path)[:-10]; s = new()
        with open(path) as f:
            next(f)
            for ln in f:
                q = ln.split()
                if len(q) < 12:
                    continue
                a_len, flop, est, span, bk = float(q[1]), float(q[2]), float(q[3]), float(q[4]), int(float(q[7]))
                ch, cd, ck = float(q[8]), float(q[9]), float(q[10])
                dc = dclass(a_len, flop, span)
                have = {}
                if ch > 0:
                    have['hash'] = ch
                if cd > 0 and dc != 0:
                    have['dense'] = cd
                if ck > 0:
                    have['k7'] = ck
                d = defw(bk)
                if len(have) < 2 or 'hash' not in have or d not in have:
                    continue
                orc = min(have, key=have.get); co = have[orc]
                pred = {}
                for k in have:
                    if k == 'hash':
                        x, c = [float(ht_slots(est)), flop, a_len, 1.0], laws['hash']
                    elif k == 'dense':
                        x = [float(math.ceil(span / PB2_W) if span > 0 else 1), flop, 1.0]
                        c = laws['dense'].get(str(dc)) or next(iter(laws['dense'].values()))
                    else:
                        x, c = [span, flop, 1.0], laws['k7']
                    pred[k] = sum(u * v for u, v in zip(c, x))
                pick = {'model': min(pred, key=pred.get), 'default': d, 'always_hash': 'hash'}
                s['n'] += 1; s['fl'] += flop; s['oc'] += co
                for p in P:
                    ok = (pick[p] == orc); t = s[p]
                    t['ag'] += ok; t['agfl'] += flop * ok; t['agoc'] += co * ok; t['cp'] += have[pick[p]]
        if s['n']:
            per[m] = s
        tot['n'] += s['n']; tot['fl'] += s['fl']; tot['oc'] += s['oc']
        for p in P:
            for k in tot[p]:
                tot[p][k] += s[p][k]
    print(f"真值目录 {a.truth};同一批行 n = {tot['n']},{len(per)} 阵")
    print(f"{'策略':<13}{'全行对齐':>9}{'乘积加权':>9}{'成本加权':>9}{'遗憾':>8}")
    for p in P:
        t = tot[p]
        print(f"{p:<13}{100 * t['ag'] / tot['n']:>9.1f}%{100 * t['agfl'] / tot['fl']:>8.1f}%{100 * t['agoc'] / tot['oc']:>8.1f}%{t['cp'] / tot['oc']:>9.3f}")
    print("逐阵(model 全行对齐, model 遗憾 | default 全行对齐, default 遗憾):")
    for m, s in sorted(per.items(), key=lambda kv: -kv[1]['n']):
        if s['n'] >= 500:
            print(f"  {m:<16}{s['n']:>8}  {100 * s['model']['ag'] / s['n']:5.1f}% {s['model']['cp'] / s['oc']:7.3f} | {100 * s['default']['ag'] / s['n']:5.1f}% {s['default']['cp'] / s['oc']:7.3f}")


if __name__ == '__main__':
    main()
