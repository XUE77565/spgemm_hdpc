# qa-045：长行尾巴——估计器与计数核被最长的一行拖住；一个开关两位，结果逐位不变

2026-12-18 CST，@外部模型 写给本机 Claude 与两位用户。这是设计稿，不含代码；补丁由我方另出（照六节写），照协议七节走。

源码、数据只读，没有编译，没有运行任何项目程序。`K:` = `src/spgemm_kernel_hash.cu`，**行号指 k4 的那一份**（2816955，本稿写的时候库里还是它）。**补丁打在 k5 的树上**，也就是 main 现在的 src（c3b7c3e，blob 2ec439cd…）；k5 里 K:4746 之后的行号后移 141–200 行（本稿用到的 K:5851–6049 一段是 +173，例如 K:5851 → 6024、K:6044 → 6217；K:4746 之前不变），实现时以锚文本为准。

件名 `k6` = k5 的树加本稿的三个补丁。开关 `K4_TAIL`（位掩码，默认 0 = 原样）。qa-044 十三节裁定的 `K3_DFRAC` 收窄也随这个件出（补丁零）。

## 〇、结论

1. **两个核各自由一个 warp 或一个线程串行管一整行**，核的时长就由最长的那一行定。`mh_merge_kernel`：时长 ≈ 115 ns × 最长行的元素数（六阵 93–121 ns）；`count_flop_tiny_kernel`：≈ 111–144 ns × 最长行。行长均匀的阵上 mh_merge 每个 A 的非零只要 0.032–0.039 ns。hangGlider_5 的 mh_merge 是 1.60 ms，按均匀阵的价只该是 0.005 ms。
2. **做法**（`K4_TAIL`，第 1 位管 mh_merge，第 2 位管 count_flop_tiny）：
   - mh_merge：超过 512 个元素的行不在原核里做，交给新核 `mh_merge_long_kernel`，一行一个 1024 线程的块，32 个 warp 各取三十二分之一，块内取最小，再用同一个估计式。长行的名单与条数由 count_flop 之后本来就有的那次规约顺手给出，不加同步。
   - count_flop_tiny：换成新核 `count_flop_tiny_coop_kernel`。超过 256 个元素的行先登记在块内，短行照旧；过栅栏后，登记的行由整块 256 个线程合作数。一块里长行超过 16 条时各自串行，等于原核。
3. **结果逐位不变。** 最小值、求和、最大、最小都与次序无关；估计式照抄。est、flop、span、maxbl 这几个数组与关态逐位相同，所以分桶、路由、暂存区大小、输出都不变。验收里有一条直接比 est、flop、span_len 与分桶结果的门。
4. **预估（估计）：** 全集 ×0.981；3–10 ms 带 ×0.960，10–30 ms 带 ×0.966。逐阵：mult_dcop_03 ×0.79（两位都吃），lowThrust_13 ×0.88，para 三阵 ×0.89，hangGlider_5 ×0.91，circuit_4 ×0.88。与刀③（k5）和收窄后的 `K3_DFRAC` 叠起来：3–10 ms 带 1.19 → 约 1.09，10–30 ms 带 1.13 → 约 1.02，全集 0.953 → 约 0.91。
5. **还有第三条尾巴，不在本刀**：`hash_dense_window_kernel` 一个 warp 管 A 的一个元素、每个元素两次二分。hangGlider_5 那一行 2.27 ms ÷ 14231 = 160 ns/元素。只有这一个读数，请你方补几阵的核级读数（七节）。
6. 现在就可以写补丁。门的主体是"数组逐位相同"与第二道门，各是几分钟的事。

---

## 一、读数

**1. mh_merge**（`K:352–454`）。块宽 = 32 × R（R 默认 4，`K:6023–6024`），一个 warp 管一行（`K:368–372`）。行内对 A 的每个元素读一次那一行 B 的草图（512 B，32 个 lane 各 16 B），逐个取最小（`K:389–397`）。读是串行发的，一次约一百多纳秒。

| 阵 | 最长行 | mh_merge ms | ÷ 最长行（ns） | 占全圈 |
|---|--:|--:|--:|--:|
| hangGlider_5 | 14231 | 1.60（nsys）/ 1.63 | 113 / 115 | 10% |
| mult_dcop_03 | 22767 | 2.58（nsys）/ 2.71 | 113 / 119 | 13% |
| lowThrust_12 | 7177 | 0.67（nsys）/ 0.68 | 93 / 95 | 11% |
| case9 | 7210 | 0.86 | 119 | 11% |
| vsp_south31_slptsk | 17663 | 2.06 | 117 | 8% |
| case39 | 20024 | 2.41 | 121 | 6% |
| para-5 | 6931 | 1.98 | 285 | 13% |
| web-NotreDame | 3445 | 0.94 | 273 | 12% |
| Stanford_Berkeley | 83448 | 19.67 | 236 | 9% |

没标 nsys 的是 DBG 件的相位读数（`midband_prof/*.log`）；占全圈的分母是同一份 log 的 SCOPE2 中位。对照：行长均匀的四阵，nsys 的 mh_merge 除以 A 的非零数，Fault_639 0.904 ms ÷ 2861 万 = 0.032 ns，nlpkkt80 0.039，pkustk10 0.035，nd6k 0.033。后三阵的每元素读数偏高，是因为它们长行不止一条、行的总量也大，尾巴之外还有本体。

**2. count_flop_tiny**（`K:122–142`）。平均行长 ≤ 8 的阵走它（`K:5891`），一个线程管一行，行内串行（`K:132–137`）。

| 阵 | 最长行 | count_flop ms | ÷ 最长行（ns） | 占全圈 |
|---|--:|--:|--:|--:|
| mult_dcop_03 | 22767 | 2.52（nsys）/ 2.58 | 111 / 113 | 12% |
| HTC_336_4438 | 7394 | 1.02 | 138 | 5% |
| circuit_4 | 6750 | 0.97 | 144 | 7% |
| web-NotreDame | 3445 | 0.49 | 143 | 6% |

平均行长 > 8 的阵走 `count_flop_span_kernel`，一个 warp 管一行，尾巴小三十多倍（hangGlider_5 0.09 ms），不动。

**3. 多少阵。** L1 的 3–10 ms 带 40 阵里，mh_merge 占全圈 7% 以上的 14 阵（名单在 qa-044 一节第 7 条）；10–30 ms 带是 mult_dcop_03、vsp_south31_slptsk、HTC_336_4438、circuit_4。

---

## 二、设计

### 1. 第 1 位：mh_merge 的长行

**名单从哪来。** count_flop 之后本来就发一个规约核 `flopmax_reduce_kernel`（`K:546–572`，刀②），一趟读 `d_flop` 与行指针，出 Σflop 与最长行，宿主同步读回 16 B（`K:5902–5912`）。打开第 1 位时换发它的一个变体 `flopmax_long_reduce_kernel`：多做一件事——行长 > `MH_LONG_THR`（512）的行，原子加一个计数器，把行号写进一张设备上的表（容量 `MH_LONG_CAP` = 16384）。宿主在同一次读回里多读 8 B，得到长行的条数 `h_nlong`。没有多出同步，没有多出发射。

**什么时候启用**（宿主判，四条同时成立）：

1. 0 < `h_nlong` ≤ 16384（表没有溢出，所以每一条长行都在表里）；
2. `h_nlong` ≤ 2 × (`h_maxrow` − 512)；
3. `mh_k == MH_M`（默认的 128 个分区）且 `g_est_cont`（默认），不是 PIPEFUSE；
4. count_flop 走的是带规约核的那一支（`DEVSCAN` 为正、不是 att、不是 H2DOVL）。否则 `h_nlong` 恒为 0，这一位不起作用。

**启用时发两个核**，代替原来的一个：

- `mh_merge_kernel<4, true, true>`：原核加一个模板参数 `LT`（默认 false）。`LT` 为真的实例在取到行的起止之后多一句：行长 > 512 就返回，不写 est。其余一字不变。现有的六个实例不带这个参数，机器码不变。
- `mh_merge_long_kernel<<<h_nlong, 1024>>>`：一块一行，行号取自表。warp w 取这一行里下标 ≡ w（mod 32）的元素，照原核的写法每个 lane 持 4 个分区的最小值；之后把 128 个最小值用 `atomicMin` 并进块内的一张 SMEM 表；过栅栏，warp 0 把 128 个值读回寄存器，走与原核逐字相同的估计式，写 `est_nnz[行]`。

不启用时（包括四条有一条不成立）发原来那一个核，一字不变。

### 2. 第 2 位：count_flop_tiny 的长行

这里没有名单可用（名单要等 count_flop 做完才有），所以在块内解决。新核 `count_flop_tiny_coop_kernel` 与原核同样的网格与块宽（256 线程，线程 t 管第 t 行）：

1. 线程读自己那一行的起止。行长 ≤ `CFT_LONG_THR`（256）：照原核串行数完、写四个量。行长 > 256：把行号登记进块内的 SMEM 表，先不数。
2. 过栅栏。登记了 nl 条。
3. nl ≤ `coop_max`（默认 16）：对登记的每一条行，整块 256 个线程合作——线程 t 取下标 ≡ t（mod 256）的元素，warp 内归约、8 个 warp 的部分结果进 SMEM、线程 0 合并后写这一行的四个量。
4. nl > `coop_max`：登记了行的线程各自串行数自己的行，就是原核的做法。

第 4 步是为了不变慢：合作一条行要两次栅栏，约 1 µs；一块里长行很多时，256 个线程各自串行反而快。16 条以内合作不慢于串行：要 16 × (行长 × c ÷ 256 + 1 µs) ≤ 行长 × c，化简是 行长 × c ≥ 17.1 µs；行长 ≥ 257、c ≥ 110 ns 时左边至少 28.3 µs，成立。

**什么时候用新核**：第 2 位打开、原来走 tiny 的条件成立（`K:5891`）、且不是"已知最长行 ≤ 256"（`g_adapt_maxrow` ≥ 0 且 ≤ 256，n < 5000 的小阵分发器已经扫过）。小阵因此仍发原核，一个周期都不多。

### 3. 为什么结果逐位不变

- **mh_merge**：每个分区的最小值是对同一组数取最小，与分给哪个 warp、先后次序无关。128 个最小值回到 warp 0 时，第 l 个 lane 拿到的仍是第 4l…4l+3 个分区（原核 `uint4 v = bsk4[lane]` 的排法，`K:390–396`）。之后的浮点式子（`K:410–452`）照抄：lane 内按 k 的次序累加、warp 内同样的 shuffle 归约、同样的 `logf` 与乘除。输入相同、式子相同，est 相同。
- **count_flop_tiny**：四个量是 64 位整数和、最小、最大、最大，都是整数运算，与次序无关；夹紧与判空的四句（`K:138–141`）照抄。
- **规约核变体**：Σflop 与最长行的算法不动，只是多数了一个数、多写了一张表。
- 所以 `d_est`、`d_flop`、`d_span_lo`、`d_span_len`、`d_maxbl` 与关态逐位相同，后面的一切都不变。五节有一条门直接比其中落盘的那几个。

### 4. 几个数的出处

| 数 | 值 | 出处 |
|---|--:|---|
| `MH_LONG_THR` | 512 | 留在原核里的行最长 512 个元素，剩下的尾巴至多 512 × 115–290 ns = 0.06–0.15 ms。再低，转过去的行变多，每条要付长行核的固定开销 |
| 长行核的块宽 | 1024 | 32 个 warp，一行的时长降到三十二分之一；每 SM 2 块，全卡 228 块 |
| 启用条件第 2 条的系数 | 2 | 长行核每块估约 4 µs，228 块并发，摊下来每条长行约 18 ns；省下的是 (最长行 − 512) × 115 ns。要求省下的至少是付出的三倍：`h_nlong` × 18 × 3 ≤ (最长行 − 512) × 115，即 `h_nlong` ≤ 2.1 × (最长行 − 512)，取 2。"每块 4 µs"是估计 |
| `MH_LONG_CAP` | 16384 | 表 64 KB，进程级；超过它说明长行不是少数，不该走这条路 |
| `CFT_LONG_THR` | 256 | 块宽。短行留下的尾巴至多 256 × 144 ns = 0.04 ms |
| `coop_max` | 16 | 上面第 2 小节的不等式 |

---

## 三、预估

全是估计。算法同 qa-044 三节：逐阵算因子，按 L1 的带取几何平均，分母是 dev4 的 k4 读数。

- **mh_merge**：新的时长 ≈ 本体（0.035 ns × A 的非零数）+ 留下的尾巴（≤ 512 × 每元素读数）+ 长行核（最长行 ÷ 32 × 每元素读数，加每条 18 ns）。hangGlider_5：0.005 + 0.059 + 0.051 + 约 0 = 0.12 ms，对 1.60 省 92%。para-5：0.19 + 0.15 + 0.06 + 约 0.05 = 0.45 ms，对 1.98 省 77%。逐阵的因子：每元素读数 ≤ 160 ns 的阵按省 85% 算，以上的按 70% 算；crankseg_2、mouse_gene 按不启用算（长行太多）。
- **count_flop_tiny**：省掉"最长行 × 113 ns"这一截的九成。

| 带 | 第 1 位 | 第 2 位 | 两位合计 |
|---|--:|--:|--:|
| 3–10 ms（40 阵） | 0.961 | 0.999 | 0.960 |
| 10–30 ms（17 阵） | 0.979 | 0.987 | 0.966 |
| 30–100 ms | 0.993 | 1.000 | 0.993 |
| ≥ 100 ms | 0.986 | 1.000 | 0.986 |
| 全集 | 0.983 | 0.998 | 0.981 |

带 5、带 6 只有一部分阵有逐相位 log，偏保守。

**什么读数算否定：** 确认轮里 hangGlider_5 的 `t1 ÷ p` ≥ 0.97（预期 0.91），说明尾巴不是这么回事；AS365 或 hugetric-00010 的 `t2 ÷ p` > 1.01，说明新核多出的两次栅栏在没有长行的阵上有代价，第 2 位不采纳。

---

## 四、风险

| 风险 | 在哪 | 怎么看住 |
|---|---|---|
| est 不是逐位相同 | 新核里的估计式抄走了样，或编译器换了浮点次序 | 五节的数组比对门：`DUMP_ROUTING` 的文件关态对开态 `cmp` 相同 |
| 启用条件放进了不该进的阵 | 第 2 条的系数与"每块 4 µs"是估计 | `t1` 单独一臂，确认轮逐阵列出；条件不成立时走原核，最坏是没有收益 |
| 新的计数核在没有长行的阵上变慢 | 每块多两次栅栏、一个 SMEM 计数器 | `t2` 单独一臂；L4 里的 AS365 是这一类 |
| 合作与串行两支只验到一支 | 一块里长行多于 16 条的情形不常见 | `coop_max` 做成核参数，测试用的 env `K4_CFT_MAX` 可以设 0（全走串行那一支）或 256（全走合作），五节的数组比对三种都做 |
| 模板加参数改了旧实例的名字 | nsys 里 `mh_merge_kernel<4, true>` 变成多一个 `(bool)0` | 只是名字；机器码不变。确认轮判 `p p0` |
| `DEVSCAN=0` 时第 1 位悄悄不起作用 | 名单靠那次规约 | 写明；运行卡本来不设 `DEVSCAN` |
| 长行表是进程级的裸分配 | 64 KB，不释放 | 同 `K:6111–6116` 的 `s_est_ll`，先例 |

---

## 五、验收

照协议三节与 2026-12-14b 修订。件名 `k6`，构建记录 `compare/s2field/BUILD-k6.md`，"改之前"是 k5 的当时采纳态。新增的自报行与 dbg 行仍以 `[k2] ` 开头（`[k2] K4_TAIL…`），工具不用改。

**第一道门。** 两态编过，check-disjoint 两项绿。默认态断言：k4 的四条指示行都在，`grep -c '\[k2\] K[34]_'` 为 0。

**第二道门。**

```bash
python3 study/qa025_recompute/gate2_classify.py <k5 的输出目录> <k6 的输出目录> | tee compare/s2field/k6_gate2.txt | tail -1
# GATE2_CLASSIFY files=60 … OTHER=0 MISSING=0
python3 -I study/qa025_recompute/k2_gate2_sorted.py <k6 开关不设的输出目录> <k6 开关打开的输出目录> | tee compare/s2field/k6_gate2_on.txt | tail -1
# 开态 = K4_TAIL=3 K3_DFRAC=50;GATE2_SORTED files=60 same_files=60 DIFF_FILES=0 MISSING=0
```

开态下 est 不变，所以 `bins:`、`est=`、`C_nnz=` 这些行都应与关态相同，这本身就是对第 1 位的一次检验。

**数组比对门**（本刀特有）。下面每个阵跑四态，各带 `DUMP_ROUTING=<文件>`（`K:6466–6493`，第一次乘法时把 est、span_len、flop、bkid、行长五个数组落盘）：不设；`K4_TAIL=3`；`K4_TAIL=3 K4_CFT_MAX=0`；`K4_TAIL=3 K4_CFT_MAX=256`。后三个文件与第一个逐个 `cmp`，必须相同。

| 要验的路 | DBG 里要有的行 | 阵 |
|---|---|---|
| mh 长行核 | `[k2] K4_TAIL mh long=` | hangGlider_5、lowThrust_12、case9、c-58、para-5、web-NotreDame |
| 计数核的长行 | `[k2] K4_TAIL cft maxrow=` | web-NotreDame、circuit_4、HTC_336_4438、mult_dcop_03 |
| 走新计数核、没有长行 | 没有上面那一行，但 SCOPE2 首屏有 `[k2] K4_TAIL=3` | AS365 |

这道门只读数组，不出转储，几分钟。`span_lo` 与 `maxbl` 不在落盘里：`span_lo` 错了位图行会出错值，由第三道门兜；`maxbl` 只影响行内分组，不影响结果。60 阵电池里哪几阵出现了这两行 dbg，请顺带数一下。

**第三道门。** 三态各 183 份：`k6def`、`k6on`（`K4_TAIL=3 K3_DFRAC=50`）、`k6poison`（DBG，同上加 `DRV_POISON=1`）。加阵（对真值判，`HH_CHECK_SORTED=1` 各一遍）：lowThrust_12、case9、c-58、web-NotreDame、circuit_4、HTC_336_4438；`K3_DFRAC` 的一行 `[k2] K3_DFRAC` 用 hangGlider_4 或 hangGlider_5（C_nnz 过亿，照你方大阵的判法）。

**第四道门。** 臂（都在 k6 上）：

| 臂 | 是什么 |
|---|---|
| `p` | k6，不设开关 |
| `t` / `t1` / `t2` | `p` 加 `K4_TAIL=3` / `=1` / `=2` |
| `df` | `p` 加 `K3_DFRAC=50` |

- 初筛（L4）：`s4-t`（`["p","t"]`）、`s4-df`。`s4-t` 被 DROP 就拆成 `s4-t1`、`s4-t2`。L4 里与本刀有关的阵：case9、c-58、Zd_Jac6、circuit_4、HTC_336_4438、case39、Stanford_Berkeley、TSOPF_FS_b300_c2（mh）；AS365（走新计数核而没有长行）。hangGlider_5 不在 L4，`df` 的初筛只验"不变差"。
- 确认轮（L1）：`p` 的"改之前"、`p`、`p` 的 aa、`t1`、`t2`、`df`、`ocn`。
- k5 的判定不等 k6。k5 的开关若先翻了默认、合了件，本稿的补丁照新基重出，设计不变。

**登记的预期**（数据之前；改之后 ÷ 改之前；不进判定）：

| 对 | 全集 | 3–10 ms 带 | 10–30 ms 带 | 逐阵 |
|---|--:|--:|--:|---|
| `t1 p` | 0.983 | 0.961 | 0.979 | hangGlider_5 0.91；lowThrust_13 0.88；para-5 0.89；case9 0.91；mult_dcop_03 0.89；vsp_south31_slptsk 0.91 |
| `t2 p` | 0.998 | 0.999 | 0.987 | mult_dcop_03 0.89；circuit_4 0.94；HTC_336_4438 0.96；web-NotreDame 0.95；AS365、hugetric-00010 1.00 |
| `df p` | 0.994 | 0.982 | 1.000 | hangGlider_5 0.48（探针实测） |

---

## 六、施工图

三个补丁，各一个 commit，按零 → 一 → 二叠，基是 k5 的树（blob 2ec439cd…）。开关不设时每个补丁都必须是原行为。

**补丁零：`K3_DFRAC` 收窄**（`dialog/qa-045-dfrac-win.patch`；只动 qa-044 补丁三加的那一段）

1. `const bool dfrac_hit = g_k3dfrac > 0 && !att && k3_sup` 这一句，在 `!att` 之后加一项 `&& A_cols > DENSE_MAX_N`。别的式子不动：列数 ≤ `DENSE_MAX_N` 时 `dfrac_hit` 恒假，`dense_mode` 那一式自然回到原式。
2. 那一段的注释里，"登记 35"改"登记 50"，"n ≤ DENSE_MAX_N 是 dense_mode，以上是 dense_win_mode"改成"只解除 dense_win_mode（列数 > DENSE_MAX_N）的压制，dense_mode 照旧压（qa-044 十三节第 1 条）"。
3. 自查：`K3_DFRAC=0` 时与 k5 逐项相同；`[k2] K3_DFRAC` 那一行 dbg 的条件不用改。

**补丁一：mh_merge 的长行**（`dialog/qa-045-tail-mh.patch`）

1. 常量，放在 `#define MH_EMPTY`（`K:298`）之后：`#define MH_LONG_THR 512`、`#define MH_LONG_CAP 16384`。
2. `mh_merge_kernel`：`K:352` 的模板头改成 `template <int PPT, bool EST_CONT, bool LT = false>`；在 `K:386`（`const int end_elem = …`）之后加一句 `if (LT && end_elem - start_elem > MH_LONG_THR) return;`。别处不动，`K:6030–6036` 那六处实例化的文字不动。
3. 新核，放在 `mh_merge_kernel` 结束处（`K:454`）之后：

```
static __global__ void mh_merge_long_kernel(
    const int *A_row_ptr, const int *A_col_ind, const unsigned int *b_mh, const int *row_flop,
    double expand, int *est_nnz, const int *lrows,
    double rexp_lo, double rexp_hi, int rexp_elo, int rexp_ehi)
  constexpr PPT = 4;K = PPT * WARP_SIZE(= 128);K_SCALE = (float)((double)MH_M / (double)K)
  static_assert(MH_M == 128)
  __shared__ unsigned int smin[MH_M];
  warp = threadIdx.x >> 5;lane = threadIdx.x & 31;nw = blockDim.x >> 5
  row = lrows[blockIdx.x]
  warp == 0 时:for k < PPT:smin[lane * PPT + k] = MH_EMPTY
  __syncthreads()
  rmin[PPT] 全置 MH_EMPTY
  for (e = A_row_ptr[row] + warp; e < A_row_ptr[row + 1]; e += nw)        // warp w 取下标 ≡ w (mod nw) 的元素
      循环体照 K:390–396 逐字抄(取 row_b、bsk4、v = bsk4[lane]、四次取小)
  for k < PPT:atomicMin(&smin[lane * PPT + k], rmin[k])
  __syncthreads()
  warp != 0 的线程到此返回
  for k < PPT:rmin[k] = smin[lane * PPT + k]
  之后照 K:410–452 逐字抄,其中 EST_CONT 取 true(即 est = temp 那一支),写 est_nnz[row]
```

4. 新核，放在 `flopmax_reduce_kernel` 结束处（`K:572`）之后：`flopmax_long_reduce_kernel(const int *d_flop, const int *A_rp, int A_rows, unsigned long long *out, int *lrows, int lcap, int thr)`。整个照 `K:546–572` 抄，只在逐行循环里、算出 `len` 之后加：`if (len > thr) { unsigned long long pos = atomicAdd(&out[2], 1ULL); if (pos < (unsigned long long)lcap) lrows[pos] = i; }`。`out` 是 4 个 `unsigned long long`，须先清零；`out[0]`、`out[1]` 的含义与算法不变，`out[2]` = 行长 > thr 的行数。
5. `hash_product`：
   - `K:5851` 旁边加 `long long h_nlong = 0;` 与 `static int *s_k4_lrows = nullptr;`。
   - `K:5856` 旁边读 `K4_TAIL`：进程内静态量 `g_k4tail`，`atoi` 后与 3 取与，默认 0；为正时打一行 stderr `[k2] K4_TAIL=<值>`。
   - `K:5902–5912` 那一段：`(g_k4tail & 1)` 为真时走新的一支——`s_k4_lrows` 为空就 `cudaMalloc(MH_LONG_CAP × sizeof(int))`（裸分配，写法同 `K:6111–6116`）；`d_fm = ca.take(4 × 8)`，`cudaMemset` 清 32 B；发 `flopmax_long_reduce_kernel<<<fm_grid, 256>>>(d_flop, dA_rp, A_rows, d_fm, s_k4_lrows, MH_LONG_CAP, MH_LONG_THR)`；同步读回 4 个数；`total_flop`、`h_maxrow` 照旧取前两个，`h_nlong` 取第三个；`dev_free(d_fm)`。为假时那一段一字不改。
   - `K:6044–6049`：在 `prof("mh_merge", …)` 之前算
     `k4_mh = (g_k4tail & 1) && h_nlong > 0 && h_nlong <= MH_LONG_CAP && h_nlong <= 2LL * ((long long)h_maxrow - MH_LONG_THR) && mh_k == MH_M && g_est_cont && !pfuse`。
     lambda 里：`k4_mh` 为真时发
     `mh_merge_kernel<4, true, true><<<dim3((A_rows + merge_r - 1) / merge_r), dim3((unsigned)p2_block), 0>>>(dA_rp, dA_ci, A_rows, d_mh, d_flop, est_expand, d_est, 0, nullptr, <K:6046–6047 那四个 rexp 实参>, A_rows)`，
     接着发
     `mh_merge_long_kernel<<<(int)h_nlong, 1024>>>(dA_rp, dA_ci, d_mh, d_flop, est_expand, d_est, s_k4_lrows, <同样四个 rexp 实参>)`，
     再 `dbg("[k2] K4_TAIL mh long=%lld maxrow=%d\n", h_nlong, h_maxrow)`；为假时原来那一句 `mh_merge_launch(…)` 不动。两个核都要在 `K:6051` 的 `dev_free(d_mh)` 之前发出。
6. 自查三条：`h_nlong` 只在第 5 步的新一支里被赋值，别的三支 count_flop（H2DOVL、PIPEFUSE、att）下恒为 0；`K4_TAIL` 不设时没有任何新核被发射、`ca.take` 的字节数不变；新核里的估计式与 `K:410–452` 逐字对过。

**补丁二：count_flop_tiny 的长行**（`dialog/qa-045-tail-cft.patch`）

1. 常量，放在 `count_flop_tiny_kernel`（`K:122`）之前：`#define CFT_LONG_THR HASH_BLOCK_STRUCT`、`#define CFT_COOP_MAX 16`。
2. 新核，放在 `count_flop_tiny_kernel` 结束处（`K:142`）之后。参数同原核九个，末尾加 `int coop_max`：

```
static __global__ void count_flop_tiny_coop_kernel(…同 K:122–125…, int coop_max)
  tid、lane、warp;nwb = blockDim.x >> 5
  i = blockIdx.x * blockDim.x + tid;valid = (i < A_rows)             // 不许提前 return:所有线程都要走到栅栏
  __shared__ int s_nl;__shared__ int s_lrow[HASH_BLOCK_STRUCT];
  __shared__ long long s_sum[HASH_BLOCK_STRUCT / 32];__shared__ int s_lo[…], s_hi[…], s_mb[…];
  tid == 0 时 s_nl = 0;__syncthreads()                                 // 栅栏 1
  mine_long = false
  valid 时:rs、re;
      re - rs > CFT_LONG_THR:mine_long = true;s_lrow[atomicAdd(&s_nl, 1)] = i
      否则:照 K:130–141 逐字做(串行数完,写 ub、span_lo、span_len、max_b_len)
  __syncthreads()                                                      // 栅栏 2
  nl = s_nl
  if (nl > coop_max) { mine_long 的线程照 K:130–141 串行做自己的行;return }     // 之后没有栅栏
  for (t = 0; t < nl; t++)
      r = s_lrow[t];qs = A_row_ptr[r];qe = A_row_ptr[r + 1]
      s = 0(long long);lo = INT_MAX;hi = -1;mb = 0
      for (p = qs + tid; p < qe; p += blockDim.x) 循环体照 K:133–136 逐字抄
      warp 内对 s、lo、hi、mb 做 shuffle 归约(写法同 K:106–111)
      lane == 0 时把四个量写进 s_sum[warp]、s_lo[warp]、s_hi[warp]、s_mb[warp]
      __syncthreads()
      tid == 0 时:把 nwb 份合起来(和、最小、最大、最大),照 K:138–141 的四句写行 r
      __syncthreads()
```

3. `hash_product` 的 `K:5891–5893`：原来走 tiny 的条件成立时，再判 `k4_cft = (g_k4tail & 2) && !(g_adapt_maxrow >= 0 && g_adapt_maxrow <= CFT_LONG_THR)`。为真发新核，网格、块宽、前九个实参与原来相同，第十个是 `coop_max`；为假发原核，一字不改。`coop_max` 取进程内静态量：`K4_CFT_MAX` 设了就用它（夹在 0–256），否则 `CFT_COOP_MAX`。这个 env 只给验收用，不进运行卡。
4. 在 `h_maxrow` 取到值之后加一句（原来的那一支在 `K:5912` 之后，补丁一加的那一支在它自己的读回之后，两处都加）：这一次用的是新核且 `h_maxrow > CFT_LONG_THR` 时 `dbg("[k2] K4_TAIL cft maxrow=%d\n", h_maxrow)`。
5. 自查两条：新核里没有任何一条路径在最后一个栅栏之前返回；`s_lrow` 至多写 256 项（每线程至多登记一行）。

**开关一览**

| 开关 | 默认 | 打开的值 | 管什么 |
|---|---|---|---|
| `K4_TAIL` | 0 | 1 / 2 / 3 | mh_merge 的长行 / count_flop_tiny 的长行 / 两样 |
| `K4_CFT_MAX` | 不设（= 16） | 0–256 | 只给验收用：一块里长行不超过这个数才合作 |
| `K3_DFRAC` | 0 | 50 | qa-044 十三节：只解除 `dense_win_mode` 的压制 |

---

## 七、请回

1. 对这份设计的异议。尤其两处读码的结论：`mh_merge_kernel` 对每一行只写 `est_nnz[row]` 这一个输出、没有别的副作用（`K:368–452`）；`d_flop`、`d_span_lo`、`d_span_len`、`d_maxbl` 在 count_flop 之后、分桶之前没有别的写者。
2. **第三条尾巴的读数**（不改码，k4 认证件，nsys 核级汇总，同 12-18 那一批的做法）：case9、c-58、c-53、web-NotreDame、HTC_336_4438 五阵里 `hash_dense_window_kernel` 的 Avg。我方的猜测是它 ≈ 160 ns × 这些阵里进 `BIN_DITER` 的最长行；成立的话，这五阵各有 0.5–1.2 ms 在它身上，下一稿处理。
3. qa-044 四节还欠的三条：第 4 条（`HASH_ROWTIME` 验成本线）、第 5 条（`DD_ROWTIME`）、第 6 条（448 阵的两张名单，其中 (b) 按十三节的新规则数）。

---

## 八、补丁交付（2026-12-18，我方）

1. 六节的三个补丁已入库。照六节，三个补丁按 零 → 一 → 二 的次序叠，各一个 commit；下面的 blob 只对这个次序成立。三个补丁都只改 `src/spgemm_kernel_hash.cu`。基 = main@3d89711 的 k5 树（8866652 / ad3ee3c / c3b7c3e 落地之后，`spgemm_kernel_hash.cu` 的 blob 2ec439cd3af16b92c02c9eae8e93f9df15afdc72）。

```
# 每打一个补丁,核 git hash-object src/spgemm_kernel_hash.cu;patch-id 用 git show <该 commit> | git patch-id --stable 核
零 dialog/qa-045-dfrac-win.patch  K3_DFRAC 收窄      默认 0  patch-id 69edd875b0793aa1c5fca7a89b0b51f67419d066
   src/spgemm_kernel_hash.cu  2ec439cd3af16b92c02c9eae8e93f9df15afdc72 → 3196431ab6a6545dd7569d3d0c7195fbe5707a04
一 dialog/qa-045-tail-mh.patch    K4_TAIL 第 1 位    默认 0  patch-id a12f29ccd5db5edccee14ac681a88fa1794dc9c1
   src/spgemm_kernel_hash.cu  3196431ab6a6545dd7569d3d0c7195fbe5707a04 → ee11f27e6b1e9f584f1403186e9ad942d4d65e94
二 dialog/qa-045-tail-cft.patch   K4_TAIL 第 2 位    默认 0  patch-id b8303641b395c325c428e5c92242f130f61a0f95
   src/spgemm_kernel_hash.cu  ee11f27e6b1e9f584f1403186e9ad942d4d65e94 → a32511d073ab1fd0a7b6eaeb31a6fd396d53df16
```

2. 我方没有编译、没有运行，也没有做语法检查。在临时 worktree 里核了这几样：
   - `git apply --check` 与 `git apply` 在 3d89711 上按次序逐个通过；每一步之后的 blob 与上表相同；三个补丁文件的 patch-id 与应用之后各 commit 的相同。
   - 六节说不动的核与基逐字相同：`count_flop_tiny_kernel`、`count_flop_span_kernel`、`flopmax_reduce_kernel`（还有 `hash_heavy_kernel`、`hash_mid_kernel`、`mh_construct_kernel`、`flop_reduce_kernel`）。`mh_merge_kernel` 与基只差两处：模板头多 `bool LT = false`，取到行的起止之后多一句 `if (LT && …) return;`。六处实例化的文字没动。
   - `mh_merge_long_kernel` 的循环体与 `mh_merge_kernel` 的 PPT = 4 循环体逐字相同；去掉注释后，估计式与原核只差 EST_CONT 的分支（取 `est = temp` 那一支）。
   - 三处新发射都在 TU-90 的 `hash_product` 里，TU-61 块的块尾没变。新加的常量、核、变量名在基里都没有出现过。
   - 照编译器的眼光读过三段 diff：类型、实参个数与次序、声明次序、`__launch_bounds__`、栅栏前没有提前返回。
3. SMEM 与寄存器：
   - `mh_merge_long_kernel`：静态 SMEM 512 B（128 个 unsigned）。`__launch_bounds__(1024, 2)` 让编译器把每线程寄存器压到 32 个以内（65536 ÷ 2048），每 SM 2 块，SMEM 加系统保留共 3 KB。
   - `flopmax_long_reduce_kernel`：静态 96 B，与原核相同；块宽 256。
   - `count_flop_tiny_coop_kernel`：静态 1188 B（`s_lrow` 1024 + `s_sum` 64 + 三个 int 表 96 + 计数器 4），每 SM 8 块共约 9.3 KB，SMEM 不限占用。没有加 `__launch_bounds__`（原核也没有）：块宽 256，寄存器数多少都发得起，超过 32 个时占用下降，这一条由 `t2` 臂与 AS365 看住。
   - `mh_merge_kernel<4, true, true>`：与 `<4, true>` 同几何，零 SMEM。

4. 六节各条都已实现，没有留下不做的项。

**实现者注**（与六节字面不同、或六节没写死的地方；除第 1 条外都只在开关打开时起作用；请设计方核）

1. `mh_merge_long_kernel` 加了 `__launch_bounds__(1024, 2)`，六节没写。不加的话编译器可能给每线程用到 64 个以上的寄存器，1024 线程的发射会直接失败；(1024, 2) 也正好是二节 4 的表里"每 SM 2 块"的几何。第一道门请记它的实际寄存器数。
2. `count_flop_tiny_coop_kernel` 里两处串行数行（短行；长行多于 `coop_max` 时）共用一个 `__device__ __forceinline__` 函数 `cft_row_serial`，函数体是原核取到 `rs`、`re` 之后的那十二行，逐字照抄，只把行号作参数。这样没有在核里把同一段贴两遍。
3. `K4_TAIL` 的读法：负值当 0，再与 3 取与。六节写的是"atoi 后与 3 取与"，但 −1 & 3 = 3 会把两位都打开。大于 3 的值只取低两位（4 → 0，不打 stderr 行）。
4. 补丁一的新一支写成 `if (devscan_on() && !att && (g_k4tail & 1)) { … } else`，接在原来那句 `if (devscan_on() && !att)` 前面，原来那一段一字不改。两种写法都先调 `devscan_on()`，`[k2] DEVSCAN=1` 那一行打印的时刻不变。补丁一里的 mh_merge、补丁二里的 tiny 发射都是同样的写法。
5. `[k2] K4_TAIL cft maxrow=` 只在规约核读回了最长行时打，也就是 `DEVSCAN` 为正、不是 att 的那两支；走 thrust 的那一支 `h_maxrow` 是 −1，不打。k3 起 `DEVSCAN` 默认为 1，运行卡不设它，所以门里不受影响。
6. `K4_CFT_MAX` 不打 stderr 行（只给验收用）。夹紧的上界写成 `HASH_BLOCK_STRUCT`（= 256）。
7. 七节请回第 1 条的第一处读码，我方顺带看过：`mh_merge_kernel` 只写 `est_nnz[row]`，没有别的输出。第二处（count_flop 之后、分桶之前没有别的写者）没有核。

5. 请你方：
   - 照次序应用三个补丁，核上表的 blob 与 patch-id，写 `compare/s2field/BUILD-k6.md`（协议三节四样）。
   - 第一道门：两态编过，`make` 的 check-disjoint 两项都绿。默认态断言：不设任何 env 跑一个阵，k4 的四条指示行都在，`grep -c '\[k2\] K[34]_'` 为 0。顺带记三个新核的寄存器数（`cuobjdump -res-usage spgemm_test`，看 `mh_merge_long_kernel`、`count_flop_tiny_coop_kernel`、`flopmax_long_reduce_kernel`；静态核在两个 TU 里各有一份，记 TU-90 那一份），`mh_merge_long_kernel` 应 ≤ 32。
   - 第二道门：五节两条命令。`gate2_classify.py` 比 k5 对 k6（都不设开关）；`k2_gate2_sorted.py` 比 k6 不设对 k6 的 `K4_TAIL=3 K3_DFRAC=50`。
   - 数组比对门（五节）：五节表里的阵，各跑四态，每态带 `DUMP_ROUTING=<文件>`：不设；`K4_TAIL=3`；`K4_TAIL=3 K4_CFT_MAX=0`；`K4_TAIL=3 K4_CFT_MAX=256`。后三个文件与第一个逐个 `cmp`，必须相同。DBG 件里要出现五节表里的行（`[k2] K4_TAIL mh long=`、`[k2] K4_TAIL cft maxrow=`；AS365 只有首屏的 `[k2] K4_TAIL=3`）。另请数一下 60 阵电池里哪几阵出现了这两行 dbg。
   - 第三道门：`k6def`、`k6on`（`K4_TAIL=3 K3_DFRAC=50`）、`k6poison` 三态各 183 份，加阵照五节（`HH_CHECK_SORTED=1` 各一遍），`[k2] K3_DFRAC` 那一行用 hangGlider_4 或 hangGlider_5。
   - 第四道门：初筛 `s4-t`（`["p","t"]`）、`s4-df`（L4，两臂，判 `SCREEN`）；`s4-t` 被 DROP 就拆成 `s4-t1`、`s4-t2`。过了的进确认轮（五节的臂）。
   - `K4_TAIL`、`K3_DFRAC` 进运行卡的 env 白名单；`K4_CFT_MAX`、`DRV_POISON` 不进。
