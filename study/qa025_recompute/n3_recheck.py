#!/usr/bin/env python3
"""n3_recheck.py —— 答(十一):序报⑨(0bca3ad)N3 读数的核对(只读库内 csv 与 .rt.gz;不运行项目程序)。
用法:python3 -I n3_recheck.py <repo_root>
1. r1 的 67 阵 × off / m2 × 2 件:四件的行数、结构列是否逐行相同;off 臂 HH 行周期全零的阵(dense 路径);
2. 照 n3_eval.py 的做法(按 (bkid, a_len, flop, est, span) 建字典取周期)重算,对 n3_eval.csv 逐格;
3. 改按行号取周期重算:三种组成的 T̂、E;与第 2 步的差;特征键不唯一的行数;
4. 离线 fits∧¬legacy 对 m2 臂真实的两遍式标记(bit63),逐行;
5. 读数:E 的中位(67 阵 / 去掉 dense 阵)、E < 1 − b 的阵数(b 取 n3_eval.py 的写法 / 两次重复各算一遍 E 之差)、
   一次重复选另一次计分的 E、同臂两次重复逐 bin 取小的 G_null、oracle ÷ 全两遍式、oracle ÷ 全哈希;
6. E < 1 − b 的阵逐 bin 拆开:门劈出的两条腿各多少行、超出最优组成的 T̂ 落在哪一类 bin;
7. r1 与 N1 都有的阵:r1 的 T̂(现役门那一项是借周期)对 N4 表的实测时长、对 N1 def 臂自己的 T̂;
8. v3(MX + S2 + T):由 mx_predict.csv / s2_predict.csv 重算逐 (阵, bin) 与逐阵的 E;
9. N1 的 14 阵(三臂都有自己的 .rt 和实测时长):离线门对 def / nogate 臂的 bit63;各臂自己的 T̂ 与实测时长下的 E;
10. DISPATCH_MODEL 的 91 个标签阵对 428 清单、337 清单,以及 n < 5000(预门之下)的阵数。
常数同 n3_eval.py:NSM=114、f=1.77 GHz、T0=1.8 µs、κ=0.5;块数 哈希 14/6/3/2/1、两遍式 16/8/4/2/2。
"""
import collections, csv, gzip, math, statistics as st, sys

root = sys.argv[1]
R1 = f'{root}/reference/r1'
B437 = f'{root}/compare/batch437'
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BUDGET = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}      # hh_smem_words(P, BM, 0, 0)
MASK = (1 << 63) - 1
med = lambda v: st.median(list(v))


def load(p):
    """.rt 一行:行号 nnzA flop est span ov 周期(最高位 = 两遍式核) nnzC bkid → (行号, a_len, flop, est, span, bkid, 周期, 标记)"""
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9:
                continue
            c = int(q[6])
            out.append((int(q[0]), int(q[1]), int(q[2]), int(q[3]), int(q[4]), int(q[8]), c & MASK, c >> 63))
    return out


def fits(span, b):          # 源码式:hh_bm2_fits(cw, cap, budget, vmode=2)(hh_bm2.cuh:32;默认 HH_BM2=2)
    cw = (span + 31) // 32
    return cw > 0 and ((2 * cw + (cw + 31) // 32 + 2) & ~1) <= BUDGET[b]


def that(grid, sc, mx, B):
    if grid <= 0:
        return 0.0
    if grid <= NSM * B:
        return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3


def legs(hc, mc, b):
    """hc / mc = 哈希腿 / 两遍式腿的周期列表 → (T̂ 合计, 哈希腿 T̂, 两遍式腿 T̂)"""
    th = that(len(hc), sum(hc), max(hc, default=0), BH[b])
    tm = that(len(mc), sum(mc), max(mc, default=0), BM[b])
    return th + tm, th, tm


# ---------- 1. 读入 ----------
mats = [l.strip() for l in open(f'{R1}/r1_mats.txt')]
ref = {r['mat']: r for r in csv.DictReader(open(f'{B437}/n3_eval.csv'))}
D = {}
n_same = 0
dense = []
for m in mats:
    F = {(a, r): load(f'{R1}/{m}.{a}.{r}.rt.gz') for a in ('off', 'm2') for r in (1, 2)}
    o1 = F[('off', 1)]
    n_same += all(len(v) == len(o1) and all(x[:6] == y[:6] for x, y in zip(v, o1)) for v in F.values())
    hh = [i for i, x in enumerate(o1) if x[5] in HT]
    if hh and max(o1[i][6] for i in hh) == 0:
        dense.append(m)
    D[m] = (F, hh)
print(f'[1] r1 {len(mats)} 阵;off / m2 各 2 件的行数与结构列(行号、a_len、flop、est、span、bkid)逐行全同的 {n_same} 阵;'
      f'off 臂 HH 行(bin4/5/7/8/9)周期全零的 {len(dense)} 阵:{" ".join(dense)}')


def legacy(o1):
    agg = {}
    for x in o1:
        if x[5] in HT:
            g, t = agg.get(x[5], (0, 0))
            agg[x[5]] = (g + (x[2] if x[4] > BMW[x[5]] * 32 else 0), t + x[2])
    return {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}


# ---------- 2. 照 n3_eval.py 的做法 ----------
def b_method(m):
    F, hh = D[m]
    O = [F[('off', 1)], F[('off', 2)]]; M2 = [F[('m2', 1)], F[('m2', 2)]]
    leg = legacy(O[0])
    key = lambda x: (x[5], x[1], x[2], x[3], x[4])
    off_c = [{key(x): x[6] for x in O[i]} for i in (0, 1)]
    m2_bm2 = [{key(x): (x[6] if (x[7] and x[6] > 0) else None) for x in M2[i]} for i in (0, 1)]
    m2_all = [{key(x): x[6] for x in M2[i]} for i in (0, 1)]
    tH = tM = tG = tO = g1 = g2 = 0.0
    for b in HT:
        rb = [x for x in O[0] if x[5] == b]
        if not rb:
            continue
        def comp(take, hash_c):
            th = []
            for r in (0, 1):
                hc, mc = [], []
                for x in rb:
                    k = key(x); c2 = m2_bm2[r].get(k)
                    if take(x) and c2:
                        mc.append(c2)
                    else:
                        hc.append(hash_c[r].get(k, 0))
                th.append(legs(hc, mc, b)[0])
            return sum(th) / 2, th
        ta = lambda x: fits(x[4], b) and b not in leg
        tg = lambda x: ta(x) and x[2] * 100 <= FX[b] * HT[b]
        h, _ = comp(lambda x: False, off_c); mm, _ = comp(ta, m2_all); g, gg = comp(tg, off_c)
        tH += h; tM += mm; tG += g; tO += min(h, mm, g); g1 += gg[0]; g2 += gg[1]
    bb = abs(math.log(g1 / g2))
    return dict(T_H=tH, T_M=tM, T_G=tG, T_oracle=tO, E=tO / tG, b=bb, G_null=min(g1, g2) / ((g1 + g2) / 2))


BM_ = {m: b_method(m) for m in mats}
nd = 0
for m in mats:
    r, x = ref[m], BM_[m]
    if any(abs(float(r[k]) - round(x[k], 1)) > 0.051 for k in ('T_H', 'T_M', 'T_G', 'T_oracle')) \
            or abs(float(r['E']) - x['E']) > 6e-5 or abs(float(r['b']) - x['b']) > 6e-5 or abs(float(r['G_null']) - x['G_null']) > 6e-5 \
            or (r['E_ok'] == 'yes') != (x['E'] < 1 - x['b']):
        nd += 1
es = [BM_[m]['E'] for m in mats]
print(f'[2] 照 n3_eval.py 的做法重算:与 n3_eval.csv 八列不同的 {nd} 阵(共 {len(ref)} 行);E 中位 {med(es):.4f};'
      f'E < 1 − b 的 {sum(BM_[m]["E"] < 1 - BM_[m]["b"] for m in mats)} 阵;G_null 中位 {med(BM_[m]["G_null"] for m in mats):.4f}')
for m in ('cavity14', 'cavity10', 'cavity13', 'bcircuit', 'memplus'):
    x = BM_[m]
    print(f'    {m:<10} H {x["T_H"]:.1f} / M {x["T_M"]:.1f} / G {x["T_G"]:.1f} → E {x["E"]:.4f}(b {x["b"]:.4f})')
print(f'    n3_eval.py 的 G_null = min(T̂_G 第 1 遍, 第 2 遍) ÷ 两遍平均 = 1 − tanh(b/2),只是 b 的另一种写法:'
      f'最大 |G_null − (1 − tanh(b/2))| = {max(abs(BM_[m]["G_null"] - (1 - math.tanh(BM_[m]["b"] / 2))) for m in mats):.1e}')


# ---------- 3. 按行号取周期 ----------
def mine(m):
    """逐 bin:三种组成 × 两次重复的 (T̂, 哈希腿 T̂, 两遍式腿 T̂, 哈希腿行数, 两遍式腿行数)"""
    F, hh = D[m]
    O = [F[('off', 1)], F[('off', 2)]]; M2 = [F[('m2', 1)], F[('m2', 2)]]
    leg = legacy(O[0])
    out = {}
    for b in HT:
        idx = [i for i in hh if O[0][i][5] == b]
        if not idx:
            continue
        ta = {i: fits(O[0][i][4], b) and b not in leg for i in idx}
        tg = {i: ta[i] and O[0][i][2] * 100 <= FX[b] * HT[b] for i in idx}
        res = {}
        for r in (0, 1):
            hH = [O[r][i][6] for i in idx]
            # 全两遍式:m2 臂自己的周期,腿按 m2 臂真实的标记分
            mM = [M2[r][i][6] for i in idx if M2[r][i][7] and M2[r][i][6] > 0]
            hM = [M2[r][i][6] for i in idx if not (M2[r][i][7] and M2[r][i][6] > 0)]
            # 现役门(借周期):过门行取 m2 臂周期,其余取 off 臂周期
            mG = [M2[r][i][6] for i in idx if tg[i] and M2[r][i][7] and M2[r][i][6] > 0]
            hG = [O[r][i][6] for i in idx if not (tg[i] and M2[r][i][7] and M2[r][i][6] > 0)]
            res[r] = dict(H=legs(hH, [], b) + (len(hH), 0), M=legs(hM, mM, b) + (len(hM), len(mM)), G=legs(hG, mG, b) + (len(hG), len(mG)))
        out[b] = res
    fid = [sum(1 for b in out for i in hh if O[0][i][5] == b and (fits(O[0][i][4], b) and b not in leg) != bool(M2[r][i][7])) for r in (0, 1)]
    return out, fid


MY = {}; FID = {}
for m in mats:
    MY[m], FID[m] = mine(m)


def tot(m, comp, r=None):
    """逐阵 Σ_bin T̂;r=None 取两次重复的平均"""
    s = 0.0
    for b, res in MY[m].items():
        s += (res[0][comp][0] + res[1][comp][0]) / 2 if r is None else res[r][comp][0]
    return s


def orac(m, r_sel=None, r_score=None):
    """逐 bin 在三种组成里取 T̂ 最小的;r_sel / r_score = 选用 / 计分用的重复(None = 两次平均)"""
    s = 0.0
    for b, res in MY[m].items():
        v = lambda c, r: (res[0][c][0] + res[1][c][0]) / 2 if r is None else res[r][c][0]
        pick = min('HMG', key=lambda c: v(c, r_sel))
        s += v(pick, r_score)
    return s


live = [m for m in mats if m not in dense]
dupm = duprows = hhrows = 0
for m in live:
    F, hh = D[m]
    cnt = collections.Counter((x[5], x[1], x[2], x[3], x[4]) for x in (F[('off', 1)][i] for i in hh))
    d = sum(c for c in cnt.values() if c > 1)
    duprows += d; hhrows += len(hh); dupm += d > 0
dl = {c: [abs(math.log(tot(m, c) / BM_[m]['T_' + c])) for m in live] for c in 'HMG'}
dE = [abs(orac(m) / tot(m, 'G') - BM_[m]['E']) for m in live]
print(f'[3] 非 dense 的 {len(live)} 阵 HH 行 {hhrows};特征键 (bkid, a_len, flop, est, span) 不唯一的行 {duprows}({100 * duprows / hhrows:.1f}%),涉及 {dupm} 阵。'
      f'按行号取周期重算,与第 2 步之比的 |ln|:全哈希 中位 {med(dl["H"]):.4f} / 最大 {max(dl["H"]):.4f},'
      f'全两遍式 {med(dl["M"]):.4f} / {max(dl["M"]):.4f},现役门 {med(dl["G"]):.4f} / {max(dl["G"]):.4f};E 之差最大 {max(dE):.4f}')
wm = max(live, key=lambda m: abs(orac(m) / tot(m, 'G') - BM_[m]['E']))
print(f'    E 差得最多的是 {wm}:{BM_[wm]["E"]:.4f} → {orac(wm) / tot(wm, "G"):.4f}')

# ---------- 4. 离线 fits∧¬legacy 对 m2 臂的标记 ----------
bad = {m: FID[m] for m in live if FID[m] != [0, 0]}
print(f'[4] 离线 fits∧¬legacy 与 m2 臂 bit63 不同的行(两次重复):非 dense 的 {len(live)} 阵 {sum(FID[m][0] for m in live)} / {sum(FID[m][1] for m in live)}'
      + (';' + ';'.join(f'{m} {v}' for m, v in bad.items()) if bad else '')
      + f';dense 的 {len(dense)} 阵 {sum(FID[m][0] for m in dense)} 行全不同(没有走 hash 梯)')
print(f'    r1 没有 def 臂:现役门那一项的 FX 那一半在 r1 上没有真实标记可对')


# ---------- 5. 读数 ----------
def readings(ms, tag):
    E = {m: orac(m) / tot(m, 'G') for m in ms}
    bB = {m: abs(math.log(tot(m, 'G', 0) / tot(m, 'G', 1))) for m in ms}                       # n3_eval.py 的 b
    bE = {m: abs(math.log((orac(m, 0, 0) / tot(m, 'G', 0)) / (orac(m, 1, 1) / tot(m, 'G', 1)))) for m in ms}   # 两次重复各算一遍 E
    Ecv = {m: (orac(m, 0, 1) / tot(m, 'G', 1) + orac(m, 1, 0) / tot(m, 'G', 0)) / 2 for m in ms}
    print(f'[5] {tag} {len(ms)} 阵:E 中位 {med(E.values()):.4f};E < 1 − b:b 取两遍 T̂_G 之差 {sum(E[m] < 1 - bB[m] for m in ms)} 阵,'
          f'b 取两遍 E 之差 {sum(E[m] < 1 - bE[m] for m in ms)} 阵;一次选另一次计分的 E < 1 − b(E 之差){sum(Ecv[m] < 1 - bE[m] for m in ms)} 阵,'
          f'|E_cv − E| 最大 {max(abs(Ecv[m] - E[m]) for m in ms):.4f};E < 0.99 的 {sum(E[m] < 0.99 for m in ms)} 阵,0.99 ≤ E < 0.9999 的 {sum(0.99 <= E[m] < 0.9999 for m in ms)} 阵')
    return E, bB, bE, Ecv


E67, _, _, _ = readings(mats, '全部')
E, bB, bE, Ecv = readings(live, '非 dense')
win = [m for m in live if E[m] < 1 - bE[m]]
# G_null:同一臂两次重复之间逐 bin 取小 ÷ 两次平均(与 oracle 同样逐 bin 选,只是候选是同一种组成的两遍)
gn = {c: [sum(min(res[0][c][0], res[1][c][0]) for res in MY[m].values()) / tot(m, c) for m in live] for c in 'HMG'}
print(f'    G_null(同一组成两次重复逐 bin 取小 ÷ 平均)中位 / 最小:全哈希 {med(gn["H"]):.4f} / {min(gn["H"]):.4f},'
      f'全两遍式 {med(gn["M"]):.4f} / {min(gn["M"]):.4f},现役门 {med(gn["G"]):.4f} / {min(gn["G"]):.4f};'
      f'E < 1 − b 的 {len(win)} 阵里 E 最大 {max(E[m] for m in win):.4f}')
# 对三个基线
SO, SH, SM_, SG = (sum(f(m) for m in live) for f in (orac, lambda m: tot(m, 'H'), lambda m: tot(m, 'M'), lambda m: tot(m, 'G')))
print(f'    Σ T̂({len(live)} 阵,µs):全哈希 {SH:.1f} / 全两遍式 {SM_:.1f} / 现役门 {SG:.1f} / 逐 bin 三选一 {SO:.1f};'
      f'÷ 现役门:{SH / SG:.4f} / {SM_ / SG:.4f} / 1 / {SO / SG:.4f};逐 bin 三选一 ÷ 全两遍式 = {SO / SM_:.4f}')
om = {m: orac(m) / tot(m, 'M') for m in live}
bM = {m: abs(math.log(tot(m, 'M', 0) / tot(m, 'M', 1))) for m in live}
lt = [m for m in live if om[m] < 1 - bM[m]]
print(f'    逐阵 逐 bin 三选一 ÷ 全两遍式:中位 {med(om.values()):.4f};< 0.9999 的 {sum(v < 0.9999 for v in om.values())} 阵;低于 1 − b(全两遍式两遍之差)的 {len(lt)} 阵:'
      + ';'.join(f'{m} {om[m]:.4f}(H {tot(m, "H"):.1f} / M {tot(m, "M"):.1f} / G {tot(m, "G"):.1f})' for m in lt))
mg = collections.Counter()
for m in live:
    h, mm, g = tot(m, 'H'), tot(m, 'M'), tot(m, 'G')
    mg['M=G' if abs(mm - g) < 1e-9 else ('M<G' if mm < g else 'M>G')] += 1
    mg['H<M'] += h < mm
print(f'    逐阵:全两遍式与现役门相同(门把合格行全收)的 {mg["M=G"]} 阵,全两遍式低的 {mg["M<G"]} 阵,高的 {mg["M>G"]} 阵;全哈希低于全两遍式的 {mg["H<M"]} 阵')
bw = collections.Counter()
for m in live:
    for b, res in MY[m].items():
        v = {c: (res[0][c][0] + res[1][c][0]) / 2 for c in 'HMG'}
        bw[min('MGH', key=lambda c: v[c])] += 1
print(f'    逐 (阵, bin) {sum(bw.values())} 格的最小者(并列记全两遍式,再现役门):全两遍式 {bw["M"]} / 现役门 {bw["G"]} / 全哈希 {bw["H"]}')

# ---------- 6. E < 1 − b 的阵逐 bin ----------
print(f'[6] E < 1 − b 的 {len(win)} 阵逐 bin(T̂ 两遍平均,µs;腿 = 现役门下 哈希腿行数 + 两遍式腿行数;槽 = 114 × 块数,哈希 / 两遍式):')
cls_ex = collections.Counter(); n_both = n_split = 0
for m in sorted(win, key=lambda m: E[m]):
    parts = []
    for b, res in sorted(MY[m].items()):
        v = {c: (res[0][c][0] + res[1][c][0]) / 2 for c in 'HMG'}
        nh, nm = res[0]['G'][3], res[0]['G'][4]
        nhM, nmM = res[0]['M'][3], res[0]['M'][4]
        ex = v['G'] - min(v.values())
        if nh and nm and nm < nmM:
            cls = 'FX 帽劈'; n_split += 1; n_both += v['G'] > max(v['H'], v['M']) * 1.005
        elif nh and nm:
            cls = 'fits 劈(全两遍式同样两条腿)'
        elif nm == 0 and nmM:
            cls = '门没收行'
        else:
            cls = '同全两遍式'
        cls_ex[cls] += ex
        if ex > 0.05 * v['G'] or '劈' in cls:
            parts.append(f'b{b} {cls} {nh}+{nm}(槽 {NSM * BH[b]}/{NSM * BM[b]}):H {v["H"]:.1f} / M {v["M"]:.1f} / G {v["G"]:.1f}')
    print(f'    {m:<10} E {E[m]:.3f}(b {bE[m]:.3f}):' + ';'.join(parts))
te = sum(cls_ex.values())
print(f'    现役门超出逐 bin 最优的 T̂ 合计 {te:.1f} µs,其中 ' + '、'.join(f'{k} {v:.1f}({100 * v / te:.0f}%)' for k, v in cls_ex.most_common())
      + f';FX 帽劈开的 {n_split} 格里现役门比全哈希、全两遍式都高(> 0.5%)的 {n_both} 格')

# ---------- 7. 与 N1 / N4 表的同阵对照 ----------
n4 = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{B437}/n4_table.csv')):
    n4[r['mat']][int(r['bin'])] = (float(r['hash_us']), float(r['bm2_us']), float(r['split_us']))
own = collections.defaultdict(float)          # N1 各臂自己的 T̂(事后式,n1_judge_clusters.csv 的 That)
for r in csv.DictReader(open(f'{B437}/n1_judge_clusters.csv')):
    own[(r['mat'], int(r['bin']), r['arm'])] += float(r['That'])
both = [m for m in live if m in n4]
print(f'[7] r1 与 N4 表都有的 {len(both)} 阵,只取 N4 表里的 bin(µs;N4 表 = N1 的单流实测发射时长,热轮;r1 = 冷启动轮周期的 T̂,现役门借周期):')
rg, ro, cells = [], [], []
for m in both:
    hs = ms_ = ss = h1 = m1 = g1 = od = 0.0
    for b, (h, mm, s) in sorted(n4[m].items()):
        if b not in MY[m]:
            continue
        v = {c: (MY[m][b][0][c][0] + MY[m][b][1][c][0]) / 2 for c in 'HMG'}
        hs += h; ms_ += mm; ss += s; h1 += v['H']; m1 += v['M']; g1 += v['G']; od += own.get((m, b, 'def'), 0)
        cells.append((m, b, s / mm, v['G'] / v['M'], s, v['G'], own.get((m, b, 'def'), 0)))
    rg.append(math.log(g1 / ss)); ro.append(math.log(od / ss) if od else 0)
    print(f'    {m:<11} 实测 H {hs:7.1f} / M {ms_:7.1f} / 劈 {ss:7.1f} → min÷劈 {min(hs, ms_, ss) / ss:.3f};r1 T̂ H {h1:7.1f} / M {m1:7.1f} / G {g1:7.1f} → {min(h1, m1, g1) / g1:.3f};'
          f'G(r1 借周期)÷ 实测劈 {g1 / ss:.3f},def 臂自己的 T̂ ÷ 实测劈 {od / ss:.3f}')
print(f'    ln(G_r1 ÷ 实测劈):中位 {med(rg):+.3f},范围 {min(rg):+.3f} ~ {max(rg):+.3f};ln(def 臂自己的 T̂ ÷ 实测劈):中位 {med(ro):+.3f},范围 {min(ro):+.3f} ~ {max(ro):+.3f}')
slow = [c for c in cells if c[2] >= 1.29]
print(f'    N4 表里 劈 ÷ 全两遍式 ≥ 1.29 的 {len(slow)} 格在 r1 上的 G ÷ M:' + ';'.join(f'{m} b{b} 实测 {a:.2f} / r1 {t:.2f}' for m, b, a, t, *_ in slow))
print(f'    这 {len(slow)} 格所在的阵:{sorted({c[0] for c in slow})};都在 E < 1 − b 的 {len(win)} 阵里:{all(c[0] in win for c in slow)};'
      f'其余 {len(both) - len({c[0] for c in slow})} 阵在 r1 上 E ≥ 1 − b 的 {sum(1 for m in both if m not in {c[0] for c in slow} and m not in win)} 阵')
print(f'    E < 1 − b 而不在 N1 的阵:{" ".join(m for m in sorted(win, key=lambda m: E[m]) if m not in n4)}')

# ---------- 8. v3 ----------
tv = collections.defaultdict(float); miss = 0
for pc in ('mx_predict.csv', 's2_predict.csv'):
    for r in csv.DictReader(open(f'{B437}/{pc}')):
        if not r['That_post_norm_us']:
            miss += 1
            continue
        tv[(r['mat'].replace('synv3_', ''), int(r['bin']), r['arm'])] += float(r['That_post_norm_us'])
cellsv = {}
for (m, b, a) in tv:
    v = tuple(tv.get((m, b, x), 0) for x in ('off', 'nogate', 'def'))
    if all(v):
        cellsv[(m, b)] = v
ev = [min(v) / v[2] for v in cellsv.values()]
print(f'[8] v3:预测表里没有 T̂ 的行 {miss};三臂齐的 (阵, bin) {len(cellsv)} 格,E 中位 {med(ev):.4f},最小 {min(ev):.3f}')
for mx in ('MX1_b4b8', 'MX2_b7b9', 'MX3_b5b8', 'MX4_split'):
    cs = {b: v for (m, b), v in cellsv.items() if m == mx}
    H, M_, G = (sum(v[i] for v in cs.values()) for i in range(3)); O = sum(min(v) for v in cs.values())
    print(f'    {mx:<10} 逐 bin E ' + ' / '.join(f'b{b} {min(v) / v[2]:.3f}' for b, v in sorted(cs.items()))
          + f';逐阵 Σ:H {H:.1f} / M {M_:.1f} / G {G:.1f},逐 bin 三选一 {O:.1f} → E {O / G:.3f},÷ 全两遍式 {O / M_:.3f},÷ 全哈希 {O / H:.3f}')
s0 = {k: v for k, v in cellsv.items() if not k[0].startswith('MX') and k[0].endswith('.s0')}
wv = collections.Counter('HMG'[min(range(3), key=lambda i: v[i])] for v in s0.values())
notm = sorted((k for k, v in s0.items() if min(v) < v[1] * 0.995), key=lambda k: s0[k][1] / min(s0[k]))
print(f'    S2 + T 的 .s0 一半 {len(s0)} 格:最小者 全哈希 {wv["H"]} / 全两遍式 {wv["M"]} / 现役门 {wv["G"]};现役门 ÷ 全哈希 的中位 {med(v[2] / v[0] for v in s0.values()):.4f};'
      f'全两遍式比最小者高 0.5% 以上的 {len(notm)} 格:' + ';'.join(f'{k[0][:-3]} {s0[k][1] / min(s0[k]):.3f}' for k in notm))
pr = [abs(math.log((min(cellsv[(k[0][:-3] + ".s0", k[1])]) / cellsv[(k[0][:-3] + ".s0", k[1])][2]) / (min(v) / v[2])))
      for k, v in cellsv.items() if k[0].endswith('.s1') and (k[0][:-3] + '.s0', k[1]) in cellsv]
print(f'    同格 .s0 / .s1 两行(.s1 的周期是 seed 0 的第 2 遍)E 之差的 |ln|:中位 {med(pr):.4f},最大 {max(pr):.4f}(n={len(pr)})')

# ---------- 9. N1 的 14 阵:三臂各有自己的 .rt 与实测时长 ----------
N1 = f'{root}/reference/n1/rt'
n1m = sorted({r['mat'] for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv'))})
fd = [0, 0]; fn = [0, 0]; nrow = 0; nbm = [0, 0]
for m in n1m:
    for r in (1, 2):
        A = {a: load(f'{N1}/{m}.{a}.{r}.rt.gz') for a in ('off', 'nogate', 'def')}
        leg = legacy(A['off'])
        for i, x in enumerate(A['off']):
            b = x[5]
            if b not in HT:
                continue
            ta = fits(x[4], b) and b not in leg
            tg = ta and x[2] * 100 <= FX[b] * HT[b]
            fn[r - 1] += ta != bool(A['nogate'][i][7]); fd[r - 1] += tg != bool(A['def'][i][7])
            nbm[r - 1] += A['def'][i][7]
            nrow += r == 1
print(f'[9] N1 的 {len(n1m)} 阵 HH 行 {nrow}:离线 fits∧¬legacy 与 nogate 臂 bit63 不同的行 {fn[0]} / {fn[1]}(两次重复);'
      f'离线现役门(加 FX 帽)与 def 臂 bit63 不同的行 {fd[0]} / {fd[1]};def 臂走两遍式的行 {nbm[0]} / {nbm[1]}')
tp = collections.defaultdict(float); tmz = collections.defaultdict(float)
for r in csv.DictReader(open(f'{B437}/n1_predict_launch.csv')):
    tp[(r['mat'], int(r['bin']), r['arm'])] += float(r['That_post_norm_us'])
for r in csv.DictReader(open(f'{B437}/n1_judge_clusters.csv')):
    tmz[(r['mat'], int(r['bin']), r['arm'])] += float(r['dur'])
print('    逐阵 Σ_bin(三臂都有发射的 bin;µs):各臂自己的 T̂ → E_T̂;实测发射时长 → E_实测;逐 bin 三选一 ÷ 全两遍式')
et, em, wt, wm_ = [], [], collections.Counter(), collections.Counter()
ST = [0.0] * 4; SMs = [0.0] * 4
for m in n1m:
    bs = sorted({b for (mm, b, a) in tp if mm == m and all((m, b, x) in tp for x in ('off', 'nogate', 'def'))})
    T = [[tp[(m, b, a)] for a in ('off', 'nogate', 'def')] for b in bs]
    Mz = [[tmz[(m, b, a)] for a in ('off', 'nogate', 'def')] for b in bs]
    sT = [sum(t[i] for t in T) for i in range(3)] + [sum(min(t) for t in T)]
    sM = [sum(t[i] for t in Mz) for i in range(3)] + [sum(min(t) for t in Mz)]
    # 照 T̂ 逐 bin 选、按实测计分
    pick = sum(z[min(range(3), key=lambda i: t[i])] for t, z in zip(T, Mz))
    for t, z in zip(T, Mz):
        wt['HMG'[min(range(3), key=lambda i: t[i])]] += 1; wm_['HMG'[min(range(3), key=lambda i: z[i])]] += 1
    et.append(sT[3] / sT[2]); em.append(sM[3] / sM[2])
    for i in range(4):
        ST[i] += sT[i]; SMs[i] += sM[i]
    print(f'    {m:<11} bin {bs}:T̂ H {sT[0]:7.1f} / M {sT[1]:7.1f} / G {sT[2]:7.1f} → {sT[3] / sT[2]:.3f};实测 H {sM[0]:7.1f} / M {sM[1]:7.1f} / G {sM[2]:7.1f} → {sM[3] / sM[2]:.3f};'
          f'÷ 全两遍式 T̂ {sT[3] / sT[1]:.3f} / 实测 {sM[3] / sM[1]:.3f};照 T̂ 选、实测计分 ÷ 实测三选一 {pick / sM[3]:.3f}')
print(f'    E 中位:T̂ {med(et):.4f},实测 {med(em):.4f};E < 0.95 的阵:T̂ {sum(e < 0.95 for e in et)},实测 {sum(e < 0.95 for e in em)};'
      f'逐 bin 最小者 T̂ 全哈希 {wt["H"]} / 全两遍式 {wt["M"]} / 现役门 {wt["G"]},实测 {wm_["H"]} / {wm_["M"]} / {wm_["G"]}')
print(f'    {len(n1m)} 阵合计:T̂ H {ST[0]:.1f} / M {ST[1]:.1f} / G {ST[2]:.1f} / 三选一 {ST[3]:.1f}(÷ G {ST[3] / ST[2]:.4f},÷ M {ST[3] / ST[1]:.4f});'
      f'实测 H {SMs[0]:.1f} / M {SMs[1]:.1f} / G {SMs[2]:.1f} / 三选一 {SMs[3]:.1f}(÷ G {SMs[3] / SMs[2]:.4f},÷ M {SMs[3] / SMs[1]:.4f})')

# ---------- 10. DISPATCH_MODEL 的标签阵 ----------
lab = [r['mat'] for r in csv.DictReader(open(f'{B437}/mrg3_labels.csv'))]
m428 = {r['mat'] for r in csv.DictReader(open(f'{root}/reference/mats_428.csv'))}
m337 = {r['mat'] for r in csv.DictReader(open(f'{root}/compare/l0_337/b_337.csv'))}
ms = sorted(float(r['ms']) for r in csv.DictReader(open(f'{B437}/mrg3_labels.csv')))
nn = {r['mat']: int(r['n']) for r in csv.DictReader(open(f'{B437}/features.csv'))}
sm = {x for x in m428 if nn[x] < 5000}
print(f'[10] 428 清单里 n < 5000(预门 L0_PREGATE_N 之下,DISPATCH_MODEL 说了算)的 {len(sm)} 阵,其中是标签阵的 {len(sm & set(lab))};'
      f'337 清单里 n < 5000 的 {len(sm & m337)};标签阵里 n ≥ 5000 的 {sum(nn[x] >= 5000 for x in lab)}')
print(f'     mrg3_labels.csv {len(lab)} 阵:在 mats_428.csv 里 {sum(x in m428 for x in lab)},在 compare/l0_337/b_337.csv({len(m337)} 阵,全在 428 里:{m337 <= m428})里 {sum(x in m337 for x in lab)};'
      f'428 − 337 = {len(m428 - m337)} 阵,与标签阵相同:{(m428 - m337) == set(lab)};标签阵的 ms:{ms[0]} ~ {ms[-1]},中位 {ms[len(ms) // 2]}')
