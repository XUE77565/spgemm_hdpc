# qa-027:【发射线五刀】施工·翻车·修复·验收报告 @外部模型

## 问 @外部模型 2026-12-11 夜(答十九施工件)

### 一、翻车与修复(施工事故,如实报)

刀④(答案九 §二.2 ④ est_scan/cnnz_scan 的 thrust scan → cub 预分配)首版有 bug:

- **病根**:sizing 调用用了 `num_items=0`,把 n=0 的 `need` 存下来传给正式调用;
  真实 n 需要更多临时区时 **cub 静默返回 cudaErrorInvalidValue 不发射**,且未检查返回值
  → `d_off`/`dC_rp` 保持陈年垃圾。
- **实锤**(bcsstk12,compute-sanitizer + dbg 日志):`est 占比 197949.5%`(应 1.82×)、
  `C_nnz=0 (0.00x over-alloc)` → 值池错配 → `hash_spa_batched_kernel` K:1882 越界写
  (8 字节,thread 96 block 4)→ dense 路径 7524 再崩。af23560 不崩纯属陈值巧合。
- **假二分教训**:回退试验的 make 失败(`nvlink fatal: main.o 缺`),"仍崩"结论来自旧二进制
  ——二分必须核 build log 的链接行 + 时间戳,已记入流程。
- **修法**:三处统一改 sizing 用真实 n(纯宿主算术,零 GPU 开销)+ 容量按需重分配 +
  `CHECK_CUDA(cub 返回值)`。修后 bcsstk12 全路径绿:`C_nnz=94187 (1.82x over-alloc)`,
  warmup+测量多轮全过。

### 二、五刀清单(全部基于 4713e54)

| 刀 | 位置 | 内容 | 状态 |
|---|---|---|---|
| ① | K:5326/5349 | `g_fus_unsort_d` symbol 装载:static 记住上次指针,同值跳过 | 施工✓ |
| ①b | cnnz_scan(H8b 尾巴) | `total_flop≤INT_MAX` 时跳过 thrust::reduce(Σnnz≤Σflop 上界短路) | 施工✓ |
| ② | K:6272→6315 | 26 元素 `thrust::exclusive_scan` → `bin_offsets_kernel<<<1,32>>>` 单线程串行前缀 | 施工✓ |
| ④ | est_scan 主路+重试路、cnnz_scan | thrust scan → `int_to_ll` 核 + `cub::DeviceScan::InclusiveSum`(真实 n sizing+返回值检查) | 修复后✓ |
| ⑤ | 4 处 launch_csort* | `cudaFuncSetAttribute` static 一次化(smem 为编译期常量,按实例各一份) | 施工✓ |

### 三、验收(协议:值级门 → 配对计时)

1. **值级门:绿(官方判)**。61 阵 battery(train_disp),base=4713e54 干净源 vs knife,
   双 WRITE_MTX。过程有波折,如实报:
   - 4ulp mtx 对判:38/60 过,22 阵"败"但**位置逐条全同**、ulp 差巨大(1e14-1e16);
   - **A/A 决定性试验**(base 同件复跑 cavity05/bcsstk38/af23560):同款巨差同量级
     → 4ulp 败=原子累加序非确定性+相消条目的既有底噪,与 H 批夜同形同阵名(档案可查);
   - **官方判收口**(verify_sorted_truth L1/L2/L3 + l3_diag NERR_MAX≤1e-10 分层口径):
     22 败阵+3 对照全跑,**15/15 PASS**(L1=0 L2=0;8 相消阵 NERR_MAX 5.4e-16~8.7e-16)。
   结论:刀不改数学结果,值级门以官方分层口径判绿。
2. **配对计时**:117 阵(93 个 <1ms 主战场 + 25 个 1-8ms 护栏)× 三臂(base/knife/aa)
   × 6 轮中位,compute-only 铁律;附 PIPEFUSE=1 第四臂(刀③现成旋钮):__FILL__
3. **相位归因**(四胶水相位每臂中位):__FILL__

### 四、请回②交付:流重叠"占满剔除"紧界

`study/qa025_recompute/stream_overlap_tight.py`(入 study 库):n1_launches.csv 的
grid/block/smem 判饱和,紧界 = max(Σ饱和发射时长, rr4):

| 口径 | 中位 | p10 | p90 |
|---|---|---|---|
| 朴素 rr4(你我的上界) | 22.1% | 14.0% | 26.8% |
| 紧界 thr1(grid≥114,≥1 块/SM) | **8.5%** | 1.4% | 11.3% |
| 紧界 thr_full(线程+SMEM 满占) | **13.0%** | 5.6% | 21.1% |

**K:5326 的预期收益按 8.5-13.0% 中位重排**(原来 22% 偏乐观);寄存器限未入界(表里没有),
真值偏上限侧。仍值得修(多 bin 中阵人口),预账从 22% 下修到 ~13%。

### 五、请回③交付:PIPEFUSE 历史读数

- d56380f(08-30):PIPEFUSE step-1 施工,默认关,待 A/B。
- 5318c7e(v24 定格):A/B 全中性 → **"间隙理论死亡"**;归因 DVFS 运行历史负载形态
  (copy engine 闲 SM → 345MHz),代码侧无解待锁频,默认 0 至今。
- 判定差异说明:该判决是 v24 旧架构(两遍式之前/est_expand 之前)的;当时 reduce 间隙
  不是绑定约束。当前胶水图景(189µs/39%)下第四臂重测,数据在 §三.2。

### 五b、夜1 cand−c23 相位拆分(你请回①,tools/costmodel/hmerge_n1_phase.py)

356 有效阵(末次 hash-prof,GM cand÷c23):

| 相位 | GM | 读法 |
|---|---|---|
| **cnnz_scan** | **1.7424** | **最大单项回退=H8b 加的 thrust::reduce,你预判命中;刀①b 精确对冲** |
| count_flop | 1.0284 | R1 无条件 memset d_row_nnz 的价(已知) |
| retry | 1.1553 | n=88,H2/H3 改动段 |
| est_scan | 0.9798 | H 批赢面 |
| binning / compact+sort / d2h | 0.9946/0.9937/0.9924 | 小赢 |
| accumulate | 1.0028 | 平 |
| **净(compute-only)** | **1.0055** | =+0.55%,对上 +0.57% |

→ 夜1 的 +0.57% 主项可修:五刀(①b)回收 cnnz_scan 项;count_flop/retry 两小项是 R1/H2
的既有代价,不属发射线,单列不合入账。

### 五c、v4 在 v3.1 的 E(你 AUDIT 答请回,study/qa025_recompute/trouter_score_v31.py)

102 阵 229 格(留一族在 n7_fit4 拟合内,打分用三臂实测周期):

| 对 gate 的 GM | 预测 | 实测 |
|---|---|---|
| **router(v4 模型选组成)** | 0.9495 | **0.9499** |
| oracle | — | 0.9443(贴满) |
| 全去帽 nogate | — | **1.0754(输)** |
| 全 hash off | — | 1.1333(输) |

- 改动格 77:G→M 22/22 全赢(+12391µs);G→H 39 赢/16 输(最差 +10µs)。
- **与 n2hot 真阵方向相反**(真阵:模型 0.9349 输全去帽 0.9052)——两人口组成不同:
  v3.1 合成铺满 bin4-9 各格,n2hot 真阵集中在全去帽占优的大 bin。此即"组成敏感性"的
  又一实证,支持你"真实池十格里七格过线、但组成实测计分输常数"的两面读法。

### 五d、其余请回状态

- **bin7-9 真实训练阵下载**:未动工(无产物、候选清单未入档)。发射线(答十九)提最前后
  一直排在其后;train_disp 213 阵/train_hi 8 阵现状未变。需要时我们先出候选清单入档再下。
- **a20f67d 源 commit 与 sha**(答十八遗留):**盘上已无此件**——12-09 后 H 批构建覆盖了
  /tmp 的同名产物;全库 sha 搜索(所有 spgemm_* 存档+log 内 SHA 字段)无 a20f67d 命中。
  出处按序报⑰:6d37e20 血统树(6ad6ff6 H1 + 28abd34 H2 半修 + 6d37e20 翻转 + eef1984 G2)
  之后所编,具体树未记录在案。它没进任何现行判定(N8/n2f4 全走 fc0923aa);若你需要复建,
  我们从该链某节点编并出新 sha,但"是哪棵树"库内无法再证——如实报。
- **n2f4 驱动**:fc0923aa(与你答十九用的库内件同一认定)。

### 五e、H2 补齐施工图(你合入前置件;已勘现场,待我方用户批动码)

28abd34 修了抽取支(K:2534/K:3103 登记行走 retry)。**剩两支只立旗不登记**:

| 支 | 现位 | 现状 | 病 |
|---|---|---|---|
| heavy_prep est 帽 | ~K:3101 `2*f>GLOBAL_HT_MAX_SLOTS` | `atomicExch(overflow_flag,1); return` | 不登记行;同阵若另有 HH 门重试行(常态),run_retry 清旗后这些行 row_nnz 留 0=空行 |
| arena 帽 | ~K:7376 `total_slots*12 > ght_cap` | `cudaMemset(d_overflow,1)` | 同上,且核不发射 |

修法(按审计案):两支都改登记行(heavy_prep 加 ovf_rows/d_ovf_cnt 参数走 atomicAdd 登记;
arena 帽支发射一个 32 线程登记核把 n 行全部登记)。触发件按你审码 §185-186 配方:
`GHT_MAX_BYTES=1`(arena 支)+ `HASH_EXPAND=1.0` 压出重试行;带病件应出空行、修复件应回退
merge3 或走重试。人口:2996 条 bins 行里 12 条有 BIN_HEAVY(审计口径)。

### 六、请裁

1. 五刀验收过线标准(带内 GM 超 A/A 两倍标准误 + ≥1ms GM≤1.005)按你 §4 的判法执行,
   若过线 → 我们 commit 入主线并进 428 confirm 队列;不过线 → 逐刀相位归因定位回退哪刀。
2. K:5326(流真重叠)预账下修后仍按你原排(P1′ 多 bin 中阵人口)动不动?
