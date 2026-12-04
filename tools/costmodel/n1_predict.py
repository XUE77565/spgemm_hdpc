#!/usr/bin/env python3
"""n1_predict.py —— qa-025 N1 预测表(答四铁序:先于任何 (a)(b)(c) 判定读数入库)。

预测对象:两遍式发射时长 ÷ 哈希发射时长(同 bin 同行集,原始与归一两口径,f 约掉——答四
"两遍式 ÷ 哈希的发射时长比不需要 f,现在就能算")。
公式(答二 N1 原案,无拟合参数):
  T̂(发射) = max( Σc / (132·B), max_i c )        [周期;除 f 得时间,比值约掉]
  B(哈希) = 每 SM 块数:bin4 14 / bin5 14 / bin7 6 / bin8 3 / bin2-3 8(块宽梯+SMEM 实测注)
  B(两遍式) = 合格行 SMEM 需求最大值决定(launch_bounds (2048>>LOG_NTHR)>>LOG_NTHR=2 的实例梯);
            近似取与哈希同 B(bin8 两核同块数,答三已注"不参与判定")
  c(哈希行) = off 臂 .rt 周期;c(两遍式行) = nogate 臂 .rt 周期(bit63 行)
口径:per (阵, bin, 臂):行集 = nogate 臂 bit63 行(两遍式执行的);哈希侧同行集取 off 臂周期。
输入:/tmp/n1/rt/{mat}.{off|nogate}.{1|2}.rt(相位 A 热轮,两次平均)
输出:compare/batch437/n1_predict.csv + stdout 汇总。
用法:python3 -I tools/costmodel/n1_predict.py
"""
import csv, glob, os
import numpy as np

B_HASH = {4: 14, 5: 14, 7: 6, 8: 3, 9: 2}     # 每 SM 块数(答二注;r0b 时代读数)
NSM = 132

def load(p):
    d = np.loadtxt(p, dtype=np.uint64)
    if d.ndim == 1:
        d = d.reshape(1, -1)
    r = d[:, 6].copy()
    mk = r > 2**62
    d[:, 6] = np.where(mk, r - np.uint64(2**63), r)
    return d.astype(np.float64), mk

def main():
    mats = sorted(set(os.path.basename(p).split('.')[0] for p in glob.glob('/tmp/n1/rt/*.off.1.rt')))
    rows = []
    for m in mats:
        try:
            o1, _ = load(f'/tmp/n1/rt/{m}.off.1.rt'); o2, _ = load(f'/tmp/n1/rt/{m}.off.2.rt')
            n1, k1 = load(f'/tmp/n1/rt/{m}.nogate.1.rt'); n2, k2 = load(f'/tmp/n1/rt/{m}.nogate.2.rt')
        except Exception:
            continue
        if not (len(o1) == len(o2) == len(n1) == len(n2)):
            continue
        both = k1 & k2
        ch = (o1[:, 6] + o2[:, 6]) / 2
        cm = (n1[:, 6] + n2[:, 6]) / 2
        bk = o1[:, 8].astype(int)
        for b in B_HASH:
            sel = both & (bk == b) & (ch > 0) & (cm > 0)
            n = int(sel.sum())
            if n < 20:
                continue
            Sc, Mc = ch[sel].sum(), cm[sel].sum()
            mx = cm[sel].max()
            Bm2 = B_HASH[b]          # 近似:同 bin 同块数(bin8 恒等;其余 bin 的归一口径随 B 变,并排报)
            T_hash = max(Sc / (NSM * B_HASH[b]), ch[sel].max())
            T_bm2 = max(Mc / (NSM * Bm2), mx)
            rows.append(dict(mat=m, bin=b, n=n, ratio_launch=T_bm2 / T_hash,
                             ratio_sum=Mc / Sc, B=B_HASH[b]))
    with open('compare/batch437/n1_predict.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    for r in rows:
        print(f"{r['mat']:<14} bin{r['bin']} n={r['n']:>6} 发射比 T̂(bm2)/T̂(hash)={r['ratio_launch']:.3f}  Σ比={r['ratio_sum']:.3f}  B={r['B']}")
    if rows:
        import statistics
        print(f"\n中位发射比={statistics.median(r['ratio_launch'] for r in rows):.3f};"
              f" 中位 Σ比={statistics.median(r['ratio_sum'] for r in rows):.3f}(差异=发射级项的贡献)")

if __name__ == '__main__':
    main()
