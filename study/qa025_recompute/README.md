# qa025_recompute：qa-025 答复里的复算脚本

外部模型为 `dialog/qa-025-rowlevel-router-plan.md` 的答复写的 4 个只读统计脚本。它们只读 csv / tsv / json，不运行任何项目程序，不需要 GPU，只用 Python 标准库。答复里"复算结果与分歧"一节的每个数都能用它们重新算出来。

对应的库版本：main@3971868，results@3504c0a。

## 输入

`data/` 下的 6 个文件取自 results 分支，可以用下面的命令重建（在仓库根执行）：

```bash
d=study/qa025_recompute/data; mkdir -p $d
git show origin/results:results/prof_p1/out/k3_ncu_long.csv        > $d/k3_ncu_long.csv
git show origin/results:results/cen_rm1/out/r3_ncu_long.csv        > $d/r3_ncu_long.csv
git show origin/results:results/prof_p1/out/p1_shadow.csv.gz       > $d/p1_shadow.csv.gz
git show origin/results:results/prof_p1/out/p1_shadow_phases.csv.gz > $d/p1_shadow_phases.csv.gz
git show origin/results:results/syn_c1/out/g1_cal_cells.csv        > $d/g1_cal_cells.csv
git show origin/results:results/syn_c1/out/g2_cal_cells.csv        > $d/g2_cal_cells.csv
```

sha256 前 16 位：k3 `bc46f15064dcd393`，r3 `8b3bb2aa313f6f07`，p1_shadow `2564c32f6b3d1e87`，phases `e5a08fa9070a86a0`，g1 `40183590727c339a`，g2 `4042069c7e3df8af`。

`d1_policies.py` 另读 main 分支的 `compare/d1_oracle/truth/*.truth.tsv`（约 300 MB）和 `compare/d1_oracle/truth/costlaws_v3b.json`。

## 运行

```bash
cd study/qa025_recompute
python3 -I ncu_launch.py                  # 约 1 秒
python3 -I shadow_labels.py               # 约 1 秒
python3 -I cells_gate.py                  # 约 1 秒
python3 -I d1_policies.py                 # 约 1 分钟;默认仓库根 = ../..,可用 --repo 指定;--truth truth_v2 换真值目录
```

前三个脚本可用 `--data DIR` 指定输入目录。我方运行时加了内存上限：`systemd-run --user --scope -p MemoryMax=4G python3 -I <脚本>`。

## 各脚本算什么，应当得到什么

### ncu_launch.py（答复表的 A–D、M、N 行）

- `[P_I]`：K3 的 30 个发射，4.78–5.50e11；落在 4.85–5.07e11 之外的 3 个，全是 msc10848 的 cm2 臂（4.78 / 5.14 / 5.50）。
- `[pairs]`：把 off 与 cm2 两臂按 (阵, NT, grid) 配对。K3 里 grid ≥ 1000 的 8 对：实测时间比 0.657–0.967；κ_off 1.32–2.10（中位 1.75），κ_cm2 1.21–2.60（中位 1.55），κ 之比 0.73–1.59；max 形式方向判错 4/8。R3 里 grid ≥ 500 的 6 对：κ 之比 0.58–1.91，方向判错 1/6。
- `[occ]`：每 SM 块数。hash_heavy 的 NT128 / 256 / 512 / 1024(HT 8192) / 1024(HT 16253) 实例 = 14 / 6 / 3 / 2 / 1；hash_bm2 的 NT128 / 256 / 512 / 1024 实例 = 16 / 8 / 4 / 2。R3 里有两个例外读数（Si41Ge41H72 的 hash_heavy NT256 是 7、NT512 的 `occupancy_limit_shared_mem` 读成 0），原样打印。
- `[small]`：grid ≤ 100 的发射，K3 有 8 个、R3 有 6 个，时长 18–103 µs。

### shadow_labels.py（F–I、O 行）

- 标签：全 428 赢 210 / 平 171 / 输 47；非微级 336 是 174 / 143 / 19。
- 常数预测器：326/428 = 76.2%；276/336 = 82.1%。
- 标签重测一致：只换基线 374/428 = 87.4%（非微级 94.9%）；两臂都按奇偶轮对半 335/428 = 78.3%（非微级 86.9%）。对应的完美预测器上限：全 428 为 87.6%–93.2%，非微级 93.0%–97.4%。
- 两臂 oracle：朴素差 1.66%（非微级 0.97%）；两个相同臂之间取较快者 GM = 0.9878（非微级 0.9965）；去偏后差 1.11%–1.17%（非微级 0.80%–0.93%）。
- accumulate 相位占计分时间：337 阵，中位 66.2%。

### cells_gate.py（J、K 行）

两种成本单位并排：`raw` = 块周期；`norm` = 块周期 ÷ 每 SM 块数（块数取自 `ncu_launch.py` 的 `[occ]`）。

- 真实训练池，raw：两遍式输的格含 2.17% 的行；遗憾：全走两遍式 1.0016，FX=1.31 为 1.0558，现役门 1.0025（centre 约定）/ 1.0082（edge 约定）；现役门 → 全走两遍式的整体效果 0.9991；每 bin 全有或全无 ÷ 格级 oracle = 1.0016。
- 真实训练池，norm：输的格含 0.11% 的行；现役门遗憾 1.0381，其中 bin9 的 152 行占 3.14 个点，去掉 bin9 后是 1.0069；现役门 → 全走两遍式：s = 9.30%，D = 0.6071，整体效果 0.9635；bin4 上 flop/HT 5.66 那一桶 R = 0.879（raw 是 1.005）。
- 合成 v1，raw：全走哈希行对齐 55.43%、遗憾 2.9923；全走两遍式 44.57%、2.0432；现役门 57.02%、2.9729。norm：50.35% / 2.3532；49.65% / 1.4230；61.43% / 2.3465。

### d1_policies.py（L 行）

同一批 1,749,897 行、24 阵（`--truth truth`）：

| 策略 | 全行对齐 | 乘积加权 | 成本加权 | 遗憾 |
|---|---|---|---|---|
| model | 63.6% | 88.4% | 81.0% | 4.141 |
| default | 65.6% | 44.5% | 59.9% | 1.274 |
| always_hash | 72.2% | 88.6% | 85.8% | 1.066 |

这张表只演示口径的数学性质。真值表是 10 月的旧核；hash / dense / k7 的块形不同，原始周期跨核族不等于时间；study/36 已判这张表漏了相位成本；阵集含 428 的阵。不从它取任何常数。

## 限定

- K3、R3、影子 428 的阵都在测试账里。这些读数只作画像和评测，不进任何系数、函数形态或门值。
- `norm` 单位是由占用数据和记账恒等式推出来的，库里没有同时带逐行周期和发射时长的运行可以直接验证它。答复里把它列为第一个要在训练账上做的判别计时。
