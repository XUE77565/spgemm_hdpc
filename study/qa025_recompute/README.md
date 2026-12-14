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

## 第四批（main@97079b9，对应 qa-025 的"答 @外部模型（四）"）

4 个脚本，只用 Python 标准库。前两个只读 `reference/r1/*.off.1.rt.gz`、`reference/r1v2/*.off.1.rt.gz`，第一个参数是仓库根；第三个不读任何文件；第四个只读 `compare/batch437/n1_launches.csv`。

```bash
cd study/qa025_recompute
python3 -I bin_rule_check.py ../..        # 约 2 分钟
python3 -I r1_feature_ranges.py ../..     # 约 1 分钟
python3 -I v3_cells_arith.py              # 约 1 秒
python3 -I n1_selfcheck1.py ../..         # 约 1 秒
```

### bin_rule_check.py

- est 表长梯（est ≤ 4096 时目标 est×150÷100，以上取 est；表长从 32 翻倍，封顶 16384；bin = 翻倍次数）对 `.rt` 第 9 列 bkid。172 ≤ est ≤ 16384 的行：r1 67 阵 187,776 行相同、0 行不同；r1v2 44 阵 313,621 行相同、0 行不同。合计 501,397。
- est > 16384 的行：r1 没有；r1v2 133,139 行，bkid 全是 13。
- 照我们对 v4 diter 门（K:3464–3478，默认参数）的读法应进 bin13、实际在梯上的行：r1 9,405，r1v2 201,097，合计 210,502。

### r1_feature_ranges.py

真实训练池 HH 行（off.1 件，周期非零）的特征范围，p10 / p50 / p90：

| bin | 行数 | 阵数 | a_len | flop÷est | span÷(BMW×32) | est 在桶内的对数位置 |
|---|---|---|---|---|---|---|
| 4 | 110,767 | 54 | 7 / 21 / 37 | 1.00 / 2.96 / 5.32 | 0.008 / 0.019 / 0.207 | 0.08 / 0.37 / 0.80 |
| 5 | 32,901 | 41 | 5 / 34 / 75 | 1.00 / 2.68 / 6.65 | 0.011 / 0.112 / 0.297 | 0.06 / 0.32 / 0.80 |
| 7 | 8,787 | 9 | 2 / 4 / 7 | 1.00 / 1.00 / 1.00 | 0.089 / 0.184 / 1.470 | 0.05 / 0.76 / 0.76 |
| 8 | 89 | 7 | 56 / 114 / 273 | 1.00 / 1.09 / 2.29 | 0.038 / 0.053 / 0.135 | 0.05 / 0.33 / 0.74 |
| 9 | 153 | 2 | 131 / 215 / 348 | 1.20 / 1.88 / 2.44 | 0.068 / 0.068 / 0.068 | 0.66 / 0.80 / 0.85 |

span 在 1/8 位图预算以内的行：bin4 81.5%，bin5 52.6%，bin7 16.3%，bin8 68.5%，bin9 100%。

### v3_cells_arith.py

照 `tools/train_synth/gen_synthv3.py`@f3ff621 的公式和源码常数另写的期望值算术，没有运行生成器，没有读 `.mtx`。

- 71 格（R 40 / Q 18 / P 3 / S 10）× 2 种子 = 142。span 只有 0.5 和 0.98 两档；a_len 在 R 格里 dup 1.5 / 4 / 16 是 32、dup 64 是 128；每个 bin 的靶行 est 都在桶的几何中点附近。
- 靶行期望落点不在目标 bin 的格：0 个。1024 条重行与靶行同 bin 的格：32 / 71。
- S_b7s、S_b8s、S_b9s 的同 bin 发射是 1536 行（512 + 1024）。
- P0：重行 est 2429（bin7）。P1：重行 est 6698（bin8），另一批 4096 行 est 8516（bin9 下沿）。P2：重行 est 11803（bin9），另一批 est 37046（bin13）。
- 混合阵（`build_multi`，第 2 格聚合行实际乘第 1 格的重行）：MX1 两格都是 flop 3872、est 241、bin4；MX2 都是 flop 30880、est 1930、bin7；MX3 是 flop 7712 与 30848、est 482、bin5；MX4 两格都是 flop 7168、est 4422、bin8、f/HT 0.88。行内重复列的概率约 (a_len−1)÷1024：MX4 是 0.50。

### n1_selfcheck1.py

- 23170 条发射，84 个进程，流 id 只有一个，相邻发射重叠 0 处；每进程发射数整除 7，各轮核序列与首轮相同。
- 自检 1（弃首轮，两进程合并 12 个热轮为一簇，簇中位 ≥ 50 µs，(max − min) ÷ 中位 ≤ 5%）：全部核 177 簇、超线 83（47%）；只看 hash_heavy / hash_bm2 是 69 簇、超线 34。HH 发射共 107 簇，38 簇中位 <50 µs。
- 逐阵 (max − min) ÷ 中位的中位（全部核）：ex19 11.7%、g7jac100 11.3%、g7jac120sc 9.5%、bcsstk38 8.0%、vibrobox 6.3%、hcircuit 4.9%、graham1 4.8%、memplus 4.4%、circuit_3 3.2%、crystm02 3.0%、af23560 2.8%；N2 2.2%、N3 1.5%、N5 2.3%。四分位距 ÷ 中位的逐阵中位 0.4%–4.9%。
- 真阵 153 簇：各热轮时长 ÷ 簇中位的中位 0.999–1.001；时长对前置空隙的秩相关中位 +0.09；进程 2 ÷ 进程 1 的中位之比的中位 1.0018。
- 稳定名单（N 族三格、af23560、crystm02、memplus）里 grid ≥ 2 倍槽数的发射：hash_heavy 7 个（off 臂），hash_bm2 12 个（def、nogate 各 6 个）。

### 限定

- `v3_cells_arith.py` 给的是期望值，不含 MinHash 估计的噪声；落点以采数后的 bkid 为准。
- est 梯的核对范围是 R1、R1V2 这 111 阵的 off 臂；diter 门那一行是我们对源码的读法与数据不符的计数，原因没有查清。

## 第五批（main@9891bbc，对应 qa-025 的"答 @外部模型（五）"）

4 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/n1/rt/*.rt.gz`、`reference/mx/*`、`reference/r1`、`reference/r1v2`、`compare/batch437/n1_launches.csv`、`compare/batch437/n1_predict.csv`。

```bash
cd study/qa025_recompute
python3 -I n1_first_compare.py ../..        # 约 3 秒;SM 数默认 114
python3 -I n1_first_compare.py ../.. 132    # 同一张表按 132 个 SM 出
python3 -I hotcold_sum.py ../..             # 约 3 秒
python3 -I mx_check.py ../..                # 约 2 秒
python3 -I mx_samerow.py ../..              # 约 3 秒
```

### n1_first_compare.py

- 第 1 节：`n1_predict.csv` 由库里的 84 件复现，26 行，最大差 0。B 表改成哈希 14 / 6 / 3 / 2 / 1 后变的 6 行：bcsstk38、g7jac100、g7jac120sc、vibrobox、synv2_N2 的 bin5，synv2_N5 的 bin7。
- 第 2 节：107 个 HH 发射簇按"核名 + 块宽 + grid = 行数"全部唯一归到 (bin, 核)。
- 第 3 节：grid ≤ 8 的 16 个发射，时长 = 1.8 µs + max c ÷ 1.770 GHz，残差 RMS 0.5 µs；哈希 9 个 1.768，两遍式 7 个 1.773。
- 第 4 节（f、T0 固定为第 3 节的读数）：grid ≥ 2×132×B 的 47 个发射里，按 132 个 SM 有 12 个高于上界 Σc ÷ 槽 + max c，按 114 个 SM 是 0 个；10 个最深的发射解出的有效 SM 数中位 107.4 / 112.3 / 116.5（κ = 0 / 0.5 / 1）；memplus def 臂 bin9 的哈希发射（124 行）时长是 T0 + max c ÷ f 的 1.427 倍。
- 第 5 节（SM 114）：κ 在 24 个哈希大发射上是 0.44–0.86，中位 0.55；30 个两遍式大发射上是 0.35–0.95，中位 0.48。
- 第 6 节（SM 114）：两遍式 ÷ 哈希，grid ≥ 2 倍槽数的 16 对；去掉 bin8、两侧都由吞吐项定的 13 对，原始 ln 中位 +0.190（13 对全为正），归一 ln 中位 −0.030、|ln| 中位 0.031、最大 0.075；两侧自检 1 都过的 6 对，归一 |ln| 中位 0.017。事先写下的归一预测对实测：N2 bin4 0.783 对 0.785，N3 bin7 0.519 对 0.519，N5 bin8 0.534 对 0.547，af23560 bin4 0.614 对 0.633。
- 第 7 节（SM 114，f = 1.77，T0 = 1.8）：(a) 原式的 |ln| 中位 0.184（全部 24 个）/ 0.145（自检 1 过线 12 个）/ 0.106（稳定名单 7 个）；事后式 T0 + [Σc ÷ 槽 + 0.5·max c] ÷ f 是 0.024 / 0.013 / 0.012。(c) 在 grid > 8 的 23 个小发射上是 0.013；f 取 1.10 时是 0.461。(b) 按绝对时长：原式 原始 0.119、归一 0.188；事后式 原始 0.169、归一 0.023。原始单位下 28 个两遍式大发射有 12 个低于吞吐下界，归一下 0 个。事后式在全部 107 个发射上：ln 中位 +0.008，|ln| 中位 0.021，超过 0.10 的 5 个。

### hotcold_sum.py

热（n1，单流热轮）对冷（r1 / r1v2）的 Σ周期，同一种组成（n1 off 对 r1 off，n1 nogate 对 r1 m2）。≥20 行的格：哈希 29 格，|ln| 中位 0.0043，最大 0.0180，超 0.03 的 0 个；两遍式 26 格，中位 0.0092，最大 0.0292，超 0.03 的 0 个。

### mx_check.py

- 四阵各有 18430 个非空行。靶行：MX1 bin4（flop 3872）与 bin8（75680），MX2 bin7（30880）与 bin9（185312），MX3 bin5（7712）与 bin8（302720），MX4 bin8 的 7168 与 38400 两组，每组 8191 行。重行落在 HH bin 的：MX1 bin8 1013 条，MX3 bin8 1021 条，MX4 bin5 81 / bin7 694 / bin8 27 条。
- MX4 bin8 的 Σ周期（M）：全哈希 1919.25，全两遍式 2452.65，按门劈（def 臂）1769.95，按门劈（搬别的臂的周期）1875.55。过门那组 8191 行的两遍式周期：def 臂 444.77，nogate 臂 564.90，比 1.270。
- 写在 nsys 之前的预测（T̂ = 1.8 µs + [Σc ÷ (114·B) + 0.5·max c] ÷ 1.77 GHz，各臂自己的周期，单次采数；µs，归一）：

| 阵 | 臂 | bin | 核 | grid | T̂ |
|---|---|---|---|---|---|
| MX1 | off | 4 / 8 | 哈希 | 8191 / 9204 | 333.6 / 5931.5 |
| MX1 | def | 4 / 8 / 8 | 哈希 / 哈希 / 两遍式 | 8191 / 8191 / 1013 | 333.8 / 5696.2 / 208.5 |
| MX1 | nogate | 4 / 8 | 两遍式 | 8191 / 9204 | 311.7 / 4219.2 |
| MX2 | off | 7 / 9 | 哈希 | 8191 / 8191 | 2194.2 / 18473.6 |
| MX2 | def | 7 / 9 | 哈希 | 8191 / 8191 | 2197.1 / 18500.6 |
| MX2 | nogate | 7 / 9 | 两遍式 | 8191 / 8191 | 1560.3 / 13603.9 |
| MX3 | off | 5 / 8 | 哈希 | 8191 / 9212 | 657.0 / 18253.7 |
| MX3 | def | 5 / 8 | 哈希 | 8191 / 8808 | 656.9 / 18140.4 |
| MX3 | nogate | 5 / 8 | 两遍式 | 8191 / 9212 | 575.5 / 14222.5 |
| MX4 | off | 8 | 哈希 | 16409 | 4813.9 |
| MX4 | def | 8 / 8 | 哈希 / 两遍式 | 8191 / 8218 | 3340.0 / 1129.6 |
| MX4 | nogate | 8 | 两遍式 | 16409 | 6176.7 |

  原始单位（两遍式也用哈希的块数）下不同的四个：MX1 nogate bin4 350.5，MX2 nogate bin7 2061.3、bin9 26960.0，MX3 nogate bin5 754.2。

### mx_samerow.py

同一批行、同一个核，nogate 臂 ÷ def 臂的 Σ周期：MX4 bin8 的 8218 行 1.270（按行号十等分 1.216–1.308），MX1 bin8 的 1013 行 0.961，MX3 bin8 的 404 行 0.946；N1 的 bcsstk38 bin4 1598 行 1.044，vibrobox bin7 96 行 1.332，memplus bin9 28 行 1.999。哈希一侧 off 臂 ÷ def 臂：MX4 bin8 的 8191 行 0.989。

### 限定

- SM 数 114 出自 USAGE.md:174 与数据的三项核对，没有读过设备属性；132 是 K:6357 的常数。
- 尾项系数 0.5 和"事后式"是看着这 107 个发射定的，不是判定读数。
- `reference/mx` 每臂只有一次采数。MX4 的 bin5、bin7 是 legacy 形态（`[bm2-stat]` 的 leg=1），块数没有核对，不出预测。

## 第六批（main@cb64fab，对应 qa-025 的"答 @外部模型（六）"）

4 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/mx/*.rt.gz`、`reference/n1/rt/*.rt.gz`、`reference/r1`、`reference/r1v2`、`compare/batch437/` 下的 `mx_launches.csv`、`mx_predict.csv`、`n1_launches.csv`、`n1_predict_launch.csv`、`n1_judge_clusters.csv`。常数：SM 114、f 1.77 GHz、T_launch 1.8 µs、尾项系数 0.5。深度 = grid ÷ (114 × 每 SM 块数)。

```bash
cd study/qa025_recompute
python3 -I mx_launch_check.py ../..     # 约 5 秒
python3 -I n1_formal.py ../..           # 约 5 秒
python3 -I legacy_b.py ../..            # 约 1 秒
python3 -I bin13_check.py ../..         # 约 2 分钟
```

### mx_launch_check.py

- `mx_predict.csv` 36 行的 grid、Σc、max c 与 rep1 的 `.rt` 相同；30 个 T̂ 最大差 0.05 µs。
- `mx_launches.csv` 6552 条、24 个进程、同一个流；每个进程的发射数整除 7，各轮核序列相同，相邻发射重叠 0 处。HH 簇 36 个全部唯一归到 (bin, 核)，其中 legacy 形态 6 个。
- ln(T̂ ÷ 12 个热轮的中位)，T̂ 用 rep1 的周期、各核自己的块数：哈希 17 个 |ln| 中位 0.006；深度 ≥ 2 的 14 个 0.005，最大 0.015。两遍式 13 个 0.013；深度 ≥ 2 的 9 个 0.013，最大 0.068；深度 1–2 的 1 个 +0.074。深度 ≥ 2 的 23 个发射深度 4.4–72，尾项占 T̂ 的 0.8–12.8%，max c ÷ 平均 c 为 1.13–2.31。
- 同一批深度 ≥ 2 的发射换常数（哈希 / 两遍式的 |ln| 中位）：尾项系数 0 是 0.022 / 0.068，1 是 0.014 / 0.038；SM 数 132 是 0.146 / 0.155。两遍式改用哈希的块数：bin4 +0.109、bin5 +0.270、bin7 +0.274、bin9 +0.628。
- 12 轮 (最大 − 最小) ÷ 中位 > 5% 的两个发射：MX2 bin9 nogate 5.6%，ln −0.056（rep2 的周期 −0.030）；MX3 bin8 nogate 8.2%，ln −0.068（rep2 −0.025）。
- 每 bin 的 nogate ÷ off，实测对预测的 ln：MX1 bin4 +0.007、bin8 −0.014；MX2 bin7 −0.006、bin9 −0.047；MX3 bin5 −0.006、bin8 −0.066；MX4 bin8 +0.000。MX4 bin8 按门劈 ÷ 全哈希：实测 0.929，def 臂自己的周期预测 0.928，搬别的臂的周期预测 0.988；按门劈 ÷ 全两遍式 0.724。
- 同行同核，MX4 bin8 过门的 8218 行，nogate ÷ def：rep1 1.270，rep2 1.260，交叉 1.273 / 1.256；不过门的 8191 行哈希 off ÷ def 0.989 / 0.984。MX1 bin8 的 1013 行 0.961 / 0.997，MX3 bin8 的 404 行 0.946 / 0.929。
- A/A：Σ周期 rep1 ÷ rep2，36 组 |ln| 中位 0.0026，最大 0.0417；行数 ≥ 1000 的 23 组中位 0.0015。发射时长进程 1 ÷ 进程 2，36 簇 |ln| 中位 0.0035，最大 0.0260。

### n1_formal.py

- `n1_predict_launch.csv` 107 行由 84 件 `.rt` 复现，T̂ 最大差 0.005 µs。
- (a) 事后式 / 原式：哈希深度 ≥ 2 的 24 个 0.024 / 0.184，两遍式 30 个 0.022 / 0.181；深度 1–2 的哈希 5 个 0.036，两遍式 9 个 0.083。全部 107 个 |ln| 中位 0.021，超 0.10 的 5 个。(c) 23 个 0.013。深度 ≥ 2 的 54 个发射 max c ÷ 平均 c 中位 1.74，范围 1.32–8.74。
- (b) 判定对象 13 对（深度 ≥ 2、去 bin8、两侧吞吐项定）：事后式含 T0 0.041，去 T0 0.038，max 形 0.031。两侧 spread ≤ 5% 的 6 对（加不加 ≥ 50 µs 都是 6 对）：0.017 / 0.016 / 0.017。全部 30 个同 grid 对里两侧 spread ≤ 5% 且 ≥ 50 µs 的是 9 对。按 bin（事后式含 T0）：bin4 的 7 对 0.053，bin5 的 4 对 0.019，bin7 的 2 对 0.021。
- SMEM：每 SM 块数 = min(2048 ÷ 块宽, ⌊233472 ÷ (每块需求 + R)⌋)。哈希每块需求 14608 / 33040 / 57600 / 115200 / 228832 B：R = 0 给 15 / 7 / 4 / 2 / 1，R = 1024 给 14 / 6 / 3 / 2 / 1。hcircuit bin4 的需求是 11024 B，两种 R 都给 16。每块需求由 `n1_judge_clusters.csv` 的 B_smem 列反推，bin5、bin7 有两个候选值分不开。

### legacy_b.py

- hcircuit 的哈希发射，B 取表值 / 取 16、7、4 时的 ln：bin4 三臂 +0.024、+0.022、+0.028 / −0.070、−0.074、−0.064；bin7 三臂 −0.125、−0.063、−0.045 / −0.253、−0.192、−0.171；bin5（32 行）不变。改后全部 107 个里超 0.10 的是 7 个。
- MX4 的 legacy 腿：bin7 的 694 行，B = 3 时 +0.206、+0.174、+0.146（off、def、nogate），B = 4 时 +0.010、−0.021、−0.050。

### bin13_check.py

- r1 67 阵、r1v2 44 阵的 off.1 件。172 ≤ est ≤ 16384 的行：梯 == bkid 187,776 + 313,621，不同 0。v4 门按默认地板（2048 / 4096）应进 13 的是 9,405 + 201,097 行；地板换成 999999999 是 0 行。
- est > 16384 的行：r1 没有；r1v2 133,139 行，全部 span ≤ 8·est、bkid = 13。bkid = 13 的行没有 est ≤ 16384 的。

### 限定

- R = 1024 是由 ncu 的表反推的，没有读过设备属性 `reservedSharedMemPerBlock`。
- MX 的行整组同 flop；尾项系数和 1–2 倍槽数的过渡区在这批数据上判不了。

## 第七批（main@76471cb，对应 qa-025 的"答 @外部模型（七）"）

3 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/n1/rt/*.rt.gz` 和 `compare/batch437/` 下的 `n1_launches.csv`、`mx_launches.csv`（76471cb 重出、带 SMEM 三列的版本）、`n1_predict_launch.csv`、`mx_predict.csv`、`n1_judge_clusters.csv`。常数：SM 114、f 1.77 GHz、T_launch 1.8 µs、尾项系数 0.5、每块预留 R 1024 B、每 SM 233472 B。每 SM 块数 B = min(2048 ÷ 块宽, ⌊233472 ÷ (static + dynamic + R)⌋)。

```bash
cd study/qa025_recompute
python3 -I smem_recheck.py ../..        # 约 2 秒
python3 -I floor_check.py ../..         # 不到 1 秒
python3 -I kappa_probe.py ../..         # 不到 1 秒
```

### smem_recheck.py

- N1 的 107 个 HH 簇：簇内 SMEM 三列恒定。R = 1024 时 B 与表（哈希 14/6/3/2/1、两遍式 16/8/4/2/2）不同的 9 个，全是 hcircuit 三臂的 bin4 / 5 / 7（每块需求 11024 → 16、29456 → 7、49408 → 4）；R = 0 时不同的 40 个。B × (需求 + R) > executed 的 0 个。
- 按逐发射的 B（T̂ 由 `.rt` 重算）：哈希深度 ≥ 2 的 24 个 |ln| 中位 0.032（按表 0.024），两遍式 30 个 0.022；深度 1–2 的哈希 5 个 0.036、两遍式 9 个 0.083。全部 107 个 |ln| 中位 0.021，超 0.10 的 7 个（按表 5 个）：hcircuit bin7 三臂 −0.253 / −0.192 / −0.171，另 4 个在深度 1–2。(c) 23 个 0.013。
- (b) 判定对象 13 对 0.041；其中两侧自检 1 过的 6 对 0.017（af23560 b4、circuit_3 b7、crystm02 b4、memplus b5、synv2_N2 b4、synv2_N3 b7）。hcircuit 不在 13 对里。
- MX 的 36 个 HH 簇：非 legacy 的 30 个 B 全部等于表；legacy 的 6 个是 bin5 29456 → 7、bin7 49408 → 4。bin7 的 694 行按 4 块：def −0.021、nogate −0.050、off +0.010（按表的 3 块是 +0.174 / +0.146 / +0.206）。深度 ≥ 2：哈希 14 个 0.005，两遍式 9 个 0.013。

### floor_check.py

- 事后式 T̂ = T_launch + [Σc ÷ (114·B) + 0.5·max c] ÷ f 在 max c > 2·Σc ÷ (114·B) 时低于 T_launch + max c ÷ f。107 个发射里落在这种情形的 3 个，都是 hcircuit bin7（1400 行、4 块、深度 3.07、max c ÷ 平均 c 约 8.6）；MX 的 36 个里 0 个。
- 这 3 个（def / nogate / off）：原 T̂ 110.4 / 109.6 / 111.5 µs，ln −0.253 / −0.192 / −0.171；加下界 T̂ = T_launch + max(…, max c) ÷ f 是 128.6 / 127.0 / 130.7 µs，ln −0.100 / −0.045 / −0.013；对 12 个热轮里最小的时长是 −0.019 / −0.009 / +0.017。
- 加下界之后：107 个里超 0.10 的 7 → 5 个，哈希深度 ≥ 2 的中位 0.032 → 0.026；MX 的读数一个都不变。

### kappa_probe.py

- 深度 1–4 的 51 个发射（107 个里的 47 个加 MX 的 4 个），由时长解出的尾项系数 [(时长 − T_launch)·f − Σc ÷ 槽数] ÷ max c。max c ÷ 平均 c < 2 的 35 个：0.28–0.66，中位 0.44。
- 它不随"离整数倍槽数多远"走：离整数倍不到 0.1 的 4 个，解出的中位 0.35，"整波走完"的读法给 0.05。

### 限定

- 下界是看着 hcircuit bin7 的三个发射加的，在它们身上只算复现。
- 尾项系数 0.5 仍然没有新发射验过；kappa_probe 的 51 个里 47 个是写式子用的那批。

## 第八批（main@fd07863，对应 qa-025 的"答 @外部模型（八）"）

4 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `compare/batch437/` 下的 `s2_predict.csv`、`mx_cross.txt`、`mx_launches.csv`、`n1_launches.csv`、`n1_predict_launch.csv`、`n1_judge_clusters.csv`、`mx_predict.csv`、`n4_table.csv`，`data/synth_v3/cells.csv`，以及 `reference/n1/rt`、`reference/mx` 的 `.rt.gz`。S2 的 `.rt.gz`、发射表和读数件在 fd07863 不在库里，这一批没有读它们。

```bash
cd study/qa025_recompute
git show e71f755:compare/batch437/s2_predict.csv > /tmp/s2_predict_v1.csv
python3 -I pred_check.py ../.. /tmp/s2_predict_v1.csv   # 不到 1 秒
python3 -I card_check.py ../..                          # 不到 1 秒
python3 -I n4_check.py ../..                            # 约 1 秒
python3 -I sched_probe.py ../..                         # 约 10 秒
```

去偏表（1c6da50）用第一批的 `cells_gate.py` 重跑：raw / norm 的现役门遗憾 1.0025 / 1.0381，去掉 bin9 是 1.0022 / 1.0069，现役门 → 全走两遍式 0.9991 / 0.9635；bin9 的超额 raw 0.03%、norm 3.14%；bin4 的 5.66 那一桶 R 是 raw 1.005、norm 0.879。

### pred_check.py

- v2 预测表（297907d，246 行）：T̂ 由表内 grid、Σc、max c、块数用答七的式子重算，最大差 0.005 µs（舍入）；legacy 行 0。
- v1（e71f755，123 行，两个种子平均）：Σc、max c、grid 等于 v2 两个种子行的平均，123 行全部如此。同一份输入上加下界改变 T̂ 的是 0 行。v2 的逐种子 T̂ 对 v1 的 |ln| 中位 0.0014，最大 0.021；两个种子之间 T̂ 的 |ln| 中位 0.0027，最大 0.042。
- 分档（去掉 4 个塌陷格后 228 行）：哈希 ≤1 / 1–2 / 2–4 / ≥4 = 12 / 44 / 48 / 48，两遍式 16 / 22 / 20 / 18。
- 下界：grid 大于槽数且下界起作用的 0 行；`s2_judge.py` 的 `floor_hit`（不看 grid）11 行，grid 都不超过槽数。
- κ 的选取条件（1 < 深度 ≤ 4 且 max c ≥ 0.5·Σc ÷ 槽数）下 100 行：深度 1.25 的 22、1.5 的 32、2.0 的 24、2.25 的 10，其余 12；没有深度 ≥ 2.57 的行。
- 哈希 2–4 档 48 行：整数倍深度（2.00 / 3.00）的 40 行；max c ÷ 平均 c 是 1.05–1.21。现式 ÷ "⌈深度⌉ 波 × 平均 c"的 ln（算术，不是实测）：2.00 是 +0.240，2.25 是 −0.068，2.57 是 +0.053，3.00 是 +0.168。
- 旧 S 对照的 S2 一侧：S2_b4_512 off 臂的行在 bin8 的哈希核，34558 周期/行；T_b4_1995 在 bin4 核是 95004。
- avg_product = naggr × 32 × L ÷ (span + 1024 + naggr)：S2_b4_64 7.3、S2_b4_512 57.8、S2_b5_64 14.6、S2_b7_64 58.4（≤ 64，est = flop）；S2_b8_64 72.7、S2_b9_64 89.7、S2_b5_512 115.1。

### card_check.py

- `mx_cross.txt` 的 16 行：ln 中位 +0.0052；时长 ≥ 1 ms 的 9 个 +0.0060，其余 7 个 +0.0024。表里两列时长只有一位小数，由它们重算的 ln 与表内 ln 最多差 0.0012。
- 卡 0 一列 16 行都等于 `mx_launches.csv` 重算的簇中位（2 进程 × 6 热轮）。卡 1 的原始件不在库里。

### n4_check.py

- 39 个 (阵, bin) 的三列时长与 `n4_table.csv` 全部相同；胜出 全两遍式 30、按门劈 9。
- 真阵里门劈 ÷ 全两遍式 ≥ 1.29 的 8 格，实测 / T̂：bcsstk38 b4 1.298 / 1.176，b5 1.456 / 1.464，circuit_3 b8 1.453 / 1.437，graham1 b4 1.366 / 1.328，memplus b7 2.098 / 2.029、b8 2.227 / 2.197、b9 1.801 / 1.831，vibrobox b7 1.739 / 1.710。
- T̂ 选的胜者与实测相同 27 / 39；不同的 12 格照 T̂ 选的实测代价 ÷ 实测最优最大 1.015。
- 门劈比两个整边都慢（> 0.5%）的 10 格。逐阵表内各 bin 合计的门劈 ÷ 全两遍式：memplus 1.568、bcsstk38 1.376、graham1 1.160、vibrobox 1.131、circuit_3 1.125；真阵 11 个的 GM 1.112，中位 1.011。

### sched_probe.py

- 把尾项换成贪心排程的完工时间（114·B 个槽，块按行号序进最早空出的槽），N1 的 107 个加 MX 的 36 个发射。深度 1–4 的 51 个：现式 |ln| 中位 0.040、超线 5 个；排程（行号序）0.045、8 个；排程（随机序）0.057、10 个。随机序之间的极差中位 7–10%。
- 现式在 N1 深度 2–4：哈希 15 个 ln 中位 −0.045，两遍式 18 个 +0.033。

### 限定

- S2 的时长读数没有核，数据不在库里。
- `sched_probe.py` 用的发射是写现式时用过的；块的真实次序库里没有。
- `n4_check.py` 的 T̂ 是各臂自己的周期算的事后值；"按模型劈"没有周期，不在表里。

## 第九批（main@9bb7691，对应 qa-025 的"答 @外部模型（九）"）

2 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/s2`（252 件 `.rt.gz`、两类 log）、`compare/batch437/` 下的 `s2_predict.csv`、`s2_launches.csv`、`mx1card_launches.csv`、`mx_launches.csv`、`n1_launches.csv`、`n1_predict_launch.csv`、`n1_judge_clusters.csv`、`mx_cross.txt`，以及 `data/synth_v3/cells.csv`。

```bash
cd study/qa025_recompute
python3 -I s2_order.py ../..     # 约 10 秒
python3 -I s2_recheck.py ../..   # 约 1 秒
```

### s2_order.py

- `reference/s2`：`.rt.gz` 252 件，`.rt` 那一遍的 log 252 件，nsys 那一遍的 log 252 件，`progress.log`；42 格 × 3 臂 × 2 件齐全。
- `.rt` 那一遍：首行 T= 从 15:32:19 到 16:02:14（+0800）；252 件读入的都是 `<格>.mtx`（seed 0），文件名末位 2 的 126 件也是。
- nsys 那一遍：首行 T= 从 16:19:17 到 17:04:39；早于 16:15:36 的 0 件；次序与链的循环次序相同，相邻间隔 9–15 秒；末位 1 的 126 件读入 `<格>.mtx`，末位 2 的 126 件读入 `<格>.s1.mtx`。
- 同一 (格, 臂) 的 `.1.rt` 与 `.2.rt`：结构列（nnzA、flop、est、span、ov、nnzC、bkid）逐行全同，126 对。
- 由 252 件 `.rt.gz` 重建预测表：246 行的键、n、grid、Σc、max c、块数、T̂ 与 `s2_predict.csv` 全同；legacy 行 0。
- 用 git 看的两件事不在脚本里：`s2_predict.csv` 在 297907d、3fee891、9bb7691 是同一个 blob；3fee891 只改了 `s2_predict_readings.txt`。

### s2_recheck.py

- avg_product ≤ 64 的格由 `cells.csv` 算出来是 4 格（7.3 / 14.6 / 57.8 / 58.4），其余最小 72.7。
- 归簇：252 个文件、246 个 HH 簇，每簇 7 次；去掉最早一次与"去掉前 1/7"取到的是同一批。246 簇都归到预测行。由 SMEM 算的块数与表里的 B_own 相同，B × (需求 + 1024) 超过 executed 的 0 簇。
- 分档（不含 4 格，228 簇）：哈希深度 ≥ 2 的 96 簇 |ln| 中位 0.0526，两遍式 38 簇 0.0152；哈希 2–4 整数倍 40 簇 ln 中位 +0.1366、超线 34，非整数倍 8 簇 +0.0259、超线 0；两遍式 +0.1054（8 簇，超线 4）/ +0.0137（12 簇，超线 0）；≥ 4：0.0144 / 0.0088。含 4 格：0.0522 / 0.0146。
- 按文件名末位分开：末位 1（`.rt` 与 nsys 同为 seed 0）哈希 48 簇 0.0407、两遍式 19 簇 0.0168；末位 2（`.rt` 是 seed 0 的第 2 遍，nsys 是 seed 1）0.0563 / 0.0139。
- 逐深度：哈希 2.00 是 +0.166，2.25 是 +0.005，2.57 是 +0.030，3.00 是 +0.116，4.00 是 +0.057，6.00 是 +0.053；两遍式 2.00 是 +0.138，2.25 是 +0.004，2.62 是 +0.047，3.00 是 +0.072。"整波"（⌈深度⌉ × 平均 c）的 ln：哈希 2.00 是 −0.075，2.25 是 +0.072，3.00 是 −0.050；两遍式 2.00 是 −0.121，3.00 是 −0.104。
- 1 < 深度 < 4：非整数倍 86 簇 ln 中位 −0.008、|ln| 中位 0.030、超线 4（都是 T_b9_142 的哈希发射，每 SM 1 块，ln −0.14 到 −0.15，κ̂ 0.75–0.78）；整数倍 48 簇 +0.129、超线 38。max c ÷ 平均 c 是 1.04–1.30。
- 两件之差：114 对 ln 之差 |Δ| 中位 0.0175；时长之比 |ln| 中位 0.0129、最大 0.0997（S2_b4_32768 的 off、def 臂哈希发射 1112 对 1229 µs）；T̂ 之比 0.0024。
- 下界：Σc ÷ 槽数 + 0.5·max c < max c 的 11 簇都是 grid ≤ 槽数；grid > 槽数的簇里 max c ÷ (Σc ÷ 槽数) 最大 1.09。
- 自检 1 超线 6 簇，都是 nogate 臂两遍式核，深度 0.62–1.75；去掉它们深度 ≥ 2 的读数不变。极差中位：哈希核 0.8–0.9%，两遍式核 2.3%。
- κ̂ 逐深度与 `s2_judge_readings.txt` 相同；非整数倍 86 簇中位 +0.514（+0.352~+0.775），整数倍 52 簇 +0.156。
- 旧 S 对照的 S2 一侧：S2_b{5,7,8,9}_512 off 臂 512 行的平均周期 78456 / 153951 / 272441 / 457423，bkid 是 5 / 7 / 8 / 9；S2_b4_512 是 34558，bkid 8。
- 四张发射表（50862 + 3416 + 6552 + 23170 条）里 grid = 91、块宽 128 的 0 条；S2_b4_64 的 HH 发射是 64 @ 1024，每件 7 次。
- 卡 1 的 MX 发射表：16 簇的中位与 `mx_cross.txt` 卡 1 一列全同；卡 1 ÷ 卡 0 的 ln 中位 +0.0052。
- N1 的 107 个发射里 1 < 深度 ≤ 6 的 55 个：max c ÷ 平均 c 最小 1.15、中位 1.78；小于 1.3 的 2 个，深度都不在整数附近。

### 限定

- 旧 S 的 `.rt`（`/tmp/v3`）不在库里，旧 S 对照的比值没有核。
- seed 1 没有 `.rt`，两个种子时长差的来历（行周期还是发射层）定不了。
- 首链 16:04 之后跑过的 nsys profile 在库里没有记录。
- nsys 的 sqlite 不在库里，时长取自 `s2_launches.csv` 这份导出。

## 第十批（main@4607e76，对应 qa-025 的"答 @外部模型（十）"）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/s2`（含 `old_S`、`seed1`）、`compare/batch437/` 下的 `s2_predict.csv`、`s2_launches.csv`、`n1_judge_clusters.csv`、`mrg3_labels.csv`，以及 `data/synth_v3/cells.csv`、`reference/mats_428.csv`、`compare/disp_train.csv`。

```bash
cd study/qa025_recompute
python3 -I seed1_olds_check.py ../..   # 约 5 秒
```

### seed1_olds_check.py

- 旧 S 对照：旧 S 行号 1024–1535 的 512 行都在自己 bin 的哈希核里，平均 84877 / 156136 / 271301 / 454677 周期每行；对 S2_b{5,7,8,9}_512 的比是 1.082 / 1.014 / 0.996 / 0.994。旧 S 全件周期 > 0 的行：b5s 是 bin5 618 行、bin6 918 行，b7s 是 bin7 620、bin8 916，b8s、b9s 的 1536 行都在同一个 bin。4 件 log 首行是 `COMMIT=…-g97079b9-dirty`，T= 2026-12-04 20:28–20:34（+0800）。
- seed 1 的 6 件都读入 `.s1.mtx`。哈希核 Σ周期 seed 1 ÷ seed 0：S2_b4_32768 是 1.0977，T_b4_4788 是 0.9052；两遍式核 1.0025 / 0.9697；seed 0 第 2 遍 ÷ 第 1 遍：哈希 0.9999 / 1.0001，两遍式 0.9946 / 0.9993。
- 两格靶行的 nnzA、flop、nnzC 两个种子相同（32 / 3872 / 134）；est 全格只有一个值（267 对 267，240 对 230）。S2_b4_32768 行周期的 5% / 50% / 95% 分位：90092 → 98587、92964 → 102067、96731 → 106331。
- 用 seed 1 自己的周期重算这两格 `.s1` 行的 ln：S2_b4_32768 哈希 −0.101 → −0.008，两遍式 −0.005 → +0.003；T_b4_4788 哈希 +0.182 → +0.083，两遍式 +0.057 → +0.028。
- avg_product 的 n 写成 span + 1024 + naggr 或 span + max(2·a_len, 1024) + naggr，≤ 64 的都是那 4 格（a_len 全是 32）；式子的 n、总 flop 与 42 格 log 里的行数、total_flop 相同。
- `s2_judge_readings.txt` 的三行：不含塌陷格是两件之差 114 对（0.0175）、下界 11 簇、κ̂ 合计 138（+0.431）；含是 123 对、23 簇、144（+0.443）。读数件里缺的哈希核五行：2–4 整数倍 40 簇 +0.1366，非整数倍 8 簇 +0.0259，≥ 4 是 48 簇 |ln| 0.0144，1–2 是 44 簇 0.0260，≤ 1 是 12 簇 0.0170。
- N1：由 `n1_judge_clusters.csv` 的列，无下界是哈希深度 ≥ 2 的中位 0.032、全部 0.021、超线 7；有下界是 0.026、0.020、5。grid 大于槽数且下界起作用的 3 簇是 hcircuit bin7 的三臂，ln −0.100 / −0.045 / −0.013。
- 两个种子的发射时长之比（38 格）：哈希 |ln| 中位 0.0207、最大 0.0994、超过 0.05 的 8 格；两遍式 0.0080、最大 0.0484。两遍式 ÷ 哈希 的变动中位 0.0223、最大 0.0896、超过 0.05 的 9 格；胜者不同的 0 格。逐 bin 的哈希种子差中位：bin4 0.041、bin5 0.022、bin7 0.034、bin8 0.018、bin9 0.008。
- `mrg3_labels.csv` 的 91 个阵：在 `reference/mats_428.csv` 里的 91 个，在 `compare/disp_train.csv` 里的 0 个。

### 限定

- 旧 S 那 4 件采数用的二进制没有记 sha，与 S2 那批是不是同一个二进制库里对不上；`src/` 从 415cb61 起没有提交动过。
- seed 1 的 `.rt` 只有两格，是时长差最大的两格；其余格的种子差只有时长。
- N8-a 的行号、DISPATCH_MODEL 权重的提交（c1859d6、375d9d0）是读源码和 git 历史得到的，不在脚本里。

## 第十一批（main@0bca3ad，对应 qa-025 的"答 @外部模型（十一）"）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/r1`（67 阵 × off / m2 × 2 件 `.rt.gz`、`r1_mats.txt`）、`reference/n1/rt`（14 阵 × 三臂 × 2 件），`compare/batch437/` 下的 `n3_eval.csv`、`n4_table.csv`、`n1_judge_clusters.csv`、`n1_predict_launch.csv`、`mx_predict.csv`、`s2_predict.csv`、`mrg3_labels.csv`、`features.csv`，以及 `reference/mats_428.csv`、`compare/l0_337/b_337.csv`。

```bash
cd study/qa025_recompute
python3 -I n3_recheck.py ../..   # 约 5 秒
```

### n3_recheck.py

- r1 的 67 阵：off / m2 各 2 件的行数和结构列逐行全同。off 臂 HH 行周期全零的 13 阵（dense 路径：cavity05、cavity08、circuit_1、ex27、G23、G25、G27、G29、G31、mbeacxc、nasa2910、orani678、qc324），剩 54 阵。
- 照 `n3_eval.py` 的做法重算，与 `n3_eval.csv` 八列全同（67 行）：E 中位 1.0000，E < 1 − b 的 20 阵，G_null 中位 0.9966，cavity14 是 0.5182，memplus 是 0.5824。脚本里的 G_null 是 min(两遍的 T̂_G) ÷ 平均，恒等于 1 − tanh(b/2)。
- 54 阵的 152,697 个 HH 行里，特征键 (bkid, a_len, flop, est, span) 不唯一的 111,154 行（72.8%）。改按行号取周期：T̂ 之比的 |ln| 最大 0.088（全哈希）/ 0.067（全两遍式）/ 0.064（现役门），E 最多差 0.012（bcsstm36，0.668 → 0.680）。
- 离线 fits∧¬legacy 对 m2 臂的 bit63：54 阵两次重复都是 0 行不同。
- 按行号取周期的读数（54 阵）：E < 1 − b 仍是 20 阵（b 取两遍 T̂_G 之差、两遍 E 之差、一次选另一次计分三种算法都是 20）；这 20 阵的 E 最大 0.8725，其余 34 阵都 ≥ 0.9999。同一组成两遍逐 bin 取小 ÷ 平均：中位 0.9953 / 0.9922 / 0.9929（全哈希 / 全两遍式 / 现役门）。
- Σ T̂（54 阵，µs）：全哈希 6070.2、全两遍式 4220.4、现役门 5148.1、逐 bin 三选一 4205.7。逐 bin 三选一 ÷ 全两遍式 = 0.9965；逐阵低于 1 − b 的只有 bcircuit（0.549）。全两遍式与现役门相同的 33 阵，全两遍式低的 19 阵。
- 20 阵逐 bin：现役门超出最优的 T̂ 共 942.4 µs，其中 924.1（98%）在 FX 帽劈开的 22 格，这 22 格的现役门都比全哈希、全两遍式高；bcircuit 的 bin4 是 fits 劈开的（69 + 71 行，全两遍式同样两条腿）。
- r1 与 N4 表都有的 11 阵：N4 表里门劈 ÷ 全两遍式 ≥ 1.29 的 8 格在 bcsstk38、circuit_3、graham1、memplus、vibrobox，这 5 阵都在那 20 阵里，其余 6 阵都不在。8 格的比，实测 1.30–2.23，r1 是 1.35–2.27。ln(r1 的现役门 T̂ ÷ 实测门劈) 中位 +0.060，范围 −0.026 ~ +0.103；def 臂自己的 T̂ 是 +0.006，−0.022 ~ +0.063。
- v3：三臂齐的 91 格，E 中位 0.7660、最小 0.497；MX 逐 bin 的 E：MX1 0.934 / 0.908 / 0.715，MX2 0.710 / 0.735，MX3 0.876 / 0.609 / 0.778，MX4 1.000；逐阵 0.727 / 0.733 / 0.781 / 1.000。逐 bin 三选一 ÷ 全两遍式：MX1–3 是 1.000，MX4 是 0.724。S2 + T 的 `.s0` 一半 41 格里全两遍式比最小者高 0.5% 以上的 4 格：S2_b4_4096（1.105）、T_b4_1995（1.076）、T_b4_2394（1.043）、S2_b4_512（1.006）。
- N1 的 14 阵（107,543 个 HH 行）：离线现役门对 def 臂的 bit63、离线 fits∧¬legacy 对 nogate 臂的 bit63，两次重复都是 0 行不同。各臂自己的 T̂：E < 0.95 的 5 阵（memplus 0.633、bcsstk38 0.760、graham1 0.870、circuit_3 0.885、vibrobox 0.886），实测时长下是 0.637 / 0.727 / 0.862 / 0.885 / 0.882。14 阵合计：逐 bin 三选一 ÷ 现役门 0.9117（T̂）/ 0.9079（实测），÷ 全两遍式 0.9973 / 0.9981。
- DISPATCH_MODEL：428 清单 = 337 清单 + 91 个标签阵（两者不相交）；428 里 n < 5000 的 82 阵全是标签阵，337 清单里 n < 5000 的 0 阵。

### 限定

- r1 是冷启动轮（WARMUP_N=0），没有 def 臂：现役门那一项是 off 臂周期与 m2 臂周期拼的。
- N1 的实测时长是单流发射时长之和；默认 4 流下的 accumulate 不在这里。
- 预门的门值 5000（`L0_PREGATE_N`）、"n ≥ 5000 强制走 hash"是读 `src/spgemm_adaptive.cu` 得到的，不在脚本里。

## 第十二批（main@4ebff30，对应 qa-025 的"答 @外部模型（十二）"）

2 个脚本，只用 Python 标准库，第一个参数是仓库根。`n3v2_check.py` 只读 `reference/r1`（54 阵 × off / m2 × 2 件 `.rt.gz`、`r1_mats.txt`、`dense13.txt`）、`reference/n1/rt`（14 阵 × 三臂 × 2 件）、`reference/s2` 与 `reference/s2/old_S` 的 8 件 `.rt.gz`，以及 `compare/batch437/` 下的 `n3_eval.csv`、`n3_readings.txt`、`n1_predict_launch.csv`、`n1_judge_clusters.csv`、`mx_predict.csv`。`score_split.py` 只读 `reference/confirm23.csv`、`reference/confirm24_replication.csv`、`reference/mats_428.csv`、`compare/l0_337/b_337.csv`、`compare/batch437/train_356.txt`、`heldout_72.txt`，以及 `compare/batch437/train_nsys19`、`nsys20` 两个目录的 `*.kern.csv`。

```bash
cd study/qa025_recompute
python3 -I n3v2_check.py ../..    # 约 7 秒
python3 -I score_split.py ../..   # 不到 1 秒
```

### n3v2_check.py

- r1 的 54 阵：按行号取周期、照 `n3_eval.py` v2 的定义重算，`n3_eval.csv` 的 54 行七列全同。E（÷ 现役门）< 1 − b 的 20 阵；E_best（÷ 逐阵三个基线里最小的）< 1 − b 的 0 阵。选噪线是 339 个 (阵, bin, 组成) 的"两遍取小 ÷ 平均"的中位 0.9945，5% 分位 0.9735，最小 0.9532。
- 换写法：b 取 Σ 口径 E 的两遍之差，仍是 20 阵，两种 b 最多差 0.0229。基线取固定的全两遍式，逐 bin 三选一 ÷ 全两遍式 < 1 − b 的 1 阵（bcircuit 0.5494）。逐阵最小的基线：全两遍式 52 阵、现役门 1、全哈希 1。池合计 4205.7 ÷ 4220.4 = 0.9965，差额 14.7 µs 里 13.0 在 bcircuit，去掉它是 0.9996。池合计口径的选噪：全哈希 0.9947、全两遍式 0.9906、现役门 0.9916。
- N1 的 14 阵：逐阵的"三选一 ÷ 全两遍式"与 `n3_readings.txt` 14 行全同；T̂ 的范围 0.9839–1.0000，实测 0.9850–1.0000；14 阵合计 T̂ 3458.5 ÷ 3467.9 = 0.9973，实测 3450.4 ÷ 3456.8 = 0.9981。
- N1 的 33 格 (阵, bin)：def 臂与 nogate 臂逐行标记（bit63，两次重复）相同的 24 格，off 臂与 nogate 臂相同的 3 格。三选一低于全两遍式的格，T̂ 9 格（def 8、off 1）、实测 10 格（def 9、off 1），赢的那一臂全部与 nogate 同组成；按组成去重后两种口径都是 1.0000。同组成的 24 格上 def ÷ nogate：T̂ 合计 1.0002、|ln| 中位 0.0080、最大 0.0308；实测合计 1.0032、中位 0.0053、最大 0.0680（hcircuit bin7，142.2 对 132.9）。组成不同的 9 格实测 def ÷ nogate 是 1.13–2.23。
- MX 逐阵：0.727 / 0.733 / 0.781 / 1.000。
- 旧 S 靶行 ÷ S2_512 靶行（两侧都读库内 `.rt.gz`）：1.082 / 1.014 / 0.996 / 0.994。

### score_split.py

- confirm23 / confirm24（n = 427）：全体 GM 0.8678 / 0.8531；337 清单内 336 阵 1.0530 / 1.0435，其余 91 阵 0.4249 / 0.4056。
- `train_356.txt` 与 `heldout_72.txt` 不相交，并集正好是 428 清单；在 337 清单里的各 281 / 56 阵。两部分的 GM：0.8526 / 0.8352（356 阵，csv 里 355）对 0.9470 / 0.9471（72 阵）；只看 337 清单内是 1.0301 / 1.0198 对 1.1758 / 1.1700。
- 核时间按核名池化。nsys20（428 里 3–10 ms 档的 19 阵，272.1 ms）：hash_bm2 15.9%、hash_heavy 15.8%（合 31.7%，逐阵中位 33.1%），拷贝 16.5%，估计器 10.6%。train_nsys19（train_disp 的 19 阵，4.3 ms）：hash_bm2 6.8%、hash_heavy 3.0%（逐阵中位 0，只有 4 阵有），拷贝 10.4%，估计器 7.3%。

### 限定

- 答十二问一里的"上界"是这些数的算术（0.317 × (1 − 0.910) 等），假设写在答复里；脚本只出输入。
- nsys20 是测试账的读数，只用来估量级。分族是按核名做的：拷贝 = `hash_compact_copy_warp` + `hash_compact_copy_flat`，估计器 = `mh_*` + `count_flop*`。
- "同组成"只比 `.rt` 的 bit63（哈希核 / 两遍式核），不比值区模式等其他形态参数。

## 第十三批（main@5dc32de，对应 qa-025 的"答 @外部模型（十三）"）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。只读 `reference/r1`（54 阵 × off / m2 × 2 件 `.rt.gz`、`r1_mats.txt`、`dense13.txt`）、`reference/n1/rt`、`reference/r0c` 的 154 个 log 与 `mats.txt`、`reference/s2/nsys` 的 252 个 log 首行、`reference/confirm23.csv`、`reference/confirm24_replication.csv`、`compare/l0_337/b_337.csv`，以及 `compare/batch437/` 下的 `n3_eval.csv`、`n1_predict_launch.csv`、`n1_judge_clusters.csv`、`n1_launches.csv`、`mx_launches.csv`、`s2_launches.csv`、`train_356.txt`、`heldout_72.txt`。

```bash
cd study/qa025_recompute
python3 -I q345_inputs.py ../..    # 约 15 秒
```

### q345_inputs.py

- **[1] 序报⑪**：`n3_eval.csv` 各列之和 6070.3 / 4220.1 / 5148.2，三选一 4205.8，÷ 全两遍式 0.9966；`E_fixM` 54 行与按行号重算的相同。N1 的 33 格：与 nogate 同组成的臂，bit63 逐行判法和"发射腿相同"（`n1_predict_launch.csv` 的 (核, 行数) 相同）都是 def 24 格、off 3 格，两种判法没有一处不同。三选一 ÷ 全两遍式：2% 启发式 0.9985（T̂）/ 0.9992（实测），两种精确判法都是 1.0000 / 1.0000。
- **[2] 设备侧发射时长的轮间极差**（单个进程 6 个热轮内的 (最大 − 最小) ÷ 中位，HH 发射，中位）：S2 是 3.4% / 1.2% / 1.1%（< 50 µs / 50–150 µs / ≥ 150 µs），N1 是 4.0% / 4.3% / 1.7%，MX 是 4.7% / 2.6% / 0.7%。S2 的 nsys log 首行 load 17.3–19.3；N1 的 31.5 和 MX 的 55–69 出自 dialog。≥ 50 µs 的发射两进程中位的 |ln|：N1 中位 0.0078、最大 0.0658（68 个），MX 中位 0.0022、最大 0.0187（26 个）。
- **[3] r0c 的计时轮**（11 阵 × 7 臂 × 2 进程 × 3 热轮）：同臂两进程 accumulate 中位的 |ln| 共 77 个，中位 0.0106，90% 分位 0.0426，最大 0.0897，≤ 0.03 的 63 个。预演（预测 accumulate = 基臂实测 − 基臂 ΣHH + 该臂 ΣHH，对 r0c 的 accumulate 之比）：用 T̂ 时 nogate ÷ off、def ÷ off、def ÷ nogate 的 |ln 误差| 中位 0.034 / 0.029 / 0.012，最大 0.055，33 个都 ≤ 0.10，斜率 1.03 / 1.07 / 1.11，秩相关 0.99 / 0.98 / 0.94。accumulate 的 def ÷ nogate：有被劈开的格的 5 阵 1.078–1.342，其余 6 阵 0.986–1.031。r0c 的 accumulate 减 N1 单流下 accumulate 段各核时长之和：中位 +58 µs，范围 −7（hcircuit off）到 +99 µs。
- **[4] 真实训练池各 bin**（r1 的 54 个非 dense 阵）：行数 110767 / 32901 / 8787 / 89 / 153（bin4 / 5 / 7 / 8 / 9）；过 FX 帽的行 3208 / 4 / 105 / 7 / 124；行数 ≥ 2 倍哈希槽数又有过帽行的阵 8 / 1 / 1 / 0 / 0。
- **[5] 337 清单内**：逐阵 ln(我方 ÷ Ocean) 的均值，train_356 部分（280 阵）+0.0296 / +0.0197，heldout_72 部分（56 阵）+0.1619 / +0.1570（confirm23 / confirm24）；差 0.1323 / 0.1373，标准误 0.0450 / 0.0454。

### 限定

- [2] 的三批采集阵不同、load 不同，只能说极差不随 load 排序；库里没有安静窗下的同类数据。
- [3] 的预演用的 11 阵就是定式子用的那批，只算复现，不是 N2 的读数。r0c 的 log 不记 load、流数、二进制。
- [5] 的"标准误"是两组各自方差 ÷ 阵数之和的平方根；72 阵当初怎么抽的不在库里。

## 第十四批（main@bcbea83，对应 qa-025 的"答 @外部模型（审码）"）

清单在 `src_review_2026-12-08.md`。3 个脚本，只用 Python 标准库，只读 `src/` 的文本和库内的 log、`.rt.gz`、csv。`src/` 自 415cb61 起没有提交。

```bash
cd study/qa025_recompute
python3 -I src_refcount.py --repo ../..   # 约 2 秒
python3 -I bin_reach.py ../..             # 约 5 秒
cd ../.. && python3 -I study/qa025_recompute/launch_streams.py   # 约 1 秒
```

### src_refcount.py

- `structural_params.cuh` 里除定义外零引用的名字 10 个：`DIM2_DENSE_BINS`、`DSTRUCT_BYTES_PER_COL`、`HYB_VAL_POOL_MAX`、`MHSAMP_MIN_ROWS`、`MHSAMP_SAMPLES`、`MRG3_K_BUCKETS`、`OCC_GATE_COEFF`、`TARGET_LOAD_FACTOR`、`dense_cols_max`、`estimator_expand`。
- `spgemm_kernel_hash.cu` 里没有发射点的核 5 个（K:196、474、946、1274、2656），只有定义的宏 5 个（K:259、277、279、1661、3017）。

### bin_reach.py

- `reference/` 下 747 个 log 的 2996 条 bins 行：出现过的 bin 号只有 0、2–9、12、13、19、21–23；没有 1、10、11、14–18、20、24、25。bin12 出现在 12 行，bin13 在 54 行。
- 54 件 `.rt.gz`（`reference/n1/rt/*.off.1.rt.gz` 14 件加 `reference/r1/*.rt.gz` 按文件名排序的前 40 件）：满足 14 号桶条件的 916 行，最终 bkid 是 2 / 3 / 4（253 / 515 / 148）；满足 11 号桶条件的 11,431 行，最终 bkid 全是 19。

### launch_streams.py

- `compare/batch437/` 的四张发射表（n1、mx、mx1card、s2），84 / 24 / 12 / 252 个 (阵, 臂, 轮次) 组，每组的 stream 列只有一个取值。库里没有 4 流的发射表。给它 4 流的表，它数相邻且不同流的 accumulate 发射里重叠的对数。

### 限定

- 引用计数是去掉注释后的整词匹配，模板实参里的名字、宏展开出来的名字都按文本算。"没有发射点"指源码里没有 `名字<…><<<`。
- `bin_reach.py` 的两个条件照 K:3345、3359、3376 的源码写，est 取 `.rt` 第 4 列（分桶时的快照）。没出现的 bin 里，20 号（largest）在源码上走得到，只是这批阵没有；10、11、14、16、17 在源码上就走不到。
- 清单里其余的结论出自读源码，没有脚本。

## 第十五批（main@1794bfc，对应 qa-025 的"答 @外部模型（十四）"）

2 个脚本加 1 份清单。脚本只用 Python 标准库，第一个参数是仓库根；只读 `reference/aaprobe/` 的 6 个 log、`reference/r0c/` 的 154 个 log、`reference/confirm23.csv`、`reference/confirm24_replication.csv`、`compare/l0_337/b_337.csv`，以及 `compare/batch437/` 下的 `calibration_data.csv`、`confirm16_428.csv`、`train_356.txt`、`heldout_72.txt`。`q14_replies.py` 不 import、不运行 `scripts/gen_routing_table.py`，只照它的规则重数一遍。
`kernel_general_opt_2026-12-08.md` 是通用性优化的排序清单，出自读源码和 dialog 旧档，没有脚本。

```bash
cd study/qa025_recompute
python3 -I aaprobe_check.py ../..   # 约 1 秒
python3 -I q14_replies.py ../..     # 约 1 秒
```

### aaprobe_check.py

- **[1] 探针**（3 阵 × 2 进程，WN=6，每进程弃第 1 轮余 6 个热轮，SHA 都是 fc0923aa13459cb2，load 3.89–4.32）：同臂两进程的 |ln|，按 `Time:` 是 0.0008 / 0.0111 / 0.3977（bcsstk38 / cavity14 / af23560），按 accumulate 的热轮中位是 0.0092 / 0.0030 / 0.0907（中位 435.0 对 439.0、166.5 对 166.0、305.5 对 334.5 µs），按 accumulate 的最小值是 0.0118 / 0.0124 / 0.0359。accumulate ÷ Time 是 0.164 / 0.124 / 0.107，d2h ÷ Time 是 0.267 / 0.110 / 0.361。af23560 进程 2 的计时轮比进程 1 多 1.396 ms，其中 Time − TOTAL(GPU) 多 1.196 ms（86%）；热轮的"一轮墙钟 − TOTAL(GPU)"进程 1 是 0.950–1.164 ms，进程 2 是 1.427–2.108 ms。6 个热轮首尾相距 8.2–22.4 ms。由报里"对安静 cyc1"一列反推的安静 Time：3.37 / 1.61 / 3.18 ms。
- **[2] r0c**（77 个 (阵, 臂)，每进程 3 个热轮）：同臂两进程的 |ln|，Time 中位 0.0208、90% 分位 0.1086、最大 0.3725，> 0.10 的 11 个；accumulate 中位 0.0106、90% 分位 0.0426、最大 0.0897，> 0.10 的 0 个；d2h 中位 0.0273、90% 分位 0.2318、最大 0.5839。accumulate ÷ Time 中位 0.119，d2h ÷ Time 中位 0.389。Time 的 |ln| > 0.10 的 11 个里，d2h 的 |ln| > 0.10 的 9 个。
- **[3] 探针对 r0c**（同阵 off 臂）：accumulate 两进程热轮合并的中位，bcsstk38 0.4380 对 0.4475（ln −0.0215），af23560 0.3105 对 0.3165（ln −0.0191）；d2h 中位 bcsstk38 探针 0.712 / 0.713 对 r0c 0.880 / 1.577。

### q14_replies.py

- **[1] RTABLE 的标定数据**：`calibration_data.csv` 1527 行，509 个阵 × 3 个变体；在 `train_356.txt` 里的 356 个，其余 153 个是合成格。`co_ms > 0` 的 470 = 真实 356 + 合成 114，另外 39 个合成阵三个变体都是 −1。没有 bins 签名、不进表的 61 个（全是走 merge3 的真实阵）；进表投票的 409 = 真实 295 + 合成 114，18 格。none_high_medium 一格 144 阵，`H69=1,H45=1` 101 票。
- **[2] heldout_72**：72 阵，56 个在 337 清单里，0 个在 `calibration_data.csv` 里；≥ 3 阵的族：bcs 12、snap 7、TSOPF 5、atmosmod 4、delaunay 4、cage 3。337 清单内 ln(我方 ÷ Ocean) 的均值差（72 一侧减 356 一侧）：按阵 56 对 280，0.1323 / 0.1373，标准误 0.0450 / 0.0454；按族均值 35 对 135，0.1253 / 0.1274，标准误 0.0527 / 0.0533（confirm23 / confirm24）。

### 限定

- 探针只有 3 阵 × 1 臂 × 2 进程；"三个臂里一个无效"定不出吵日的无效率。安静窗的件不在库里，"对安静"一列没有复算。
- r0c 的 log 不记 load、流数、二进制；[3] 是两批不同日子的采集并排。
- [2] 的族键是名字开头的字母串，另手工并了 atmosmod、blowey、bcs、snap 四组，是粗分；按族的标准误只用来说明"把阵当独立样本"会低估。
- 清单里的"证据现状"一列出自读源码和 dialog 旧档；没有一条有训练账上的配对读数。

## 第十六批（main@a408877，对应 qa-025 的"答 @外部模型（十五）"）

3 个脚本，只用 Python 标准库。前两个的第一个参数是仓库根。`n2_recheck.py` 不 import、不运行 `tools/costmodel/n2_judge.py` 和 `n3_eval.py`，T̂ 的式子与常数照 dialog 答六–答九另写了一遍；它读 `reference/n2s1/` 的 490 个 log、`reference/r1/` 的 `.rt.gz`，以及 `compare/batch437/` 下的 `n3_eval.csv`、`n2_judge.csv`、`n1_predict_launch.csv`、`n1_judge_clusters.csv`、`n1_launches.csv`。`q15_replies.py` 读 `reference/aaprobe/`、`reference/r0c/`、`reference/n2s1/`、`compare/batch437/external_72.txt` 与库内各名单、`compare/flexbench142/` 的两个 csv。`v3_spec_arith.py` 没有输入文件，只照 `tools/train_synth/gen_synthv3.py` 里写明的常数和公式做算术，不 import、不运行生成器。

```bash
cd study/qa025_recompute
python3 -I n2_recheck.py ../.. [逐阵逐对表的输出路径]   # 约 10 秒
python3 -I q15_replies.py ../..                        # 约 1 秒
python3 -I v3_spec_arith.py                            # 不到 1 秒
```

### n2_recheck.py

- **[1] 计时侧**：490 件 = p1 216、p2 216、p3 29、p4 29；SHA、SM、NS、WN、ENV、7 轮、阵名、`[bm2-stat]`、nnz(C) 都没有不符的件。跑的次序：第 1 遍 off → def → nogate → m1（每臂 54 阵一段，10:00:10–10:18:21），第 2 遍倒过来（10:18:26–10:36:32）；同一遍里同阵相邻两臂隔 270–277 秒；同臂两进程隔 1911 / 1363 / 818 / 274 秒。load1 3.89–5.58。首轮 a 中位 0.0081、九成 0.0388、最大 0.2118，a > 0.03 的 29 / 216（off 10、def 5、nogate 5、m1 9），与重采的 29 臂同一份名单；重采 10:44:55–10:49:44；新对 a 最大 0.0347（g7jac060 def）；有效 215 / 216。
- **[2] 预测侧**：off / nogate / def 的 ΣT̂ 对 `n3_eval.csv` 最大差 0.05 µs；没有 m1 臂 `.rt` 的阵 vibrobox；HH 行 < 50 的阵 bcsstm38（42）、mark3jac020sc（32）；判据内 52 阵。
- **[3] 六个策略对**：A（照 `n2_judge.py` 的取法，53 阵）与 `n2_judge.csv` 的 315 行逐行最大差 0.00005。B（协议：判据内 52 阵，vibrobox 只从含 m1 的对里去掉）：有效 52 / 51 / 51 / 51 / 50 / 51；|ln 误差| ≤ 0.10 的 100 / 96.1 / 100 / 100 / 98.0 / 100%；斜率过原点 1.042 / 0.897 / 0.787 / 0.994 / 0.747 / 0.934，带截距 1.006 / 0.808 / 0.785 / 0.977 / 0.773 / 0.822；秩相关 0.958 / 0.940 / 0.836 / 0.904 / 0.876 / 0.774。C–E 是基臂、合并方式的三种变体。
- **[4] 稳健性**：F、G 把每臂两个进程拆成两半各判一遍，九成线 100 / 98.0 / 100 / 100 / 98.0 / 100 和 100 / 96.1 / 100 / 100 / 98.0 / 100；H 去掉重采臂，有效 38 / 38 / 35 / 34 / 30 / 30。"一轮墙钟 − TOTAL(GPU)"：accumulate 比同臂最低进程高 3% 以上的 34 个进程里 26 个这一列高 0.1 ms 以上，其余 240 个里 0 个；用到的 216 对里两个进程都高的 0 对。432 发按时间排，被扰的 31 发，相邻两发都被扰的 3 对（独立期望 2.2）。
- **[5] N1 的 11 个真阵**：r1 冷轮（def 借周期）的 ΣT̂ 对 N1 热轮表，ln：off −0.010 到 +0.019，nogate −0.017 到 +0.036，def −0.015 到 +0.091（bcsstk38 +0.091、memplus +0.081、vibrobox +0.061、graham1 +0.044）。I / J / K 三种预测来源在这 11 阵上的六对读数。自检 3：22 个差全过，最大 18.4 µs。accumulate − 单流 nsys 的 accumulate 段核时长之和：+48 到 +101 µs，中位 +69。
- **[6] 单列的阵**：g7jac060 的 def 臂、HH 行 < 50 的两阵、vibrobox、超线的三个阵。
- **[7]**：L 去掉 N1 的 11 阵（41 阵），def ÷ off 的斜率 0.734 / 0.662，其余五对在 0.7–1.3 内；四臂都有效的 51 阵 accumulate 合计 off 14043 / def 12863 / nogate 12123 / m1 12397 µs；def ÷ nogate 在组成不同的 19 阵上 1.055–1.286，组成相同的 32 阵上 0.966–1.027。

### q15_replies.py

- **[1]** 3 个安静件对探针件、对 N2 这一批：accumulate 的 ln，bcsstk38 −0.055 / −0.046，cavity14 −0.127 / −0.130，af23560 −0.018 / +0.073；bcsstk38 安静件的"墙钟 − TOTAL"1.53 ms（同阵其余 4 个进程 0.93–0.99）；cavity14 安静件首行无 SHA、load 4.19。
- **[2]** r0c 对 N2 这一批，33 个 (阵, 臂)：ln 中位 +0.0126，范围 −0.0704 到 +0.0951；同阵两臂之比在两批之间的变动中位 0.0168、最大 0.0393。
- **[3]** external_72：72 阵，nnz 0.10M–1151M，> 5000 万的 9 阵；与 428、train_356、heldout_72、标定 509 阵重名 0；与 r1_mats、r0c、N1、N2 重名 1（vibrobox）；qa-020 的 8 阵里 struct3 在名单内；同族的 cavity18、crystm03、g7jac160sc、c-54 / c-59 / c-70。
- **[4]** flex142：133 阵，113 个在 428 里，4 个在 external_72 里（Long_Coup_dt0、RM07R、TSOPF_FS_b300_c1、TSOPF_FS_b39_c19）；我方 ÷ Ocean 的 GM：note 为 "/" 的 129 对 0.9206（93 胜），在 428 里的 112 阵 0.9332，不在的 20 阵 0.8820（12 胜）。

### v3_spec_arith.py

- 规格书的 est 三档"桶下沿 × 2、几何中点、桶上沿 ÷ 2"：bin4、5、7、9 两头都出桶，bin8 是对数位置 0.37 / 0.50 / 0.63。桶内对数位置 1/4、1/2、3/4 的 est：204 / 242 / 287，407 / 483 / 575，1624 / 1931 / 2297，3595 / 4731 / 6225，9741 / 11582 / 13771。
- 最小有效 a_len 与 est 无关（32 / 32 / 32 / 128）；est 取中点时最大可行 a_len 与最小的不同的 (bin, dup) 19 个。
- 成对格：dup 16 的基格不取列池时一行的不同列数约 4.5 万，出 bin8 的桶；dup 1.5 约 6700，在桶内。
- 格数：全交叉 351；一次只动一条轴 125（est 只加 bin8、bin9 是 101）。

### 限定

- N2 的读数是单流。预测用的是 r1 的冷启动轮周期，def 臂借周期；n2hot 的 `.rt` 不在库里，没有用它重算。m1 臂的预测只有 r1 一个来源。
- 首行不记卡号；"卡 1"出自驱动脚本。
- "被扰"按"比同臂最低进程高 3% 以上"数，是事后的指示，不是协议里的判据；协议的判据只有 a。
- [5] 的自检 3 和宿主成本两项用的 nsys 是 N1 那一批的，早于这次计时，不是同批采的。
- q15 的 [2] 里 r0c 不记流数；[3] 的同族是按名字去掉末尾编号后的前缀判的；[4] 的 csv 不记二进制，11-16 的二进制不是认证件。
- `v3_spec_arith.py` 的"不同列数"用的是均匀抽样的期望 w × (1 − e^(−flop/w))，估计器给出的 est 以采回来的 bkid 为准。

## 第十七批（main@ddb4b70，对应 qa-025 的"答 @外部模型（十六）"）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。`n2hot_recheck.py` 不 import、不运行 `tools/costmodel/n2_judge.py` 和 `n3_eval.py`，T̂ 的式子与常数照 dialog 答六–答九另写（与 `n2_recheck.py` 相同）；它读 `reference/n2hot/` 的 162 件 `.rt`、162 件 `.rt.gz`、163 件 log，`compare/batch437/qa025_manifest_v3_n2hot.txt`，`reference/n2s1/` 的 490 个 log，`reference/r1/` 的 `.rt.gz`，以及 `compare/batch437/` 下的 `n2_judge.csv`、`n1_predict_launch.csv`。

```bash
cd study/qa025_recompute
python3 -I n2hot_recheck.py ../.. [逐阵逐对表的输出路径]   # 约 10 秒
```

### n2hot_recheck.py

- **[0] 清单**：8be7f72 的清单里 n2hot 条目 325 行（`.rt` 162、log 163），逐件 sha256 相符 325 / 325；库里没有清单之外的明文件；162 件 `.rt.gz` 解压后等于同名 `.rt`；`.rt` 的名字 = r1 名单去掉 dense13 的 54 阵 × off / nogate / def。
- **[1] log 与 `.rt`**：162 件 log 的 SHA（fc0923aa13459cb2）、ENV、阵名都对，每件 2 轮（预热 1 轮），起始 12-04 20:39–21:01；首行没有记 NS / WN / load。三臂与 r1 的 off 臂逐行特征不同的行 0；54 阵的 HH 行 152,697，周期为 0 的 0；bit63 对门的规则不符的行 0；`[bm2-stat]` 的 taken_rows 与 bit63 行数不同的 0 / 108 件；对 n2s1 同阵同臂的 log，nnz(C) 与 mtx 路径不同的 0 / 162 件。判据内 52 阵，def 与 nogate 组成不同的 19 阵。
- **[2] ΣT̂ 两张表**：ln(r1 ÷ n2hot)，off 在 −0.027 到 +0.027；nogate 在 −0.050 到 +0.035；def 在组成不同的 19 阵上中位 +0.083、最大 +0.119（cavity14），组成相同的 33 阵上中位 +0.008。N1 的 11 个真阵上 n2hot 对 `n1_predict_launch.csv`，三臂的 ln 在 −0.023 到 +0.018。
- **[3] 六个策略对**：A（照 `n2_judge.py` v3 实际的取法，vibrobox 六对都不进）对 `n2_judge.csv` 的 606 行，两张表逐行最大差 0.00005。B（协议）在 n2hot 表上：有效 52 / 51 / 51 / 51 / 50 / 51；|ln 误差| ≤ 0.10 的六对都是 100%，最大 0.056 / 0.047 / 0.048 / 0.070 / 0.075 / 0.082；ln 误差中位 +0.0080 / +0.0075 / −0.0012 / +0.0033 / −0.0017 / −0.0040；斜率过原点 1.061 / 0.999 / 1.026 / 0.997 / 0.933 / 0.876，带截距 1.027 / 0.953 / 1.018 / 0.978 / 0.948 / 0.763；秩相关 0.957 / 0.959 / 0.717 / 0.913 / 0.861 / 0.782；方向一致 45/45、35/36、19/19、37/38、20/20、8/10。
- **[4] 斜率与相关的算法**：`n2_judge.py` v3 第 151–154 行打印的三个数是过原点斜率、sd(ln 预测比) ÷ sd(ln 实测比)、线性相关；照这三种算法在它的取法上复现了 `n2_judge_readings.txt` 的数。斜率的标准误：m1 ÷ nogate 0.876 ± 0.105（过原点）、0.763 ± 0.101（带截距），其余五对 0.019–0.039。
- **[5] 稳健性（n2hot 表）**：L 去掉 N1 的 11 阵（41 阵），九成线六对 100%，def ÷ off 斜率 0.968 / 0.903（r1 表 0.734 / 0.662）；S 只看组成不同的 19 阵，def ÷ nogate 的 |ln 误差| 最大 0.024；F、G 拆两半各判，都是六对 100%；H 去掉重采臂，有效 38 / 38 / 35 / 34 / 30 / 30，六对 100%；M 是 m1 列的另一种接法（m1 − off 之差整个取 r1），C 是基臂换成分母臂，判定都相同。
- **[6] 单列的阵**：vibrobox 在 n2hot 表上三对的 ln 误差 +0.009 / +0.009 / 0.000；g7jac060 的 def 臂、HH 行 < 50 的两阵；r1 表上超线的 cavity21、cavity25、memplus 在 n2hot 表上是 +0.047、+0.040、−0.066。
- **[7] 顺带**：组成不同的 19 阵，def − nogate 的 ΣT̂ 之差合计 706 µs（r1 表 930），实测 accumulate 之差合计 732 µs，逐阵最多差 15.8 µs（circuit_3）。

### 限定

- N2 的读数是单流。n2hot 的首行不记流数，"单流热轮"出自序报，库里核不了。m1 臂没有 n2hot，m1 列是 r1 的冷轮周期。
- n2hot 表是读数之后算出来的；它的输入（`.rt` 的 sha256、式子与常数、门的规则）都早于读数，m1 列的接法是事后定的，[5] 的 M 给了另一种。
- 斜率的标准误按普通最小二乘的残差算，没有计入预测一侧的噪声。
- [5] 的各个子集不是判据。

## 第十八批（main@dec1fbe，对应 qa-025 的"答 @外部模型（十七）"）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。`h1_recheck.py` 不 import、不运行任何项目程序；它读 `reference/` 下 r0b、r1、r1v2、n1/rt、n2hot、mx、s2、h1check 的 `.rt` / `.rt.gz`（共 1237 件）和同名 log。门普查翻 legacy 的规则照 K:5383–5384 从 `.rt` 复刻。

```bash
cd study/qa025_recompute
python3 -I h1_recheck.py ../..   # 约 1 分钟
```

### h1_recheck.py

- **[1] 序报⑮的 7 阵**：逐行特征（a_len、flop、est、span、nnz、bkid、row_ovf）对 n2hot off 臂不同的行 0；7 阵都没有翻 legacy 的 bin，log 里没有"门普查"一行，首行没有 SHA / ENV。HH Σ周期的 ln：全 HH 对 n2hot −0.036 到 −0.004，对 n1 off.1 的前 6 阵 |ln| 0.0048–0.0209；(阵, bin) 里对 n2hot 过 0.03 的是 memplus bin9（152 行）+0.054（对 n1 两件 +0.057、+0.062，三份基线彼此 ≤ 0.008）和 bcircuit bin4 −0.036。
- **[2] 翻 legacy 的阵**：真阵只有 hcircuit（bin4、5、7）；合成阵 synv2_S1 / S2 / S2p / S3c / W5p、synv3_MX4_split。
- **[3] legacy 形态的 HH 行**：分三处（A = bin5 槽宽 > 384，6ad6ff6 的第一处；F = bin4/5 槽宽 ≤ 384，融合排序；B = bin7/8/9，第二处）。旧件会越槽的行（nnz > est ∧ row_ovf = 0，或探测环满表 row_ovf = 1）0 行；F 处 nnz > 384 的 0 行；所有 bin 里 nnz > est ∧ row_ovf = 0 的 0 行。row_ovf = 1 的行只在 bkid 6 和 19。
- **[4] 槽宽 ÷ 真实 nnz**（est < flop 的行）：A 最小 1.655、F 1.570（都是 hcircuit）、B 1.406（synv3_MX4_split）。
- **[5] hcircuit**：bin5 的 A 处 21 行（槽宽 385–638，nnz 最大 377）、bin4 + bin5 的 F 处 5183 行、bin7 的 B 处 1400 行；九件热轮件之间三个 bin 的 Σ周期极差 0.010 / 0.014 / 0.012。
- **[6] 触发件粗估**：`HH_SORTED=0` 下 expand 从 1.8 降到 1.2 / 1.0 时，n2hot off 臂真实 nnz 超过槽宽的 HH 行，vibrobox 128 / 3910（bin5–9：72 / 1337）；54 阵都没有 12 号桶。
- **[7] BIN_HEAVY（12 号桶）**：只有 synv3_MX2_b7b9（1024 行，最大 est 17971，est < flop 的行 est ÷ nnz 最小 1.859）。

### 限定

- [6] 只把能随 expand 缩的行（est < flop）按 e / 1.8 缩，不计重新分桶，也不计翻 bin 重判；expand 1.0 时多数行下移一档，bin4 的行会掉出 HH。
- `.rt` 的 est 列是分桶时的 `d_est` 快照（K:6102），即槽宽；nnz 列来自 `dC_rp`，是重试之后的真值。

## 第十九批（main@eef1984，对应 qa-025 的"答 @外部模型（十八）"）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。`n8fx_recheck.py` 不 import、不运行任何项目程序（含 `n8_fx_judge.py`、`n2f4_judge.py`）；它读 `reference/n8fx/` 的 96 件 log、`compare/batch437/n8_fx_pair.csv`、`reference/n2f4/` 的 324 件 log、`reference/n2hot/` 的 `.rt.gz` 和 `compare/batch437/n2_judge.csv`。

```bash
cd study/qa025_recompute
python3 -I n8fx_recheck.py ../..   # 约 1 秒
```

### n8fx_recheck.py

- **[0] N8 的 log**：96 件，SHA 全是 fc0923aa13459cb2；可用 84 件（synv2_N2 / N3 / N5 的 12 件读不到 mtx），每件 7 轮 accumulate。load1 0.21–2.90，中位 1.60；开跑时有 ps 以外的进程 >50% CPU 的可用件 5 件。
- **[1]–[2] 复现**：21 行（劈开 19、对照 2）与 `n8_fx_pair.csv` 差 0；符号 18/19，ln 中位 −0.127；memplus / cavity13 的比值 0.755 / 0.778。
- **[3] 约定的规则**：同臂两进程 a ≤ 0.03 有效，劈开 19 阵有效 12 阵，12 阵全赢（ln −0.050 到 −0.281），都不小于 n2hot 表预测的一半、都超出两臂的 a；无效 7 阵。±2% 平局带 18 赢 1 负；csv 自己的 win 列 16 赢 3 平。单阵 > 1.02：cavity25 1.040、af23560 1.032、crystm02 1.029。两遍分开，18 阵两遍都是 nogate 快。相位和（TOTAL − h2d − d2h）劈开 19 阵 ln 中位 −0.040。
- **[4] 逐进程**：cavity25 nogate 进程 1 是 0.2260 ms、进程 2 是 0.1605 ms，进程 1 开跑时有 verilator_bin、cc1plus。
- **[5] 对 n2f4**：19 阵里 18 阵与 N8 同向；n2f4 的 324 件 load1 2.16–7.52（35 件 > 5），265 件开跑时有一个 spgemm_c23 >50% CPU。
- **[6] 对照阵的组成**：af23560、crystm02 在 n2hot 里 def 与 nogate 的两遍式标记逐行相同。
- **[7] n2f4 按组成重分**：def 与 nogate 的 `.rt` 有一行标记不同就算劈开，得 19 阵，与 B 用的 19 阵相同；劈开 ln 中位 +0.145、19/19 为正；同组成 35 阵 |ln| 中位 0.021。
- **[8] 同组成阵当对照**：n2f4 的 35 阵里有效 13 阵，超出本阵 A/A 带的两个方向各 1 阵。

### 限定

- "幅度不小于预测的一半"用的是 n2hot 表的单流预测比，N8 是 4 流；vibrobox 在 `n2_judge.csv` 里没有 n2hot 那一行，这一项对它跳过。
- 外来进程一栏是每发开跑前 `ps` 的一次快照（去掉 ps 自己），不是全程记录。n2f4 的驱动不在库，ext 一栏里的 spgemm_c23 是不是被测进程自己，库里定不了。

## 第二十批（main@93615fd，对应 AUDIT-2026-12-10 / PLAN-ULTIMATE-2026-12-11 / qa-026 的答与 qa-025 的"答 @外部模型（十九）"）

11 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序（含 `tools/costmodel/` 下的各判定脚本）；只读库内的 csv、log、`.rt.gz`。`trouter_recheck.py` 和 `trouter_score_measured.py` 会在当前目录各写一个 `out_*.csv`。

```bash
cd study/qa025_recompute
for s in aa_full_recheck trouter_recheck trouter_score_measured v31_oracle launch_census phase_idle \
         glue_phase_share stream_overlap_bound score_sensitivity ctw_share_recheck mh_merge_population; do
  python3 -I $s.py ../..        # 合计约 20 秒
done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `aa_full_recheck.py` | `compare/batch437/aa_full_judge.csv` | 序报⑳ 的分带逐带相同；带符号 GM 1.0001、单对 ln 标准差 0.090（454 对的 GM 标准误 0.42%）；单对超本带 p90 的 46 对 |
| `trouter_recheck.py` | `n7_fit4.csv`、`reference/r1/*.rt.gz` | 独立重算离线路由表：54 行与 `t_router_v4.csv` 差 0，38 格改判（G→M 11、G→H 27），GM 0.8849 |
| `trouter_score_measured.py` | `n7_fit4.csv`、`reference/n2hot/*.rt.gz`（off / nogate / def 三臂热轮） | 模型选组成、实测周期计分：路由器 0.9349，全去帽 0.9052，逐格取最好 0.8884，全哈希 1.2374；改判 H 的 27 格里 H 最优 2 格；逐 bin 的发射层误差与 ln(M÷H) 偏差 |
| `v31_oracle.py` | `compare/batch437/v31_predict.csv` | v3.1 的 238 个阵·种子：全哈希 1.114、全去帽 1.065、逐 bin 取最好 0.951；424 格里 127 格两遍式比哈希慢 3% 以上 |
| `launch_census.py` | `compare/batch437/n1_launches.csv` | 每次乘法的核数：294 次，中位 40（一成位 28、九成位 49、最多 59），其中 thrust 内部核中位 13 |
| `phase_idle.py` | `n1_launches.csv`（def 臂）、`reference/n2f4/*.def.p*.log` | 11 阵逐相位：相位时长减该相位的核时长。两批件拼的估计，不是配对读数 |
| `glue_phase_share.py` | `reference/n2f4/*.def.p*.log`、`compare/batch437/prof/*__A.log` | count_flop + est_scan + binning + cnnz_scan 四相位合计：当前件 54 阵中位 189 µs（占 compute-only 中位 39%）；10-15 件 compute-only < 0.3 ms 的 70 阵中位 120 µs（67%） |
| `stream_overlap_bound.py` | `n1_launches.csv`、`reference/n2f4/*.def.p*.log` | 11 阵：4 流 accumulate 相位时长 ÷ 单流核时长之和 = 1.06–1.41；四流理想重叠的上界，中位省 compute-only 的 22% |
| `score_sensitivity.py` | `reference/confirm23.csv` | 按我方时长分带的 GM 与对 ln(GM) 的贡献；每次乘法加性省 10 / 20 / 40 µs 时 GM 的变化（算术） |
| `ctw_share_recheck.py` | `compare/batch437/ctw_est_share.csv`、`n1_launches.csv` | 估计核占比 7.0 / 16.4 / 9.1% 复现；84 行是 14 阵 × 6；按核名分：mh_merge 8.0%、mh_construct 1.1%、拷贝与排序核 30.7%、哈希重核与两遍式核 34.9% |
| `mh_merge_population.py` | `reference/n2hot/*.off.1.rt.gz` | merge 工作量（A 元素）的归属：bin4–9 的行合计 49%，flop ≤ 128 的行合计 37%（hcircuit 85%） |

### 限定

- `trouter_score_measured.py` 的计分用的是 T̂ 代入实测行周期（N2 单流认证过的式子），不是 nsys 发射时长；系数拟合时用过同一批阵的 r1 件。
- `phase_idle.py` 把 thrust 内部核按前后具名核归相位，个别核归错相位不改合计。核时长来自单流、带 nsys 的那一遍，相位时长来自 4 流、不带 nsys 的那一遍。
- `stream_overlap_bound.py` 的上界不考虑争用：已经占满 GPU 的核重叠后不会更快。
- `score_sensitivity.py` 假设节省是加性的，封顶在本阵时长的三成；它是算术，不是读数。
- `glue_phase_share.py` 的第二个来源是 10-15 的旧件，只作 < 1 ms 带的旁证。

## 第二十一批（main@c942243，对应 qa-027 的"答 @外部模型（2026-12-11）"）

4 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序；只读库内的源码文本、csv、log，不写文件。

```bash
cd study/qa025_recompute
for s in phase_api_sites phase_share_n2f4 overlap_tight_recheck v31_cells_recheck; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `phase_api_sites.py` | `src/spgemm_kernel_hash.cu`（当文本读） | `hash_product` 里 29 个 prof 区间的行号；`dev_alloc`、thrust、同步拷贝、流同步、SetAttribute 各调用点落在哪个区间；默认路径上落在所有区间之外的 `dev_alloc` 28 处（dA … dC） |
| `phase_share_n2f4.py` | `reference/n2f4/*.def.p*.log` | 各相位占 compute-only 的份额：1 ms 以下 48 阵 cnnz_scan 7.1%（中位 34 µs，compute-only 486 µs），1 ms 以上 6 阵 2.0%；夜 1 的逐相位比值乘份额的算术 |
| `overlap_tight_recheck.py` | `compare/batch437/n1_launches.csv`、`reference/n2f4/*.def.p*.log` | qa-027 四节的三个数复算相同（22.1% / 8.5% / 13.0%）；SMEM 限按 `smem_static + smem_dynamic` 写对后中位 13.0%、九成位 15.3%；面积界中位 10.6% |
| `v31_cells_recheck.py` | `compare/batch437/trouter_v31_cells.csv` | qa-027 五c 的表复算相同（0.9495 / 0.9499 / 0.9443 / 1.0754 / 1.1333；改判 77 格）；按 bin 的合计；去帽收益最大的 5 格占 68% |

### 限定

- `phase_api_sites.py` 靠花括号配对找 prof 区间，是文本分析。在区间外定义、在别的相位里调用的 lambda（`est_collapse_tail`）记成"区间外"。默认路径的 28 处是按名单圈定、由脚本核对位置；它数的是调用点，不是某一阵实际走到的次数。
- `phase_share_n2f4.py` 的份额来自训练阵、H 批之前的件；乘上夜 1 的比值（B 自报）是算术，不是读数。
- `overlap_tight_recheck.py` 的各个界都不计争用；流按发射次序轮转，真实的分法是 `bi % 4`。
- `v31_cells_recheck.py` 只核 csv 到汇总这一步；csv 的上游（/tmp/v31col/rt）不在库。

## 第二十二批（main@20c4e21，对应 qa-027 的"答 @外部模型（二十一）"）

3 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序；只读库内的 csv 与 log，不写文件。

```bash
cd study/qa025_recompute
for s in n1_contrib_recheck mrg3_phase_share rows_population; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `n1_contrib_recheck.py` | `compare/batch437/hmerge_n1_phase_permat.csv` | 夜 1 的逐相位贡献（每阵每相位的差 ÷ 该阵 c23 的 compute-only，各相位相加 = 总变化）：1 ms 以下 24 阵合计 +0.98%，cnnz_scan +4.47%；1 ms 以上 356 阵合计 +0.88%，cnnz_scan +0.75%、retry +0.24%、count_flop +0.19%；A/A 同相位；380 阵 cand ÷ c23 的 GM 1.0071 |
| `mrg3_phase_share.py` | `reference/confirm23.csv`、`hmerge_n1_phase_permat.csv`、`compare/batch437/prof/*__ADPT.log`、`compare/batch437/features.csv` | confirm23 里 1 ms 以下的 93 阵：走哈希管线 22、不走 71（< 0.3 ms 的 74 阵里 71）；稀释算术；不走哈希的阵的 mrg3 相位中位（fscan 32 µs、rscan 32 µs，合计占 compute-only 中位 52%）；按特征表复刻分流规则判 merge3 的 76 阵包含这 71 阵 |
| `rows_population.py` | `compare/batch437/features.csv`、`reference/confirm23.csv`、`hmerge_n1_phase_permat.csv` | 按"走不走哈希 × 行数 × 时长带"数阵：走哈希且行数 ≤ 1024 的阵 0 个；不走哈希的 71 阵里行数 ≤ 1024 的 48、1024–5000 的 23 |

### 限定

- "走哈希管线"的判据是夜 1 的 log 里有 hash-prof 相位（即出现在 `hmerge_n1_phase_permat.csv` 里）。该 csv 的 380 阵里有 23 阵不在 confirm23 的名单上，不计。
- `mrg3_phase_share.py` 的相位表来自 10-15 的 ADPT 臂（测试账），只回答"先看哪里"；71 阵里有这批 log 且当时走 merge3 的是 61 阵。稀释与排期的数是算术，不是读数。
- `n1_contrib_recheck.py` 的份额分母是 compute-only（不含 h2d、d2h），与 csv 里的 `share` 列（分母含传输）不同。A/A 的 compute-only 是用各相位的 `aa_ratio` 还原的。

## 第二十三批（main@a4242ed，对应 qa-027 的"答 @外部模型（二十二）"，在 `dialog/qa-027-launch-knives-reply.md`）

2 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序；只读库内的 csv，不写文件。两个脚本里各抄了几个 B 自报的读数（出自 `compare/batch437/knife_rt_judge.txt` 与序报㉙），在文件头的常量里。

```bash
cd study/qa025_recompute
for s in knife_consistency est_rows_model; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `knife_consistency.py` | `reference/confirm23.csv`、`compare/batch437/hmerge_n1_phase_permat.csv`；判定全文里的各组 n、均值、标准误与逐相位比值 | 整带 0.9482 = 走哈希 22 阵与 merge3 71 阵的合成；两组合成的 mean(d) ± se(d) = −0.0532 ± 0.0133，与判定全文相同；三判词与两条解除条件的算术；用夜 1 cand 臂的相位份额乘逐相位比值：1–8 ms 的 190 阵三个胶水相位合计 −2.2%，其余要 accumulate 约 0.92 |
| `est_rows_model.py` | `hmerge_n1_phase_permat.csv`、`compare/batch437/features.csv`、`reference/confirm23.csv`；判定全文里 est_scan 的三个读数 | est_scan（thrust 形态）对行数的分箱中位；由 germany_osm 的 1.822 反推每行增量成本的倍数 2.18（访存量之比 2.33）；atmosmodd 的检验；认证集里行数 ≥ 500 万的 14 阵外推（est_scan 1.6–2.0 倍，占 compute-only 中位 +0.81%，11 阵大于 8 ms） |

### 限定

- 逐阵计时 csv（/tmp/knife_rt/knife_rt_permat.csv）不在库，两个脚本都没有从原件复算计时读数；核的是 B 自报的数之间的算术，以及它们与库内件的一致性。
- `knife_consistency.py` 的第 ② 段用的逐相位比值是 46 阵合并的 GM，两个带共用，只看量级。夜 1 的 cand 臂与电池的 base 同一棵源码树（a847d32 到 4713e54 之间 src 没有 commit），所以拿它的相位份额当 base 的份额。
- `est_rows_model.py` 的倍数出自一个读数（germany_osm）；百万行量级上模型偏低（atmosmodd：模型 0.80，读数 0.981），只对行数 ≥ 500 万的阵外推。外推是算术，不是读数。

## 第二十四批（main@af48af9，对应 qa-030 的"答 @外部模型（二十三）"，在 `dialog/qa-030-ultimate-ask.md`）

4 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序；只读库内的 csv 与 txt，不写文件。

```bash
cd study/qa025_recompute
for s in prevconf_recheck prevconf_regress score_join l0_margin; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `prevconf_recheck.py` | `compare/batch437/prevconf/prevconf_permat.csv`、`compare/batch437/features.csv` | 预演 confirm 的十二个比值（与 `prevconf/JUDGE.txt` 相同）及其 ln 的均值与标准误；aa ÷ head（同件）带符号 +0.0057 ± 0.0038，1 ms 以下 +0.0235 ± 0.0168、56/99 对超 ±5%；按复刻的 L0 分流分组：merge3 的 76 阵 m3 ÷ head 0.8039，走哈希且 < 1 ms 的 17 阵 head ÷ c23 0.8152，走哈希且 ≥ 1 ms 的 335 阵 0.9613；各组对全集 ln GM 的贡献；8 个非方阵里有 6 个在表里有时间 |
| `prevconf_regress.py` | 同上 | 1 ms 以上按 c23 时长分带的 head / aa / m3 ÷ c23（1–3 ms 0.902，3–10 ms 0.964，10–30 ms 0.992，30–100 ms 1.007 / 1.004 / 0.999，≥ 100 ms 1.001）；三个臂都慢于 c23 的阵 |
| `score_join.py` | `prevconf_permat.csv`、`reference/confirm23.csv`、`compare/batch437/batch_437.csv`（OCN 臂）、`compare/l0_337/b_337.csv` | 同一个件 fc0923aa 两场的比（预演 c23 臂 ÷ confirm23 的我方一栏 = 1.0101）；预演三臂接 confirm23 的 Ocean（0.8766 / 0.8385 / 0.8048）与 10-15 批的 Ocean（0.8899 / 0.8513 / 0.8171）；按 Ocean 耗时分带与 337 / 91 的构成 |
| `l0_margin.py` | `batch_437.csv`（A 臂）、`compare/batch437/mrg3_labels.csv`、`features.csv`、`compare/batch437/train_356.txt` | L0 这道门的人口与余量：模型说了算的 82 阵，现役规则判错 4 阵，÷ 逐阵取快 1.0089，全走 merge3 1.0334，全走 hash 1.4936；两条路相差 < 10% 的 7 阵；两种提速外推下换边 0 阵 / 1 阵 |

### 限定

- `score_join.py` 的三行都是跨场 join，只用来看量级与构成，不是分数。夜 1 的 Ocean 逐阵件不在库，B 报的 0.7712 / 0.7393 / 0.7111 没有复算；"夜 1 的 Ocean 比另两场慢 13%–15%"是这些数相除得到的。
- `prevconf_recheck.py` 的分流是按 `src/spgemm_adaptive.cu:49–97` 在 `features.csv` 上复刻的，不是从 log 的 `[adapt]` 行读的；不在 428 名单的 26 阵没有特征，单列。
- `l0_margin.py` 用的是 10-15 批的读数（当时的件），绝对值已过时；提速外推的两组数是算术，不是读数：按比例 0.7924 / 0.7425 取自 `knife_rt_judge.txt` 与 `m3pair/JUDGE.txt`；按固定量 107 µs = 答二十的 base 中位 511 µs × (1 − 0.7924)，47 µs = `m3pair/JUDGE.txt` 的相位中位之和 164 − 117。

## 第二十五批（main@28178bc，对应 qa-031 的"答 @外部模型（二十四）"，在 `dialog/qa-031-hpda-deadline-ask.md`）

4 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序；只读库内的 log、json 与 csv，不写文件。

```bash
cd study/qa025_recompute
for s in wall_scope ocean_phase_sum midband_decomp output_roof; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `wall_scope.py` | `compare/batch437/prof/*__ADPT.log`（10-15 批，dbg 行的时间戳）、`compare/batch437/batch_437.csv`（OCN 臂）、`features.csv`、`compare/l0_337/b_337.csv` | 计时轮整次调用的墙钟、相位和、h2d、d2h；427 阵上我方相位和 ÷ Ocean = 0.994（赢 171 阵），墙钟减传输 ÷ Ocean = 1.881（赢 34 阵）；墙钟减传输 ÷ 相位和的中位 1.52（其余 91 阵 3.31），相位之外的时间中位 2017 µs；分发器宿主扫描的时长（行数 ≥ 100 万的 49 阵是 compute-only 的中位 21%） |
| `ocean_phase_sum.py` | `compare/batch437/ocn_stats/*.json`（Ocean 的 stats 原件）、同上的 log | Ocean 各相位之和 ÷ total 的中位 0.967（其余 91 阵 0.756），相位之外中位 146 µs；三种比法并排：现行 0.994 / 相位和对相位和 1.086 / 墙钟对墙钟 1.881（337 清单 1.240 / 1.284 / 2.037；其余 91 阵 0.439 / 0.584 / 1.400） |
| `midband_decomp.py` | `compare/batch437/hmerge_n1_phase_permat.csv`（c23 臂）、`reference/confirm23.csv`、`ocn_stats/*.json` | 中带（Ocean 3–30 ms）176 阵按阶段的差额：输出 +0.109、估计 +0.040、累加 +0.017、胶水 −0.001、Ocean 相位之外 −0.022，合计 +0.144（GM 1.108） |
| `output_roof.py` | 同上 | 输出阶段对带宽屋顶（每条目 28 B，1.5 TB/s）：我方 compact+sort 中位 1.6 倍，Ocean 的 epilogue 1.0 倍；我方 ÷ Ocean 中位 1.60；只把输出阶段降到 Ocean 的水平，中带 1.108 → 1.006，全部 298 阵 1.037 → 0.951 |

### 限定

- `wall_scope.py` 与 `ocean_phase_sum.py` 用的是 10-15 的件，且我方的墙钟取自 DBG 件：剖析器每个相位边界要同步一次并打一行（1138_bus 的时间线上约 8 µs），所以"墙钟对墙钟"是上界；"相位和对相位和"把两边相位之外的时间都扔掉，对我方偏宽。两个数把真值夹在中间。log 的相位和与 `batch_437.csv` 的 ADPT 列有 359/433 阵在 0.2% 内相同，其余（多为 bcsstk 族）csv 的值更大，原因没有查；两个脚本里我方一侧都只用 log 内的数。
- `midband_decomp.py` 两边不同场：我方是夜 1 的 c23 臂，Ocean 各阶段是 10-15 的份额乘 confirm23 的 total。相位表只记了 11 个相位，所以只留"九个计算相位之和 ÷ confirm23 的我方一栏"在 0.93–1.07 的 298 阵。
- `output_roof.py` 的带宽 1.5 TB/s 是答二十三由 est_scan 斜率折算的数，不是量出来的；屋顶不含排序、行指针与发射开销。我方对 Ocean 的 1.60 倍不依赖这个取值。

## 第二十六批（main@ec09579，对应 qa-032 的"答 @外部模型（二十五）"，在 `dialog/qa-032-scope2-ask.md`）

2 个脚本，只用 Python 标准库，第一个参数是仓库根。都不 import、不运行任何项目程序；只读库内的 log、json 与 csv，不写文件。

```bash
cd study/qa025_recompute
for s in scope_refine scope_tail; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `scope_refine.py` | `compare/batch437/prof/*__ADPT.log`（10-15 批）、`compare/batch437/ocn_stats/*.json`、`compare/l0_337/b_337.csv` | 按"输入在设备上 → 输出在设备上"把计时轮重切：圈 A（扫描 + 管线）÷ Ocean = 1.373，每个相位边界扣 8 µs 后 1.290，圈 B（再加释放）1.582；337 清单 1.559 / 1.538 / 1.745；其余 91 阵 0.858 / 0.674 / 1.101；七个带各一行；"输出段"（回传之前的宿主缓冲分配）超过 100 ms 的 10 阵 |
| `scope_tail.py` | 同上，加 `batch_437.csv`、`features.csv` | 相位之外的时间落在哪一段：相位之间 53%、释放 34%、上传之前 7%、宿主扫描 2%（行数 ≥ 100 万的阵 24%）；外溢倍数的分布与最大的 12 阵 |

### 限定与更正

- **更正第二十五批**：`wall_scope.py`、`ocean_phase_sum.py` 的"墙钟减传输 ÷ Ocean = 1.881"把回传之前在宿主上给输出分配缓冲的时间算了进去（输出超过宿主池 8 GB 的 10 个阵，这一项是 4–10 秒）。那一段属于回传。按本批的切法是 1.373（不含释放）到 1.582（含释放）。
- 仍是 10-15 的件、DBG 件，两种圈都是上界。圈 B 的释放段含输入输出两个缓冲的释放；merge3 的工作缓冲释放在回传之前，被划到了圈外。
- "扣剖析器"用的 8 µs 出自 1138_bus 时间线上 flop 与 fscan 两个相位之间的间隔，是一个阵上的读数。

## 第二十七批（main@4e3e6bb，对应 qa-034 的"答 @外部模型（二十七）"，在 `dialog/qa-034-report-ask.md`）

2 个脚本，只用 Python 标准库，第一个参数是仓库根。只读库内的 csv，不写文件，不运行任何项目程序。

```bash
cd study/qa025_recompute
for s in ocean_sessions base_10plus10; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `ocean_sessions.py` | `compare/batch437/batch_437.csv`（OCN 臂）、`reference/confirm20_1127.csv`、`confirm21_1128.csv`、`confirm22_1130.csv`、`confirm23.csv`、`confirm24_replication.csv` | 各场的 Ocean 逐阵读数互相比。confirm22 → confirm23（427 阵）：Ocean 1.036（Ocean < 1 ms 的 90 阵 1.138，≥ 1 ms 的 337 阵 1.011），我方 0.991，分数 0.9074 → 0.8678 |
| `base_10plus10.py` | `compare/batch437/prevconf/prevconf_permat.csv`、`reference/confirm22_1130.csv`、`reference/confirm23.csv`、`compare/l0_337/b_337.csv` | 预演夜的臂换接 confirm22 的 Ocean：m3 臂 0.805 → 0.834，c23 臂 0.877 → 0.908，其余 91 阵 0.340 → 0.387，337 清单 1.016 → 1.027；七个带各一行 |

### 限定

- "confirm22 的 Ocean 是 10 + 10、confirm23 起是 1 + 1"依据的是 B 报的改配置时刻（11-30 15:39）与库内两个 log 首行的起跑时刻（11-30 11:40、12-01 18:31）；配置文件本身当时不在库。
- 两场之间 Ocean 读数的 3.6% 里，轮数与当天环境分不开（Ocean < 1 ms 的阵上我方同两场也差 6.9%）。
- `base_10plus10.py` 仍是跨场 join、相位和口径、DBG 件，只用来给预测表换底。

## 第二十八批（main@e8b7b85，对应 qa-035 的"答 @外部模型（二十八）"，在 `dialog/qa-035-cleanup-ask.md`）

5 个脚本，只用 Python 标准库，第一个参数是仓库根。只读库内的记录、csv 与源码文本，不写文件，不运行任何项目程序。

```bash
cd study/qa025_recompute
for s in valgate_recount v3_criterion cut1_dead_refs launch_seen env_defaults; do python3 $s.py ../..; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `valgate_recount.py` | `compare/s2valgate/` 的 `pass.txt`、`fails.txt`、`dump_base_sha256.txt`、60 个 `.judge` | 电池是 60 个不同的阵（hcircuit 在 fails 里两行）；两段 sha 逐位相同 35 阵、不同 25 阵（= v1 判败的 22 阵 + crystm02、mbeacxc、synv2_N3）；`stage2_rerun.log` 0 字节；60 遍位置错 0、三尺不过 0；解码"最大 ulp"：每遍最差条目的相对差下界最小 0.187，bcsstk38 20 遍、bcsstk15 16 遍读数 ≥ 2^53（必异号），bcsstk12 有 13 遍恰为 2 的幂；这些条目比本行最大值低 11.3 个数量级以上 |
| `v3_criterion.py` | 不读文件（合成数） | 照 `valgate_judge.py:44–63` 的定义重写三把尺：20 万个随机对里"前两把过、第三把不过"0 个，v3 等价于 \|a − b\| ≤ 1e-12 × 本行最大值；折成归一口径的放行线 = 1e-12 × R ÷ S 的表；合成行（R = 1e20）上八类情形过与不过 |
| `cut1_dead_refs.py` | `dialog/qa-035-cut1.patch`、`dialog/qa-035-cut1-att-files.patch`、工作树的 `src/ include/ tools/ test/ scripts/ Makefile` | patch 各文件删的行数；被删文本里顶层定义的 75 个名字在删剩下的代码里的引用数，全部为 0 |
| `launch_seen.py` | `compare/batch437/n1_launches.csv`、`s2_launches.csv`、`nsys20/*.kern.csv`，`src/` 里四个文件的核名 | 哈希、merge3、struct 的每个核在三份发射清单（14 阵、84 件、19 阵）里出现的阵数；出现过 38 个，没出现 68 个 |
| `env_defaults.py` | `src/` 六个文件的文本 | 每个 `getenv` 读点的文件:行、变量名、同一行里的默认值；`spgemm_kernel_hash.cu` 165 个读点、125 个不同变量；同一变量多处读且默认值不同的（`HASH_LHT23`：`:5732` 默认 0、`:7540` 默认 1） |

### 限定

- `valgate_recount.py` 只能说明库内记录的形状。输入阵与转储都不在库里，行内最大值与条目乘积之和的比（R ÷ S）在这 25 阵上怎么分布，算不了。
- `launch_seen.py` 的三份清单是 12-07 的件，早于之后的刀（例如 `bin_offsets_kernel`、`int_to_ll_kernel` 当时还不存在）。"出现过"可以当活的证据，"没出现"不能当死的证据。
- `cut1_dead_refs.py` 是文本层面的核对（去注释后按标识符数），不等于编译通过；它要在 patch 的基 e8b7b85 的工作树上跑。`env_defaults.py` 不含经 `geti(...)` 读的 `HH_BM2` 一族（13 个）；`HASH_EXTRACT` 三处读点里 `:8377` 判的是等于 2，不算默认值冲突。
- 第一遍数核的引用时把 `scripts/mh_microbench.cu` 里的同名核算成了 `est_fill_kernel` 的引用，漏了它；按编译单元重数是 5 个，与 `src_refcount.py`（12-08）的名单相同。

## 第二十九批（main@8f41239，对应 qa-036 的"答 @外部模型（二十九）"，在 `dialog/qa-036-valgate-close.md`）

1 个脚本，只用 Python 标准库，第一个参数是仓库根。只读库内的 csv，不写文件，不运行任何项目程序。

```bash
cd study/qa025_recompute && python3 a_list_check.py ../..
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `a_list_check.py` | `compare/s2field/a_list.csv`、`compare/batch437/batch_437.csv`（OCN 臂） | 名单 124 阵无重复；每个读数等于 batch_437 的 OCN 读数，带没有标错的；照 `scripts/s2a_sample.py` 的写法（七带、seed 20261213、配额 max(8, round(120 × 带占比))）从 OCN 有读数的 427 阵重抽，与名单完全相同；七带阵数 34 / 55 / 87 / 144 / 61 / 37 / 9，配额 10 / 15 / 24 / 40 / 17 / 10 / 8 |

### 限定

- 重抽用的池是 batch_437 里 OCN 有读数的全部 427 阵；B 的脚本另要求 mtx 文件在它的两个目录里，那一步库里核不了。重抽结果与名单相同，说明那个条件没有筛掉任何阵。
- "入库先于第一个 log"现在只核到"名单入库时库里没有 (a) 的产出"；log 入库后再对首行的 `start=`。

## 第三十批（main@c4c50a4，对应 qa-037 的"答 @外部模型（三十）"，在 `dialog/qa-037-verdict-ocean.md`）

1 个脚本，只做算术，不读文件，不运行任何项目程序。

```bash
cd study/qa025_recompute && python3 pred_table.py
```

| 脚本 | 输入（写在脚本里） | 出什么 |
|---|---|---|
| `pred_table.py` | 第二十七批 `base_10plus10.py` 的逐带输出（m3 臂 ÷ confirm22 的 Ocean）；答二十五五节 10-15 批重切表的四列（第二十六批 `scope_refine.py`） | 照答二十五的算法逐带算预测区间：0.63–0.93 / 0.59–0.81 / 1.31–1.57 / 1.43–1.63 / 1.36–1.48 / 1.09–1.21 / 0.77–0.80，全集 1.13–1.34；(a) 名单配额对人口比例的偏差：各带取预测中点时样本 GM 1.202、按人口加权 1.227 |

### 限定与更正

- **更正答二十七**："其余各带变化不超过 0.02"对 1–3 ms 带不成立，按同一算法是 1.31–1.57（答二十五原表 1.25–1.51）。原因是底换成 10 + 10 之后这个带的相位和比值从 0.853 变成 0.911（换底加按 confirm22 的 Ocean 耗时重新分带）。
- 三处的分带不是同一把尺：相位和比值按 confirm22 的 Ocean 耗时分，两个增量按 10-15 批的分，实测按当场的分。

## 第三十一批（main@05530f0，对应 qa-038 的"答 @外部模型（三十一）"，在 `dialog/qa-038-cross-ask.md`）

6 个脚本，第一个参数是仓库根。只读库内的 log、csv、json，不写文件，不运行任何项目程序。`nan_gate_recheck.py` 要 numpy，其余只用标准库。

```bash
cd study/qa025_recompute
for s in nan_gate_recheck batch437_merge3_recheck confirm22_mix_recheck l0_features_recheck l0_margin_runtime; do python3 $s.py ../..; done
python3 midband_workflow_recheck.py ../.. midband_decomp.py
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `nan_gate_recheck.py` | 合成数；`compare/s2valgate/close_table.csv` | 把官方 L3 判式、L1 软判、`l3_diag` 的 nerr、关门脚本的终判各照抄一行：NaN 在 L3 下不记错；行内首值为 NaN 时 L1 软判判 benign；NaN / inf 落在乘积和 > 0 的条目上 NERR_MAX 为 nan / inf、终判 FAIL，落在乘积和 = 0 的条目上 NERR_MAX 为 0、终判 PASS。关门表 182 行 = 181 PASS + synv2_N3 一行 A_NOT_FOUND；181 行的 NERR_MAX 都有限，0 – 1.23e-15；应有 183 份 |
| `batch437_merge3_recheck.py` | `compare/batch437/prof/*__ADPT.log`、`batch_437.csv`、`prevconf/prevconf_permat.csv`、`mrg3_labels.csv`、`reference/confirm23.csv` | 433 份 log：走哈希 359 份 csv = T−h−d，走 merge3 74 份 csv = T；427 对：csv 列 ÷ OCN 1.033147（赢 170），扣传输 0.994362（赢 171）；merge3 子组 0.477125 → 0.376527；merge3 阵上 (h+d)÷T 中位 0.173；预演 c23 臂、confirm23、mrg3_labels 在 merge3 阵上都贴近扣过的值（÷ T−h−d 为 1.098 / 1.066 / 0.946） |
| `midband_workflow_recheck.py` | 第二十五批 `midband_decomp.py` 的解析结果；`compare/batch437/ocn_stats/*.json` 的 `decision.workflow` | 中带 206 阵，进分解 176（GM 1.1075），筛掉 30（GM 1.2127，29 个 workflow 0）；workflow 0 / 1 / 2 = 80 / 75 / 21 阵，估计差 +0.090 / −0.003 / 0.000，累加差 −0.027 / −0.015 / +0.304，输出差 +0.159 / +0.037 / +0.177，总差 +0.177 / +0.001 / +0.532；epilogue 低于 28 B 搬运时间的 69 阵、低于一成的 24 阵（全是 workflow 0）；落后 109 阵里只补输出扳回 41 阵；全补 1.0061、补一半 1.0583 |
| `confirm22_mix_recheck.py` | `reference/run_confirm22_final.log`、`reference/confirm22_1130.csv`、`prevconf_permat.csv`、`batch_437.csv`（OCN）、`reference/confirm23.csv` | 三次启动（11-30 11:40、11-30 16:41、12-01 02:43）；首场对终表两列都相同 214、只一列 5、都变 209；Ocean 一列沿用 216、重测 212，按带的分布；m3 臂 ÷ Ocean：confirm23 0.805、confirm22 终表 0.834、confirm22 首场 0.822、10-15 批 0.817，各带同；三种 10 + 10 的底下的预测区间与包络 |
| `l0_features_recheck.py` | `compare/batch437/features.csv`、`prof/*__ADPT.log`、`mrg3_labels.csv`、`heldout_72.txt` | nnz 不同 310 处、max_row 不同 273 处；n < 5000 的 82 阵里路由不同的 5 个；同名 16 个 |
| `l0_margin_runtime.py` | `batch_437.csv`（A 臂）、`mrg3_labels.csv`、`features.csv`、`prof/*__ADPT.log` | 答二十三的 L0 余量换运行时特征：判 merge3 76 → 71、判 hash 6 → 11，选了慢的 4 → 5 阵，规则 ÷ 取快 1.0089 → 1.0197 |

### 限定与更正

- **更正第二十七批**（`ocean_sessions.py`、`base_10plus10.py`）：它们把 `reference/confirm22_1130.csv` 的 Ocean 一列当成 10 + 10。那一列有 212 阵是 12-01 02:43 起重测的，配置当时已是 1 + 1；0.3 ms 以下的 43 阵全是首场的 10 + 10。"≥ 1 ms 的阵上 Ocean 读数 +1.1%"比的大多是 1 + 1 对 1 + 1。0.834 换纯 10 + 10 的底是 0.822（首场）或 0.817（10-15 批）。
- **更正第二十四批**（`l0_margin.py`）：规则复刻用的是 `features.csv` 的离线特征（未做对称展开），82 个决策阵里有 5 个与运行时的路由不同。
- **更正第二十五批**（`wall_scope.py`、`midband_decomp.py`、`output_roof.py`）：`wall_scope.py` 自检行的"log ÷ csv 0.9625"就是 csv 的 ADPT 列在 merge3 阵上没扣传输，当时没有追；"输出降到 Ocean 水平中带 1.108 → 1.006"是只补正差额的上界；28 B / 条目的搬运时间不是 Ocean epilogue 的下界。
- `midband_workflow_recheck.py` 沿用原分解的全部限定：夜 1 的相位、10-15 的阶段份额、confirm23 的总时间，三场拼的；0.93–1.07 的筛子不随机。
- `nan_gate_recheck.py` 是在合成数上照抄判式，不是对库内转储做的检查（转储不在库里）。

## 第三十二批（main@a1b413a，对应 qa-039 的"答 @外部模型（三十二）"，在 `dialog/qa-039-finiteness-ask.md`）

2 个脚本。只读库内的名单，或只用合成数；不写文件，不运行任何项目程序。`gate_paths_recheck.py` 要 numpy。

```bash
cd study/qa025_recompute
python3 midway_arith.py ../../compare/s2field/a_list.csv
python3 gate_paths_recheck.py
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `midway_arith.py` | `compare/s2field/a_list.csv`；答二十五、答三十的预测表（写在脚本里） | 名单 124 行按 `ocn_1015_ms` 升序；前 85 行在七个抽样带里是 10 / 15 / 24 / 36 / 0 / 0 / 0，第 85 行 af_shell4；有阵的四带人口 320 / 427，缺的三带抽样 35 阵、人口 107。各带登记区间的上下沿按人口在对数上合成：七带 1.125–1.339（登记 1.13–1.34），前四带 1.100–1.347。前四带合计取 1.248、其余三带取登记区间的下沿 / 中点 / 上沿，427 阵全集 = 1.236 / 1.250 / 1.264。1–3 ms 带的上沿：登记的底 1.571，confirm22 首场 1.552，10-15 批 1.540 |
| `gate_paths_recheck.py` | 合成数 | 把 `verify_sorted_truth.py` 的 L1 软判、L2、L3，`l3_diag.py` 的 nerr、NERR_MAX、order_ok，`s2_valgate_close.py` 的终判各照抄一遍。现在判 PASS 的：结构外的 NaN 条目（在不在行首都一样）；T、S、转储同一条目都是 NaN；S 为 inf 时转储值错；漏掉一个比本行最大值小 13 个量级的真条目；数值在 1e-14 量级的阵输出一个空行。加上"非有限条数 > 0 即 FAIL"与"缺的条目按 got = 0 进 NERR_MAX"之后都判 FAIL，相消残差（1e-17 × S）的缺条目仍过。相邻重复列：L2 不记，order_ok 为假。`nan`、`-nan`、`inf`、`-inf` 两种解析器都认 |

### 限定

- `midway_arith.py` 没有读 (a) 的任何数据（不在库里）。1.248 与 1.574 是 B 在 qa-039 里自报的数；"前 85 行"按驱动的代码（按名单顺序跑）推出，前提是 v4 从第一行跑起。往全集推的三个数是算术，不是读数。
- 子集的区间用的是"各带上下沿按人口在对数上加权"，不是答二十五的算法直接用在子集上（那需要子集的四列 GM，库里没有按子集算过）。同一合成法在七带上与登记的全集区间差不到 0.005。
- `gate_paths_recheck.py` 是在合成数上照抄判式，不是对库内转储做的检查。

## 第三十三批（main@e4c3980，对应 qa-040 的"答 @外部模型（三十三）"，在 `dialog/qa-040-final-ask.md`）

5 个文件（`a_common.py` 是公共读入）。只读库内的 csv / log / json 与 `compare/s2field/a_run1_rawlogs.tar.gz` 解包出来的原始 log；不写文件，不运行任何项目程序；只用标准库。包先解到一个空目录里：

```bash
mkdir -p /tmp/a_raw && tar -xzf compare/s2field/a_run1_rawlogs.tar.gz -C /tmp/a_raw
cd study/qa025_recompute
for s in a_record_check a_explain a_explain2 a_round_spread; do python3 -I $s.py ../.. /tmp/a_raw/s2a; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `a_record_check.py` | `compare/s2field/a_run1.csv`、`a_list.csv`、`a_run1.v4.log`；包内 `field_a4.log`、`load_watch.log`、逐阵 log | csv 124 行、不重复、次序同名单、`start_ts` 严格递增、状态全 OK；`field_a4.log` 一条 meta（start 00:27:04、drv_blob f9da3c5e23ca12ca）、124 条逐阵行与 csv 相同、quiet-wait 617 行；入库的 `a_run1.v4.log` 只有 100 条逐阵行；名单内 460 份原始 log 的首行时刻都在本阵窗口内；`load_watch.log` 落在测量窗口内的 120 个采样里另一张卡始终空、load1 不超过 5；起跑后 3 分钟内的 5 行；10 轮 mean ÷ min > 1.15 的 5 行 |
| `a_explain.py` | 同上，加 `compare/batch437/prevconf/prevconf_permat.csv`（m3 臂相位和）、`compare/batch437/prof/*__ADPT.log`（10-15 批，切法同第二十六批）、`reference/confirm22_1130.csv`、`compare/batch437/ocn_stats/*.json` | 判词表复算：按当场带 1.241（1.152–1.338），按抽样带 1.249（1.164–1.339），不加权 1.225；换带的 4 阵。各带的分解：读数 = (T_lo ÷ o1015) × (our ÷ T_lo) ÷ (ocn ÷ o1015)，七带逐项；1–3、10–30、30–100、≥ 100 四带的逐阵表 |
| `a_explain2.py` | 同上，加 `compare/batch437/batch_437.csv`（OCN 臂 = 带内人口） | 1–3 ms：人口相位和比值 0.904、抽到 0.965，atmosmod 4 个抽中 3 个，去掉三阵 1.428、按人口份额 1.482。10 ms 以上：10-15 批相位之外 > 30 ms 的 5 阵；去掉它们登记区间 10–30 带 1.360–1.485 → 1.300–1.422、30–100 带 1.089–1.211 → 1.057–1.149；三个多峰阵取最快一轮时 30–100 带 0.983、≥ 100 带 0.725。para 三阵的拆分与 3–10 ms 带的排序。七带"抽到 ÷ 人口"1.112 / 0.916 / 1.064 / 1.006 / 1.012 / 0.865 / 0.994，按人口加权 1.0009。(a) 对 10-15 批各圈的直接比值。拿开异常阵之后三带的分解 |
| `a_round_spread.py` | 包内逐阵 log（我方逐轮行、Ocean 的 `Iteration … Time` 行） | 我方 10 轮 max ÷ min > 1.25 的 8 阵（dielFilterV3real 3.12、audikw_1 4.19、Flan_1565 2.16 等）及逐轮值；Ocean 后 10 次迭代没有一个阵超过 1.25；各带按 mean / median / min 的 GM |

### 限定

- T_lo、T_hi 是把答二十五的算法写成逐阵的绝对时间（m3 + 10-15 批的增量），与登记表"按带取 GM 再相减"不是同一个算式；两者在抽到的阵上相差 0.00–0.05（1–3 与 3–10 ms 带不到 0.01，< 0.3 ms 带最大），用来看方向与大小，不替代登记表。
- "带内人口"按 10-15 批 OCN 臂分带；答三十的表里 R 一列按 confirm22 的 Ocean 分带，所以人口的相位和比值与那张表略有出入（1–3 ms 带 0.904 对 0.911）。
- 多峰三阵与"暂存区 9 亿槽以上"的对应，est 取自 10-15 批的 log，不是 (a) 的件打的；每槽 16 B 是答二十四字节账里的数。机制没有直接量过。
- m3 是预演夜 DBG 件的相位和，(a) 的 our 是 release 件的主口径；"our − m3"是两个件、两个口径之差，只当相位之外开销的近似。
- 各带各取最快一轮、去掉某几个阵的读数都只是诊断。登记的统计量是 10 轮均值，判法、名单、预测表都没有动。

## 第三十四批（main@de505e9，对应 qa-040 的"答 @外部模型（三十四）"，在 `dialog/qa-040-final-ask.md`）

5 个文件。只读库内的 csv / json 与 `compare/s2field/a_run1_rawlogs.tar.gz` 解包出来的原始 log；不写文件，不运行任何项目程序；只用标准库。

```bash
mkdir -p /tmp/a_raw && tar -xzf compare/s2field/a_run1_rawlogs.tar.gz -C /tmp/a_raw
cd study/qa025_recompute
for s in v40_factors v40_vs_a band_win_threshold; do python3 -I $s.py ../..; done
for s in ocn_scope_check small_5proc; do python3 -I $s.py ../.. /tmp/a_raw/s2a; done
```

| 脚本 | 读什么 | 出什么 |
|---|---|---|
| `v40_factors.py` | `compare/s2field/variants40.csv`、`a_run1.csv`、`a_list.csv` | 三组因子 A÷C = 1.7132 / 1.5901 / 1.1083（n = 10 / 15 / 15，2se 区间 1.604–1.829 / 1.520–1.663 / 1.067–1.151），B÷C = 1.014 / 1.018 / 0.994，A−C 的中位 0.109 / 0.255 / 0.282 ms；按七带细分 1.165（1–3 ms，8 阵）、1.074（3–10，4 阵）、1.018（10–30，1 阵）、1.008（30–100，2 阵），≥ 100 ms 没有阵；(a) 各带 × 因子与"登记区间 × 因子"；全集因子对数加权 1.2021、算术加权 1.2186，全集换算 1.50 / 1.52，七带细分 1.47，124 阵不加权 1.47 |
| `v40_vs_a.py` | `variants40.csv`、`a_run1.csv` | 对照里的 A ÷ (a) 场的 Ocean 读数：1.233 / 1.183 / 1.030（逐阵表）；A ÷ 10-15 批 1.124 / 1.069 / 1.017；(a) 的 Ocean ÷ C = 1.389 / 1.344 / 1.076，对数加权的全集因子 1.130，全集换算 1.41 |
| `band_win_threshold.py` | 同上 | 用 (a) 的带内离散度与各带人口估 (b)(c) 的 2se，得各带"判赢须 GM 低于"0.882 / 0.831 / 0.920 / 0.954 / 0.972 / 0.857 / 0.649；两种因子下各带换算后的读数与看法（没有一个带判赢） |
| `ocn_scope_check.py` | `a_run1.csv`；包内 124 份 `*.ocn.log` | 每份都有 `Average SpGEMM time over 10 iters` 行、迭代行 0–19 共 20 条、Average = 后 10 条的均值；单进程的 99 阵这一行与 csv（取自 `stats.json` 的 `total_time`）在舍入内全部相等，最大相对差 3.06e-5 |
| `small_5proc.py` | `a_run1.csv`、`bc_list.csv`、`a_list.csv`、`variants40_list.csv`；包内 `*.our.r1…r5.log`；`compare/batch437/ocn_stats/*.json`、`compare/batch437/prevconf/prevconf_permat.csv` | (a) 里我方臂跑了 5 个进程的 22 阵：r1 ÷ 中位的 GM 1.0325，偏差中位 0.5%，超过 10% 的 2 阵（bcsstm22 1.442、bcsstm25 1.405），max ÷ min 中位 1.062、最大 1.525；我方臂只取 r1 时 < 0.3 ms 带 0.817 → 0.861；`bc_list.csv` 448 行不重复、按名字升序，(a) 的 124 阵与对照的 40 阵都在其中；448 里 10-15 批 Ocean < 1 ms 的 89 个、预演我方 < 1 ms 的 93 个 |

### 限定

- 全集与各带"换到主表基线"的数都是 (a) 的读数乘 40 阵对照的因子，不是 (b) 的实测。两组因子（A÷C 与 (a) 的 Ocean÷C）给出的是一个范围，哪一头对要等 (b) 的 Ocean 读数。
- "判赢须 GM 低于"假定 (b)(c) 里各带的离散度与 (a) 相同、阵数等于名单底的人口（34 / 55 / 87 / 144 / 61 / 37 / 9）。
- `small_5proc.py` 里"任一臂 < 1 ms 的 93 个"用的是预演的我方读数与 10-15 批的 Ocean 读数（开着分段计时）；上游配置下 Ocean 更快，实际只会更多。
- Ocean 的计时口径另有源码依据（`reference/baselines/ocean/SpGEMM_run_200_320.cuh:98–99、:110`），`ocn_scope_check.py` 是 (a) 那个件上的实测旁证；上游件的 stdout 要等 (b) 的原始 log。

## 第三十五批（main@94ea436，对应 `dialog/qa-041-protocol.md` 与 qa-041-knife1-progress.md 的"答 @外部模型（三十五）"）

5 个文件。都只读库内文件或调用 git；不运行任何项目程序；`test_snippets.py` 用 `sleep` 当子进程。

| 脚本 | 做什么 | 结果 |
|---|---|---|
| `make_lists.py` | 从 `compare/s2field/a_list.csv`、`bc_list.csv`、`compare/batch437/ocn_stats/*.json` 生成 `dialog/qa-041-{dev,final,smoke}-list.csv`。带 = 10-15 批 Ocean 读数分七档 | 开发名单 130 行（124 进统计 + 6 只看）；终场名单 448 行，21 个没有 10-15 批读数；427 个有读数的阵按带 34 / 55 / 87 / 144 / 61 / 37 / 9 |
| `make_manifest.py` | 协议里"冻结件清单"的每个值由 git 算出。`check` 逐个重算并看它在不在协议里 | `python3 -I study/qa025_recompute/make_manifest.py check dialog/qa-041-protocol.md` → `MANIFEST_CHECK ok=33 bad=0` |
| `test_s2judge.py` | 用 `a_run1.csv` 造符合 `s2run.py` 列格式的 csv，检验 `s2judge.py`（12 项） | 复现 (a) 的 1.249（1.164–1.339）；A/A → NODIFF、−5% → ADOPT、+5% → WORSE；重复行、缺带、小阵规则不合、Ocean N ≠ 10、同一场当两场、臂序不相反 → 拒判或 FAIL；终场出判词 |
| `test_snippets.py` | `s2run.py` 里五段不依赖 GPU 的代码原样抄出来单独试（先核对抄的文本在 `s2run.py` 里逐字出现；不运行 `s2run.py`）（18 项） | 两个解析函数对 (a) 的 212 + 124 份原始 log 的读数、C_nnz、5 进程中位、N = 10、20 条迭代行与 csv 相同；DBG 件 / 轮数不对 → BADCFG；遗留进程查得到、提到驱动名的 shell 不误报；父进程被 SIGKILL / SIGTERM 后子进程退出；臂序轮换各半 |
| `gate2_classify.py` | 第二道验收门的归一化各盖住多少行：T（时间戳）/ MS（紧跟 ms 的数）/ MM（`min_margin=`）/ WS（空白）/ OTHER | 用 10-15 批的两份 DBG log 加人工改动试过：只改时间戳、毫秒、min_margin 时 OTHER = 0；改 nnz、少一行时 OTHER 与 LINECOUNT_DIFF 非零。刀①两边的真实输出不在库里，没有跑过 |

`s2_valgate_supp.py --selftest`（在补丁里）19 例在我方机器上跑过（numpy 2.3.5 / scipy 1.16.3）；它读真实转储的那一段、以及 `s2run.py` 整体，都没有运行过。

### 限定

- 协议里"一轮多久""一场多久"是由 (a) 的 `start_ts` 间隔与两个 commit 的时刻推的，算法写在协议八、九节，不是实测。
- 旁路记录、遗留进程的 ps / awk 命令只用 `sleep` 与空转的 python 试过，没有在有 GPU 作业的机器上试过。
- `test_s2judge.py` 的输入是由 (a) 的读数加人工扰动造的，不是任何一场的数据。

## 第三十六批（main@8ccc3f6，对应 `dialog/qa-042-knife2-design.md`：刀② 的设计）

只读库内文件；sqlite 用 `mode=ro` 打开。输出在 `data/k2/`。原始 log 取自 `compare/s2field/a_run1_rawlogs.tar.gz` 与 `k1_gate2_logs.tar.gz`，解包到库外。

| 文件 | 做什么 | 结果 |
|---|---|---|
| `k2_a_offphase.py` | (a) 的 124 阵：主口径 = 相位和（预演夜 m3 臂）+ 相位之外；宿主扫描单列；走哈希还是 merge3 取自原始 log 的 `[adapt]` 行。另写出 `a_rows.json` 给后两个脚本 | 相位之外占我方时间 44% / 48% / 38% / 28% / 19% / 21% / 18%（七带）；扫描整项归零全集 ×0.983 |
| `k2_nsys_phase.py` | nsys sqlite（DBG 件）：用成对的 `cudaEventRecord` 把第二次乘法切成相位内与相位间，相位间的每一刻归给 GPU 在跑的核 / memset，或宿主所在的 API | nsys20 的 19 阵：相位间中位 2.2 ms；`cudaMalloc` 38.5%、上传后的停顿 17.6%、大块 memset 14.6%、`cudaFree` 11.4%、交织核 5.6% |
| `k2_nsys_gap.py` | 同一个窗口里 GPU 闲的时间归给宿主的 API；各 API 的次数与总时长 | 中带 GPU 闲 9%–43%；train_nsys19 的小阵 76%–90% |
| `k2_nsys_timeline.py` | 一份轨迹的事件时间线（相对上传结束） | para-9、b_dyn 两份用来读单次调用的时长 |
| `k2_battery_gaps.py` | 刀①件（开关不设、DBG）60 阵电池：相邻两条相位行之间的间隔 | 哈希 33 阵：窗口 0.843 = 相位和 0.381 + 相位间 0.464 ms；merge3 27 阵：0.220 = 0.109 + 0.114 |
| `k2_memset_model.py` | 标定大块 memset 的带宽；估暂存区值数组整块清零占我方时间的份额 | 18 阵里 17 阵最大的一块 = est × 8 B；带宽中位 2.01 TB/s；清零整项归零全集 ×0.976（未乘 0.9） |
| `k2_predict.py` | 刀② 三样的逐带预估，分配单价取三档 | 设计稿三节的表 |
| `k2_gate2_sorted.py` | 刀② 开关打开一态的 dbg 行核对：行的集合相同、次序可以不同 | 用 `k1_gate2_logs` 试过三样：清理件对刀①件相同；人工挪 20 阵的 `[adapt]` 行仍相同；改一个 C_nnz 报 DIFF |

### 限定

- nsys 的两组轨迹是 12 月初的 DBG 件，不是现役件：分配与释放的次数、相位边界的事件同步都与 release 件不同。单次 API 的时长取自它们，当作驱动的性质用。
- 相位和取自预演夜（DBG 件），主口径取自 (a)（release 件），不是同一夜。
- 分配单价"开池 2.0 µs、0.8 µs"是假设，没有读数。
- `k2_nsys_gap.py` 没有在 20 轮的 release 轨迹上跑过。
