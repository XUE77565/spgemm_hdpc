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

## 第二批（main@6e7b44a，对应 qa-025 的"答 @外部模型（二）"）

4 个脚本，只读 `reference/r0b/*.rt|*.log`、`reference/r0c/*.log`，需要 numpy。门的离线复刻（HT / BMW / FX / legacy）照抄 `tools/costmodel/router_eval.py`@6e7b44a。参数是仓库根，默认 `../..`。

```bash
cd study/qa025_recompute
python3 -I r0c_time.py        # 约 1 秒
python3 -I r0b_cycles.py      # 约 1 分钟(读 44 个 .rt)
python3 -I cell_oracle.py     # 约 1 分钟
python3 -I proxy_check.py     # 约 1 分钟;data/k3_ncu_long.csv 在时末尾多打一行 ncu 时钟
```

### r0c_time.py（判定表第 1、2 行）

- 热轮（每个 log 的第 2–4 轮，每臂 6 个值取中位），11 阵 GM：co（TOTAL − h2d − d2h）nogate/def 0.9710、off/def 1.0518；accumulate 0.9378 / 1.1494。A/A（def1 ÷ def2）：co 0.9922，accumulate 0.9966。
- 四个单开臂对 off 的 accumulate GM：b4 0.9976、b5 0.9918、b7 0.9938、b89 1.0028，逐阵 0.972–1.022。
- 只取计分轮（每臂 2 个值）的 co：0.9604 / 1.0402，即 6e1b9ce 报的数。
- `reference/r0b` 的 log 各只有 1 轮：accumulate 9.00–15.35 ms；同臂两次重复 |ln 比| 中位 0.170、最大 0.402；T = mean(m2) ÷ mean(off) 在 0.782–1.267（af23560 是 0.964）。

### r0b_cycles.py（三问第 1 条；判定表第 3 行）

- `[G]`：G(现役) 1.0273、G(常数) 1.0259，与 `router_eval.py` 报的相同。G_null（off1 对 off2 逐行取小）1.0465。用第 1 次重复选核、第 2 次计分：现役 0.9923、常数 0.9892。
- A/A：HH 行周期和的 |ln(第 1 次 ÷ 第 2 次)|，哈希中位 0.0020、最大 0.0113；两遍式中位 0.0032、最大 0.0250。
- `[pred]`：各策略对在行周期口径下的预测比，raw 与 norm 并排。

### cell_oracle.py（三问第 3 条；判定表第 3 行）

- fid（离线 fits∧¬legacy 对 m2 臂 bit63）：11 阵两次重复都是 0。
- contested 74,483 行、143 格，一次重复选、另一次计分，两个方向平均，相对"全走两遍式"的 Σ周期：现役门 1.0028，格级 oracle 1.0000，逐行 argmin 1.0111，全走哈希 1.3119。

### proxy_check.py（二.5）

- 被 FX 帽挡下的行与实测 nogate ÷ def（accumulate）：有行被挪的 5 阵 GM 0.8681，其余 6 阵 1.0001。
- 固定效应回归 T_acc = a_阵 + k·X，33 个点。斜率放开：X_raw 残差 RMS 25.6 µs（隐含时钟 1.08 GHz）、X_norm 20.9（1.43）、X_L_raw 21.9（1.21）、X_L_norm 13.3（1.45）。nogate ÷ def 实测 GM 0.9378，四式预测 0.9974 / 0.9887 / 0.9128 / 0.9238，实测对预测的对数斜率 17.5 / 3.4 / 0.74 / 0.85。
- 时钟固定 1.10 GHz：残差 RMS 25.6 / 29.6 / 22.9 / 26.5 µs。
- K3 的 ncu：`smsp__cycles_active.avg ÷ gpu__time_duration` 最大的 8 个发射 1.089–1.103 GHz。

### 限定

- 时间来自 `reference/r0c` 的 accumulate 相位（log 没有 ENV 行，流数看不出），周期来自另一批带 `HASH_ROWTIME` 的运行；11 个阵都是小阵（accumulate 0.2–1.1 ms）。
- 发射数和行归属是离线复刻出来的，def 臂没有 `[bm2-stat]` 读数对过。
- `proxy_check.py` 的斜率和截距是在同一批点上拟合的，它给的是解释，不是样本外检验。

## 第三批（main@d4f7d94，对应 qa-025 的"答 @外部模型（三）"）

6 个脚本，只读 `reference/r1/*.rt.gz`、`reference/r1v2/*.rt.gz`、`reference/r0b/*.rt`，需要 numpy。第一个参数是仓库根。门的离线复刻照抄 `tools/costmodel/router_eval.py`@66063f4；`--float` 表示照它用 float64 读 `.rt`（带 bit63 的两遍式周期会被舍入到 2048 的倍数），不加是整数精确读入。

```bash
cd study/qa025_recompute
python3 -I manifest_check.py ../..                       # 约 20 秒
git show origin/results:results/syn_c1/out/g2_cal.txt > data/g2_cal.txt
python3 -I r1_recompute.py ../.. data/g2_cal.txt [--float]   # 约 1 分钟
python3 -I r1v2_cells.py ../.. [out.csv] [--float]       # 约 2 分钟
python3 -I r1v2_permat.py ../.. [--float]                # 约 1 分钟
python3 -I samefeat_rows.py ../..
python3 -I r0b_exact_check.py ../..
```

### manifest_check.py

- r1：400 个 `.rt.gz`，sha256 前 16 位和行数与 MANIFEST.raw 全部相符。
- r1v2：264 个，全部相符；S3 的 6 件为空；N1.m1.2、O1.off.2、W16.off.2、W3.off.1 尾部有残行。

### r1_recompute.py

- 名单 67 阵；缺件只有 vibrobox 的 m1 两件。off 臂 HH 行周期全零的 12 阵加 mbeacxc（37 个 HH 行，同样全零）= dense13.txt。HH 行 <50 跳过 bcsstm38、mark3jac020sc、mbeacxc，入账 52 阵。
- `--float`：GM G(现役) 1.0188、G(常数) 1.0178、b（逐行相对差中位，全部行）0.0151，即 da3628e 报的数。整数读入：1.0186 / 1.0176。
- G_null 1.0277。同口径带宽 |ln(Σ第 1 次 ÷ Σ第 2 次)|：哈希中位 0.0022、最大 0.0133；两遍式 0.0046、0.0249。
- fid：bcircuit 两次重复各 69 行（合计 138），其余为 0。legacy 阵只有 hcircuit。
- contested 145,950 行、178 格，一次重复选、另一次计分，两个方向平均，相对"全走两遍式"的 Σ周期：现役门 1.0021，格级 oracle 1.0002，逐行 argmin 1.0082，全走哈希 1.2732。
- `[hot]`：逐阵 R（全收，模式 2）对 syn_c1 G2（WARMUP_N=1），34 阵，ln(R1 ÷ G2) 中位 −0.0088，|ln| 中位 0.0135，最大 0.0875。

### r1v2_cells.py

- 每个 (阵, bin) 一行，50 格有 ≥30 个 contested 行。池化名单内、bin7–9、n ≥ 4096 的 22 格：G_const GM 1.4670，G(现役门) GM 1.0031（最大 1.038），现役门与格 oracle 选边相同 22/22（归一口径 18/22）。
- fid 在近似式和源码式下都是 0。S2、S2p、S3c 的 bin7 / bin8 是 legacy，没有 contested 行。

### r1v2_permat.py

- 池化名单里有 contested 行的 19 阵。`--float`：G_const GM 1.4787（1.00–2.27），G(现役门) 1.0033（最大 1.0377），G(全哈希) 1.0549，每 bin 整体取较小者 1.0031；照 `r2_fit.py` 的做法留一阵（逐 bin 最小二乘 [1, flop, a_len, cw]）G_model 1.0802，加 flop/cw 项 1.0571。整数读入：1.4787 / 1.0033 / 1.0549 / 1.0031 / 1.0801。
- 模型好过现役门（差 >0.5%）的阵 0 个；现役门好过模型的 7 个（W11p、W12p、W13p、W14p、W16p、W8p、W9p）。
- 归一口径（两遍式周期 × 哈希块数 ÷ 两遍式块数，分母取每 bin 整体较小者）：常数 GM 1.3076，现役门 GM 1.0081，最大 W9p 1.101。

### samefeat_rows.py

- synv2_W13 的 bin8，f/HT ≤ 1.31：2338 行，R 0.699 / 0.688；1.31–2：1768 行，0.807 / 0.801。
- synv2_W12p 的 bin8，f/HT ≤ 1.31：2446 行，R 1.046 / 1.065；1.31–2：1671 行，1.159 / 1.210。两阵这两档的 a_len、flop、est、span、c_nnz 中位相同。

### r0b_exact_check.py

- r0b 11 阵，float64 读入：G(现役) 1.0273、G(常数) 1.0259，contested 74,483 行上逐行 argmin ÷ 常数 1.0111。整数读入：1.0272 / 1.0258 / 1.0109。第二批的 `r0b_cycles.py`、`cell_oracle.py`、`proxy_check.py` 用的是 float64 读法。

### 限定

- R1、R1V2 是 `WARMUP_N=0`、默认流数下采的行周期。合成 W、V、X 族的坐标取自 428 的阵，读数只作诊断。
- `r1v2_permat.py` 的留一阵模型是照 `r2_fit.py` 的做法另写的，没有运行 `r2_fit.py` 本身。
