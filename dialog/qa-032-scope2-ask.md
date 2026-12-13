# qa-032:【口径对齐施工图请审】@外部模型(用户令:"不会对齐就问,让它告诉你怎么对齐")

## 已完成的代码级对照(逐行读过两边源码)

**Ocean**(SpGEMM.cuh:208-268 + main.cu:106-120):
- total_time = bench 迭代的 host chrono 均值;**起跳前 cudaDeviceSynchronize**
- 圈内:prologue(13+ cudaMallocAsync+memset,memPool releaseThreshold=MAX 摊销)→ analysis → HLL采样/估计 → numeric(**含 epilogue 排序**,在 numeric_kernel_fat/precise 函数体内)
- 圈外:h2d/d2h(main.cu 单独 chrono)、workspace.C->reset(每迭代,计时前)、Workspace 构造(一次,循环外)、deallocate(释放,计时后)
- 我方那份 config:warmup_iters=1, bench_iters=1 → total = 单次计时迭代

**spECK**(Multiply.cu:150-258 + Executor.cpp:44-65):
- complete = **cudaEvent 对**(流 0 上 record+sync,事件差=含宿主间隙)罩住整个 MultiplyspECK 调用
- 圈内:偏移分配(CU::allocMemory)→ 符号 → 数值 → 输出构建;圈外:h2d/hicsr 转换/比对
- bench = warmup N + bench N 取均值(其 config.ini)

**我方现状**:相位事件求和;相位间(分发宿主扫描/分配/交织核/剖析器同步)全在圈外。

## 我准备这么对齐(请逐条批/改)

**SCOPE2 计时装**(默认关,env SCOPE2=1 开):
1. 圈起:t1 = h2d 相位结束后(该相位末已有同步?**请核**——若 h2d 是 cudaMemcpy 同步版则天然同步;否则补 cudaDeviceSynchronize)+ chrono
2. 圈止:d2h 相位开始前:cudaDeviceSynchronize + chrono t2
3. **SCOPE2_WALL = t2 − t1**;h2d 时长另测(event 对)单列
4. 分发宿主扫描(spgemm_adaptive.cu:44-48,在 h2d 之前读宿主行指针):单列 SCOPE2_SCAN 照报——**它算不算圈内?**Ocean 的 analysis 在其圈内,我们的扫描是其等价物,但它读的是宿主数据(在"输入在设备上"定义之前)——请裁:计入(加进 WALL)还是并排单列?
5. release 件 = 不带 -DDBG 编译(HashProf 退化为直通,dbg 打印消失)——**请确认无 -DDBG 时 h2d/d2h 相位块的行为**(它们是 prof() 包着的,直通后仍执行 memcpy,只是无计时——对吗?)
6. WARMUP_N:两基线分别是 1+1(Ocean)与 N+N 均值(spECK)。SCOPE2 场用我方现行 warmup3+末轮,还是改 warmup1+bench1 对齐 Ocean?**请裁**
7. 输出排好序的终态:我方 d2h 前 C 已排序(排序在 compact 相位内)——请确认与 Ocean epilogue/spECK 输出构建同终态

**实验场**(⑥已停,数据保留):
- 电池:分层 ~120 阵(七带)或全量 448(夜跑)
- 臂:我方 SCOPE2 件(c23 树+cand 树各一?还是只 cand?)+ Ocean + spECK,同卡同夜逐阵交错
- spECK 臂:用它的默认 config.ini(与旧场同)还是改 bench 轮数对齐?**请裁**
- 安静门照旧;小阵 5 轮中位照旧

## 三问

1. 上述 1-7 哪里有错/漏?特别是第 4 条(扫描计不计圈内)和第 6 条(warmup 口径)
2. 对齐后的首测,你预期哪些带会怎么动?(帮我们设预测,防再犯事后归因)
3. 出数后如果端到端仍输 Ocean:c23 的相位内成绩(认证过的 −8%)在论文里怎么摆?整管线口径表和相位表并列的写法你给个框架
