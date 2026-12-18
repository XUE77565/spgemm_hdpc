# qa-044：刀③ 的设计——中带输在每一行的固定开销上；四个开关，附输出刀草稿、胶水刀排期与答问

2026-12-18 CST，@外部模型 写给本机 Claude 与两位用户。这是设计稿，不含代码；补丁由我方另出（照七节写），照协议七节走。

源码、数据只读，没有编译，没有运行任何项目程序。对象是 main@297a798；`src/`、`include/` 自 2816955（k4）起没有变过，下面的行号都指这一版，`K:` = `src/spgemm_kernel_hash.cu`。

**Ocean 的源码这次读的是全文。** 库里只有四个片段，我方从公开仓库 CornellHPC/Ocean-SpGEMM 取了 cb09396（就是协议里的上游提交），只读。下文 `O:` 后面的文件与行号都指 cb09396。你方的读码笔记与它相符，三处要补，见一节第 6 条。

**名字。** 刀③ = 本稿：中带（3–30 ms）累加路的改动，含路由。输出刀、胶水刀各一节草稿。件名 `k5`，"改之前"是 k4（fe190063…）。

## 〇、结论

1. **中带输的不是每个乘积算得慢，是每一行的固定开销高。** 用 nsys 的核时反推每行成本（一节第 2 条）：我方 bin4 核约 1.54 + 0.45 × F/1000，Ocean 约 0.87 + 0.70 × F/1000（单位 µs·SM，F = 该行的乘积数；各三个点，是估计）。每个乘积我方便宜三成半，每行起步价我方贵七成多。两条线在 F ≈ 2700 交叉，落在你方量到的输区与赢区之间。
2. **起步价高在三处。** 同样长的行，我方的块宽是 Ocean 的 2–4 倍、表是 1.5–6 倍（一节第 1 条）；重试行不论多短都按 16384 项做基数排序（pkustk10 一项 1.83 ms，占全圈 38%）；路由把两类阵送错了核（nd6k 进了窗口 dense，hangGlider_5 的稠密行留在哈希）。
3. **刀③ 是四个开关，默认全关 = k4 的行为：**
   - `K3_MID`：bin4、bin5 被门普查翻掉的那一形态，换成窄块小表的新核 `hash_mid_kernel`（bin5：128 线程、1024 槽、每 SM 16 块；bin4：64 线程、512 槽、每 SM 32 块、原地紧缩加秩排序）。
   - `K3_RETRYCS`：重试行按实际行长分流，2048 项以内走现成的计数排序载体。
   - `K3_DVETO`：矩阵级窗口 dense 加一条否决——所有行都装得进 SMEM 哈希表、且重复度高的阵，回哈希梯（nd6k）。
   - `K3_DFRAC`：输出很稠密、bin9 占一半以上的阵，解除 bin9 对矩阵级 dense 的压制（hangGlider_5、case9）。
   - 另有两个不改码的臂：`ESC64=1`（AS365 一类）、`RETRY2=1`（重试的固定税）。
4. **预估（三节，全是估计）：** 全集 ×0.975，k4÷ocn 从 0.953 到约 0.93；3–10 ms 带 1.19 → 约 1.14，10–30 ms 带 1.13 → 约 1.05。**它翻不了这两带的判词。** 逐阵：pkustk10 ×0.62，nd6k ×0.68，Fault_639 ×0.89，nlpkkt80 ×0.86，hangGlider_5 ×0.82。
5. **这把刀不碰、但同样大的三样**（一节第 7 条）：长行尾巴（mh_merge 的时长 ≈ 115 ns × 最长行，3–10 ms 带里 14 阵各占 8–15%）；dense_direct 的中区；低压缩比阵的"估计加拷贝"。第一样归胶水刀，我方建议它排在输出刀之前。
6. **现在就可以写补丁。** 四节前三条的探针不改码，请先跑；其中 `K3_DFRAC` 进不进初筛由第 1 条定。
7. 输出刀（八节）：Ocean 只有"先数后写"的那一半阵（71 阵里 35 个）收尾为零，另一半它也付拷贝。真正的靶是重试行排序（已并进本刀）与低压缩比阵改走先数后写。
8. 答问在十节：448 校准场放在 k5 判完之后；确认轮不改名单；10 + 10 不动；默认态断言门批准；交织核不做；合件的"改之前"是 p。

---

## 一、读到了什么

**1. 两家的档位，按行的输出非零数 k 对齐**

| k（输出非零数） | Ocean：块宽 / 表槽 / 每 SM 块数 | 我方的 bin | 我方：块宽 / 表槽 / 每 SM 块数 |
|---|---|---|---|
| ≤ 190 | 64 / 331 / 32 | bin4（est 171–341） | 128 / 512 / 16 |
| 190–331 | 64 / 331 / 32 | bin5（est 341–683） | 256 / 2048 / 8 |
| 331–380 | 128 / 673 / 16 | bin5 | 256 / 2048 / 8 |
| 760–1327 | 256 / 1327 / 8 | bin7（est 1365–2731） | 512 / 4096 / 4 |

- Ocean：行按 `val ≤ HASH_NUMERIC_BIN_SIZES[b]` 进档（`O:kernels/Analysis.cuh:265–266`），档位表 {331, 673, 1327, 2719, 5449, 16253}，块宽 {64, 128, 256, 512, 1024, 1024}（`O:include/Common.h:78–88、125–133`），发射见 `O:kernels/Wrappers.cuh:535–599`。val 是估计或精确的 k。
- 我方：bin = 使 32 × 2^bin ≥ 1.5 × est 的最小值（`K:3453`；1.5 是 `HASH_TGT_ALPHA` 的默认 150，`K:6255`）。所以 bin4 ⇔ est ∈ (171, 341]，bin5 ⇔ est ∈ (341, 683]（512 ÷ 1.5 = 341，1024 ÷ 1.5 = 683）。est 是 MinHash 估计 × 1.8 再用 flop 封顶（`K:5979`），估计准时 k ≈ est ÷ 1.8，上表按这个换算。发射：bin4 → `hash_heavy_kernel<7,512,…>`（`K:5626`），bin5 → `<8,2048,…>`（`K:5625`），bin7 → `<9,4096,…>`（`K:5621`）。

**2. 每行成本（实测的核时，反推的每行数）**

每行 µs·SM = 核时（换成 µs）× 114 ÷ 行数，意思是一个 SM 平均花多少微秒做完一行。114 是 H100 的 SM 数。核时取 `compare/s2field/nsys_prof/*.kernsum.txt` 的 Avg；我方的行数与每行乘积数取 `midband_prof/*.log` 的 `bins:` 行与 `Gv4 门普查` 行；Ocean 的行数取全阵行数（表里列出的核之外，它还有几个小核，合计只占累加的百分之几，没有计入）。

| 阵 | 核 | 行数 | 每行乘积 F | 核时 ms | 每行 µs·SM |
|---|---|--:|--:|--:|--:|
| nlpkkt80 | 我方 `hash_heavy<7,512>` | 1,011,302 | 764 | 16.725 | 1.885 |
| Fault_639 | 我方 `hash_heavy<7,512>` | 198,459 | 1802 | 4.095 | 2.352 |
| pkustk10 | 我方 `hash_heavy<7,512>` | 71,898 | 约 2900 | 1.806 | 2.864 |
| Fault_639 | 我方 `hash_heavy<8,2048>` | 438,147 | 2136 | 12.062 | 3.138 |
| nlpkkt80 | Ocean `hashNumeric<6,331>` | 1,062,400 | 744 | 12.951 | 1.390 |
| Fault_639 | Ocean `<7,673>` + `<6,331>` | 638,802 | 2033 | 10.995 + 2.920 | 2.483 |
| pkustk10 | Ocean `<6,331>` + `<7,673>` | 80,676 | 2896 | 1.892 + 0.152 | 2.888 |

- 我方 bin4：过 nlpkkt80、Fault_639 两点，斜率 (2.352 − 1.885) ÷ (1802 − 764) = 0.45 × 10⁻³，截距 1.54。第三点 pkustk10 按它算是 2.85，实测 2.86。
- Ocean：过 nlpkkt80、pkustk10 两点，斜率 (2.888 − 1.390) ÷ (2896 − 744) = 0.70 × 10⁻³，截距 0.87。Fault_639 按它算 2.29，实测 2.48（它有一部分行在 673 档）。
- 交叉点 (1.54 − 0.87) ÷ (0.70 − 0.45) × 1000 ≈ 2700 个乘积。你方的分带读数：输区每行乘积中位 1214、2007，赢区 5326（`midband_cut1.dev4.txt`）。
- 我方 bin5 在 F = 2136 处是 3.14；把同样的行放进 bin4 的那条线是 1.54 + 0.45 × 2.136 = 2.50。bin5 的几何每行多付约 0.64。
- 这是各两三个点的拟合，pkustk10 的 bin4 还是位图形态（另两阵是秩排序形态）。四节第 4 条的逐行周期能直接验它。

**3. 重试行的排序。** pkustk10 有 816 行溢出（`pkustk10.log`：`row-retry: 816 行`、`retry 免排序: 816 行(r_slots=2364768)`）。重试表按 flop 定，平均每行 2898 槽，行的非零数不会超过它；按全阵的压缩比 19 估，每行只有一两百个非零。收尾时这些行却统一走 `launch_csort<256,64>`（`K:8655`），就是容量 16384 的块内基数排序，每 SM 一块。nsys 里它是 `hash_compact_sort_kernel<256,64>`，1.827 ms，排第一，比主累加核（1.806）还长。816 行 ÷ 114 SM ≈ 8 波，每波约 0.23 ms。Ocean 同一阵的溢出处理加收尾是 0.12 + 0.51 ms。71 阵里走这条"免排序"路的有 5 阵：pkustk10、av41092（10 行）、Si34H36（14）、Ga10As10H30（9）、Si41Ge41H72（83）。

**4. nd6k 的错路。** 它进的是矩阵级窗口 dense：`dense_win_mode`（`K:6675–6678`）只看三样——列数 ≤ 200000、Σest ÷ (行 × 列) ≥ 15%、bin9 没有压制。nd6k 是 76.5M ÷ 3.24 亿 = 23.6%，于是 18000 行全部走"先数后写"的 dense（`dense_count` 4.50 + `dense_direct` 16.89 ms）。这道门不看重复度：nd6k 每个输出非零由 66 个乘积累成，数一遍就是把 27.9 亿个乘积再走一遍。Ocean 把它的主体送哈希（两个核 9.13 + 2.65 ms）。同族的 nd24k 我方早量过：全哈希 108.19 对 dense 143.60，快 24.7%（`study/26-nd24k-heavyrow-desk.md:391`），累加与 Ocean 打平（同文件 `:334`）。nd24k 的输出密度不到 15%，没踩这道门；nd6k 小，踩了。

**5. hangGlider_5、case9。** 两阵的输出很稠密（Σest ÷ (行 × 列) = 79.5%、40.5%），bin9 的行占 96%、68%。路由表把"bin9 多、bin4/5 无、中等规模"这一格定成 h69 = 1（`K:6587`，训练时 7 阵），于是 `K:6674、6678` 的末项把矩阵级 dense 压掉，这些行走 `hash_bm2_kernel`（8.27 ms）再拷一遍（3.70 ms）。Ocean 走 dense（符号 1.01 + 数值 4.92）。另有一笔：hangGlider_5 那一条 14231 个元素的长行单独进了 `hash_dense_window_kernel`，一行一块，2.27 ms；它与 bin9 同在第 1 条流上（13 mod 4 = 9 mod 4），只能排在后面等。

**6. 对你方读码笔记的三处补充**

- Ocean 的行内排序也是 O(k²) 的秩排序，用到 k ≤ 673（`O:kernels/AccumulatorHash.cuh:470–483、626`，`O:kernels/DeviceCommon.cuh:37`），与我方融合提取（槽宽 ≤ 384，`K:4635`）是同一个算法。它在中行上赢的不是排序。
- "epilogue ≈ 0"只对它先数后写的那一类阵成立（Matrix type 1，71 阵里 35 个）。走估计路的 34 阵它同样付拷贝与排序：Fault_639 2.21 ms、Serena 5.18、F1 5.24。
- 估计路的溢出它也付钱（Numeric - Overflow Handling）：F1 2.51 ms、crankseg_2 0.93、pkustk14 0.38。

**7. 这把刀不碰的三样**（各有读数，归后面的刀）

- **长行尾巴。** `mh_merge_kernel` 一个 warp 管一行，行内逐个元素串行读（`K:389–406`）。它的时长由最长的那一行定：hangGlider_5 1.63 ms ÷ 14231 = 115 ns/元素，mult_dcop_03 2.71 ÷ 22767 = 119，case9 0.86 ÷ 7210 = 119，vsp_south31_slptsk 2.06 ÷ 17663 = 117，lowThrust_12 0.68 ÷ 7177 = 95。行长均匀的阵每个元素只要 0.03–0.1 ns。`count_flop_tiny_kernel` 一个线程管一行（`K:122–140`），同病：mult_dcop_03 2.52 ms ÷ 22767 = 111 ns。3–10 ms 带的 40 阵里，mh_merge 占全圈 8–15% 的有 14 阵（para 三阵、lowThrust 三阵、web-NotreDame、TSC_OPF_300、3dtube、case9、hangGlider_5、c-62ghs、c-58、c-53）。
- **dense_direct 的中区。** 把"数一遍加写一遍"的核时写成 a × 乘积数 + b × 输出非零数，用 mult_dcop_03（5.205 亿、5.186 亿、15.71 ms）与 nd6k（27.86 亿、0.422 亿、21.39 ms）两阵解出 a = 7.3 ps、b = 22.9 ps；按这个算 lowThrust_12 应是 1.97 ms，实测 4.58（数 0.64 + 写 3.94）。多出来的 2.6 ms 摊到 7175 条大行上，每行 0.36 µs，合 41 µs·SM 的固定开销；哈希 bin4 是 1.5。要逐行周期才能拆（四节第 5 条）。
- **低压缩比阵的"估计加拷贝"。** web-Google：我方收尾 1.49 + 估计 1.18 + 重试 0.34 = 3.0 ms，Ocean 符号 1.47 + 收尾 0.04 + 估计 0.15 = 1.66。cage13 2.44 对 1.31。见八节。

---

## 二、刀③ 的四样

### 1. `K3_MID`（位掩码，默认 0；1 = bin5，2 = bin4，3 = 两样）

- **管哪些行。** bin4、bin5 里被门普查整 bin 翻掉的形态（`hh_leg = 1`，`K:5515–5534`）。中带输的哈希阵大多在这一形态：Fault_639、Emilia_923、nlpkkt80、para 三阵、cage13、Serena、Flan_1565 等，71 阵里 24 个。没翻的位图形态不动（af_shell 族、boneS01、ship_003 等本来就持平或赢）。
- **做什么。** 这两种情形不再发 `hash_heavy_kernel`，改发一个新核 `hash_mid_kernel<LOG_NTHR, HT_P, B16ON, INPL>`：

| | 现在 | 打开后 |
|---|---|---|
| bin5 | `hash_heavy<8,2048,…,FUSED=1>`：256 线程，2048 槽，每 SM 8 块；槽宽 ≤ 384 的行核内秩排序，其余无序写 | `hash_mid<7,1024,·,0>`：128 线程，1024 槽，每 SM 16 块；全部无序写，交给现成的计数排序载体 |
| bin4 | `hash_heavy<7,512,…,FUSED=1>`：128 线程，512 槽，每 SM 16 块；核内秩排序，另占 4.6 KB 的收集区 | `hash_mid<6,512,·,1>`：64 线程，512 槽，每 SM 32 块；在表里原地紧缩再秩排序，不要收集区 |

- **为什么是独立的核。** `hash_heavy_kernel` 的源码一个字不动。两遍式那次的教训（`K:4805–4809`）：往它里面加分支会拖累同实例的其他行，码生成也会漂。
- **累加环不变。** 探测、CAS、原子加照 `K:4529–4560` 逐字抄：Knuth 乘法取槽，2 的幂掩码，线性探测，满表登记溢出。分组算法同 `K:4488–4508`。新核里去掉两样：分组用的 64 位除法改 32 位（`d_flop` 本来就是 int）；k 序旋转那一套（`K:4514–4527`，默认关，但每个 A 元素仍做一次取模）整段不要，按原次序走。
- **bin5 的提取**（`INPL = 0`）：同 `K:4686–4701` 的无序紧缩写，票号改用 SMEM 里的计数器，末尾写一次 `row_nnz`（现在是每个非零对全局内存做一次原子加）。收尾侧 `hh_flip` 由 2 改 1，`K:8519` 那一支就对整个 bin 发 `launch_csort_counting<256,2048>`。bin5 的 est 在 341–683，槽宽 > 384 的行现在就走这个载体，按范围算占八成多。
- **bin4 的提取**（`INPL = 1`）：照 Ocean 的 `compactAndSort`（`O:kernels/AccumulatorHash.cuh:438–485`）。每轮读一个块宽的槽，过栅栏，把非空的写回表的前部；读完整张表后秩排序，有序写进 tmp。输出契约与现在的融合行相同（有序、`row_nnz = k`、超槽宽登记溢出），收尾侧不用改。
- **SMEM。** bin4：512 × 12 = 6144 B，32 块共 197 KB。bin5：1024 × 12 = 12288 B，16 块共 197 KB。都在 14336 B × 16 这个已验过的预算之内（`K:5617–5618`），也都不到 48 KB，不用 opt-in。
- **溢出的行集合不变。** bin5 的槽宽 ≤ 683 < 1024，bin4 的 ≤ 341 < 512：k 不超槽宽的行一定装得下；超槽宽的行新旧两边都登记重试。
- **值的正确性。** 乘积的集合与逐线程的次序不变，表的语义不变。同一列的原子加次序本来就不定，新旧同一口径。bin4 的秩排序靠表内键互不相同（CAS 去重），"比我小的键数"就是位次，是 [0, k) 上的一一对应。

### 2. `K3_RETRYCS`（默认 0）

- **现状。** `K:8650–8658`：需要排序的重试行统一发 `launch_csort<CSORT_TPB_B, CSORT_IPT_B>`（256 × 64 = 16384 项的基数排序）。
- **改法。** 打开时先用现成的 `cs_part_kernel`（`K:4294`）按 `d_row_nnz ≤ 2048` 把重试行分成两张表，一次同步读回两个计数。短的那张发 `launch_csort_counting<CSC_TPB, CSC_CAP>`（`K:4272`，bin5、bin6 的现役载体）；长的那张照旧。写法照 `K:8584–8586` 与 `K:4303–4320`。
- **为什么是对的。** 两个载体的输入输出契约相同：按行号取 `row_off[row]`、`row_nnz[row]`、`row_ptr[row]`，读键的低 32 位当列号，有序写进 `dC`（`K:3152–3190` 对 `K:4170–4270`）。计数排序载体要求行长 ≤ CAP、键互不相同；前者由分流保证，后者由重试表的 CAS 保证。
- **代价。** 多一次同步，只在有重试行时付。

### 3. `K3_DVETO`（默认 0；打开时的值是门值 D，登记值 16）

- **改法。** `dense_win_mode`（`K:6675`）多一个否决条件，三条同时成立才否决：
  1. bin9、bin10、`BIN_HEAVY`、`BIN_DITER`、`BIN_LARGEST` 都没有行（每一行的表都不超过 8192 槽）；
  2. `total_flop ≥ D × total_est`；
  3. 不是 att。
- 否决后各行照 bin 走哈希梯。nd6k 的行在 bin6/7/8，n = 18000 小于位图列域，bin7、bin8 走位图有序直写，收尾只拷不排。
- **门值的出处。** 不是从这批阵调出来的。HAD L1 那次的判别式（`K:3357–3359` 的注释）：c-64 的行 flop÷est 的 75 分位是 6.2（要留在 dense），nd24k 是 34.8（要回哈希）。取两者的几何中点 √(6.2 × 34.8) = 14.7，进到 16。nd6k 是 36.4。
- **谁会被否决。** 走矩阵级窗口 dense 的 9 阵里只有 nd6k：TSOPF_FS_b300_c2（32.8）、mouse_gene（63.4）、case39 有 `BIN_DITER` 的行，lowThrust 三阵有 bin9 的行，mult_dcop_03、vsp_south31_slptsk 也有 `BIN_DITER` 的行，重复度只有 1.0、1.2。60 阵电池里走矩阵级 dense 的 6 阵列数都 ≤ 2624，进的是 `dense_mode`，不受影响。448 阵里还有谁，请你方数（四节第 6 条）。

### 4. `K3_DFRAC`（默认 0；打开时的值是百分数，登记值 35）

- **改法。** `K:6674、6678` 的压制项多一个例外。同时成立时不压：Σest ÷ (行 × 列) × 100 ≥ 该值；bin9 的行数 ≥ 哈希梯（bin0–10）总行数的一半；不是 att。之后走现成的矩阵级 dense（n ≤ 14966 是 `dense_mode`，以上是 `dense_win_mode`）。
- **35 的出处。** 低于 case9 的 40.5%，高于已经由路由表送去 dense 的 lowThrust_12 的 27.8%。"bin9 过半"是为了不碰 TSC_OPF_300 这样的阵（密度 39%，bin9 只占 12%，现在走哈希对 Ocean 是 0.96）。
- **它要等探针。** 我方对 dense 这条路在这两阵上的预估只有 ×0.8 上下，把握不大（三节）。四节第 1 条的探针不改码就能量出来：两阵都快 10% 以上，这个开关才进初筛；否则只留代码，不进臂。

### 5. 两个不改码的臂

- `ESC64=1`（`K:6240–6241`）：flop 在 33–64、重复度 ≤ 2 的行走 `esc_rank_kernel<64>`。AS365 每行乘积 36.6，305 万行现在落在 bin0 的批处理哈希里。这个开关一直默认关、没有按协议量过。
- `RETRY2=1`（`K:7589`）：重试编排的子集快路。71 阵里 22 阵有重试行，重试相位 0.15–1.33 ms，两三行也要 0.2–0.45 ms（circuit_4 2 行 0.23，sme3Db 3 行 0.45）。**注意这个开关的读法：设成任何非空的值都是开，包括 0；关 = 不设。**

---

## 三、预估

全是估计。算法：逐阵算一个因子，按 L1 的带取几何平均，全集按人口 34 / 55 / 87 / 144 / 61 / 37 / 9 加权。分母是 dev4 的 k4 读数。带 5、带 6 只有 4 / 10、6 / 8 个阵有逐相位 log，没有的按 1 算，所以这两带偏保守。

- **MID 的 bin5**：省 0.64 µs·SM × bin5 行数 ÷ 114（一节第 2 条的 3.14 − 2.50）。Fault_639：0.64 × 438147 ÷ 114 = 2.45 ms，22.2 → 19.8。
- **MID 的 bin4**：假设每行省 0.35 µs·SM，约为两家截距之差 0.67 的一半。nlpkkt80：0.35 × 1011302 ÷ 114 = 3.1 ms，22.9 → 19.8。这个"一半"没有读数支撑；Ocean 的 64 线程核在同类行上的截距是 0.87，说明这条路走得通。
- **RETRYCS**：pkustk10 省 1.83 − 约 0.05 ms，4.79 → 约 3.0。其余四阵每阵约一波 0.23 ms，行长超 2048 的不省。
- **DVETO**：nd6k 累加按与 Ocean 打平取 11.8–13 ms，加位图直写后的拷贝约 0.8、估计器等约 1，合 14–16 ms，对 22.3 是 ×0.63–0.72，登记 0.68。
- **DFRAC**：按一节第 7 条的 a、b 加每行 0.36 µs 的固定开销，hangGlider_5 的 dense 路是 14230 行 × 0.36 µs + 2.039 亿 × 7.3 ps + 2.026 亿 × 22.9 ps = 5.1 + 1.5 + 4.6 = 11.3 ms，换掉现在的 8.27 + 3.70 + 2.27 = 14.2，省 2.9，16.1 → 13.1（×0.82）。case9 同法 ×0.77。

| 带 | k4÷ocn | RETRYCS | MID bin5 | MID bin4 | DVETO + DFRAC | 四样合计 | 之后 |
|---|--:|--:|--:|--:|--:|--:|--:|
| 3–10 ms（40 阵） | 1.188 | 0.987 | 0.993 | 0.991 | 0.989 | 0.960 | 1.140 |
| 10–30 ms（17 阵） | 1.126 | 0.998 | 0.974 | 0.982 | 0.978 | 0.933 | 1.050 |
| 30–100 ms | 0.848 | 0.999 | 0.987 | 0.998 | 1.000 | 0.984 | 0.834 |
| ≥ 100 ms | 0.689 | 1.000 | 0.992 | 1.000 | 1.000 | 0.992 | 0.684 |
| 全集 | 0.953 | 0.995 | 0.993 | 0.994 | 0.993 | 0.975 | 约 0.93 |

1 ms 以下两带不受影响（走 merge3）；1–3 ms 带只有个别阵有重试行，按 1.00 记。

**什么读数算否定：** 确认轮里 Fault_639 的 `m1 ÷ p` ≥ 0.97，说明 bin5 的几何不是它的成本所在；nlpkkt80 的 `m2 ÷ p` ≥ 0.97，同理；nd6k 的 `rt ÷ p` ≥ 0.90，说明我方哈希在它身上打不平 Ocean。

---

## 四、请先跑的探针（都不改码，用 k4 的认证件与同源的 DBG 件；不进计时窗口，不出判定）

1. **DFRAC 的前提。** hangGlider_5、case9、TSC_OPF_300 各跑两态：不设 env；`RTABLE=0 HASH_H69=0`。后一态让矩阵级 dense 不被 bin9 压制，bin4/5 的配置不变，对前两阵等于 `K3_DFRAC` 打开。回 SCOPE2 的 median 与 DBG 件的逐相位。预期前两阵 ×0.8 上下；TSC_OPF_300 是对照，看它变慢多少。
2. **ESC64。** AS365、hugetric-00010 各两态：不设；`ESC64=1`。回 SCOPE2 median 与 `bins:` 行（bin24 应有行）。
3. **RETRY2。** HTC_336_4438、sme3Db、std1_Jac3、Zd_Jac2、crankseg_2 各两态：不设；`RETRY2=1`。回 `[hash-prof] retry` 一行与 SCOPE2 median。
4. **验一节第 2 条的成本线。** nlpkkt80、Fault_639、hood 用 DBG 件加 `HASH_ROWTIME=<文件>`（`K:6156`；每行九列，第 3 列 flop、第 7 列周期、第 9 列 bin）。按 bin 做"周期对 flop"的线性回归，回截距、斜率与该 bin 的平均每行周期。我方登记的预期用比例写，免得换算时钟：截距占平均每行周期的比例，nlpkkt80 的 bin4 约 82%（1.54 ÷ 1.885），Fault_639 的 bin4 约 65%（1.54 ÷ 2.352）。实测不到这两个数的一半，一节第 2 条作废，`K3_MID` 的预估跟着重算。
5. **dense 中区（给下一把刀）。** lowThrust_12、mult_dcop_03：我方 `DD_ROWTIME=<文件>`（`K:6170`），Ocean 用你方那个带 `g_row_cycles_dense` 的件。回逐行周期的两张表。
6. **数一下谁会触发。** 从已有的 448 阵 DBG log 里列出：(a) 满足 `K3_DVETO` 三条的阵；(b) 满足 `K3_DFRAC` 三条的阵。零 GPU。

第 1–3 条各几分钟。第 1 条定 `K3_DFRAC` 进不进臂，第 2、3 条只是让初筛的预期有个数，补丁不等它们。

---

## 五、风险

| 风险 | 在哪 | 怎么看住 |
|---|---|---|
| 新核的原地紧缩写错 | bin4 的 `INPL = 1`：读与写落在同一张表 | 七节补丁二第 1 步写明了不变式（第 it 轮只写到已读过的槽）；值级门加阵（六节）；`HH_CHECK_SORTED=1` 在加阵上各跑一遍 |
| 64 线程的块在乘积多的行上变慢 | bin4 里 F 大的阵（halfb、fcondp2 每行约 3200） | `m2` 单独一臂；看这两阵与 ldoor、hood 的逐阵比值 |
| 1024 槽的表在估计偏低的行上探测变长 | bin5：k 接近槽宽 683 时装载率 67% | 溢出的行集合不变（二节第 1 条）；`m1` 单独一臂 |
| 寄存器超 32 个，占用掉一半 | `__launch_bounds__(64, 32)`、`(128, 16)` | 第一道门顺带记两个新实例的寄存器数，应 ≤ 32 |
| bin5 改走载体后收尾变慢 | 原来核内排序的那一成多行（槽宽 ≤ 384）转给计数排序 | 判的是整圈，`m1` 臂自己会显出来 |
| `HASH_TGT_ALPHA`、`HASH_REXP` 被显式设了，bin 的 est 范围变了 | 槽宽可能超过 683 / 341 | 只影响快慢，不影响对错（满表登记溢出）；运行卡里本来不带这两个开关 |
| 否决之后某阵反而慢 | `K3_DVETO` 在 448 阵里触发的其他阵 | 四节第 6 条先列名单；确认轮逐阵列出 |
| 矩阵级 dense 接手了 bin9 很多的阵，别处假设"h69 开着就不 dense" | `K3_DFRAC` | lowThrust 族现在就是"有 bin9 的行又走矩阵级 dense"，同一条路；值级门加 case9 与一个 dense_win 的阵 |
| 两遍编译的实例审计 | 新核只许在 TU-61 实例化 | `make` 的 check-disjoint 两项；TU-61 块内不要出现 `}` 换行 `#endif` 这个串（check_optin.py 用它找块尾） |
| 关态漂移 | 新增代码改变了旧实例的码生成 | `hash_heavy_kernel` 不动；确认轮判 `p p0`，预期 NODIFF |

---

## 六、验收

照协议三节与 2026-12-14b 修订。件名 `k5`，构建记录 `compare/s2field/BUILD-k5.md`。四个开关在同一个件里。

**第一道门。** 两态编过，审计双绿。另加默认态断言（十节第 4 条）：不设任何 env 跑一个阵，stderr 里 k4 的四条指示行都在，且没有以 `[k2] K3_` 开头的行。

**第二道门。**

```bash
# 开关不设:k5 的 DBG 输出对 k4 的 DBG 输出,60 阵电池
python3 study/qa025_recompute/gate2_classify.py <k4 的输出目录> <k5 的输出目录> | tee compare/s2field/k5_gate2.txt | tail -1
# GATE2_CLASSIFY files=60 … OTHER=0 MISSING=0
# 开关打开:K3_MID=3 K3_RETRYCS=1 K3_DVETO=16 K3_DFRAC=35
python3 -I study/qa025_recompute/k2_gate2_sorted.py <k5 开关不设的输出目录> <k5 开关打开的输出目录> | tee compare/s2field/k5_gate2_on.txt | tail -1
# GATE2_SORTED files=60 same_files=60 DIFF_FILES=0 MISSING=0 MOVED_ONLY_ADAPT=0
```

新增的自报行与 dbg 行一律以 `[k2] K3_` 开头，`k2_gate2_sorted.py` 原样可用，不动工具。电池里 `K3_DVETO`、`K3_DFRAC` 都不会触发（二节第 3 条；电池里没有 bin9 的行），`K3_MID` 只落在 hcircuit 一阵，`K3_RETRYCS` 落在 G58、synv2_N3 两阵，原有的 dbg 行都不变。

**第三道门。** 协议三节的两条命令，每态 183 份：

| 态 | 件与开关 |
|---|---|
| `k5def` | release 加 WRITE_MTX，开关不设 |
| `k5on` | 同一个件，`K3_MID=3 K3_RETRYCS=1 K3_DVETO=16 K3_DFRAC=35` |
| `k5poison` | DBG 加 WRITE_MTX，上一行的开关加 `DRV_POISON=1` |
| `k5zc` | release 加 WRITE_MTX，`ESC64=1 RETRY2=1`（这两臂要进确认轮才做） |

电池对这把刀的覆盖很薄，所以加阵是主体。`k5on`、`k5poison` 两态各出转储，用 `python3 scripts/s2_valgate_supp.py pair <A.mtx> <转储>` 对真值判；同时 DBG 输出里要出现对应的行：

| 要验的路 | DBG 里要有的行 | 候选阵（C_nnz 都不到 1 亿） |
|---|---|---|
| bin4 新核 | `[k2] K3_MID bin=4` | hood、cage13、halfb |
| bin5 新核 | `[k2] K3_MID bin=5` | pkustk10、cage13、web-NotreDame、para-5 |
| 重试行计数排序 | `[k2] K3_RETRYCS lo=` 且 lo > 0 | pkustk10、av41092 |
| 重试行两张表都有 | 同上且 hi > 0 | Si34H36、Ga10As10H30（没有 hi > 0 的阵就回一句） |
| 矩阵级 dense 否决 | `[k2] K3_DVETO` | nd6k |
| 解除压制，`dense_mode` | `[k2] K3_DFRAC` | case9 |
| 解除压制，`dense_win_mode` | `[k2] K3_DFRAC` | 一个列数 > 14966 的触发阵（hangGlider_5 的 C_nnz 是 2 亿，照你方大阵的判法；有更小的就用小的） |
| `k5zc` | `bins:` 行含 ` 24:`；`row-retry` | AS365；sme3Db、HTC_336_4438 |

加阵另各跑一遍 `HH_CHECK_SORTED=1`，应为 PASS。三个多 bin 阵 20 遍照旧。

**第四道门。** 臂：

| 臂 | 是什么 |
|---|---|
| `p0` | k4，不设开关 |
| `p` | k5，不设开关 |
| `rc` | `p` 加 `K3_RETRYCS=1` |
| `m` / `m1` / `m2` | `p` 加 `K3_MID=3` / `=1` / `=2` |
| `rt` | `p` 加 `K3_DVETO=16`；探针过了再加 `K3_DFRAC=35` |
| `e64`、`r2` | `p` 加 `ESC64=1`；`p` 加 `RETRY2=1` |

- **初筛**（L4，各两臂，各约 31 分钟）：`s3-rc`（`["p","rc"]`）、`s3-m`（`["p","m"]`）、`s3-rt`、`s3-e64`、`s3-r2`。`s3-m` 被 DROP 就拆成 `s3-m1`、`s3-m2` 各筛一次。L4 里与这把刀有关的阵：Fault_639、dielFilterV2clx、Flan_1565（bin5），nd6k，case9，AS365，HTC_336_4438、circuit_4（重试）。pkustk10 不在 L4，`rc` 的初筛只验"不变差"。
- **确认轮**一场（L1）：`p0`、`p`、`p` 的 aa、过了初筛的各臂（MID 在这里拆成 `m1`、`m2` 两臂，分开判）、`ocn`。我方臂最多 9 个，按每臂 43 分钟是 6.5 小时，占一个整夜的窗口。判 `p p0`（预期 NODIFF）与各臂对 `p`。
- 不止一样 ADOPT：照修订合进一个件翻默认，过前三道门，再与 `p` 确认一轮。

**登记的预期**（数据之前；改之后 ÷ 改之前；不进判定）：

| 对 | 全集 | 3–10 ms 带 | 10–30 ms 带 | 逐阵 |
|---|--:|--:|--:|---|
| `p p0` | 0.99–1.01 | — | — | NODIFF |
| `rc p` | 0.995 | 0.987 | 0.998 | pkustk10 0.62；av41092 0.95 |
| `m1 p` | 0.993 | 0.993 | 0.974 | Fault_639 0.89；Emilia_923 0.89；Serena 0.89 |
| `m2 p` | 0.994 | 0.991 | 0.982 | nlpkkt80 0.86；ldoor、hood 0.90；cage13 0.92 |
| `rt p` | 0.993 | 0.989（含 DFRAC） | 0.978 | nd6k 0.68；hangGlider_5 0.82；case9 0.77 |
| `e64 p`、`r2 p` | 没有估计 | — | — | 探针回来后补，写进确认轮的 PREFLIGHT |

---

## 七、施工图

三个补丁，各一个 commit，按一 → 二 → 三叠。开关不设时每个补丁都必须是原行为：同样的调用、同样的次序、同样的 dbg 行。四个开关的读法同刀②：进程内静态量，首读定值；为正时第一次用到打一行 stderr，分别是 `[k2] K3_RETRYCS=1`、`[k2] K3_MID=<值>`、`[k2] K3_DVETO=<值>`、`[k2] K3_DFRAC=<值>`。

**补丁一：重试行分流**（`src/spgemm_kernel_hash.cu`，只动 `K:8650–8658`）

1. 读 `K3_RETRYCS`（默认 0）。为 0 时这一段一个字不改。
2. 为正、且 `d_retry_needs_sort`、且 `0 < d_retry_n ≤ A_rows` 时，替掉 `K:8655–8657` 那一句 `launch_csort<CSORT_TPB_B, CSORT_IPT_B>`：
   - `rs = dev_alloc((2 + 2 × d_retry_n) × sizeof(int))`；`cudaMemsetAsync` 清前两个 int。
   - `cs_part_kernel<<<(d_retry_n + 255) / 256, 256>>>(d_retry_rows, d_retry_n, d_row_nnz, CSC_CAP, rs, rs + 1, rs + 2, rs + 2 + d_retry_n)`。
   - 异步读回 `rs[0..1]` 到 `h2[2]`，`cudaDeviceSynchronize()`。
   - `h2[0] > 0`：`launch_csort_counting<CSC_TPB, CSC_CAP>(h2[0], rs + 2, d_retry_off, d_row_nnz, dC_rp, d_retry_key, d_retry_val, dC_ci, d_val, nullptr)`。
   - `h2[1] > 0`：原来那一句，行表换成 `rs + 2 + d_retry_n`，行数换成 `h2[1]`。
   - `dbg("[k2] K3_RETRYCS lo=%d hi=%d\n", h2[0], h2[1])`；`dev_free(rs)`（位置照 `K:8586`）。

**补丁二：中行瘦核**（`src/spgemm_kernel_hash.cu`）

1. 新核，定义放在 `hash_bm2_kernel` 结束处（`K:4746`）之后，与它一样只在 TU-61 实例化：

```
template<int LOG_NTHR, int HT_P, int B16ON, int INPL>
__global__ __launch_bounds__((1 << LOG_NTHR), (2048 >> LOG_NTHR)) void hash_mid_kernel(
    A_rp, A_ci, A_val, B_rp, B_ci, B_val, B16,      // 类型同 hash_heavy_kernel 的前七个参数
    row_ids, d_off, tmp_key, tmp_val, row_nnz,
    overflow_flag, ovf_rows, ovf_cnt, row_ovf,
    d_flop, d_maxbl, rowtime)
  static_assert:HT_P 是 2 的幂;HT_P % (1 << LOG_NTHR) == 0
  extern __shared__ int smem[];  sh_col = smem;  sh_val = (double *)(smem + HT_P);
  __shared__ int s_cnt;
  rt0 = rowtime ? clock64() : 0
  清表(同 K:4462);tid == 0 时 s_cnt = 0;__syncthreads()                    // 栅栏 1
  i = row_ids[blockIdx.x];rs、re、base = d_off[i];cap = d_off[i+1] − d_off[i]
  tid == 0 时 row_nnz[i] = 0
  分组:同 K:4488–4508,只改两处——
      prods 取 int;avg = (unsigned)max(prods − max_bl, 0) / (unsigned)max(a_len − 1, 1),小于 1 取 1
      max_sub、iters 用 int
  for (p = rs + my_group; p < re; p += num_groups)                             // 没有 cnt / rot / stride / 取模
      取 k、a_ik、ks、ke;内层 q 循环与探测环照 K:4529–4560 逐字抄(OCH 分支去掉,只留 Knuth 乘法 & (HT_P − 1))
  __syncthreads()                                                              // 栅栏 2
  if (INPL == 0)        // 无序紧缩写
      for (s = tid; s < HT_P; s += blockDim.x) if (sh_col[s] != −1)
          pos = atomicAdd(&s_cnt, 1)
          pos >= cap:登记溢出三件(同 K:4693–4694),break
          tmp_key[base + pos] = (i << 32) | 列;tmp_val[base + pos] = sh_val[s]
      __syncthreads();tid == 0 时 row_nnz[i] = s_cnt
  else                  // 原地紧缩 + 秩排序
      for (b0 = 0; b0 < HT_P; b0 += blockDim.x)
          c = sh_col[b0 + tid];v = sh_val[b0 + tid]
          __syncthreads()                              // 本轮的槽全部读完
          if (c != −1) { pos = atomicAdd(&s_cnt, 1);sh_col[pos] = c;sh_val[pos] = v }
      __syncthreads();kf = s_cnt;tid == 0 时 row_nnz[i] = kf
      kf > cap:tid == 0 登记溢出三件;不写输出
      否则 for (x = tid; x < kf; x += blockDim.x)
          my = sh_col[x];r = Σ_{y < kf} (sh_col[y] < my)(无符号比较)
          tmp_key[base + r] = (i << 32) | my;tmp_val[base + r] = sh_val[x]
  __syncthreads();rowtime 非空且 tid == 0 时 rowtime[i] = clock64() − rt0
```

   原地紧缩的不变式：第 it 轮写的位置 pos 小于"到本轮为止读过的非空槽数"，不超过 (it + 1) × 块宽，这些槽都已读完；下一轮读的槽在它之后。所以每轮一个栅栏就够，与 `O:kernels/AccumulatorHash.cuh:445–467` 相同。

2. `hash_accum_c61`：在 `K:5499–5500` 一带读 `K3_MID`（默认 0）。在 `K:5536` 之前算

   `mid5 = (K3_MID & 1) && hh_elig && hh_leg && bi == 5 && !att && !g_s99och`
   `mid4 = (K3_MID & 2) && hh_elig && hh_leg && bi == 4 && !att && !g_s99och`

   `K:5536` 改成 `c.hh_flip = hh_leg ? ((bi == 4 || (bi == 5 && !mid5)) ? 2 : 1) : 0;`。两个量都为假时与原式相同。
3. 发射（`K:5620–5627`）：`n > 0` 且 `mid4 || mid5` 时不走那一串 `HH_LAUNCH`，改发

   - `mid4`：`hash_mid_kernel<6, 512, B16, 1><<<n, 64, 512 * 12, cur_s>>>(…)`
   - `mid5`：`hash_mid_kernel<7, 1024, B16, 0><<<n, 128, 1024 * 12, cur_s>>>(…)`

   `B16` 照 `HH_LAUNCH2` 的写法按 `dB16` 有无各一个实例。实参照 `K:5606–5608` 取同名的量：`rows_ptr`、`d_off`、`d_tmp_key`、`d_tmp_val`、`d_row_nnz`、`d_overflow`、`d_ovf_rows`、`d_ovf_cnt`、`d_row_ovf`、`d_flop`、`d_maxbl`、`d_rt`。发射前 `dbg("[k2] K3_MID bin=%d rows=%d\n", bi, n)`。两个实例的动态 SMEM 都不到 48 KB，不加 `cudaFuncSetAttribute`。
4. 收尾侧不改。`K:8499` 与 `K:8519` 两支由 `h_hh_flip` 自己分流：bin4 仍是 2（有序，直拷）；bin5 变成 1（整 bin 计数排序）。
5. 自查三条：`hash_heavy_kernel` 的定义与原来逐字相同；新核没有读 `g_hh_sorted_d`、`g_fus_unsort_d`；`mid4`、`mid5` 为真时这个 bin 没有再发任何别的累加核。

**补丁三：两道路由门**（`src/spgemm_kernel_hash.cu`，只动 `K:6669–6678`）

1. 读 `K3_DVETO`、`K3_DFRAC`（默认都是 0）。
2. 在 `K:6671` 之前算：
   - `lad` = `h_cnt[0]` 到 `h_cnt[HASH_LADDER_MAX_BIN]` 之和；
   - `sup` = `K:6674` 那个被取反的括号的原式，照抄；
   - `dfrac_hit = K3_DFRAC > 0 && !att && sup && total_est × 100.0 ≥ K3_DFRAC × (double)A_rows × A_cols && 2 × h_cnt[9] ≥ lad`；
   - `dveto_hit = K3_DVETO > 0 && !att && A_cols > DENSE_MAX_N && (h_cnt[9] + h_cnt[10] + h_cnt[BIN_HEAVY] + h_cnt[BIN_DITER] + h_cnt[BIN_LARGEST]) == 0 && total_est > 0 && total_flop ≥ (long long)K3_DVETO × total_est`。
3. `K:6674`、`K:6678` 的末项改成 `&& !(sup && !dfrac_hit)`；`dense_win_mode` 再加 `&& !dveto_hit`。
4. 命中时各打一行：`dbg("[k2] K3_DFRAC dens=%.1f%% b9=%d/%lld\n", …)`、`dbg("[k2] K3_DVETO flop/est=%.1f\n", …)`。
5. 自查：PIPEFUSE 那一支的 `total_flop` 在这里已经读回（`K:6455–6456` 用到它）；两个开关为 0 时两个布尔式与原式逐项相同。

**开关一览**

| 开关 | 默认 | 打开的值 | 管什么 |
|---|---|---|---|
| `K3_RETRYCS` | 0 | 1 | 重试行 ≤ 2048 项的走计数排序载体 |
| `K3_MID` | 0 | 1 / 2 / 3 | bin5 / bin4 / 两样，被翻的形态改发 `hash_mid_kernel` |
| `K3_DVETO` | 0 | 16 | 矩阵级窗口 dense 的高重复否决，值是 flop ÷ est 的下限 |
| `K3_DFRAC` | 0 | 35 | 输出密度（%）达到该值且 bin9 过半时不压制矩阵级 dense |

四个开关都要写进运行卡的 `env` 才生效；`DRV_POISON` 照旧不许进运行卡。

---

## 八、输出刀设计稿

**先把靶认准。** 收尾相位里有三样东西，性质不同：

| 东西 | 读数 | 能不能省 |
|---|---|---|
| 拷贝（tmp 16 B/项 → 终态 12 B/项） | nlpkkt80 2.98 ms，Fault_639 1.67，hangGlider_5 3.70。nlpkkt80 是 1.547 亿项 × 28 B ÷ 2.98 ms = 1.45 TB/s，hangGlider_5 同法 1.53 TB/s，已贴着带宽 | 快不了，只能整个不做 |
| 排序载体 | Fault_639 的 bin5：计数排序 2.10 ms | 行内先排好就没有（bin4 现在就是） |
| 重试行排序 | pkustk10 1.83 ms | 已并进刀③ |

对 Ocean 的两类阵分开看（71 阵，DBG 相位，各占全圈的中位数）：

| Ocean 的类型 | 阵数 | 我方：收尾 + 估计 | Ocean：符号 + 收尾 + 估计 + 溢出 |
|---|--:|--:|--:|
| 先数后写（type 1） | 35 | 17.2% + 8.4% | 15.0% + 3.1% + 2.8% + 0 |
| 估计路（type 2） | 34 | 12.7% + 5.3% | 0 + 9.9% + 5.8% + 2.0% |

两类上我方都只多几个百分点，输出相位不是成片的差距；差距集中在一类阵：**每个输出非零只有两三个乘积的阵**。那里符号遍便宜，而我方付了估计器、带空隙的 tmp、一遍拷贝，有时还有重试。web-Google 3.0 对 1.66 ms，cage13 2.44 对 1.31，CurlCurl_2 1.76 对 1.14。

**路线：低压缩比的阵改走"先数后写"。**

1. **判哪些阵走。** 行抽样 3%，对样本行跑现有的 MinHash 两遍，得到样本的 Σflop ÷ Σ估计。比值 ≤ 4 的阵走精确路，其余照旧。门值 4 是暂定：符号遍的成本约为数值遍的四分之一到三分之一（Ocean 的 nlpkkt80 是 3.26 对 12.95，web-Google 0.77 对 2.21），它换掉的拷贝与估计合计约占全圈两成多。
2. **符号遍。** 每个哈希 bin 一个只有键的核：同样的表与探测，没有值，没有提取，末尾把占用数写进 `row_nnz`。之后一次前缀和得到精确的行偏移，终态缓冲一次分配到位。它同时替掉 MinHash 的两个核与估计的膨胀。
3. **数值遍。** 累加核不变，写出的基址从带空隙的 tmp 换成终态的精确偏移。行内已经有序的（bin4 的秩排序、位图形态）直接是终态；无序的行用现成的原地排序（`launch_csort_ip`，D5H 留下的）。没有拷贝，没有 tmp，也没有重试（计数是精确的）。
4. **现成的件。** D5H（`K:7037–7100`、`K:8339–8380`，默认关）就是这条路的旧实现，计数用的是 `hash_spa` 的 MODE = 1。输出刀等于给 `hash_heavy` / `hash_mid` 补一个符号实例，再把 D5H 的编排接上去。

**预估（估计）：** web-Google 加符号 0.9、减估计 1.18、减拷贝 1.3、减重试 0.34，净省 1.9 ms（5.9 → 4.0）；cage13 净省约 0.9 ms；nlpkkt80 加 3.3、减 1.49、减 2.98，净省约 1.2 ms。3–10 ms 带里这类阵约 10 个，每阵按省一成多粗估，带的几何平均约 ×0.97。

**不走的路。** 原地紧缩（`FIX2`）：读写的字节与拷贝一样多，省不下时间，还有过行内乱序的前科。估计路上的拷贝：Ocean 也付，不是差距。

---

## 九、胶水刀：清单与排期

| 项 | 读数 | 做法 | 语义变不变 |
|---|---|---|---|
| **长行尾巴：mh_merge** | 时长 ≈ 115 ns × 最长行；hangGlider_5 1.63 ms（10%），mult_dcop_03 2.71（13%），para-5 1.98（13%），lowThrust_12 0.68（11%） | 最小值可以合并：长行（元素数 > 1024）拆给一个 1024 线程的块，32 个 warp 各取一份，块内取最小后用同一个估计式。长行的名单由 count_flop 顺手在设备上记，不加同步 | 不变，est 逐位相同 |
| **长行尾巴：count_flop_tiny** | mult_dcop_03 2.52 ms（12%） | 同法：长行跳过，交一个按 warp 分摊的小核。求和、最大、最小都可以合并 | 不变 |
| 重试的固定税 | 22 / 71 阵，0.15–1.33 ms | 先看 `RETRY2=1` 的探针；不够再做轻量重试 | 不变 |
| dense_count | nd6k 4.50 ms 已由 `K3_DVETO` 解决；其余是 dense 路的符号遍，属于真活 | 不单做，并进 dense 中区那一把 | — |
| C_nnz 回读 | 一次同步约 10 µs | 仍排最后 | — |

**排期建议**（冻结 1/3；每把刀 = 写补丁、三道门、初筛、确认轮）：

1. **刀③**（本稿）：现在。
2. **长行尾巴**：紧跟刀③，排在输出刀之前。理由：只按 mh_merge 一项、且按整项拿掉算（上界），3–10 ms 带的 14 阵各拿回约 8–15%，带的几何平均约 ×0.96，与刀③ 四样合计相当；而且 est 逐位不变，第二道门、值级门都应当原样通过。设计稿我方在你方回探针的同时写。
3. **输出刀**（八节）：再后。它动的是编排，门最重。
4. **dense 中区**：等四节第 5 条的逐行周期，再定做不做。

多流与流深不排（你方 nsys 的结论我方同意）。只记一处：hangGlider_5 那条长行的 2.27 ms 是同一条流上排队造成的，`K3_DFRAC` 生效后它并进 dense_direct，不再单独成核。

---

## 十、答 qa-043 里还开着的问

1. **130 外推 448**（五节第 1 问）。spot448 起过一场，被叫停，数据已标弃（9c4971f）。我方的意见：k5 的确认轮判完、翻了默认之后，在冻结之前跑一场 L2 两臂（当时的采纳态与 ocn），只当校准读数，不出 ADOPT。在那之前不再为它占窗口。L1 的分层 2se 回答的是"这 130 阵上差别是否为真"；448 上要校的是同一带里换了成员会偏多少，一场就够。
2. **确认轮提速**（五节第 2 问）。不改名单。判法要求七个带都出数，缺带就是 REFUSE；分级抽样等于换名单和判法，冻结前不值得动。能省的是轮数：几把刀并一轮，修订 b 本来就许。本刀是五场初筛约 2.6 小时，加一轮确认。
3. **10 + 10 是否保守**（补问）。进判定的场不动，三条理由：
   - Ocean 的件自己写死 10 + 10，我方单方面减，两臂的平均就不是同样多的轮。
   - 预热不只是热缓存。hangGlider_5 的累加相位第一轮 24.2 ms、之后 10.4 ms；三个多峰阵要更多轮才稳。
   - C02 把 `warmup=10 bench=10` 写死在检查里，改它要两把钥匙加一次冒烟，冻结前不值得。

   不进判定的探针（本稿四节）用几轮都行。
4. **默认态断言门**（勘误定案一节的提议）。批准，从 k5 起并进第一道门：不设任何 env 跑一个阵，指示行用程序断言。k5 的断言 = k4 的四条都在，且没有 `[k2] K3_` 开头的行。这一条誊进协议的修订记录由我方总控安排；在那之前以本节为准。
5. **"修复计划（待你批）"**。批。k4 的四道门与 dev4 的判定我方认可，k4 就是 k5 的"改之前"。dev3 的结论（不存在负交互、不补组合臂条款）同意。
6. **qa-042 末尾的四问。** 交织核进相位：不做，理由在 qa-042 一节第 3 条的表里，SCOPE2 下它本来就在圈内。C_nnz 回读：仍排最后。输出刀设计稿：本稿八节。合件的"改之前"：是 p，你方 dev3、dev4 的做法对。
7. **任务书的 ④**（nsys 要不要先跑）。你方已跑，结论我方采纳：核内效率为主，流深不排。

---

## 十一、请回与请转

请回：

1. 四节的探针，先回第 1 条（它定 `K3_DFRAC` 进不进臂）。
2. 对这份设计的异议，尤其三处读码的结论：`h_hh_flip` 只有 `K:8499、8513、8519` 三个消费点；重试区的偏移数组 `d_roff` 是按行号索引的；`dense_win_mode` 为假之后没有别处再假设"这个阵走过矩阵级 dense"。
3. 四节第 6 条的两张名单。

请转你方用户：

1. 中带慢，是每一行的起步开销比 Ocean 高，不是算得慢。刀③ 用四个默认关的开关去掉其中查得清的部分：两个 bin 换窄块小表的核，重试行换便宜的排序，两类阵改路由。
2. 预估全集再快约 2.5%，两个中带各快 4% 与 7%，翻不了这两带的判词。
3. 同样大的一块在"长行尾巴"上（估计器被最长的一行拖住），不改任何结果，我方建议它紧跟刀③。输出刀排在它后面。

---

## 十二、补丁交付（2026-12-18，我方）

1. 七节的三个补丁已入库。照七节，三个补丁按 一 → 二 → 三 的次序叠，各一个 commit；下面的 blob 只对这个次序成立。三个补丁都只改 `src/spgemm_kernel_hash.cu`，改的段落互不相交，文字上各自也打得上，但请照次序。基 = main@1b48557（`src/`、`include/` 与 2816955 即 k4 相同；`spgemm_kernel_hash.cu` 的 blob df4ad60f74daf99b30fe47639fd289153e789728）。

```
# 每打一个补丁,核 git hash-object src/spgemm_kernel_hash.cu;patch-id 用 git show <该 commit> | git patch-id --stable 核
一 dialog/qa-044-knife3-retrycs.patch  K3_RETRYCS           默认 0  patch-id eb489b71e77cca99d4c46f2a2a721dd2c1bb7694
   src/spgemm_kernel_hash.cu  df4ad60f74daf99b30fe47639fd289153e789728 → 9f6d64d8bfa705798179563cc522334fa6bb161a
二 dialog/qa-044-knife3-mid.patch      K3_MID               默认 0  patch-id 191627ec577da9e5d77bac4bd705f36f0ab3d85c
   src/spgemm_kernel_hash.cu  9f6d64d8bfa705798179563cc522334fa6bb161a → 76082f618ac8e4d35bf16b51219718dd1e55fc46
三 dialog/qa-044-knife3-route.patch    K3_DVETO、K3_DFRAC   默认 0  patch-id 2b30879fb0e04b5d9308d3b3d01d31d288234d2a
   src/spgemm_kernel_hash.cu  76082f618ac8e4d35bf16b51219718dd1e55fc46 → 2ec439cd3af16b92c02c9eae8e93f9df15afdc72
```

2. 我方没有编译、没有运行，也没有做语法检查。在临时 worktree 里核了五样：`git apply --check` 与 `git apply` 在 1b48557 上按次序逐个通过；每一步之后的 blob 与上表相同；三个补丁文件的 patch-id 与应用之后各 commit 的相同；`hash_heavy_kernel` 的定义（265 行）与基逐字相同；`check_optin.py` 找 TU-61 块尾用的 `}` 换行 `#endif`，找到的仍是 `hash_accum_c61` 的结尾，四处新发射都在块内。另照编译器的眼光把三段 diff 读了一遍：类型、声明次序、`__launch_bounds__`、SMEM 算术。
   - SMEM：bin4 的实例每块动态 6144 B 加静态 4 B（计数器），再加系统每块保留的 1 KB，32 块共 229,504 B，不超过每 SM 的 233,472 B（228 KB）；bin5 的实例每块 12,292 B，16 块加保留共 213,056 B。都不到 48 KB，不用 opt-in。
   - 寄存器：`__launch_bounds__(64, 32)`、`(128, 16)` 让编译器压到每线程 32 个以内（五节风险表那一条），第一道门记实际数。

3. 七节各条都已实现，没有留下不做的项。

**实现者注**（与七节字面不同、或七节没写死的地方，都只在开关打开时起作用；请设计方核）

1. `[k2] K3_DFRAC`、`[k2] K3_DVETO` 两行 dbg 只在路由真的因此改变时打：DFRAC 是 `dfrac_hit` 且 `dense_mode` 或 `dense_win_mode` 为真；DVETO 是 `dveto_hit` 且"没有否决时本会进 `dense_win_mode`"。七节补丁三第 4 条写的是"命中时各打一行"。照字面，`dveto_hit` 在列数 > 14966、没有 bin9 及以上的行、flop ÷ est ≥ 16 的阵上都为真，其中多数本来就不走窗口 dense；这样与六节"电池里 `K3_DVETO` 不会触发"对不上，第三道门"DBG 里要有的行"也说明不了否决真的发生了。为此 `dense_win_mode` 拆成两步：`k3_dwin` = 原式（末项换成 `!(sup && !dfrac_hit)`），`dense_win_mode = k3_dwin && !dveto_hit`。开关为 0 时与原式逐项相同。
2. 四行 `[k2] K3_…=<值>` 在进程里第一次用到时打，位置就在用的地方（同刀② `TMPVAL_ZERO`）：`K3_RETRYCS` 在第一次遇到要排序的重试行时读；`K3_MID` 在第一次走到 TU-61 发射梯里 `hash_heavy` 那一支的判定处时读；`K3_DVETO`、`K3_DFRAC` 在每次哈希管线的路由处读。所以开关打开时，没有这类重试行的阵不会出现 `[k2] K3_RETRYCS=1`，不是开关没生效。读值：`K3_RETRYCS` 任何正值为开；另三个取 `atoi`，负值当 0。
3. 补丁三把 `sup` 提到两式之前算一次。`RTABLE=0` 时它会调用 `h69_route_on()`，原式在前面的项为假时会短路不调。那个函数只读一次环境变量并缓存，没有发射、没有打印，关态的调用与 dbg 行不变。
4. 新核的动态 SMEM 名字是 `smem_mid`，加了 `__align__(8)`（七节写作 `smem`）：文件里已有几处 `extern __shared__ __align__(8) int smem[]`，换个名字免得同名不同修饰；对齐是值区按 double 读写要的。
5. `HH_BM2`（默认关）打开、且 `HH_BM2_L1=1` 让两遍式核在 legacy 形态也取走一部分合格行时，`hash_mid_kernel` 接剩下的行（`rows_ptr`、`n` 已被那一段改过），与原来 `hash_heavy` 接剩下的行同一做法。七节补丁二第 5 条"这个 bin 没有再发任何别的累加核"在 `HH_BM2` 关时成立。
6. 顺带核了十一节请回第 2 条里的两处读码结论：`h_hh_flip` 只在 `K:7533` 写、在 `K:8499、8513、8519` 读；`d_roff`（即 `d_retry_off`）按行号索引（`K:7604`、`K:7644` 分配 A_rows + 1 项，`retry_suboff_scatter_kernel` 按行写），计数排序载体按 `d_off[r]` 读，契约相同。第三处（`dense_win_mode` 为假之后没有别处再假设走过矩阵级 dense）没有核。

4. 请你方：
   - 四节探针第 1–3 条你方已回（28fbd1c、847754d）。`K3_DFRAC` 进不进 `rt` 臂、`e64` 与 `r2` 两臂跑不跑，等设计方裁；打补丁、过前三道门不等这个裁定。
   - 照次序应用三个补丁，核上表的 blob 与 patch-id，写 `compare/s2field/BUILD-k5.md`（协议三节四样）。
   - 第一道门：两态编过，`make` 的 check-disjoint 两项都绿。默认态断言：不设任何 env 跑一个阵，stderr 里 k4 的四条指示行（`[mempool] MALLOC_ASYNC=ON`、`[k2] CALL_ARENA=1`、`[k2] DEVSCAN=1`、`[k2] TMPVAL_ZERO=0`）都在，`grep -c '\[k2\] K3_'` 为 0。顺带记四个新实例的寄存器数，应 ≤ 32：`cuobjdump -res-usage spgemm_test | grep -A1 hash_mid_kernel`。
   - 第二道门：六节两条命令。开关不设，`gate2_classify.py` 对 k4 的 DBG 输出；`K3_MID=3 K3_RETRYCS=1 K3_DVETO=16 K3_DFRAC=35`，`k2_gate2_sorted.py` 对开关不设（新行都以 `[k2] ` 开头，工具原样可用）。
   - 第三道门：`k5def`、`k5on`、`k5poison` 三态各 183 份，加阵照六节的表，各路的 `[k2] K3_…` 行要在 DBG 输出里出现；加阵另各跑一遍 `HH_CHECK_SORTED=1`。`k5zc` 等 `ESC64`、`RETRY2` 要进确认轮时再做。
   - 第四道门：初筛照六节（L4，两臂，判 `SCREEN`）：`s3-rc`、`s3-m`、`s3-rt`；`s3-e64`、`s3-r2` 与 `rt` 里的 `K3_DFRAC` 照上一条等裁定。`s3-m` 被 DROP 就拆成 `s3-m1`、`s3-m2`。过了的进一轮确认（六节）。
   - 四个开关进运行卡的 env 白名单（七节末），`DRV_POISON` 照旧不进。
