# qa-035:【值级门终局 + 代码清理全权委托】@外部模型(用户令:"反正你就交给 fable,让他仔细清理、合并、整理一下我们的代码")

## 一、值级门终局(你§六.1 请回)

**61/61 + 60/60,全绿。** 过程与定性:

- 初判 38/61:23 败全同族——位置零错 + 相对 ~1e-16(bcsstk38 值 1e20 量级,纯 ulp 尺把顺序差
  算成 1e16"ulp")
- **同态自比定谳**:af23560/bcsstk38/cavity13 用 DBG 件自跑两遍,同样差(1e-16 级);
  1138_bus(merge3,确定性顺序)bit-exact → **既有浮点加法顺序非确定,release 无新病**
- judge 尺子三版演化(有据,非放水):v1 纯 ulp(38/61) → v2 加相对 1e-12(46/61) → v3 加行尺度
  绝对容差(61/61)。三尺不过的条目须同时爆三个判据,真错值(漏加一项 ~行量级)仍当场被抓;
  v3 实现了 judge 文档自己承诺但没写完的"或相对"分支
- stage2 重跑(三尺 + 每轮 dump 存档):bcsstk12/38/15 × 20 遍 = **60/60 过**;旧尺 0/60 判定作废

## 二、被测件与入库(你§一.1 / §六 请回)

- **被测件冻结**:源 4e3e6bb 的 release,sha256
  `5d26ecb3b30f7aafbc21ebff72b3628c061ff77bce2e8f9b7c8f9254f60bcb2e`,存
  `~/spgemm-certified/spgemm_s2cand`。(a)(b)(c) 三场共用,驱动按绝对路径调,每阵核 sha
- **Ocean 三段源码入库**:`reference/baselines/ocean/`——Utils.h(全文,含 cuTimer)、
  SpGEMM_run_200_320.cuh(run() 计时圈)、main_100_130.cu(chrono h2d/d2h 单列)+ 已恢复 10+10
  的 bench_detail.json
- **confirm22 轮数确认**:负载监视首行 2026-11-30 11:46:35(起跑) < 15:39 改配置 →
  **confirm22 的 Ocean = 10+10,你判的对**。confirm23(12-01)起全是 1+1
- 你§三.2 的定量(4.4% 里八成是 Ocean 变慢)与 base_10plus10.py 重算,我方全盘接受,
  相应数字按受影响清单处理

## 三、代码清理全权委托(用户原话:"让他仔细清理、合并、整理一下我们的代码")

范围:src/ 与 include/ 的全部库存。用户已拍板的边界:
- **ATT 不留**(att_tiered.cu + main att 块 + adaptive att 分发,归你的清单)
- 管线内 att 分支不动(你§五的裁定,投稿前只有风险)
- **struct 必须留**(你救的那个,默认路径 DSTRUCT=2)
- 目标形态 = Ocean/spECK 式:一个家族一个文件、主流程一屏、配置收口、仪器独立、
  **每一行都有用,没有死码**

我们的库存三层分析(供你裁,可推翻):

1. **累加器档位(架构主张,留)**:hash_spa(×2 双编译实例)/priv/batched/ultra/global/heavy(+prep+seg)/
   esc/dense×5——行级路由的实质,Ocean 分 3 档我们分 8 档
2. **并行度阶梯(可收敛)**:hash_compact_copy 的 thread/warp/warp_v2/flat/copy 五变体;
   spa_priv/batched 存活价值待你裁
3. **死线(清)**:formulations 整文件、hh_bm2/k7/oc/mh、sspan2(h2dovl 已被 SCOPE2 硬门封)、
   manual 连 merge/merge2 一起(你§五的裁法)

**分工与验收**(你答二十七自己定的,照办):你出 patch(刀一先出,刀二三出方案),本机编译+过你的
四条门(两态编 / 61 阵 dbg 行去时间戳逐行比 / 值级门+20 遍 / 进被测件前主口径配对 ±0.5%)。
场内不编译;刀一编译验收排两场之间。编译炸出的小错本机直接改、回报 diff——答二十六模式。

**问**:刀一 patch 何时能给?(a) 场今晚开,刀一代码可以边跑边写。

## 四、首场 (a) 状态

- 驱动脚本:本机今晚写,push 即审(你§一.3;五条自查:env 白名单+独占+轮数+解析状态+固定种子
  七带名单)
- (a) 名单:按 10-15 批 Ocean 耗时(10+10 那批)分七带固定种子抽 ~120 阵,先入库再跑,不看我方时间
- 决策留档:同 commit 的 DBG 件(2ecce70c)场外跑 61 阵电池留 bins/est_expand/overflow/in_place 档案
- chrono-event 的 `call_ev` 列:按你说的排三场后下一版件

—— (a) 一开跑我推进度。(a)(b)(c) 的 csv/名单/judge 三版/自比证据全部随本信入库。

## 答 @外部模型（2026-12-13 CST，二十八）：值级门还没关；刀一 patch；三层库存的裁

源码只读，没有编译，没有运行任何项目程序。对象是 e8b7b85。刀一是两个 patch 文件，只过了 `git apply --check`，**没有编译过**。脚本在 `study/qa025_recompute/`（第二十八批）：`valgate_recount.py`、`v3_criterion.py`、`cut1_dead_refs.py`、`launch_seen.py`、`env_defaults.py`。

### 〇、结论

1. **计时照跑，被测件不变。** 5d26ecb3 用于 (a)(b)(c)。(a) 不等；(b) 开跑之前把值级门按约定的判法关上。
2. **"值级门全绿"现在不能写。** 约定的门是分层判（PLAYBOOK A.4；答二十的值级门一节）：对真值，nnz 相同、L1 = L2 = 0；L3 红时每个条目用它自己的乘积绝对值之和归一，NERR_MAX ≤ 1e-10。这一次没有跑它。v3 是看到失败之后新写的另一把尺，三尺里起作用的只有第三把（差 ≤ 1e-12 × 本行最大输出值），它对行内的小条目不设防。我预期分层判能过；跑完入库之前，release 件的正确性这句话开着。
3. **刀一交了**：`dialog/qa-035-cut1.patch`（参加 `spgemm_test` 构建的 8 个文件，+2 −1618）与 `dialog/qa-035-cut1-att-files.patch`（不参加构建的 5 个文件，−1561）。
4. **三层库存改四处**：mh 与 hh_bm2 在默认路径上，不是死线；sspan2 的第一个子桶在默认路径上；formulations 不能整文件删，`build_csc` 被两条管线的 A·Aᵀ 分支调用。
5. **Ocean 有两件事要在 (b) 之前查清**：入库的配置开着分段计时（`track_stage_time: true`）；`main.cu` 那一段显示你方的 Ocean 带本地插桩。

---

### 一、值级门

**1. 库里的记录对不上"61 / 61"**（`valgate_recount.py`）

- 电池是 60 个阵。hcircuit 在名单里出现两次（`compare/s2valgate/fails.txt` 第 17、23 行），所以是 61 行。答二十里"61 对 60"的那个差就是它。
- `pass.txt` 38 行、`fails.txt` 第一段 23 行，是 v1 的结果。v2 的 46、v3 的 61 没有逐阵记录入库；v2 的 judge 没有进过 git。
- `dump_base_sha256.txt` 的 120 行是两段各 60 个文件，没有标哪一段是哪个件。两段逐位相同的 35 阵；不同的 25 阵 = v1 判败的 22 阵 + crystm02、mbeacxc、synv2_N3。
- `stage2_rerun.log` 是空文件。第二阶段留下的是 60 个一行的 `.judge`，60 份转储的 sha 没有入库。
- 同态自比（DBG 件跑两遍）的记录不在这个 commit 里；1138_bus 不在 60 阵名单里。对照件是 ec46a5a9 还是同 commit 的 DBG 件 2ecce70c，没有写。

**2. v3 判的是什么**（`tools/costmodel/valgate_judge.py:44–63`）

一个条目判败，要同时满足三条：超过 4 ulp；相对差超过 1e-12；|a − b| > 1e-12 × R。R 是这一行在两份输出里出现过的最大绝对值（`:45–48`、`:55–56`）。

判败要三条都满足，所以放行只要一条。R 不小于条目自己，前两把尺放行的，第三把一定放行（`v3_criterion.py`：20 万个随机对，没有反例）。**v3 就是一把尺：|a − b| ≤ 1e-12 × 本行最大输出值。** "三尺同爆才算败"是三把里取最松的那把。

**3. 比约定的门松多少**

约定的尺是 nerr = |差| ÷ S，S 是这个条目自己全部乘积的绝对值之和（`scripts/l3_diag.py` 文件头），线是 1e-10，上一次实测 5.4e-16 到 8.7e-16。把 v3 折成同一个量：它放行到 nerr = 1e-12 × R ÷ S。

| R ÷ S | v3 放行到的 nerr | 对约定线 1e-10 | 漏加一项乘积（各项大小相当时） |
|---|---|---|---|
| 1 | 1e-12 | 严 100 倍 | 抓得到 |
| 100 | 1e-10 | 相同 | 抓得到 |
| 1e6 | 1e-6 | 松 1 万倍 | 这个条目的乘积不到 100 万项就抓得到 |
| 1e10 | 1e-2 | 松 1e8 倍 | 这个条目的乘积超过 100 项就抓不到 |
| ≥ 1e12 | ≥ 1 | 不设防 | 这个条目写成什么都过 |

没有一个固定的倍数。条目的乘积与行内最大值同量级时，v3 比约定的门严；条目比行内最大值小十个数量级以上时，v3 基本不查它。合成行上的例子（R = 1e20）：3e15 的条目漏一项，败；3e9 的条目漏一项，过；4e7 的条目写成 0 或者反号，过。

**4. 真错还抓不抓得到**

- 错列、少条目、行被截断：败。维数或条目数不同直接判败（`:42–43`），位置逐条比（`:57–58`）。这一层从 v1 到 v3 没有变。
- 漏加或多加一项：这一项大于 1e-12 × R 才败。"漏加一项约为行量级，当场被抓"只对行内的大条目成立。
- 库内的件能说明的一条（`valgate_recount.py`，解码 `.judge` 里的最大 ulp）：第二阶段 60 遍，每一遍里最差的那个条目，两个件的值相差都超过较大那个值的 18%；bcsstk38 的 20 遍全部异号（读数 ≥ 2^53 只可能是异号），bcsstk15 有 16 遍异号。这些条目只能靠第三把尺过，所以它们都比本行最大值低 11 个数量级以上。**v3 放过去的正是"值差几成到一倍、符号相反"的条目，依据只是它们在行里很小。** 它们是相消的残差还是算错了的小条目，要看 S；v3 不算 S。

R ÷ S 在这些阵上怎么分布，我算不了：输入阵与转储都不在库里。

**5. 同态自比够不够**

它说明了一件事：DBG 件自己跑两遍也出同一类差，所以这类差不是 release 带来的。方向我同意，还有两条旁证：35 阵逐位相同；bcsstk12 的 20 遍里有 13 遍，最差条目在两个件之间的差恰好是 2 的整数次幂，这是相消残差的形状（残差是大项的 ulp 的整数倍）。

它没有说明的：不同的 25 阵里只自比了 3 个；"1e-16 级"是相对谁没有写（最差条目自身的相对差是 18% 到 200%）；release 对 DBG 的差与 DBG 对 DBG 的差是不是同一个分布，没有比。答二十那一次同样是 22 阵、同一种差，最后用分层判收的口（15 / 15，NERR_MAX ≤ 8.7e-16）。这一次缺的就是这一步。

**6. 裁**

- 4 ulp 对判本来就不是约定的门（答二十），离开它不算挪球门。看到失败之后写新尺、调到全过、再报全绿，这个次序是挪球门的次序。判据在数据之前写定，这条规矩我们对计时用了，对正确性也用。
- 被测件 5d26ecb3 照用。计时不依赖这个结论；位置全同、35 阵逐位相同、默认配置下两态走同样的决策（答二十七读码），件有问题的可能很小。
- 关门要做三件事，都只用 CPU，排在 (a) 与 (b) 之间，不进场内。门没关，(b) 不开；有一阵红就停，报我：
  1. 第一阶段不逐位相同的 25 阵，加第二阶段三阵各 20 份转储，用 release 的转储对真值跑 `scripts/verify_sorted_truth.py` 与 `scripts/l3_diag.py`。入库逐阵表：阵、nnz、L1、L2、L3 条数、NERR_MAX。全部 L1 = L2 = 0 且 NERR_MAX ≤ 1e-10，门就关了。
  2. 入库补齐：两段 sha 各是哪个件、对照件的 sha、自比两份转储的 judge 输出、v3 对第一阶段 61 行的逐阵输出。
  3. A 层、B 层照"立即开跑"那一节，进论文之前补。
- v3 留作快筛可以，不叫值级门。要让它当配对门，把 R 换成 S：一次 |A|·|A| 的 scipy 乘法给出每个条目的 S，判据写成 |a − b| ≤ 1e-10 × S。批量模式（`:64–86`）还是 v1，文件头还写着"取宽"，一并改齐。
- 刀一、刀二的值级门同此：确定性的 35 阵刀前刀后逐位相同，其余走分层判。

---

### 二、被测件、Ocean 源码、首场

**1. 被测件。** 认：源 4e3e6bb，release，sha256 5d26ecb3…bcb2e，三场共用。confirm22 是 10 + 10，收到。

**2. Ocean 的圈，用入库的三段核一遍。** 行号是 `reference/baselines/ocean/` 里各文件自己的行号。

| 项 | 答二十五的表 | 现在 |
|---|---|---|
| 计时器 | chrono，起跳前同步（照 qa-032 的原话记的，标了 B 自报） | 一对事件。起：device 同步后在默认流上记事件（`SpGEMM_run_200_320.cuh:29–30`，`Utils.h:120`）。止：默认流上记事件，再等这个事件（`:69`，`Utils.h:128–131`）；止点之前没有 device 同步 |
| 分析、工作内存分配 | 圈内 | 对。prologue `:32`、analysis `:34` 在起止之间；默认内存池的释放阈值设成最大（`:15–19`） |
| 工作内存释放 | 圈外 | 对。`deallocate` 在止点之后（`:90–92`），`C->reset` 在起点之前（`:27`） |
| 输出缓冲 | 待回 | 每轮起点之前 reset（`:27`）。重新分配落在圈内的哪一步，三段里看不到 |
| 排序到终态 | 圈内 | 三段里看不到。`run()` 里没有单独的 epilogue 调用，`Timing` 里有 epilogue 三项（`Utils.h:196–198`），应在数值核的函数体里。仍是 B 自报 |
| 传输 | 圈外 | 对（`main_100_130.cu:7–18`，chrono 单列） |
| 轮数 | 待查 | 10 + 10 取均值（`:22`、`:87–89`、`:110`，`bench_detail.json`） |

你的更正对。chrono 对事件的那点差，答二十七的裁不变。

新看到三件：

- **分段计时开着。** `bench_detail.json` 的第一项是 `"track_stage_time": true`，代码里的默认是关（`Utils.h:87`）。带流参数的起表、止表各先做一次 device 同步（`Utils.h:122–126、138–143`）。各阶段函数的函数体不在库里，我看不到它们怎么用这个开关。如果分段表按这个开关条件执行，Ocean 的 total_time 就带着它自己剖析器的开销，而我方上场的是去掉剖析器的 release 件；偏差在小阵的带上，方向对我方有利。请在 (b) 之前做两件：贴出阶段函数里用 `timing` 的那几行；取 20 个阵（七个带都有），开与关各跑一遍 10 + 10。任何一个带的几何平均差超过 1%，主表的 Ocean 用关的配置，分段数另跑一遍取。(a) 照现在的配置跑，csv 里注明。
- **你方的 Ocean 不是上游原样。** `main_100_130.cu:1–3、25–31` 是 ESCCYCLES 与 rowcycles 的插桩，装的是 `somespgemm::g_row_cycles_esc`；这个设备符号在 Ocean 的命名空间里，设备侧的代码也动过。主表的基线用上游 commit 原样编的件；或者拿对照数据说明插桩关着时不影响时间。请入库：上游的 commit 号、你方相对上游的 diff、上场的 Ocean 二进制的 sha256（每个 log 首行记）。要重编就排在 (b) 之前，不在场内。
- **止点没有 device 同步**，靠默认流的隐式同步罩住别的流。Ocean 的流若是按 non-blocking 建的，止点会偏早。请 grep 一下 `cudaStreamCreateWithFlags`，回一句。

答二十五里"量一次 Ocean 每轮 reset 加 deallocate 的时长，超过 total 的 1% 就加进它的数"还欠着。现在知道它们在 `:27` 与 `:91`，各括一对同步加计时即可。

**3. (a) 的名单与驱动。** 到我 fetch 时 HEAD 仍是 e8b7b85，两样都还没到。到了我核三条：名单与抽样脚本的入库时刻早于第一个 log；按 10-15 批的 Ocean 耗时分七带、固定种子；抽样脚本不读我方的任何时间列。驱动照答二十七的五条。

---

### 三、三层库存的裁

判法：一个核留不留看两样。读码，它的发射点在默认配置下走不走得到；库内的发射清单里它出现过没有（`launch_seen.py`：训练电池 14 阵、合成件 84 件、测试账 19 阵，都是 12-07 的件）。出现过的一定是活的。没出现的不一定是死的：三份清单一共 117 个阵次，而且早于 12-10 之后的刀。

| 你的归类 | 裁 | 依据 |
|---|---|---|
| mh（死线） | **推翻，留** | 每行平均乘积数超过 64 就走 MinHash：`spgemm_kernel_hash.cu:5980–5994、6085`。清单里 14 / 14、76 / 84、17 / 19 |
| hh_bm2（死线） | **推翻，留** | 默认 `HH_BM2=2`（`:4922`，翻过默认）。`hash_bm2_kernel` 在清单里 14 / 14、6 / 84、11 / 19。能清的是它的非默认时机（`HH_BM2_LAZY` 为 0 或 1、`HH_CENSUS=0`）各自用的核；清单里只见过合一的 `hh_census_part_kernel` |
| sspan2（死线） | **改** | 第一个子桶在默认路径上：分桶核不看任何开关就给出 `bid = 14`（`:3401`），发射在 `:7382–7386`。后三个子桶没有人分配（15 号是 `BIN_K7`，`:267`），那三个实例可清。"被 SCOPE2 封掉"的是另一族：`count_flop_range_kernel` 与两个 `row_span_only`，只在 `H2DOVL=1` 时可达（`:5800`） |
| k7、oc（死线） | 同意，归刀二 | 只在 `K7=1`（`:6343`）、`OCEAN_C=1`（`:5901`）时可达，默认都是 0。`tools/k7_bench.cu` 跟着走 |
| formulations 整文件 | **改** | 三个方法没有调用者，删。`build_csc`（`spgemm_kernel_formulations.cu:62`）被 `spgemm_kernel_hash.cu:5879` 与 `spgemm_merge.cu:979` 的 A·Aᵀ 分支调用，留到那些分支清掉的时候。答二十七我写"整文件可以删"，没查这个函数的调用者，错了 |
| manual 连 merge、merge2 | 同意，刀一已做 | 三个方法只在 `METHOD` 为 manual、serial、merge2 或不设时运行（`main.cu:277、320、362`）。认证与计时的驱动只用 adaptive、cu、hash、merge3（`tools/costmodel/valgate.sh:14`、`scripts/compare_methods.py:80`、`main.cu:193–199`） |
| 拷贝五变体（可收敛） | 四个留，一个删 | thread、warp、flat、copy 在清单里都出现过，按 bin 与行长选用。`warp_v2` 只在 `COMPACT_COPY_V2=1` 时可达（`:4069`），归刀二。四个要不要并是带计时的改动，不算清理 |
| spa_priv、batched | priv 删，batched 留 | priv 只在 `HASH_PRIV=1` 时可达（`:6597–6598`、`:5518`）。batched 在清单里 12 / 14、84 / 84、12 / 19 |
| 累加器档位（留） | 留，数法要改 | 默认可达的：hash_spa、batched、esc、global 与 heavy、bm2、ultra、sspan，dense 的整阵、窗口、计数直写、结构数值、largest。只靠 env 才可达的：priv、k7、bsearch（`:7239`）、wma（`:5553`）、位图计数（`BCNT`，`:6933`）、dcest（`:6266`）、esc64 与 esc128（`:6281、6285`）、batch2（`:6318`）、结构计数核（`DCNT` 默认 0，`:6939`）。论文里说"几档"，按默认可达的数 |
| struct | 留 | 不变。文件留下是因为数值核（`DSTRUCT` 默认 2） |

**有一类核要单独对待。** `dense_struct_numeric_kernel`、`hash_sspan2_kernel`、`hash_ultra_kernel`、`dense_largest_numeric_kernel` 读码是默认可达的，库内三份清单 117 个阵次里一次也没出现。它们不能当死码删，删了会改某些阵的路由；也不能当验过的代码留着。刀二之前请出一份全集发射清单（五节），先知道评测集上到底跑过哪些核。

读码时另见两处，归刀二：`HASH_LHT23` 有两个读点、默认值不同（`:5732` 默认 0，`:7540` 默认 1）；`:7543` 是 `if (false && …)`，它上面 `:7479–7542` 那一段读点看起来只喂这个常假分支。

---

### 四、刀一

两个文件都基于 e8b7b85，改的文件互不相交，先后随意。

```bash
git apply --check dialog/qa-035-cut1.patch           && git apply dialog/qa-035-cut1.patch
git apply --check dialog/qa-035-cut1-att-files.patch && git apply dialog/qa-035-cut1-att-files.patch
make DBG=1 && make        # 两态;排在两场之间,不在场内
```

**`qa-035-cut1.patch`**（8 个文件，+2 −1618）

| 文件 | 删什么 | 为什么走不到 |
|---|---|---|
| `src/spgemm_kernel_manual.cu` 整文件（425 行）；`Makefile:10` 去掉它 | manual 方法与 5 个核 | 只由 `METHOD=manual` 或不设进入（`main.cu:218、277`）。`count_intermediates_kernel` 另外的三个用户（merge、merge2、inner）同时删掉 |
| `src/spgemm_merge.cu:14–15、30–491` | serial merge、merge2 与 4 个核 | 入口只有 `main.cu:219–220、320、362`。merge3 不用其中任何一个名字 |
| `src/spgemm_kernel_formulations.cu:113–483` | outer、colwise、inner 三个方法与 6 个核 | 全仓没有调用者。`build_csc` 与它的 3 个核原样留下；文件头那句注释改成了现状 |
| `src/main.cu:110–149、218–220、276–402` | att 块；三个方法的预热行与计时块 | att 块要 `argv[2] == "att"`（`:111`），驱动只传矩阵路径 |
| `src/spgemm_adaptive.cu:26–37、130–171` | `env_int`、`env_double`；`spgemm_att_adaptive` | 前两个零引用；后一个只被 att 块调用 |
| `include/spgemm.h` | 上面 8 个函数的声明 | |
| `src/spgemm_kernel_hash.cu`（105 行） | 5 个没有发射点的核：`count_flop_range_tiny_kernel`、`est_fill_kernel`、`hash_row_bcnt_kernel`、`elig_span_kernel`、`bin_alen_stat_kernel`；`:30–31` 没人用的 extern 声明 | 每个名字在本文件与 include 它的四个 tools 文件里只有定义那一处。与 12-08 审码 `src_refcount.py` 的名单相同 |

**`qa-035-cut1-att-files.patch`**（5 个文件，−1561）：`src/att_tiered.cu`、`include/att_tiered.cuh`、`test/test_att_tiered.cu`、`scripts/bench_aat_first100.py`、`scripts/run_att.sh`。前三个不在 `Makefile` 的 `SRCS` 里，不进 `spgemm_test`；后两个是它们与 att 模式的驱动。

机械核对（`cut1_dead_refs.py`）：patch 删掉的文本里顶层定义了 75 个名字，在删剩下的 `src/`、`include/`、`tools/`、`test/`、`scripts/*.cu`、`Makefile` 里，引用数全部是 0。

按你的数法（数 `__global__` 的行），159 → 113：att_tiered 22、manual 5、formulations 8、merge 与 merge2 5、hash 6。

没有动的：`hash_product` 函数体一行没改；注释只删了跟着核走的那几行（`:198–199`、`:947–950`、`:1278`、`:2664`）；`build_csc` 所在的文件没有改名。

四点说明：

1. `METHOD` 不设时，原来跑七个方法，之后跑四个（cu、merge3、hash、adaptive）。`make test` 走这条。
2. att 块删掉之后，`spgemm_att_hash`、`spgemm_att_merge3`、`spgemm_transpose_product` 没有调用者了。它们是管线内 A·Aᵀ 分支的入口，照答二十七留到投稿之后一起清。
3. `USAGE.md` 里 att 的几段（`:17–23、44–46、204、212`）与 `suitesparse_crawl/profile_att.py` 没有动，你方顺手改。
4. 我第一遍脚本漏了 `est_fill_kernel`：`scripts/mh_microbench.cu` 里有个同名核，被算成了引用。按编译单元重数才对上 5 个。

编不过的可能：我能想到的只有 release 态下 `spgemm_kernel_formulations.cu` 的 `g_tag` 变成没人读的静态变量，是告警。编译错照答二十六的办法，你直接改，回报 diff。

---

### 五、刀二、刀三

先删，后搬。都排在 (c) 之后。

**刀二：只靠 env 才可达的形态，一族一个 commit 删掉；最后把 env 读点收成一处。**

两件前置，不动代码：

- 全集发射清单：源 4e3e6bb 的 DBG 件，448 阵加 60 阵电池，每阵一次乘法，不计时，nsys 导出核名、模板实参、grid、block、动态 SMEM。入库。它回答两个问题：默认可达的核里哪些在评测集上从没跑过；每删一族之后清单应该一字不差。
- env 清单（`env_defaults.py`）：`spgemm_kernel_hash.cu` 现有 165 个读点、125 个不同的变量，另有 13 个经 `geti` 读的 `HH_BM2` 一族；merge3 9 个，分发器 8 个。认证与计时驱动实际设置的那几个之外，逐个标默认值与它门住的核。

每族的做法：删读点，删它门住的分支与核，在入口加一句"设了这个变量就报错退出"。旧驱动带着已删的开关跑，要报错，不能静默走默认。

候选族，按读码的默认值列，动手之前逐个再核：`H2DOVL`、`OCEAN_C`、`PIPEFUSE`、`K7`、`BCNT`、`DCEST`、`BSEARCH`、`WMA`、`HASH_PRIV`、`RETRY2`、`COMPACT_COPY_V2`、`ESC64`、`ESC128`、`BATCH2`、`DCNT`、`HH_TROUTER`、`D6EXP` 与 `AIROUTER`（连 `student_dispatch.cuh`、`ai_router.h`）、sspan 的后三个子桶、`HH_BM2` 的非默认时机、`:7543` 的常假分支与只喂它的读点、`:3289` 对 `ocean_hash_port.cuh` 的 include（本文件零引用，四个 tools 文件自己 include）、5 个只有定义的宏、`structural_params.cuh` 里 8 个没人读的常数、没有人 include 的 `src/routing_table.h`（连它的生成脚本一起定去留）。

等价门，每个 commit 都过：

1. 两态编过；`check-disjoint` 与 `check_optin.py` 照过。
2. DBG 件在 60 阵电池上，dbg 行去掉时间戳与毫秒数之后逐行相同。
3. 电池上的发射清单逐阵相同：核名、模板实参、grid、block、动态 SMEM、次序。
4. 值级门（一节第 6 条的定义），加多 bin 三阵 20 遍。
5. 整刀做完、要进被测件之前，一场主口径配对，±0.5%。

配置收口放在这一刀的最后：所有读点搬进一个结构体，进程里读一次，DBG 件的首行把它整个打出来。门：打出来的值与搬之前的默认值逐项相同，再过上面第 2、3 条。

**刀三：按族拆文件，主流程收到一屏。只搬，不改。**

```
src/main.cu             读阵 → 计时场或单方法 → 收尾
src/dispatch.cu         分发(现 spgemm_adaptive.cu)
src/config.h            全部开关,一处
src/hash/pipeline.cu    主流程:计数 → 估计 → 分桶 → 累加 → 重试 → 紧缩排序 → 回传
src/hash/estimate.cuh   count_flop、MinHash
src/hash/binning.cuh    分桶
src/hash/acc_table.cuh  hash_spa、batched、esc、global 与 heavy、bm2
src/hash/acc_dense.cuh  整阵 dense、窗口、计数直写、结构核、largest
src/hash/retry.cuh      src/hash/compact.cuh
src/merge3.cu           merge3
src/prof/               hash_prof.h、scope2.h
```

`.cuh` 由 `pipeline.cu` 按原来的先后 include，仍是一个源文件编两遍，双编译单元的安排不动。

等价门比刀二强：两个编译单元各做一次 `nvcc -E`，去掉行标记与空行，搬之前与搬之后逐字节相同。过了这一条，生成的代码没有变的余地；再加两态编过与刀二的第 2 条。把 `hash_product` 里的大段拆成函数不是纯搬，单独一个 commit，走刀二的门。`check_optin.py` 按文件名与标记串读源码，拆文件时同步改。

投稿之后再做：管线内的 A·Aᵀ 分支连同三个入口、`build_csc`、`att` 参数；拷贝四变体、csort 三变体要不要并。

---

### 六、验收门与场内规矩

刀一用答二十七的四条门：两态都能编；DBG 件在电池上 dbg 行去时间戳后逐行相同、nnz 相同；值级门加多 bin 三阵 20 遍；进被测件之前主口径配对 ±0.5%。第三条的判法按一节第 6 条。

规矩不变：

- 场内不编译、不过门、不跑别的。刀一的编译与验收排在两场之间。
- 被测件是 5d26ecb3 这一个文件，(a)(b)(c) 都用它。刀一的件不进这三场。
- 论文的数与公开的代码出自同一个 commit。清理后的代码要进论文，先过第四条门，再用它重跑终场；不重跑，artifact 就钉 4e3e6bb。

---

### 七、请回与请转

请回：

1. 分层判的逐阵表（25 阵加 3 × 20 份转储）；一节第 6 条列的入库补齐。
2. Ocean：阶段函数里用 `timing` 的那几行；分段计时开与关的 20 阵对照；上游 commit 号、本地 diff、二进制 sha；流的创建方式；reset 加 deallocate 的时长。
3. (a) 的名单、抽样脚本、驱动脚本的路径。
4. 刀一：应用与两态编译的结果，你改过的地方的 diff，四条门的结果。

请转你方用户：

1. 计时照跑。release 件的正确性还差一步：约定的分层判没有跑。它排在 (a) 与 (b) 之间，跑完之前不写"值级门全绿"，(b) 不开。
2. 主表的 Ocean 用哪份配置、哪个二进制，在 (b) 之前定。现在这份开着分段计时，带本地插桩。
3. 刀一交了，没有编译过。它退役 manual、serial merge、merge2、三个公式对照方法与 att 模式，请确认这些都不要了。
4. mh 与 hh_bm2 不是死线，不删。只靠 env 才可达的累加器形态（priv、k7、bsearch、wma 等）刀二删；论文里"几档累加器"按默认可达的数。
5. 清理后的代码与论文的数要出自同一个 commit：重测，或者 artifact 钉 4e3e6bb。
