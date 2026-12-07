#!/usr/bin/env python3
"""router_eval.py —— qa-025 R0-e:行级路由的统一口径脚本(G/D/s + 诊断),所有拟合与评测都经它。

口径(qa-025 §三.3;2026-12-04 外部模型答(二)后:**成本单位未定**——R0-b 判别读数为冷启动轮已作废,等 N1 逐发射时长判别;Σ行周期未过代理有效性(nogate÷def 实测 0.938 vs 预测 0.997),本脚本 G/D/s 停用作筛子,只作诊断):
  行成本 c_k(i)  = 该行在核 k 下的原始块周期;**发射层口径见 n3_eval.py(N3:T̂ 组成比较,本脚本 G/D/s 只作诊断)**;
                   两遍式行在 .rt 里带高位标记(掩掉);单位 = cycle。
  遗憾 G        = Σ c_模型所选(i) ÷ Σ min_k c_k(i)。逐阵报 + 跨阵 GM + 最差阵。1/G ↔ HELIX 97.8%。
  改判行 D      = Σ_改判行 c_模型 ÷ Σ_改判行 c_现役。改判行 = 模型与现役门选了不同核的行。
                   "方向一致" 的定义 = D < 1 − b,b = 同口径 A/A 带宽(R0-b 的两次重复)。
  份额 s        = Σ_改判行 c_现役 ÷ Σ_HH行 c_现役。
  整阵预测      = 1 − h·s·(1−D),h = HH 成本占整阵计分时间(相位图,默认 0.662 中位)。
  现役门(离线复刻)= fits ∧ (FX 门:flop×100 ≤ 371×HT(bin4/5)/ 131×HT(bin7-9)) ∧ (CX:关)
                   ∧ legacy bin(普查判据离线近似);bin0-3/6 无两遍式。
  常数预测器    = 永远选两遍式(fits 时)/ 哈希(其余)——自检锚点。
输入:R0-b 的 .rt 对(同一阵 off 臂与 m2 臂各 2 重复);两臂行序同(d_sort 序)。
用法:python3 -I tools/costmodel/router_eval.py <rt_dir> [mats.txt]
输出:逐阵表(mat, n_hh, s, D, G, G_const)+ 汇总;A/A 带宽 b 自动从两次重复估。
"""
import os, sys, glob, statistics, math
import numpy as np

HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}   # 位图词数预算(fits 代理)
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}          # 现役门(qa-018 裁决,415cb61)
GATED_BUDGET, GATED_FRAC = 64 << 20, 5                   # legacy bin 普查判据(离线近似)
H_DEFAULT = 0.662                                        # HH 占 accumulate 相位中位(外部模型 P 行)


def load_rt(path):
    """返回 (rows×9 float64):row a_len flop est span ov rt crn bkid。rt 高位=两遍式标记,掩掉后另行返回。
    整数精确读入(答(三)定谳:float64 直读把 bit63 两遍式周期舍到 2048 倍数,±1024 周期/行)。"""
    d = np.loadtxt(path, dtype=np.uint64)
    if d.ndim == 1:
        d = d.reshape(1, -1)
    r = d[:, 6].copy()
    mk = r > 2**62                      # 该行实际走了两遍式(真实二进制决策)
    d[:, 6] = np.where(mk, r - np.uint64(2**63), r)
    return d.astype(np.float64), mk     # 周期 <2^40,float64 化无损(2^53 内整数精确)


def legacy_bins(bk_all, flop_all, span_all):
    leg = set()
    for b in HT:
        m = bk_all == b
        if not m.any():
            continue
        g = flop_all[m & (span_all > BMW[b] * 32)].sum()
        t = flop_all[m].sum()
        if g > GATED_BUDGET or g * 100 > GATED_FRAC * t:
            leg.add(b)
    return leg


def gate_take(row, leg):
    """现役门离线复刻:该 HH 行走两遍式与否。row = (flop, est, span, bkid)。"""
    b = int(row[3])
    if b not in HT or b in leg:
        return False
    cw = int(row[2] + 31) // 32
    if not (row[2] > 0 and cw <= BMW[b]):
        return False
    return row[0] * 100 <= FX[b] * HT[b]


def eval_dir(rtdir, mats_file=None):
    mats = [l.strip() for l in open(mats_file)] if mats_file else sorted(set(
        os.path.basename(p).rsplit('.', 3)[0] for p in glob.glob(f'{rtdir}/*.off.1.rt')))
    out = []
    for m in mats:
        def two(arm, rep):
            p = f'{rtdir}/{m}.{arm}.{rep}.rt'
            return load_rt(p) if os.path.exists(p) else None
        to1, to2, tm1, tm2 = two('off', 1), two('off', 2), two('m2', 1), two('m2', 2)
        if any(x is None for x in (to1, to2, tm1, tm2)):
            continue
        o1, _ = to1; o2, _ = to2; m1, mk = tm1; m2, _ = tm2
        if not (len(o1) == len(o2) == len(m1) == len(m2)):
            continue
        # A/A 带宽 b:同臂两次的逐行周期中位相对差
        aa = np.median(np.abs(o2[:, 6] - o1[:, 6]) / np.maximum(o1[:, 6], 1))
        hh = np.isin(o1[:, 8].astype(int), list(HT))
        if hh.sum() < 50:
            continue
        if o1[:, 6][hh].max() <= 0:
            # dense 累积器路径接管(13/13 实证 2026-12-04):hash_product 内 est 占比门翻 dense,
            # 那套核不写 d_rt → rt 全零。这类阵属 L1 矩阵级派发,不在行级 hash 路由域内,整阵排除。
            print(f"[dense路径排除] {m}:off 臂 HH 行周期全零(hash 梯未跑)")
            continue
        # legacy 近似用全阵行(近似:HH 行的 bin 判据)
        leg = legacy_bins(o1[:, 8].astype(int), o1[:, 2], o1[:, 4])
        c_hh = o1[:, 6]          # 哈希周期(off 臂)
        c_m2 = m1[:, 6]          # 两遍式周期(m2 臂,无门)
        take = np.array([gate_take((o1[i, 2], o1[i, 3], o1[i, 4], o1[i, 8]), leg) for i in range(len(o1))])
        take &= hh
        # 保真校验:离线 fits∧¬leg(无 FX 帽,与 m2 臂环境同形)vs 真实 bit63 take;应逐位一致
        sp = o1[:, 4]
        cw = (sp.astype(np.int64) + 31) // 32
        fits = np.zeros(len(o1), bool)
        for b in HT:
            fits |= (o1[:, 8].astype(int) == b) & (cw <= BMW[b]) & (sp > 0)
        fid = int((fits & hh & ~np.isin(o1[:, 8].astype(int), list(leg)) ^ (mk & hh)).sum())
        # 逐行最优
        c_best = np.where(hh, np.minimum(c_hh, c_m2), c_hh)
        c_cur = np.where(take, c_m2, c_hh)     # 现役门所选
        # 常数预测器(fits 全收两遍式;这里以"无门两遍式"近似——差在 fits,与 G 的关系一致)
        c_const = np.where(hh, c_m2, c_hh)
        G = c_cur[hh].sum() / max(c_best[hh].sum(), 1)
        Gc = c_const[hh].sum() / max(c_best[hh].sum(), 1)
        contested = mk & hh & (o1[:, 6] > 0)     # 两重复都真实走两遍式的行(双核都有读数,改判才有意义)
        changed = contested & (take != (c_m2 < c_hh))   # 模型=逐行 argmin 时被改判的行(现役 vs 最优);
                                                          # 限 contested——非 HH/未执行行双臂同为 hash,噪声伪改判
        n_ch = int(changed.sum())
        D = (c_cur[changed].sum() / max(np.where(c_m2 < c_hh, c_m2, c_hh)[changed].sum(), 1)) if n_ch else 1.0
        s = c_cur[changed].sum() / max(c_cur[hh].sum(), 1)
        out.append(dict(mat=m, n_hh=int(hh.sum()), s=s, D=D, G=G, G_const=Gc, aa=aa, n_ch=n_ch,
                        frac_take=take.mean(), fid=fid))
    return out


def main():
    rtdir = sys.argv[1] if len(sys.argv) > 1 else '/tmp/r0b'
    mf = sys.argv[2] if len(sys.argv) > 2 else '/tmp/r0b_mats.txt'
    rows = eval_dir(rtdir, mf)
    print(f"{'mat':<14}{'n_hh':>7}{'take%':>7}{'s':>7}{'D':>7}{'G':>7}{'G_const':>9}{'A/A':>7}{'n_ch':>6}{'fid':>5}")
    for r in rows:
        print(f"{r['mat']:<14}{r['n_hh']:>7}{r['frac_take']*100:>6.0f}%{r['s']:>7.3f}{r['D']:>7.3f}{r['G']:>7.4f}{r['G_const']:>9.4f}{r['aa']:>7.3f}{r['n_ch']:>6}{r['fid']:>5}")
    if rows:
        gm = lambda k: math.exp(sum(math.log(r[k]) for r in rows) / len(rows))
        print(f"\nGM:G(现役门)={gm('G'):.4f}  G(常数=全两遍式)={gm('G_const'):.4f}  "
              f"1/G(现役↔HELIX 97.8%)={1/gm('G'):.4f}")
        print(f"A/A 带宽中位 b={statistics.median(r['aa'] for r in rows):.4f}(方向一致的线:D < 1−b = {1-statistics.median(r['aa'] for r in rows):.4f})")
        print(f"自检锚:恒等于 1.0 的只有逐行 argmin;G_const={gm('G_const'):.4f} 是\"无门常数\"对 oracle 的遗憾,")
        print(f"        G(现役)−G_const = {gm('G')-gm('G_const'):+.4f}(正=现役门劣于无门常数;与 R0-c 同向即自洽)。")
        print("离线门保真:legacy+fits 代理 vs m2 臂 bit63 实际 take,逐位一致(2026-12-04 r0b 11/11 实证;fid=分歧行数)")


if __name__ == '__main__':
    main()
