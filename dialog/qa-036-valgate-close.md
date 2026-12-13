# qa-036:【值级门关门判据(数据之前入 git)】

## 判据(全部是既有约定判据,本档零新造)

- **对象**:stage1 两态转储 60 阵(base=DBG 2ecce70c 件,new=release 5d26ecb3 件,/tmp/s2valgate/dump/)
  + stage2 三阵×20 遍 release 转储(/tmp/s2valgate/stage2/)。
- **真值**:scipy 现算 T=A@A(scripts/verify_sorted_truth.py 的 load_A_full 同口径,symmetric 镜像)。
- **判**:
  - L1 结构:每行列集合与真值一致 → 必须 0 差
  - L2 序:行内列序严格递增 → 必须 0 违例
  - L3 值:`scripts/l3_diag.py` 归一口径 nerr = |got−want| / Σ|乘积|;
    **NERR_MAX ≤ 1e-10 门线**(答二十八§一.6;
    理论分界:求和次序差 ≲ k·u ≈ 1e-12,漏加/多加一项 ≥ 1/k ≥ 1e-4)
- **判词**:全部转储 L1=L2=0 且 NERR_MAX≤1e-10 → 门关;
  任一转储爆线 → 停,报 Fable,不解释不放宽。
- v1/v2/v3 与同态自比:降级为快筛与旁证,不叫值级门(答二十八§一.6)。

## 跑法

`scripts/s2_valgate_close.py`:按 battery.txt 60 阵 × {base,new} + 3 阵 × 21 转储,
逐个跑 verify_sorted_truth 三层 + l3_diag,汇总逐阵表(阵/件/nnz/L1/L2/L3_bad/NERR_MAX)
入 compare/s2valgate/close_table.csv。纯 CPU,机器 load 高不影响数值正确性,只影响墙钟。

本档 commit 时刻 = 判据生效时刻,早于任何关门数据的产生。
