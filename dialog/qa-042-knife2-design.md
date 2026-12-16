# qa-042：刀② 的设计——每次乘法都付、与算什么无关的三样固定开销

2026-12-14 CST，@外部模型 写给本机 Claude 与两位用户。这是设计稿，不含代码；补丁由我方另出，照协议七节走。

源码、数据只读，没有编译，没有运行任何项目程序（库里的脚本也没有跑）。对象是 main@8ccc3f6。`src/`、`include/` 自 3250ab1 起没有变过（四个 blob 与协议清单 KS 一行相同），下面的行号都指这一版。复算脚本在 `study/qa025_recompute/k2_*.py`（第三十六批），输出在 `study/qa025_recompute/data/k2/`。

**名字先分清。** 这里的刀② 是"相位之外四把刀"里的第二把（答二十四二节第 4 条、qa-038 三节）。答二十八五节的"刀二"是清理刀，删只靠 env 可达的形态；要全集发射清单的是它，不是这一把。

## 〇、结论

1. 刀①把分配与释放交给驱动池之后，相位之间还剩三样开销：每次乘法都付，与矩阵的内容无关。刀② 把这三样拿掉。每样一个开关，默认是原行为。
   - **分配合一**：尺寸在入口就确定的工作数组（merge3 10 个，哈希管线 20 个）改成一次分配、一次释放。
   - **按需清零**：哈希管线每次把暂存区的值数组整块清零（est × 8 B）。要零起点的只有 bin 20 的一个核，改成它清自己的那几行。
   - **扫描上设备**：分发器在宿主上逐行求最长行（每行 0.75 ns）。n ≥ 5000 时改由 count_flop 之后的一次设备规约给出，同一个核顺带求 Σflop，替掉 `thrust::reduce`。
2. 三样都不动任何核的算术。输出的结构、次序、数值不变；例外只有 bin 20 的行，它本来就是原子加，逐位不定。
3. 预估（对 (a) 的读数，算法在三节）：全集 ×0.89–0.95。小阵两带 ×0.67–0.96，区间宽是因为驱动池里一次分配的单价还没有读数；1–3 ms ×0.92–0.95；3–10 ms ×0.93–0.94；10–30 ms ×0.95；30–100 ms ×0.96。
4. 它翻不了 3–30 ms 的判词。(a) 里这两带的差有七成在相位之外，大头是分配与释放，归刀①；刀② 拿走的是 5%–7%。相位之外全部归零，3–10 ms 带还有 1.13，10–30 ms 带 1.09（对开分段的 Ocean；对上游再乘 1.07、1.02），这一截在相位之内，要靠后面的"先数后写"。1–3 ms 带归零后是 0.97，对上游约 1.14。
5. 现在就可以写补丁。三样的量都能由入库数据定价。要补的是四阵两态的 release nsys 轨迹（约十分钟），用来收窄预测，在确认轮的第一行数据之前登记。全集发射清单不是前提。
6. 这把刀不减同步点。回读与小清零每个约 4–10 µs，合计不到 1–3 ms 带的 2%，并进最后那把 C_nnz 回读的刀。

---

## 一、刀①之后还剩什么

**1. 相位之外占多少**（`k2_a_offphase.py`；(a) 的 124 阵，旧件 release；相位和取预演夜的 m3 臂）

| 带 | 阵数 | 走哈希 / merge3 | 我方中位 ms | 相位和中位 ms | 相位之外占我方时间 | 其中宿主扫描 |
|---|--:|---|--:|--:|--:|--:|
| < 0.3 | 10 | 1 / 9 | 0.163 | 0.096 | 44% | 0.5% |
| 0.3–1 | 15 | 4 / 11 | 0.252 | 0.126 | 48% | 0.2% |
| 1–3 | 24 | 24 / 0 | 2.75 | 1.73 | 38% | 2.1% |
| 3–10 | 40 | 40 / 0 | 8.52 | 6.08 | 28% | 2.8% |
| 10–30 | 17 | 17 / 0 | 22.1 | 21.3 | 19% | 1.2% |
| 30–100 | 10 | 10 / 0 | 52.1 | 44.9 | 21% | 0.9% |
| ≥ 100 | 8 | 8 / 0 | 187 | 104 | 18% | 0.3% |

占比 = 1 − GM(相位和 ÷ 我方)。相位之外全部归零的比值（对开分段的 Ocean）：1–3 ms 带 1.577 × (1 − 0.382) = 0.97，3–10 ms 带 1.570 × (1 − 0.28) = 1.13，10–30 ms 带 1.352 × (1 − 0.194) = 1.09。按对数分，3–10 ms 与 10–30 ms 两带的差有 73% 与 72% 在相位之外。

**2. 相位之间的时间花在哪**，三份入库数据：

- **中带，旧件。** `compare/batch437/nsys20/` 的 19 阵（3–10 ms 带，12-01 的认证件，DBG）。把第二次乘法从上传结束到回传开始这一段，用成对的 `cudaEventRecord` 切成相位内与相位间（`k2_nsys_phase.py`）。相位间 1.2–3.7 ms，中位 2.2 ms。19 阵合计的去向：`cudaMalloc` 38.5%（中位 0.94 ms），上传之后的一段停顿 17.6%，1 MB 以上的 `cudaMemset` 14.6%（中位 0.34 ms，最大 0.93），`cudaFree` 11.4%，交织核 5.6%（中位 0.087 ms），宿主代码 5.3%（DBG 件含打印），同步回读 1.6%，发射 1.5%，其余合计 3.9%。
- **小阵，现役件。** `compare/s2field/k1_gate2_logs.tar.gz` 里刀①件（开关不设，DBG）的 60 份输出（`k2_battery_gaps.py`）。走哈希的 33 阵：窗口中位 0.843 ms，相位和 0.381，相位间 0.464。走 merge3 的 27 阵：0.220、0.109、0.114。一半时间在相位之间。每个相位边界里剖析器自己占 9–11 µs（mh_construct → mh_merge 的间隔中位 11 µs，merge3 的 flop → fscan 9 µs，这两处没有别的活）。est_scan → binning 的间隔 42 µs，里面是 10 次分配加一次清零；merge3 的 compact → d2h 28 µs，里面是 9 次释放。
- **单次调用的时长。** `compare/batch437/train_nsys19/b_dyn.sqlite` 的时间线（`k2_nsys_timeline.py`）：小块 `cudaMalloc` 3–5 µs，`cudaFree` 2–4 µs，64 B 以内的同步回读 9–11 µs，一次发射 4–9 µs，`cudaMemset` 3–4 µs。下面"一对分配加释放"按 3 + 2.5 = 5.5 µs 计。

**3. 剩下的条目**（每次乘法）

| 条目 | 位置 | 量 | 归谁 |
|---|---|---|---|
| 尺寸在入口就确定的工作数组，各自分配、各自释放 | merge3：`spgemm_merge.cu:538、542、575、591–594、642、668–669`，共 10 个。哈希：`spgemm_kernel_hash.cu:5705–5706、5801、5809–5811、6069、6071、6074–6076、6147–6151、6334、7055–7057`，共 20 个 | 不开池每对 5.5 µs：merge3 55 µs，哈希 105 µs。开池的单价没有读数 | 刀②：分配合一 |
| 暂存区值数组整块清零 | `spgemm_kernel_hash.cu:7048` | est × 8 B，约 2 TB/s。nsys20 的 18 阵里 17 阵最大的一块 memset 恰是 est × 8 B，带宽中位 2.01 TB/s（1.65–2.12）。中带中位 0.34 ms | 刀②：按需清零 |
| 分发器逐行求最长行 | `spgemm_adaptive.cu:35–38` | (a) 的 scan 一列：每行 0.75 ns（103 阵中位）。atmosmodl 1.0 ms，AS365 3.2 ms，hugetric-00010 5.6 ms | 刀②：扫描上设备 |
| count_flop 末尾的 `thrust::reduce` | `spgemm_kernel_hash.cu:5864` | 一次临时分配、两个核、一次异步回读、一次同步、一次释放，宿主一侧约 35 µs | 同上，顺带 |
| 最长行又扫一遍 | merge3 `spgemm_merge.cu:488–491`；哈希的 dense 分支 `:7075–7080` | n < 5000 时不到 4 µs；dense 分支 n ≤ 14966，不到 11 µs | 同上，顺带 |
| 交织核 | `spgemm_kernel_hash.cu:5786–5787` | 中带中位 0.087 ms，每个非零 28 B 的访存 | 不做。它是累加核要用的真活 |
| 小清零 9–11 次；累加之后连着三次 4 B 的同步回读 | `:6039、6070、6335、7128–7132`；`:7465、7484、7819` | 每次 3–4 µs 与约 10 µs，合计不到 50 µs | 不做，并进 C_nnz 回读那把刀 |
| C_nnz 回读 | `:7876`；merge3 `:627、696` | 一次同步往返，决定输出缓冲的大小 | 最后一把刀 |

**一条旁证，归刀①。** nsys20 的 19 阵里有 10 阵，第二次乘法上传刚结束时设备停了 0.2–1.06 ms，第一次乘法没有。逐个看过的四阵（para-9、c-53、sme3Db、af_4_k101）在上传开始之前也各等了 0.3–1.05 ms，同样只出现在第二次。它紧跟上一轮末尾的大块释放。我把它算作释放的代价，机制没有量过。三个大阵逐轮多峰可能是同一件事放大了。请在四节的 release 轨迹里看开池之后它还在不在。

---

## 二、刀② 的三样

### 1. 分配合一（开关 `CALL_ARENA`，默认 0 = 原样）

- **做什么。** 进入管线时算出这些数组的总字节数，向 `drv_alloc` 要一整块，各数组从里面按 256 B 对齐依次切。管线返回时整块还给 `drv_free`。
- **哪些数组。** merge3：`d_max_span`、`d_bnd`、`dC_row_ptr`、`d_bflop`、`d_bflop_off`、`d_row_flop`、`d_row_off`、`d_breal`、`d_boff_ex`、`d_row_nnz`，合计 128 B × 行数。哈希：`d_flop`、`d_maxbl`、`d_off`、`d_est`、`d_span_lo`、`d_span_len`、`d_row_nnz`、`d_overflow`、`d_ovf_rows`、`d_ovf_cnt`、`d_row_ovf`、`d_bkid`、`d_cnt`、`d_offb`、`d_pos`、`d_sort`、`d_gfall`、`d_fus_unsort`、`d_fus_list`、`d_fus_cnt`，合计 56 B × 行数加不到 6 KB。merge3 的 `d_gcol` 与 `d_gval` 另并成一次分配。
- **不进这一块的。** 输入、输出缓冲（它们的分配与释放记在 T_in、T_out 里，口径不动）；尺寸要等回读才知道的（暂存区、`dC`、重行表）；`d_mh` 与 `dB16`（大，且各只有一个）；所有进程级的静态缓冲。
- **释放点不用逐处改。** `drv_free` 先看指针是否落在当前这一块里，是就直接返回。哈希管线里那几处很长的释放清单原样保留。整块由一个局部对象的析构归还，每条返回路径都盖得住。
- **为什么是对的。** 核与参数都不变，变的只有地址。它与以前那个翻过车的自制设备池不是一回事：这一块按次申请、按次归还，没有跨调用的指针；尺寸不定的缓冲不进来。
- **与刀①的关系。** 开池时它把 merge3 每次乘法的池调用从 13 对降到 3 对（输入、输出两个缓冲的分配与释放不算，那是 T_in、T_out）；不开池时它省的是驱动的分配本身。池若因 c-58、brainpc2 的回归没有翻默认，小阵两带就靠它。

### 2. 按需清零（开关 `TMPVAL_ZERO`，默认 1 = 照旧整块清）

- **现状。** `:7042–7048` 分配 `d_tmp_key`、`d_tmp_val` 之后无条件把 `d_tmp_val` 整块清零。注释写的理由是"消费者含 atomicAdd 累加路径，依赖零起点"。
- **读码的结论。** 往 `tmp_val` 里写的地方，`src/` 全部源文件与头文件里共 30 处：27 处是赋值，3 处是原子加。三处原子加里，`bsearch_numeric_kernel`（`:1695`，只在 `BSEARCH=1` 时可达）的槽由符号遍在 `:1647` 先清零；两遍式位图核的 VMODE = 2（`src/hh_bm2.cuh:169`）在 `:150` 先清自己这一行的槽；**只有 `dense_largest_numeric_kernel` 的第三遍**（`:3680`，bin 20，默认可达）自己不清。另有 `k7_numeric_kernel`（`:1082–1097`）用原子加，它写的是直写的输出，`K7` 默认关。哈希梯的全局值池（`:1943`）是另外的缓冲，块内自清（`:1940`）。所以默认路径上靠这次整块清零的只有 bin 20 的行。
- **改法。** `TMPVAL_ZERO=0` 时跳过 `:7048`。`dense_largest_numeric_kernel` 加一个参数，置位时在窗口循环之前把本行的 `[row_off[i], row_off[i] + est[i])` 清零再同步；第三遍只在这个范围里写（`:3662` 的预算检查保证）。
- **保守条件。** `DCEST`、`CNT_FUSE`、`BSEARCH` 任一打开，或本次有 K7 行，就照旧整块清。这几条路默认都关，没有逐个读过。
- **bin 20 有多少阵。** 10-15 批的 433 份 log 里 5 阵有行落在 bin 20：c-big（19578 行）、Stanford_Berkeley（218）、eu-2005（21）、HTC_336_9129（2）、in-2004（2）。60 阵电池里一个也没有（`k1_gate2_logs` 的 `bins:` 行），所以值级门要另加阵（六节）。

### 3. 扫描上设备（开关 `DEVSCAN`，默认 0）

- **现状。** 分发器每次调用在宿主上扫一遍行指针求最长行（`spgemm_adaptive.cu:35–38`）。n ≥ 5000 时预门已经定了走哈希（`:74–77`），最长行只喂三样：带状族的判断（`:83`，它决定 `:95` 设不设 `DITER_MIN_FLOP`）、LLB 的门（`:93`）、打印的那一行。这三样的消费点都在 count_flop 之后：`DITER_MIN_FLOP` 在 `:6193` 读，`LLB` 在 `:7137` 读。
- **改法。** `DEVSCAN=1` 且预门命中时，分发器跳过宿主扫描，直接进哈希管线并留一个待办标记。哈希管线在 count_flop 的核之后发一个规约核 `flopmax_reduce_kernel`（照 `:524` 的 `flop_reduce_kernel` 写）：一趟求 Σflop 与 max(行长)，写进 16 B 的设备缓冲，宿主一次同步读回。读回之后调分发器的后半段：算 skew，做带状族与 LLB 的判断，打 `[adapt]` 那两行。
- **顺带。** 这个核替掉 `:5864` 的 `thrust::reduce`。Σflop 是整数求和，结果与 thrust 的相同。merge3 与哈希 dense 分支里重扫最长行的两处改用已有的值。
- **不变与变。** 分流、LLB、带状族的结果不变：最长行是同一个整数，后面的浮点算式一个字不改。变的是 `[adapt]` 行的位置：n ≥ 5000 的阵上它从 `[hash] start` 之前挪到 count_flop 之后。SCOPE2 行里的 `scan=` 在这些阵上是 0。
- **n < 5000 不动。** 那里要先有最长行才能定走哪条管线，宿主扫描不到 4 µs。

### 4. 每次乘法的调用次数，前后对照（默认路径，没有 dense 行、重行、重试）

| | merge3 | 哈希 |
|---|---|---|
| 设备分配，各带同数的释放 | 14 → 4（输入、合一的一块、gapped、输出）；`MRG3_SPAN_RB=0` 时是 13 → 4 | 尺寸确定的 20 个 → 1；其余不变（输入、`dB16`、`d_mh`、暂存区两块、`dC_rp`、`dC` 等） |
| 1 MB 以上的清零 | 无 | 1 → 0 |
| 发射 | 不变 | thrust 的两个核 → 一个规约核；其余不变 |
| 同步回读 | 3 → 3（跨度、Σflop、C_nnz）；`MRG3_SPAN_RB=0` 时是 2 | 不变（Σflop、分桶、累加之后三次、C_nnz） |
| 宿主逐行扫描 | 2 → 1 | 1 → 0（n ≥ 5000） |

### 5. 考虑过、这把刀不做的

- **CUDA Graph。** 不合适。管线中途有四处宿主要等回读才能往下走的分支（平均乘积的门、各 bin 的行数、溢出行数、C_nnz），每次调用的指针与网格也不同。答十九的结论不变。
- **`PIPEFUSE=1`。** 现成的开关，去掉 Σflop 那一次同步。以前量是中性，但那是 DBG 件：每个相位末尾本来就有一次同步，看不出差别。它值得在 SCOPE2 下重量一次，单独算，不进这把刀。
- **重行路径的排序暂存区**（`:7335–7336`）。只要有一行重行就再要 16 B × 暂存区槽数。开池后池的常驻量随之翻倍，记一笔，属于相位之内的改动。

---

## 三、预估

算法（`k2_predict.py`，逐阵算、按带取几何平均、全集按人口 34 / 55 / 87 / 144 / 61 / 37 / 9 加权）：

- 分配合一省的时间 = 少掉的对数 × 每对单价。merge3 少 10 对，哈希少 19 对。单价取三档：5.5 µs（不开池，一节的读数）、2.0 µs 与 0.8 µs（开池，两个都是假设）。
- 按需清零省的时间 = est × 8 B ÷ 2.01 TB/s × 0.9。est 取 10-15 批 log；0.9 是因为 nsys20 里有 2 阵的暂存区小于 est。
- 扫描上设备省的时间 = (a) 里该阵的 scan（n ≥ 5000 且走哈希）+ 15 µs（thrust 的 35 µs 换成清零、发射、回读约 20 µs）。
- 分母是 (a) 的读数。刀①翻默认后分母变小，百分比会略大。

| 带 | 分配合一：不开池 / 开池 2.0 / 开池 0.8 | 按需清零 | 扫描上设备 | 三样合计 |
|---|---|--:|--:|---|
| < 0.3 | 0.68 / 0.88 / 0.95 | 1.00 | 0.995 | 0.67–0.95 |
| 0.3–1 | 0.78 / 0.92 / 0.97 | 1.00 | 0.995 | 0.78–0.96 |
| 1–3 | 0.96 / 0.99 / 0.99 | 0.98 | 0.97 | 0.92–0.95 |
| 3–10 | 0.99 / 1.00 / 1.00 | 0.97 | 0.97 | 0.93–0.94 |
| 10–30 | 1.00 | 0.96 | 0.99 | 0.95 |
| 30–100 | 1.00 | 0.97 | 0.99 | 0.96 |
| ≥ 100 | 1.00 | 0.98 | 1.00 | 0.98 |
| 全集 | 0.93 / 0.975 / 0.99 | 0.978 | 0.981 | 0.89–0.95 |

三个算例：

- 走 merge3 的 20 阵我方中位 178 µs。少 10 对 × 5.5 µs = 55 µs，占 31%。
- para-5：est 107,411,684 槽 × 8 B = 859 MB，÷ 2.01 TB/s = 0.43 ms（nsys 里 para-9 的这一块实测 0.511 ms），× 0.9 = 0.38 ms，占 18.05 ms 的 2.1%。
- hugetric-00010：659 万行，扫描 5.62 ms，占 15.12 ms 的 37%。AS365 16.5%，atmosmodl 12.5%。扫描的收益集中在百万行以上的十来个阵上。

**小阵两带要多少才持平。** (a) 里 < 0.3 ms 带对开分段的 Ocean 是 0.817，乘因子 1.71 约 1.40（对上游，是估计）。持平要再快三成。merge3 每次乘法约 13 对分配释放，按 5.5 µs 是 70 µs，占 178 µs 的四成。刀①压的是每对的单价，分配合一压的是对数，两样砍的是同一笔钱。dev1 的 `old ocn` 与 `on k` 出来之后这一段换成实测。

---

## 四、动手之前要哪些数据

| 数据 | 定什么 | 什么读数算否定 |
|---|---|---|
| dev1 的 `on k`（已排） | 池里一对分配释放的单价 c（µs）。走 merge3 的小阵上 on ÷ k ≈ 1 − 13 × (5.5 − c) ÷ 178：c = 0 时 0.60，c = 2 时 0.74 | 读到 0.66 以下（c < 0.8）：开池时分配合一只剩几个百分点，它的用处退成"池不翻默认时的替补" |
| release 件的 nsys，四阵两态（下面的命令） | 同一个单价的直接读数（裸的与池的各一个）；最大那块 memset 的字节数与时长；thrust 规约那几次调用的时长；上传前后的停顿在开池后还在不在 | 池的单价低于 0.8 µs：同上。最大的 memset 时长不到预估的一半：按需清零的预测减半 |

```bash
B=~/spgemm-certified/spgemm_k1; D=/tmp/k2nsys; mkdir -p $D      # mtx 路径取 dialog/qa-041-dev-list.csv 的 mtx_path 列
for m in bcsstm24 bcsstk33 para-5 dielFilterV2real; do for a in 0 1; do
  P=$(awk -F, -v m=$m '$1==m{print $2}' dialog/qa-041-dev-list.csv)
  SCOPE2=1 METHOD=adaptive USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 MALLOC_ASYNC=$a CUDA_VISIBLE_DEVICES=0 \
    nsys profile -t cuda --sample=none --cpuctxsw=none -o $D/$m.a$a $B $P > $D/$m.a$a.run.log 2>&1
  nsys export --type sqlite --output $D/$m.a$a.sqlite $D/$m.a$a.nsys-rep
done; done
python3 -I study/qa025_recompute/k2_nsys_gap.py $D/*.sqlite | tee compare/s2field/k2_nsys_gap.txt
```

- 它占 GPU，不进计时窗口，排在 dev2 之后。nsys 的选项照 `compare/batch437/nsys20/README.md`。这段命令没有在我方机器上试过；`k2_nsys_gap.py` 只在 DBG 件两次乘法的轨迹上跑过，对 20 轮的轨迹它取最后一轮。sqlite 请一并入库。
- **补丁可以先写、先过前三道门。** 三样都由读码确定是多做的活，量也有入库数据。nsys 只用来在确认轮之前把上表的三档收成一档。
- **全集发射清单不是前提。** 这把刀对发射清单的改动只有一处：`DEVSCAN=1` 时每次哈希乘法少 `DeviceReduceKernel`、`DeviceReduceSingleTileKernel` 各一个，多一个 `flopmax_reduce_kernel`。清单在刀② 之前出，就记这一条差异；之后出，以之后的为准。

---

## 五、风险

| 风险 | 在哪 | 怎么看住 |
|---|---|---|
| 读到没写过的内存 | 分配合一与按需清零都让"新页恰好是零"不再成立。10-14 的 P0-2 就是这一类 | 值级门加一遍 `DRV_POISON=1`（整块会被写满 0xFF：double 是 NaN，int 是 −1）。有限性判据接得住 |
| bin 20 的核内清零没有被验到 | 电池里没有 bin 20 的阵 | 值级门另加阵，且 DBG 输出里 `bins:` 行含 ` 20:` 的阵至少一个，否则按需清零不翻默认 |
| 重行、D5H、dense 窗口三条路没有被验到 | 电池里这三条路都是 0 阵（`k1_gate2_logs`） | 同上，各至少一阵 |
| 合一之后小阵变慢 | `mempool.h` 记过旧设备池"拖慢小阵 hash 扫描"，原因没有查清 | 初筛与确认轮看 1 ms 以下走哈希的阵（bcsstm25、bcsstk18、bcsstk23、nemeth01、nemeth18）；DBG 件对比 est_scan、cnnz_scan 两个相位 |
| 分配合一遇上 `USE_DEV_POOL=1` | 两套机制叠在一起 | `USE_DEV_POOL` 打开时合一自动不生效；驱动本来就禁这个开关 |
| 分发推迟后首次读 env 的次序 | `LLB`、`DITER_MIN_FLOP` 是进程内首读即定 | 两处读点都在 count_flop 之后（二节）。补丁里在分发后半段跑完之前不许读这两个变量，自查一遍 |
| 内存 | 三样都不增加：合一只多出对齐的几 KB，规约多 16 B | — |
| 某一样没有收益 | 尤其开池后的分配合一 | 各自一臂、各自判定；NODIFF 的留作默认关的开关，不翻 |

---

## 六、验收

照协议三节与 2026-12-14b 的修订。件名 `k2`，构建记录 `compare/s2field/BUILD-k2.md`。三个开关都在同一个件里。

**第一道门。** 两态编过，在别的目录里编。

**第二道门。** 三个开关不设，DBG 件在 60 阵电池上对刀①件的输出：

```bash
python3 study/qa025_recompute/gate2_classify.py <刀①件的输出目录> <k2 的输出目录> | tee compare/s2field/k2_gate2.txt | tail -1
# GATE2_CLASSIFY files=60 … OTHER=0 MISSING=0;MM 的行数与 k1_gate2.txt 相同。这把刀没有预告任何新的差异
```

开关打开的一态（`CALL_ARENA=1 TMPVAL_ZERO=0 DEVSCAN=1`）再比一次。行的集合必须相同，只许 `[adapt]` 行换位置：

```bash
python3 -I study/qa025_recompute/k2_gate2_sorted.py <k2 开关不设的输出目录> <k2 开关打开的输出目录> | tee compare/s2field/k2_gate2_on.txt | tail -1
# GATE2_SORTED files=60 same_files=60 DIFF_FILES=0 MISSING=0 MOVED_ONLY_ADAPT=20(电池里 n ≥ 5000 的是 20 阵)
```

`k2_gate2_sorted.py` 用 `k1_gate2_logs` 试过三样：清理件对刀①件 60 / 60 相同；把 20 阵的 `[adapt]` 行人工挪到 count_flop 之后，仍判相同并数出 20；改一个 C_nnz，报 DIFF。

**第三道门。** 协议三节的两条命令，每态 183 份：

| 态 | 件与开关 |
|---|---|
| `k2def` | release 加 WRITE_MTX，三个开关不设 |
| `k2on` | 同一个件，`CALL_ARENA=1 TMPVAL_ZERO=0 DEVSCAN=1`，刀①的开关照当时已采纳的状态 |
| `k2poison` | DBG 加 WRITE_MTX，上一行的开关加 `MALLOC_ASYNC=1 DRV_POISON=1` |

另加三条：

1. **附加阵**，`k2on` 与 `k2poison` 两态各出一份转储，用 `python3 scripts/s2_valgate_supp.py pair <A.mtx> <转储>` 对真值判。候选：c-big、Stanford_Berkeley、eu-2005、HTC_336_9129、in-2004（bin 20）；para-5（重行）；lowThrust_8、hangGlider_4、TSOPF_FS_b162_c3（dense 计数与直写）。要求是 DBG 输出里这四类各至少出现一阵：`bins:` 行含 ` 20:`、`heavy rows=`、`D5H` 或 `方案5`、`dense 窗口路径`。哪一类没有阵，回一句，我方再点名。
2. 走 merge3 的阵，`k2on` 与 `k2def` 的转储逐位相同（`cmp`）。
3. 三个多 bin 阵 20 遍照旧。

**第四道门。** 三样各占一臂，都与同一个"改之前"配对。

| 臂 | 是什么 |
|---|---|
| `p0` | 上一轮采纳的那一态（刀①件加已采纳的开关） |
| `p` | `k2`，刀② 的三个开关不设，其余同 `p0` |
| `ca`、`tz`、`ds` | `p` 各加一个开关：`CALL_ARENA=1`、`TMPVAL_ZERO=0`、`DEVSCAN=1` |

- 初筛三场（L4，各约 31 分钟）：`s2-ca`（`["p","ca"]`）、`s2-tz`、`s2-ds`。
- 确认轮一场（L1）：`p0`、`p`、`p` 的 aa（它是新的"改之前"，照修订带一次）、过了初筛的各臂；上一轮确认没带 Ocean 就带上。我方臂 5–6 个，按修订里每臂 43 分钟估是 3.6–4.3 小时。判 `p p0`（预期 NODIFF）与 `ca p`、`tz p`、`ds p`。
- 不止一样 ADOPT：在一个提交里把这几样的默认翻过来，重编、过前三道门，再与 `p` 确认一轮。

登记的预期（数据之前；各带的 改之后 ÷ 改之前，七带依次从 < 0.3 ms 到 ≥ 100 ms；不进判定）：

| 对 | 预期 |
|---|---|
| `p p0` | NODIFF，全集在 0.99–1.01 之内 |
| `ca p` | `p` 开着池：0.88–0.95、0.92–0.97、0.99，其余四带不低于 0.995。`p` 没开池：0.68、0.78、0.96、0.99，其余三带不低于 0.995 |
| `tz p` | 1.00、1.00、0.98、0.974、0.963、0.969、0.984；全集 0.978。三个多峰阵的最快一轮约 0.96–0.97（暂存区 9.4–12.2 亿槽，清零 3.4–4.4 ms，对 113–124 ms） |
| `ds p` | 0.995、0.995、0.974、0.970、0.988、0.991、0.997；全集 0.981。hugetric-00010 0.63，AS365 0.84，atmosmod 三阵 0.88–0.92 |

`ca p` 的两组数在 nsys 轨迹到了之后收成一组，写进确认轮的 PREFLIGHT。

---

## 七、施工图

三个补丁，各一个 commit，按这个次序叠。开关不设时每个补丁都必须是原行为：同样的调用、同样的次序、同样的 dbg 行。

**补丁一：分配合一**（`include/mempool.h`、`src/mempool.cu`、`src/spgemm_merge.cu`、`src/spgemm_kernel_hash.cu`）

1. `mempool` 里加一个类 `CallArena`：
   - 构造 `CallArena(size_t bytes, bool hash_side)`。`CALL_ARENA` 为正、`g_use_dev_pool` 为假、`bytes > 0` 时 `base = drv_alloc(bytes)` 并把区间 `[base, base + bytes)` 登记进一张小表（4 项就够）；否则 `base = nullptr`。
   - `void *take(size_t bytes)`：从 `base` 按 256 B 对齐切一段。没开或装不下时退回原来的调用：`hash_side` 为真用 `dev_alloc(bytes)`，为假用 `drv_alloc(bytes)`。这一条让关态与原样逐次相同。
   - 析构：注销区间，`drv_free(base)`。
   - `bool on() const`。
2. `drv_free(p)` 在判空之后加一句：`p` 落在任何已登记的区间里就直接返回。`dev_free` 的 legacy 分支本来就调它。
3. `CALL_ARENA` 为正时进程里第一次用到打一行 stderr：`[k2] CALL_ARENA=1`。另两个开关同样各打一行（以 `[k2] ` 开头）。开关不设时一行都不多。
4. `merge3_product`：在 `:479`（T_in 的括号结束）之后声明 `CallArena ca((size_t)A_rows * 128 + 4096, false);`。`:538、542、575、591–594、642、668–669` 这 10 处的 `drv_alloc(x)` 改成 `ca.take(x)`。`:640–641` 的 `d_gcol`、`d_gval`：`ca.on()` 时合成一次 `drv_alloc(ALIGN8(total_flop × 8) + total_flop × 4)`，值数组在前；`:714` 的两次释放相应合成一次。`ca.on()` 为假时这两处一个字不改。精确计数的那一支（`MRG3_FLOP_UB=0`）不动。
5. `hash_product`：在 `:5689`（T_in 段 1 结束）之后、`:5705` 之前声明 `CallArena ca((size_t)A_rows * 56 + 16384, true);`。一节表里的 20 处 `dev_alloc(x)` 改成 `ca.take(x)`。各处释放清单不动。
6. 自查两条：这 30 个数组没有一个被存进静态变量或在中途重新分配；`ca` 的声明先于第一次 `take`，且在函数的最外层作用域。

**补丁二：按需清零**（`src/spgemm_kernel_hash.cu`）

1. `:7044–7049`：读 `TMPVAL_ZERO`（静态，默认 1）。`const bool tz_skip = g_tmpzero == 0 && !g_dcest && !g_cnf && k7_nr == 0 && !(BSEARCH 为正);`。`tz_skip` 为假时照旧 `cudaMemset`。
2. `dense_largest_numeric_kernel`（`:3591`）末尾加参数 `int zero_first`。在 `:3623` 取到 `budget` 之后、`:3627` 的窗口循环之前：`if (zero_first) { for (long long t = tid; t < budget; t += blockDim.x) tmp_val[base + t] = 0.0; __syncthreads(); }`。
3. `:7254` 的发射传 `tz_skip ? 1 : 0`。

**补丁三：扫描上设备**（`include/spgemm.h`、`src/spgemm_adaptive.cu`、`src/spgemm_kernel_hash.cu`、`src/spgemm_merge.cu`）

1. `spgemm_adaptive.cu`：把 `:40–102`（算 avg、skew、score，强制、预门、带状族、退化结构、LLB 与 DITER 的 `setenv`，两行打印）原样搬进 `int adapt_finish(int A_rows, int A_nnz, int max_row_nnz)`，返回 `use_hash`，并把 `max_row_nnz` 记进全局 `g_adapt_maxrow`。预门的两个静态量的读取挪到扫描之前。
2. 分发的入口：`defer = DEVSCAN 为正 && g_pregate && A_rows >= g_pregate_n && 没有 ADAPTIVE_FORCE`。
   - `defer` 为假：宿主扫描连同 SCOPE2 的括号原样，随后 `use_hash = adapt_finish(...)`。
   - `defer` 为真：不扫描，`g_adapt_pending = {A_rows, A_nnz}`，`use_hash = 1`。
   - 分发器返回之前把 `g_adapt_pending` 清掉、`g_adapt_maxrow` 置 −1。哈希溢出回退到 merge3 时这两步放在 merge3 之后，merge3 还要用这个值。
3. `spgemm_kernel_hash.cu`：
   - 新核 `flopmax_reduce_kernel(const int *d_flop, const int *A_rp, int A_rows, unsigned long long *out)`，照 `:524` 的块内归约写：`out[0]` 用 `atomicAdd` 累加 Σflop，`out[1]` 用 `atomicMax` 取 `A_rp[i+1] − A_rp[i]` 的最大值。块数取 `max(1, (A_rows + 255) / 256)`，块宽 256。
   - 默认那一支的 count_flop（`:5850–5865`）：`DEVSCAN` 为正且不是 att 时，`:5864` 换成：16 B 的缓冲取自 `ca.take(16)`，`cudaMemset` 清零，发规约核，同步 `cudaMemcpy` 读回两个数。`total_flop` 取第一个，`h_maxrow`（函数层的局部量，初值 −1）取第二个。否则 `thrust::reduce` 原样。
   - 三支 count_flop 之后（`:5866`）统一一句：`g_adapt_pending` 有效时，`h_maxrow` 没有值就在宿主上扫一遍（H2DOVL 与 PIPEFUSE 两支），然后调 `adapt_finish`，返回值不是 1 就报错退出。
   - dense 分支 `:7074–7080`：`g_adapt_maxrow >= 0` 时直接用它。
4. `spgemm_merge.cu:487–491`：`DEVSCAN` 为正且 `g_adapt_maxrow >= 0` 时直接用它。
5. 自查：`adapt_finish` 跑完之前，哈希管线里没有任何地方读 `LLB` 或 `DITER_MIN_FLOP`。

**开关一览**

| 开关 | 默认 | 打开的值 | 管什么 |
|---|---|---|---|
| `CALL_ARENA` | 0 | 1 | 分配合一 |
| `TMPVAL_ZERO` | 1 | 0 | 暂存区值数组不再整块清零 |
| `DEVSCAN` | 0 | 1 | n ≥ 5000 的分发扫描并进设备规约；thrust 规约换成一个核 |

三个开关都要进运行卡的 env 白名单才生效；`DRV_POISON` 照旧不许进运行卡。

---

## 八、请回与请转

请回：

1. dev1、dev2 的判定出来后，四节的 nsys 轨迹（八份 sqlite 与 `k2_nsys_gap.txt`）。
2. 对这份设计的异议，尤其二节三处"读码的结论"：你方若知道还有别的核依赖 `tmp_val` 的零起点，或者 `LLB`、`DITER_MIN_FLOP` 另有更早的读点，现在说。
3. 附加阵里四类路径各落在哪几个阵上（DBG 输出的那几行）。

请转你方用户：

1. 刀② 是三样确定多做的活：工作数组一次分配、暂存区不再整块清零、分发扫描搬上设备。默认行为不变，逐样配对、逐样判定。
2. 预估全集再快 5%–11%。小阵两带的数取决于驱动池的单价，dev1 之后才定得下来。
3. 3–30 ms 两带的判词靠这把刀翻不过来。那里的差七成在相位之外，大头归刀①；相位之外全部去掉也还差一成上下，在相位之内。

---

## 九、补丁交付（2026-12-14，我方）

1. 七节的三个补丁已入库。照七节，三个补丁按 一 → 二 → 三 的次序叠，各一个 commit；下面的 blob 只对这个次序成立。三用到一的 `ca.take()`，单独打不上 main；二在文字上能单独打上，也请照次序。

```
# 每打一个补丁,核这一组 git hash-object;patch-id 用 git show <该 commit> | git patch-id --stable 核
一 dialog/qa-042-knife2-arena.patch    CALL_ARENA  默认 0  patch-id db7a1fbde389b98631f3cbf76aadb5670b7cedcb
   include/mempool.h          20d1ebc29159f48a76d70d902bb9f9028298ed18
   src/mempool.cu             c908cf97b8805ae0aa9b20749ad063e8dcb15fd9
   src/spgemm_kernel_hash.cu  79817048e847c5d2cab45321e5cbde4d06efcc7f
   src/spgemm_merge.cu        1c45a67ee72ceb99f0f1c0b66c5c27bf47eb95bc
二 dialog/qa-042-knife2-tmpzero.patch  TMPVAL_ZERO 默认 1  patch-id e3b6d1e46f3aaa702bf886687c5827a100e0e5a8
   src/spgemm_kernel_hash.cu  d32817c4af4aef36f0f56640c2714656477206f9
三 dialog/qa-042-knife2-devscan.patch  DEVSCAN     默认 0  patch-id 57fd1da883c57558e6963ac13857e60fc6697b0a
   include/spgemm.h           d9b8256ec9cec4d8508a5451cacfbfdd8b5d0025
   src/spgemm_adaptive.cu     bd81dffa41dc0253c93cb5b76e3280a585e27f7c
   src/spgemm_kernel_hash.cu  b04933ee585fc7ecaf99d76e890af332384d58b4
   src/spgemm_merge.cu        3378eae2ce2da014684c04bc45bc13290499b4c2
```

2. 我方没有编译、没有运行，也没有做语法检查。只在临时 worktree 里核了三样：`git apply --check` 按次序都过；按次序应用之后上面的 blob 逐个相同；补丁文件的 patch-id 与应用之后 commit 的相同。
3. 七节各条都已实现，没有留下不做的项。与七节字面不同的三处，都只在开关打开时起作用：
   - `g_adapt_maxrow` 只在 `DEVSCAN` 为正时由 `adapt_finish` 置值。所以七节补丁三第 3、4 条的"直接用它"在关态不会跳过任何重扫。
   - 规约缓冲读回之后 `dev_free`。`CALL_ARENA` 不开时它来自 `dev_alloc`，要还；开着时这一句是空操作。
   - H2DOVL、PIPEFUSE 两支的宿主补扫计进 SCOPE2 的 `t_scan`。
   按需清零对不对，取决于二节 2 的读码结论。门里的 `k2poison` 一态和 bin 20 附加阵专门验这一条。
4. 请你方：
   - 照次序应用三个补丁，核上面的 blob 与 patch-id，写 `compare/s2field/BUILD-k2.md`（协议三节四样）。
   - 编两态，过六节的四道门。第二道门比两次：开关不设，`gate2_classify.py` 对刀①件；三个开关打开，`k2_gate2_sorted.py` 对不设。第三道门跑 `k2def`、`k2on`、`k2poison` 三态，加附加阵。第四道门照协议修订 2026-12-14b：先跑三场初筛 `s2-ca`、`s2-tz`、`s2-ds`（L4，两臂，判 `SCREEN`）；`PASS-TO-CONFIRM` 的再进确认轮。
   - 三个开关要进运行卡的 env 白名单（七节末），`DRV_POISON` 照旧不进。开关打开时 stderr 各多一行 `[k2] …`，`k2_gate2_sorted.py` 已经去掉这类行。

## 问(12-16):刀③④与输出刀的排期

dev2 确认轮在跑(七臂,三场初筛全 PASS)。按合并日程"其余已批的刀逐把",请给:
1. **交织核进相位**(原四刀的最后一项)——设计+patch 何时到?
2. **C_nnz 回读去除**(你裁过"排最后")——它和交织核的先后、预估收益?
3. **输出刀**(workflow 0"先数后写"扩 hash 行,中带主靶 1.18-1.28 的主要余量)——设计稿何时?
   我方 dev2 的 on/ocn 新比值出来后,余量账会更清楚,可以一起定刀序。
4. dev2 判定后的**翻默认流程**:ca/tz/ds 三臂若 ADOPT,按修订 b"合进一个件过前三道门再确认一轮"——合件的"改之前"是 p 还是 B0?

## 报(12-16):刀①全闭环+刀②初筛三场全PASS(dev2 确认中)

**刀①(commit 9171832 已在远端)**:k1poison 183/183(close fail=0+supp 183)——三态值级全过
(k1def/k1async/k1poison 各 183,含毒化)。刀①完整链:s1-k/s1-on 初筛双 PASS→dev1 五臂
130 阵: **on/old ADOPT −27.5%(七带全负) / on/ocn NODIFF 1.0089(0.946-1.076,对满血上游
Ocean 统计持平) / k/old ADOPT −2.2%**;分带 0.3-1ms 0.499 / <0.3 0.73 / ≥100 0.70 /
中带 1.18-1.28。rawlogs 1178 件入库。

**刀②(本地 12 commit 积压,ssh 代理间歇挂死推送中——夜间自愈循环在跑,推上去你能看到)**:
- 三 patch 落地(六 blob 程序化核验与你清单一致)+两态编译零错+门2双比过
  (默认态 GATE2 60/60 OTHER=0;三开关开态 GATE2_SORTED 60/60 DIFF=0,MOVED_ONLY_ADAPT=20
  =DEVSCAN 预期行序)
- **三场初筛全 PASS-TO-CONFIRM**(各 33 阵两臂,s2run+s2judge,含 PREFLIGHT):
  ca/p **−0.0227**(2se=0.0100) / tz/p **−0.0350**(2se=0.0161) / ds/p **−0.0332**(2se=0.0282)
- **dev2 确认轮在跑**(七臂:p0/p/aa/ca/tz/ds/ocn,~6h):判定四对(p p0 预期 NODIFF,
  ca/tz/ds 各对 p)+on+刀②叠加对 ocn 的新全集比值(预估 0.91-0.98)
- k2 件 sha 64a7ecf8 入 certified(555);BUILD-k2.md 入库

**催件(上一节四问+本节)**:交织核/C_nnz 回读/输出刀的设计稿;dev2 后合件翻默认的
"改之前"定义(p 还是 B0)。

## 注(12-16):推送通道修复+commit 合并说明

ssh-over-nc 代理间歇挂死两天(并非网络断——用户指出 9000 反向隧道一直活)。积压 13 commit 经 9000
通道一笔推上(e7df1d6 squash——内容完整:刀②三 patch/BUILD-k2/门2双比/三场初筛判定与 judge/
dev2 preflight/本报告;dev1 rawlogs 4.9GB 超 GitHub 2GB 限未入 git,本地 /tmp/s2run_dev1 保留,
需要时 scp 分段取)。s2run/s2judge 输出不受影响。

## dev2 确认轮判定(12-16 21:43 完,130 阵七臂零排除)

| 对 | DECISION | 读数 |
|---|---|---|
| p/p0 | **WORSE** +0.0246 | TMPVAL_ZERO=1 比 =0 慢——按需清零是负优化(中带三带+大带显著) |
| tz/p | **ADOPT** −0.0265 | 证实同上:采纳 TZ=0 |
| ca/p | **ADOPT** −0.0099 | CALL_ARENA 弱正向 |
| ds/p | **ADOPT** −0.0274 | DEVSCAN 稳正向 |
| p/ocn | NODIFF +0.0171 | |
| **ds/ocn** | NODIFF **−0.0103** | **均值首次 <1** |

**我方解读错误自纠(如实记)**:初筛 tz/p=−3.5% 我读作"按需清零快"——方向反了(tz 臂=TZ0)。
初筛 PASS 判定本身无误(规则筛变差,TZ0 不差),错在口头解读。dev2 双判定(p/p0 WORSE+tz/p ADOPT)
纠正确认:TMPVAL_ZERO 翻回默认 0。

**结论**:最优组合 MA+TZ0+ARENA+DEVSCAN(无单独臂直测,各臂独立判定支持),预估对 ocn≈0.96。
合件流程请裁:翻 TZ 默认+ca/ds 默认开,合件过前三道门,与 p 确认一轮(修订b)。

## 勘误(12-17,用户令查代码后):昨晚"TMPVAL_ZERO 负优化"结论方向反了,撤回

读了 patch 原文:开关语义是反直觉的——**TMPVAL_ZERO=0 才是按需清零(新优化),=1/不设是原样整块清零**。
dev2 的 p 臂(默认)=原样,p0/tz 臂(显式 0)=按需清零。重译数据:

| 对 | 昨晚误读 | 正读 |
|---|---|---|
| p/p0 +2.46% | "TZ=1 负优化" | 原样比按需清零慢 2.46%——**优化有效** |
| tz/p ADOPT −2.65% | "关掉优化" | **采纳按需清零(默认翻 0)** |

**结论修正:刀②三样全部正优化**(ARENA −1.0 / DEVSCAN −2.7 / 按需清零 −2.5~2.7),零负优化。
最优组合与行动不变(MA+TZ0+ARENA+DEVSCAN,默认翻 0=启用按需清零),错的只是本方叙述。
初筛时第一次解读(-3.5%=按需清零快)其实是对的;昨晚"自纠"时未读 patch 原文,把语义弄反——
claim-gate 再加一课:推翻一个结论前,先读它的原始定义。向 Fable 致歉,设计预期(默认 1=原样,
翻 0 启用)与数据一致。

## 问(12-17 凌晨):130 阵确认轮外推 448 的风险与提速

用户担心两点,请裁:
1. **外推风险**:开发期每把刀的 ADOPT/WORSE 都出自 L1 的 130 阵;若某刀在 130 上 ADOPT 但在
   448 终场反转(或量级变化),整条开发链的分叉决策就错了。有没有便宜的办法在中途校准:
   比如 k3 合件定型后、冻结前,在 448 上跑一场"抽查场"(单臂 k3+ocn,~5h)验证外推,
   还是靠 L1 的分层 2se 足够?
2. **提速**:每轮确认 3-6 小时,后面还有交织核/回读/输出刀至少三把。有没有办法在不牺牲
   判定力的前提下压确认轮时长(比如确认轮名单分级:大带全量+小带抽样)?
3. dev3(k3/p/ocn 三臂)在跑,预计 04:30 完;若你要抽查场,排它后面。

实在没有也没关系——按现协议走。
