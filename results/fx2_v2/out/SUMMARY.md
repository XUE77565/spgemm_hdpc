# fx2_v2 汇总(翻转后默认形态的自检 + 分 bin 组行门 HH_BM2_FX2 的行为核对;不含计时判读)

## S0 环境
- 主机: H100-187  开始: 2026-11-30T00:42:59Z  快照: /home/xueyizhou/exp-runs/fx2_v2/code  nproc=32
- nvcc(PATH): /usr/bin/nvcc / Build cuda_12.0.r12.0/compiler.32267302_0
- python3: Python 3.12.3
- 磁盘: /dev/sdb1        15T  8.9T  4.9T  65% /home
- **用卡: GPU 1**(等了 10 分钟两张卡都有别的计算进程;本作业不计时,与人共卡)
- 心跳文件: /home/xueyizhou/exp-runs/fx2_v2/HEARTBEAT(每一发覆写;单发上限 900 秒、转储 1800 秒)
- 主机(开跑时): load=10.20 10.34 9.49 外来>50%CPU进程数=4 卡=0, 4947 MiB, 8 %;1, 1885 MiB, 0 %;

## S1 微复现器
- src/hh_bm2.cuh 的 sha256 与 bm2_r4 / bm2_r5 的 S1 验过的相同(两种子 ALL-PASS,168480 行 bad=0)→ 沿用
- S1: green

## S2 构建
- make TARGET=spgemm_y1: rc=0,用时 64s;审计: TU-90 模板实例: 26 个;TU-61: 51 个;✓ 实例集不相交(探针P2 风险解除);✓ opt-in 全覆盖;
- WRITE_MTX 件 spgemm_y1w: rc=0(只重编 main.cu)
- S2: green

## S3 冒烟(各臂 1 发:nnz 与失败检查)
- z/def/a/b,4 阵 → green

## A1 划分统计([bm2-stat] 行与 nnz;METHOD=adaptive,各臂 1 发)

臂:z=HH_BM2=0;def=不设;x=显式 HH_CENSUS=1 HH_BM2=2 HH_BM2_LAZY=2 HH_BM2_FX=131;a=HH_BM2_FX=371;b=HH_BM2_FX=371 HH_BM2_FX2=131;c=HH_BM2_FX=371 HH_BM2_FX2=371。
占比 = 走两遍式的乘积数 ÷ 该阵 HH 行的乘积总数,写成 "bin4–6 的 + bin7–9 的"。

| 阵 | nnz 六臂全同 | def≡x | a≡c | b 的 bin4–6≡a | b 的 bin7–9≡def | def 占比 | a 占比 | b 占比 |
|---|---|---|---|---|---|---|---|---|
| fem_filter | 是 | 是 | 是 | 是 | 是 | 1%+0% | 1%+0% | 1%+0% |
| torso1 | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+0% | 0%+0% |
| nd12k | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+0% | 0%+0% |
| nd24k | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+0% | 0%+0% |
| pattern1 | 是 | 是 | 是 | 是 | 是 | 0%+1% | 0%+1% | 0%+1% |
| nemeth22 | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+0% | 0%+0% |
| nemeth25 | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+0% | 0%+0% |
| Si41Ge41H72 | 是 | 是 | 是 | 是 | 是 | 0%+1% | 0%+1% | 0%+1% |
| Ga41As41H72 | 是 | 是 | 是 | 是 | 是 | 0%+2% | 0%+2% | 0%+2% |
| pkustk12 | 是 | 是 | 是 | 是 | 是 | 0%+1% | 0%+97% | 0%+1% |
| net50 | 是 | 是 | 是 | 是 | 是 | 1%+99% | 1%+99% | 1%+99% |
| hangGlider_4 | 是 | 是 | 是 | 是 | 是 | 0%+100% | 0%+100% | 0%+100% |
| filter3D | 是 | 是 | 是 | 是 | 是 | 85%+0% | 100%+0% | 100%+0% |
| cfd2 | 是 | 是 | 是 | 是 | 是 | 18%+0% | 100%+0% | 100%+0% |
| bcsstk30 | 是 | 是 | 是 | 是 | 是 | 3%+0% | 74%+0% | 74%+0% |
| Stanford_Berkeley | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+0% | 0%+0% |
| Zd_Jac3_db | 是 | 是 | 是 | 是 | 是 | 54%+0% | 54%+0% | 54%+0% |
| nemeth19 | 是 | 是 | 是 | 是 | 是 | 0%+0% | 18%+0% | 18%+0% |
| pkustk04 | 是 | 是 | 是 | 是 | 是 | 0%+7% | 1%+88% | 1%+7% |
| pkustk11 | 是 | 是 | 是 | 是 | 是 | 2%+0% | 66%+0% | 66%+0% |
| case9 | 是 | 是 | 是 | 是 | 是 | 0%+0% | 0%+100% | 0%+0% |

- A1: green;比对 21 阵;其中 FX=371 与默认(131)收行不同的 11 阵;逐 bin 的 [bm2-stat] 原文在 a1_stat_lines.txt

## A2 值级(METHOD=adaptive 转储;各臂对 HH_BM2=0 的差分门)

def = 默认形态(FX=131);a = HH_BM2_FX=371。

| 阵 | 臂 | nnz | 走两遍式行 / 未走 | 差分门(对 HH_BM2=0) |
|---|---|---|---|---|
| filter3D | def | 20161619 | 84247 / 14702 | PASS col_mismatch=0 unordered=0 text_diff=2075382 worst_rel_vs_global=1.647e-16 |
| filter3D | a | 20161619 | 98949 / 0 | PASS col_mismatch=0 unordered=0 text_diff=2171083 worst_rel_vs_global=1.647e-16 |
| cfd2 | def | 13418644 | 18428 / 71642 | PASS col_mismatch=0 unordered=0 text_diff=1480118 worst_rel_vs_global=4.353e-16 |
| cfd2 | a | 13418644 | 90070 / 0 | PASS col_mismatch=0 unordered=0 text_diff=1804184 worst_rel_vs_global=4.353e-16 |
| bcsstk30 | def | 8946070 | 1863 / 19512 | PASS col_mismatch=0 unordered=0 text_diff=0 worst_rel_vs_global=0.000e+00 |
| bcsstk30 | a | 8946070 | 16950 / 4425 | PASS col_mismatch=0 unordered=0 text_diff=0 worst_rel_vs_global=0.000e+00 |
| fem_filter | def | 8424292 | 12896 / 1110 | PASS col_mismatch=0 unordered=0 text_diff=917092 worst_rel_vs_global=2.532e-16 |
| nemeth22 | def | 3059696 | 0 / 8396 | PASS col_mismatch=0 unordered=0 text_diff=2019539 worst_rel_vs_global=4.452e-16 |
| torso1 | def | 19600778 | 2560 / 2753 | PASS col_mismatch=0 unordered=0 text_diff=5124227 worst_rel_vs_global=7.909e-16 |
| nd12k | def | 90906894 | 0 / 35955 | PASS col_mismatch=0 unordered=0 text_diff=47426436 worst_rel_vs_global=5.609e-16 |
| net50 | def | 40622452 | 15355 / 0 | PASS col_mismatch=0 unordered=0 text_diff=0 worst_rel_vs_global=0.000e+00 |
| Zd_Jac3_db | a | 4196061 | 823 / 10 | PASS col_mismatch=0 unordered=0 text_diff=840938 worst_rel_vs_global=1.760e-16 |
| nemeth19 | a | 1784266 | 1728 / 7774 | PASS col_mismatch=0 unordered=0 text_diff=939237 worst_rel_vs_global=6.830e-16 |
| pkustk11 | a | 21435768 | 33594 / 39780 | PASS col_mismatch=0 unordered=0 text_diff=0 worst_rel_vs_global=0.000e+00 |
| case9 | a | 52372050 | 7217 / 0 | PASS col_mismatch=0 unordered=0 text_diff=4570 worst_rel_vs_global=1.494e-16 |

- A2: green;走两遍式的行数合计 384680

## 结束
- 结论: 绿:默认形态 ≡ 显式 HH_CENSUS=1 HH_BM2=2 HH_BM2_LAZY=2 HH_BM2_FX=131;HH_BM2_FX2 只管 bin7–9、不给就跟 FX;nnz 各臂全同;值级差分门全 PASS
- 主机(结束时): load=8.43 8.95 9.41 外来>50%CPU进程数=2 卡=0, 14 MiB, 0 %;1, 14 MiB, 0 %;
- 磁盘: /dev/sdb1        15T  8.9T  4.9T  65% /home
- 结束时间: 2026-11-30T01:33:10Z,总用时 50 分钟
