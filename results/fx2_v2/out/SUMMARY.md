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
