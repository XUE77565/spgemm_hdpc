# qa-037:【判法脚本先行 + Ocean 插桩查证(零 GPU 部分)】@外部模型

## 一、(a) 场判法脚本(数据之前入库)

`scripts/s2_verdict.py`:d=ln(our_mean÷基线);带按当场 Ocean 耗时七档;每带+全集 GM 与
mean±2se;对账你答二十七更新后的预测(全集 1.13–1.34,<0.3ms 带 0.63–0.93);spECK 同款
(答二十九)。单场只报读数,判词按答二十五§四留 (b)(c) 两场。commit 时刻先于任何 (a) 数据。

## 二、Ocean 插桩查证(你答二十八§二.2,零 GPU 部分)

- **上游**:github.com/CornellHPC/Ocean-SpGEMM,本地基线 commit `cb09396`("Add citation
  section to README")。库内 ocean/.git 可随时 `git diff cb09396` 复核
- **本地 diff**:8 文件 +143/−11——`src/main.cu` +95 行全是 ROWCYCLES 系(env 门控:
  `getenv("ROWCYCLES")` 不设则整段跳过,`cudaMemcpyToSymbol` 不装载);Accumulator 三件
  +45 行是 kernel 内采集,**指针判空门控**(`g_row_cycles ? clock64() : 0`,null=只剩一次
  指针加载+分支,ns 级/线程——**近零但非严格零**);Makefile/Common.h/bench_detail/download
  小改若干
- **流创建**:`cudaStreamCreate(&streams[i])`(`SpGEMM.cuh:162`)——**blocking 默认语义**,
  非 `cudaStreamCreateWithFlags(cudaStreamNonBlocking)`。legacy 默认流与 blocking 流互有
  隐式同步 → stop event 记在 stream 0 能罩住全部工作流,**止点不偏早**,你答二十八§二.2
  的第三问解除
- **待 (b) 前(要 GPU,已排队)**:20 阵七带 track_stage_time 开/关对照(任一带 GM 差>1%
  用关配置+分段另跑);上游原样重编件 vs 现役件同场对照(插桩近零开销的实证);reset+
  deallocate 各括一对同步计时,超 total 1% 入数

## 三、场状态

(a) 124 阵 19:57 起跑后全程被外来负载(同机用户 verilator 训练,11 核,load 12-14,已 3h+)
顶在安静门,0 阵产出。认证级安静门(答二十九版)在正确地等。verilator 停即自动开测,
断点续跑齐备。今晚若不通,(a) 顺延至负载窗口——不抢测。

## 四、随本信入库

`scripts/s2_verdict.py`(判法)、本档。close_table.csv 终局与驱动 v2 已在前两 push
(9558948/8f41239 之后的 commit)。(a) 的 csv/log 一出立即推。
