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
