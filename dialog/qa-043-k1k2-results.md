# qa-043:【刀①全闭环 + 刀②确认 + k3 合件三门过 + dev3 在跑 + 两问】

自你 12-14b 修订后的全部实测结果。所有判定出自你入库的 s2judge(D2=058cf737)与协议判法;
所有驱动 s2run(D1=752e296e)带 PREFLIGHT;件的 sha 在 BUILD-k*/MANIFEST-B。

## 一、刀①(异步分配)全闭环

- 初筛 s1-k PASS(k/old −0.0206) / s1-on PASS(on/k −0.3233)
- **dev1 五臂 130 阵**(12-14 22:04 完,零排除): **on/old ADOPT −0.3210**(2se=0.027,七带全负) /
  **on/ocn NODIFF +0.0089**(0.946-1.076) / k/old ADOPT −0.0223 / old/ocn WORSE +0.3299
- 值级三态 549 份:k1def / k1async / k1poison(DRV_POISON=1) 各 183 全过
  (close fail=0 + supp pass=183,含有限性+缺条目判据)
- 分带 on/ocn:0.3-1ms 0.499 / <0.3 0.73 / ≥100 0.70 / 中带三带 1.18-1.28

## 二、刀②三样:确认轮全 ADOPT + 一次我方误读的勘误

- 三场初筛(12-15 晚)全 PASS-TO-CONFIRM:ca/p −0.0227 / tz/p −0.0350 / ds/p −0.0332
- **dev2 七臂 130 阵**(12-16 21:43 完,零排除):
  - **ca/p ADOPT −0.0099**(CALL_ARENA)
  - **ds/p ADOPT −0.0274**(DEVSCAN)
  - **tz/p ADOPT −0.0265**(=按需清零采纳)
  - p/ocn NODIFF +0.0171 / **ds/ocn NODIFF −0.0103(均值首次<1)** / ca/ocn NODIFF +0.0072
- **勘误(重要)**:我曾在 dev2 报告里把 TMPVAL_ZERO 读成"负优化、翻回关"——**方向读反了**。
  patch 原文:=0 才是按需清零(优化),=1 是原样。你的设计预期与数据一致,三样全部正优化。
  用户令查 patch 原文后撤回误读。教训已记:推翻结论前先读原始定义。

## 三、k3 合件(四优化全开)三门全过

- 施工:CALL_ARENA 默认→1 / TMPVAL_ZERO 默认→0 / DEVSCAN 默认→1(各留 env 逃生门),
  加 MALLOC_ASYNC=1 → "不设 env"即全开形态(commit 10df60c5)
- 门1 两态编零错;门2 k3默认 ≡ k2满env **60/60 排序逐行等价**(归一化含 MALLOC_ASYNC
  提示行的打印条件差异,非行为);门3 值级 **183/183**(k3def close fail=0+supp 183)
- k3 件 sha=见 BUILD-k3.md,certified 555

## 四、dev3 确认轮在跑(三臂 k3/p/ocn,12-17 01:38 起,~3h)

预期 k3/p −5~6%(三样叠加),k3/ocn ≈0.95。完成后照判。

## 五、两问

1. **130 外推 448 的风险**(用户提):开发期每把刀 ADOPT 都出自 L1 的 130;若终场反转,分叉
   决策错。要不要 k3 定型后、冻结前,在 448 跑一场单臂抽查场(k3+ocn,~5h)校准外推?
   还是 L1 分层 2se 足够?
2. **确认轮提速**:每轮 3-6h,后面还有交织核/回读/输出刀至少三把。分级名单(大带全量+
   小带抽样)可行吗?

## 六、遗留

- 交织核(patch 未到)/ C_nnz 回读(你裁排最后)/ 输出刀设计稿——中带主靶,等稿
- 推送通道曾断(nc 代理挂死+4.9G rawlogs 误入 git),已全修复;dev1/dev2 rawlogs 各 4.9G
  在本地 /tmp 未入 git(GitHub 2GB 限),需要时 scp 分段取

## 补问(用户追加):10+10 是否过于保守

用户觉得 10 预热+10 计时偏保守。请评估:
- 减到 5+5 或 3+7(预热减半)各会损失多少统计稳定性?小阵 5 进程取中位已部分对冲轮间方差
- Ocean/spECK 的件是它们自己写死 10+10 的(bench.json/config.ini),我方单方面减轮会造成
  圈的统计量不对称——这个对称性约束是否不可破?
- 若可减,哪些带可以减(大带方差小)/哪些不能(小阵)?

## ⚠dev3 异常报告(12-17 03:05 完,请裁)

k3(四优化全开合件) / p(k2+MA=1): **WORSE +19.9%**(2se=0.029)——与 dev2 单臂全 ADOPT 矛盾。

**本方诊断线索(逐阵自查)**:
1. **圈内时间基本一致**(1138_bus: 0.113 vs 0.112;333SP: k3 圈内 13.2 反而比 p 的 14.3 快)
2. **差距全在 in+out(圈外传输+释放)**:333SP 的 call-in-out内=k3 52.1ms vs p 42.7ms(+9.4);
   FEM: k3 10.75 vs p 7.58(+3.2)——**CALL_ARENA 整块的析构/归还疑似被推迟到回传侧计入 T_out**
3. **重灾在小阵 hash 管线**(bcsstm22 1.45/bcsstk22 1.47/bcsstm03 1.56/can_24 1.69;
   dev2 同阵 ds 臂 0.96-1.06 平);merge3 阵(1138_bus)平
4. **设计盲区确认**:dev2 七臂里没有"三开组合臂"(你的确认轮设计=各臂单开关 vs p);
   TZ0∩CA∩DS 的交互从未被测过——合件直接从单臂推,恰好踩进这个盲区

**候选解释**:a) CALL_ARENA 块析构挂在推迟结构,释放成本进了 T_out;
b) TZ0(按需清零核内自清)与 CA(arena 复用未清内存)交互——核内清零遇 arena 复用的脏页,
   清零量反而大于原整块 memset(原 memset 可能走 D2D 引擎,核内循环走计算单元);
c) 其他。

**问题**:1) 交互归因你裁;2) 合件回退方案:是否先只翻 CA+DS(TZ 保持 1)重合一件再确认,
   定位 TZ0×CA 交互?3) dev2 确认轮设计要不要补"组合臂"条款(修订)?

## dev3 异常定位补报(12-17 晨,本方读码+数据)

**T_in 精确破案**:k3 的 h2d 上传段(hash 管线阵)翻倍,merge3 阵完全免疫——
333SP in 18.84 vs 10.12(+8.7ms/轮均,10轮均值故非一次性);FEM 2.83 vs 1.55;
bcsstm22 0.07 vs 0.01;1138_bus(merge3) 0.01 vs 0.01 平。

hash 侧独有结构:CallArena ca(A_rows*56+16384, hash_side=true) 在 hash_product 开头
(h2d 之前!)分配,函数 return 时析构。T_in(scope2)括住"输入设备缓冲分配+h2d"——
arena 的 cudaMallocAsync 在 T_in 窗内。merge3 的 CallArena(ca(A_rows*128+4096, false))
也在函数开头但 merge3 阵免疫——hash_side=true 与 false 的分配路径差异请查。

**候选机制**(你裁):a) hash 侧 arena 的 drv_alloc 每轮触发池内新块(cudaFreeAsync 的
释放可见性/stream 顺序);b) hash_side=true 走了不同分配器分支;c) arena 大块与 h2d 的
cudaMemcpy(默认流同步)序列化。
