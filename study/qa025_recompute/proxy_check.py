#!/usr/bin/env python3
"""proxy_check.py —— 代理有效性:行周期的几种聚合方式,哪一种能预测 R0-c 实测的 accumulate 相位时间。
只读 reference/r0b/*.rt(行周期)与 reference/r0c/*.log(相位时间),不跑项目程序。
三个臂(off / def / nogate)的行归属照 router_eval.py@6e7b44a 的门复刻(fid=0 已证逐位一致)。
每个 (阵, 臂) 算 HH 行的四个聚合量(单位:千周期):
  X_raw    = Σ_行 c ÷ (132·B_hash(bin))                      原始周期假设(两核同一换算)
  X_norm   = Σ_行 c ÷ (132·B_k(bin))                         归一假设(各核用自己的每 SM 块数)
  X_L_raw  = Σ_发射 max( Σc ÷ (132·B_hash) , max_i c )       发射时长 = 吞吐项与最长块取大,原始周期
  X_L_norm = Σ_发射 max( Σc ÷ (132·B_k)    , max_i c )       同上,归一
发射 = (bin, 核);同一 bin 被门劈成哈希与两遍式两部分时是两个发射。
检验:固定效应回归 T_acc(阵,臂) = a_阵 + k·X(阵,臂),33 个点(11 阵 × 3 臂)。报 k、隐含时钟 1/k、残差、
      以及三个策略对(def÷off、nogate÷off、nogate÷def)的预测比对实测比。
用法:python3 -I proxy_check.py [repo_root](默认 ../..)
"""
import os, re, sys, math, statistics as st
import numpy as np
root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
db, dc = os.path.join(root, 'reference/r0b'), os.path.join(root, 'reference/r0c')
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}; NSM = 132
pat = re.compile(r'\[hash-prof\]\s+(\S+)\s+([\d.]+) ms')

def acc(m, arm):
    v = []
    for rep in (1, 2):
        cur = []
        for line in open(f'{dc}/{m}.{arm}.{rep}.log', errors='replace'):
            k = pat.search(line)
            if k and k.group(1) == 'accumulate': cur.append(float(k.group(2)))
        v += cur[1:]                                   # 弃冷启动轮
    return st.median(v)

def load(p):
    a = np.loadtxt(p, dtype=np.float64, ndmin=2)
    r = a[:, 6].copy(); mk = r > 2**62
    a[:, 6] = np.where(mk, r - 2**63, r)
    return a, mk

mats = [l.strip() for l in open(f'{db}/mats.txt') if l.strip()]
pts = []; moved = {}
for m in mats:
    ps = [f'{db}/{m}.{a}.{r}.rt' for a in ('off', 'm2') for r in (1, 2)]
    if not all(os.path.exists(p) and os.path.getsize(p) > 0 for p in ps): continue
    (o1, _), (o2, _), (m1, k1), (m2, k2) = [load(p) for p in ps]
    bk = o1[:, 8].astype(int); fl = o1[:, 2]
    hh = np.isin(bk, list(HT)); cont = k1 & k2 & hh
    fx_ok = np.zeros(len(o1), bool)
    for b in HT: fx_ok |= (bk == b) & (fl * 100 <= FX[b] * HT[b])
    ch, cm = (o1[:, 6] + o2[:, 6]) / 2, (m1[:, 6] + m2[:, 6]) / 2
    mv = cont & ~fx_ok                                   # FX 帽挡下的行:def 走哈希,nogate 走两遍式
    moved[m] = (int(mv.sum()), float(ch[mv].sum()), float(cm[mv].sum()), float(ch[hh].sum()))
    for arm, take in (('off', np.zeros(len(o1), bool)), ('def', cont & fx_ok), ('nogate', cont)):
        X = dict(raw=0.0, norm=0.0, L_raw=0.0, L_norm=0.0); nl = 0
        for b in HT:
            for msk, c, Bk in (((bk == b) & ~take, ch, BH[b]), ((bk == b) & take, cm, BM[b])):
                if not msk.any(): continue
                nl += 1
                s, mx = c[msk].sum(), c[msk].max()
                X['raw'] += s / (NSM * BH[b]); X['norm'] += s / (NSM * Bk)
                X['L_raw'] += max(s / (NSM * BH[b]), mx); X['L_norm'] += max(s / (NSM * Bk), mx)
        pts.append(dict(mat=m, arm=arm, T=acc(m, arm), nl=nl, **{k: v / 1e3 for k, v in X.items()}))

ms = sorted(set(p['mat'] for p in pts))
print(f"{'mat':<12}{'arm':<8}{'T_acc ms':>9}{'发射数':>6}{'X_raw':>9}{'X_norm':>9}{'X_L_raw':>9}{'X_L_norm':>9}")
for p in pts:
    print(f"{p['mat']:<12}{p['arm']:<8}{p['T']:>9.3f}{p['nl']:>6}{p['raw']:>9.1f}{p['norm']:>9.1f}{p['L_raw']:>9.1f}{p['L_norm']:>9.1f}")
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
print("\n被 FX 帽挡下的行(def 走哈希、nogate 走两遍式)与实测 nogate÷def(accumulate):")
grp = {True: [], False: []}
for m in ms:
    q = {p['arm']: p for p in pts if p['mat'] == m}
    n, sh, sm, tot = moved[m]; r = q['nogate']['T'] / q['def']['T']
    grp[n > 0].append(r)
    print(f"  {m:<12} 挪 {n:>5} 行  Σ哈希周期占 HH {sh/tot*100:5.1f}%  这些行 Σ两遍式÷Σ哈希 = {(sm/sh if sh else float('nan')):.3f}  发射数 def {q['def']['nl']} → nogate {q['nogate']['nl']}  实测 nogate÷def = {r:.3f}")
print(f"  有行被挪的 {len(grp[True])} 阵 GM = {gm(grp[True]):.4f};没有行被挪的 {len(grp[False])} 阵 GM = {gm(grp[False]):.4f}")
print()
for key in ('raw', 'norm', 'L_raw', 'L_norm'):
    # 固定效应:逐阵去均值后单斜率最小二乘
    xs, ys = [], []
    for m in ms:
        q = [p for p in pts if p['mat'] == m]
        mx, my = np.mean([p[key] for p in q]), np.mean([p['T'] for p in q])
        xs += [p[key] - mx for p in q]; ys += [p['T'] - my for p in q]
    xs, ys = np.array(xs), np.array(ys)
    k = (xs @ ys) / (xs @ xs); res = ys - k * xs
    r2 = 1 - (res @ res) / (ys @ ys)
    # 策略对:预测比 = (a_阵 + k·X_臂1) ÷ (a_阵 + k·X_臂2),a_阵 取该阵三臂残差均值为零的截距
    out = {}
    for a1, a2 in (('def', 'off'), ('nogate', 'off'), ('nogate', 'def')):
        pr, me = [], []
        for m in ms:
            q = {p['arm']: p for p in pts if p['mat'] == m}
            a = np.mean([q[x]['T'] - k * q[x][key] for x in q])
            pr.append((a + k * q[a1][key]) / (a + k * q[a2][key])); me.append(q[a1]['T'] / q[a2]['T'])
        lp, lm = np.log(pr), np.log(me)
        sl = (lp @ lm) / (lp @ lp) if (lp @ lp) > 0 else float('nan')
        out[(a1, a2)] = (gm(pr), gm(me), sl, float(np.max(np.abs(lp - lm))))
    print(f"X_{key:<7} k={k*1e3:7.3f} µs/千周期 → 隐含时钟 {1/k/1e3:5.2f} GHz;组内 R²={r2:.3f};残差 RMS={math.sqrt(res@res/len(res))*1e3:5.1f} µs")
    for (a1, a2), (p_, m_, sl, mxe) in out.items():
        print(f"     {a1}÷{a2}: 预测 GM {p_:.4f}  实测 GM {m_:.4f}  实测对预测的对数斜率 {sl:5.2f}  最大单阵 |ln 误差| {mxe:.3f}")

# ---- 时钟固定(不拟合斜率):f 取 ncu 读数(K3 跑满发射 smsp__cycles_active.avg ÷ gpu__time_duration = 1.09–1.10 GHz)----
F_GHZ = 1.10
print(f"\n时钟固定 f = {F_GHZ} GHz(k = {1/F_GHZ:.3f} µs/千周期),只留逐阵截距:")
for key in ('raw', 'norm', 'L_raw', 'L_norm'):
    k = 1 / F_GHZ / 1e3
    res = []; out = {('def', 'off'): [], ('nogate', 'off'): [], ('nogate', 'def'): []}
    for m in ms:
        q = {p['arm']: p for p in pts if p['mat'] == m}
        a = np.mean([q[x]['T'] - k * q[x][key] for x in q])
        res += [q[x]['T'] - a - k * q[x][key] for x in q]
        for (a1, a2) in out:
            out[(a1, a2)].append(((a + k * q[a1][key]) / (a + k * q[a2][key]), q[a1]['T'] / q[a2]['T']))
    res = np.array(res)
    s_ = '  '.join(f"{a1}÷{a2} 预测 {gm([x[0] for x in v]):.4f} 实测 {gm([x[1] for x in v]):.4f}" for (a1, a2), v in out.items())
    print(f"  X_{key:<7} 残差 RMS={math.sqrt(res@res/len(res))*1e3:5.1f} µs;{s_}")

# ---- ncu 时钟读数(可选):data/k3_ncu_long.csv 在时才算(重建命令见 README"输入"一节)----
k3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'k3_ncu_long.csv')
if os.path.exists(k3):
    import csv, collections
    U = {'ns': 1e-9, 'us': 1e-6, 'ms': 1e-3, 's': 1.0}
    dd = collections.defaultdict(dict)
    for r in csv.DictReader(open(k3)):
        try: dd[(r['mat'], r['arm'], r['launch'])][r['metric']] = (float(r['value'].replace(',', '')), r['unit'])
        except ValueError: pass
    fs = sorted((v['smsp__cycles_active.avg'][0] / (v['gpu__time_duration.sum'][0] * U[v['gpu__time_duration.sum'][1]]) / 1e9
                 for v in dd.values() if 'smsp__cycles_active.avg' in v and v.get('gpu__time_duration.sum', (0, ''))[1] in U), reverse=True)
    print(f"\nK3 的 ncu:smsp__cycles_active.avg ÷ gpu__time_duration,最大的 8 个发射 = {fs[7]:.3f}–{fs[0]:.3f} GHz")
