#!/usr/bin/env python3
"""a_phase_factors.py —— qa-019 第一批要的三个零 GPU 数(外部模型指定;train_disp 定值,428 只作预报)。

 ① HH 行(hash_heavy 人口 = bin 4/5/7/8/9)按 (平均 B 行长 = flop/a_len, a_len/块宽) 二维分桶的乘积占比 —— A-1 的中间因子;
 ② 现行组宽规则(K:4497–4519)下各行的组间不均衡比(最大组乘积 ÷ 平均组乘积)分布 —— 动态领取值不值得做;
 ③ 两遍式行(默认 FX=131 收行)在 bin4/5 与 bin7–9 的乘积占比 —— A-3/A-5 的中间因子。
数据:dump 目录(默认 /tmp/sigdump;train_disp 转储到 /tmp/sigdump_train)+ mtx(CPU 算每 k 的 B 行长)。
用法:python3 -I tools/costmodel/a_phase_factors.py [dump_dir] [--label 名]
"""
import os, sys, struct, argparse, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from symcsr import sym_csr
from wb_prep import HT

DATA = os.path.expanduser('~/spgemm-challenge/data')
NT = {4: 128, 5: 256, 7: 512, 8: 1024, 9: 1024}
HH_BINS = (4, 5, 7, 8, 9)
LEN_B = [(0, 4), (4, 8), (8, 16), (16, 32), (32, 64), (64, 10**9)]
AL_B = [(0, 0.25), (0.25, 1), (1, 4), (4, 16), (16, 10**9)]


def find_mtx(m):
    for sub in ('train_disp', 'ocean/square', 'first100', 'flex142', 'synth_disp'):
        p = f'{DATA}/{sub}/{m}.mtx'
        if os.path.exists(p):
            return p
    return None


def load_dump(p):
    with open(p, 'rb') as f:
        n, _ = struct.unpack('<ii', f.read(8))
        a = [np.frombuffer(f.read(4 * n), dtype='<i4').copy() for _ in range(5)]
    return n, dict(est=a[0], span=a[1], flop=a[2], bkid=a[3], a_len=a[4])


def pick_g(a_len, prods, max_bl, log_nthr):
    """复刻 K:4497–4519 的组宽选择;返回 (lg, group_size, num_groups)。"""
    avg = (prods - max_bl) // (a_len - 1 if a_len > 1 else 1)
    avg = max(avg, 1)
    lg = avg.bit_length() - 1
    lg = max(2, min(lg, log_nthr))
    def sub_iter(lg_):
        return ((max_bl + (1 << lg_) - 1) >> lg_), ((a_len + (1 << (log_nthr - lg_)) - 1) >> (log_nthr - lg_))
    max_sub, iters = sub_iter(lg)
    while max_sub > iters * 2 and lg < log_nthr:
        lg += 1; max_sub, iters = sub_iter(lg)
    while iters > max_sub * 2 and lg > 2:
        lg -= 1; max_sub, iters = sub_iter(lg)
    return lg, 1 << lg, (1 << log_nthr) >> lg


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('dump', nargs='?', default='/tmp/sigdump'); ap.add_argument('--label', default=''); ap.add_argument('--no-imbalance', action='store_true')
    a = ap.parse_args(); DUMP = a.dump
    b1 = collections.defaultdict(lambda: [0, 0, 0])       # (len桶, al桶) → [乘积, 行, Σ乘积]
    imb = []; tp = collections.Counter(); tot_hh = 0
    mats = [fn[:-4] for fn in sorted(os.listdir(DUMP)) if fn.endswith('.bin')]
    for m in mats:
        d = load_dump(f'{DUMP}/{m}.bin'); n, dd = d
        hh = np.isin(dd['bkid'], HH_BINS)
        if not hh.any():
            continue
        flop, al, bk, span = dd['flop'].astype(np.int64), dd['a_len'].astype(np.int64), dd['bkid'], dd['span'].astype(np.int64)
        idx = np.nonzero(hh)[0]
        # ① 分桶
        for i in idx:
            L = flop[i] / al[i] if al[i] else 0.0; nt = NT[bk[i]]; r = al[i] / nt
            lb = next(k for k, (lo, hi) in enumerate(LEN_B) if lo <= L < hi); ab = next(k for k, (lo, hi) in enumerate(AL_B) if lo <= r < hi)
            e = b1[(lb, ab)]; e[0] += flop[i]; e[1] += 1; e[2] += flop[i]
        tot_hh += int(flop[idx].sum())
        # ③ 两遍式行(默认 FX=131;fits 代理 cw ≤ 位图词数)
        ht = np.array([HT[b] for b in bk[idx]], np.int64); cw = (span[idx] + 31) >> 5
        ok = (span[idx] > 0) & (flop[idx] * 100 <= 131 * ht) & (cw <= 2048)
        for b in HH_BINS:
            tp[b] += int(flop[idx[ok & (bk[idx] == b)]].sum())
        # ② 组间不均衡(要 mtx 的每 k 行长)
        if a.no_imbalance:
            continue
        p = find_mtx(m)
        if not p:
            continue
        _, rp, ci = sym_csr(p); Lk = np.diff(rp).astype(np.int64)
        for i in idx:
            ks = ci[rp[i]:rp[i + 1]]; lens = Lk[ks]
            if len(lens) == 0:
                continue
            lg, gs, ng = pick_g(int(al[i]), int(flop[i]), int(lens.max()), NT[bk[i]].bit_length() - 1)
            g = np.arange(ng); prods_g = np.array([lens[g0::ng].sum() for g0 in g], dtype=np.int64)
            if prods_g.mean() > 0:
                imb.append(prods_g.max() / prods_g.mean())
    print(f'=== {a.label or DUMP}:{len(mats)} 阵,HH 行乘积 {tot_hh/1e6:.1f}M ===')
    print('① HH 行乘积占比(行:平均 B 行长 flop/a_len;列:a_len/块宽):')
    lab = lambda lo, hi: f'{lo}+' if hi > 1e8 else f'{lo}-{hi}'
    print('行长\\a_len/块宽 ' + ''.join(f'{lab(lo, hi):>10}' for lo, hi in AL_B))
    for lb, (lo, hi) in enumerate(LEN_B):
        row = f'{lab(lo, hi):>16}'
        for ab in range(len(AL_B)):
            e = b1.get((lb, ab)); row += f'{(e[0]/tot_hh*100 if e else 0):>9.1f}%'
        print(row)
    if imb:
        imb = np.array(imb); print(f'② 组间不均衡比(最大组/平均组)n={len(imb)}:p50={np.percentile(imb,50):.2f} p75={np.percentile(imb,75):.2f} p90={np.percentile(imb,90):.2f} p99={np.percentile(imb,99):.2f} 最大={imb.max():.1f};按乘积加权均值={np.average(imb, weights=np.ones(len(imb))):.2f};>1.3 的行占比={(imb>1.3).mean()*100:.1f}%')
    s = sum(tp.values()) or 1
    print('③ 两遍式行(默认 FX=131)乘积:' + ', '.join(f'bin{b} {tp[b]/1e6:.2f}M({tp[b]/s*100:.1f}%)' for b in HH_BINS) + f';bin4/5 合计 {sum(tp[b] for b in (4,5))/s*100:.1f}% vs bin7–9 {sum(tp[b] for b in (7,8,9))/s*100:.1f}%;占 HH 总乘积 {s/tot_hh*100:.1f}%')


if __name__ == '__main__':
    main()
