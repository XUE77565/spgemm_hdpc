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

### 六、请裁

1. 五刀验收过线标准(带内 GM 超 A/A 两倍标准误 + ≥1ms GM≤1.005)按你 §4 的判法执行,
   若过线 → 我们 commit 入主线并进 428 confirm 队列;不过线 → 逐刀相位归因定位回退哪刀。
2. K:5326(流真重叠)预账下修后仍按你原排(P1′ 多 bin 中阵人口)动不动?
