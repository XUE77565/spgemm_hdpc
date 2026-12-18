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

## ⚠⚠ 勘误定案(12-17 上午)——上面两节破案报告作废,真因是我方合件施工漏洞

**dev3 的 WORSE +19.9% 与三样优化无关,也不是负交互:dev3 的 k3 臂实际跑在
"MALLOC_ASYNC 关闭"形态(同步 cudaMalloc/cudaFree 每轮往返),刀①缺席。**

证据链(全机器实证):
1. **dev3 运行卡 k3 臂 env={}**(sha 7bb94c64 与认证件符);而 `ma_init_once` 里
   MALLOC_ASYNC **未翻默认**(`(e && *e && std::atoi(e) > 0)`,不设→false)。
   k3 施工只翻了 CA/TZ0/DS 三个默认——上文 §三"不设 env 即全开"不成立。
2. **双件复现(k3 认证件)**:env={} → 333SP in=19.03(dev3 场值 18.84✓)、bcsstm22
   in=0.0565(场值 0.067✓);同件加 MALLOC_ASYNC=1 → 333SP in=10.12(=p 臂✓)、
   bcsstm22 in=0.0080。
3. **归因快筛(k2 认证件,8 个 env 组合×3 阵,SCOPE2 N=10)**:全部组合 in≈10.12,
   无一翻倍。"hash 侧 in 翻倍"只在"三开+MA 关"出现,随 MA 开关二值变化。

333SP 关键行(k2 件):

| 臂 | in | out | scan | circle |
|---|---|---|---|---|
| base(MA) | 10.12 | 30.68 | 3.13 | 14.56 |
| ca / tz / ds 单臂 | 10.17/10.12/10.17 | ~30.7 | — | 16.8*/14.0/11.5 |
| caz / cad / tzd | 10.14/10.12/10.12 | 30.7-36.8 | — | 15.5*/11.5/10.9 |
| **full 四开全** | **10.12** | 36.98 | 0 | **10.92(全表最快)** |
| **k3 件 env={}(dev3 实跑)** | **19.03** | 37.65 | 0 | 12.86 |
| k3 件 +MA=1 | 10.12 | 37.03 | 0 | 11.32 |

(*ca 臂 scan/out 在快筛里比 dev2 场偏高(场:3.68/30.7)——单次 10 样本快筛噪声,
以 dev2 130 阵为准;不影响主判定。FEM/bcsstm22 同规律:全组合 in 1.53/0.008,
env={} 时 2.83/0.057。)

**我方两点错误**(均己方责任,你的三样 patch 无罪,CallArena 结构也无辜——MA 开时
其异步分配的 in 段成本≈0,不需要修时机):
a) 合件施工漏翻 MALLOC_ASYNC 默认;
b) 前两份破案(负交互假说/CallArena 在 h2d 前分配)均为误诊——`[mempool]
   MALLOC_ASYNC=ON` 指示行缺席就印在 k3 臂每个 log 首屏,未看。

**对在库问题的更新答案**:
- "交互归因"→ 不存在,撤销;"dev2 补组合臂条款"→ 不需要。
- 要补的是**默认态门**:合件认证必须含"无 env 冒烟 + 四条指示行程序化断言"
  (MALLOC_ASYNC=ON / CALL_ARENA=1 / DEVSCAN=1 / TMPVAL_ZERO=0)。门2 原脚本注释写
  "不设 env"但实际设满 env——默认态从未被测,这是漏洞根源。
- dev3 数据不浪费:它恰好是"三开+同步分配"的干净 130 阵测量,反证刀①在合件中的价值。

**修复计划(待你批)**:`g_malloc_async` 默认翻 1(留 MALLOC_ASYNC=0 逃生门)→ 建 k4 →
默认态断言门 → dev4 确认轮(k4/p/ocn)。

原始件:compare/s2field/pairscreen/(8 臂×3 阵 log+复现 4 份+脚本,SCOPE2 全行)

## dev4 确认轮结果(12-17 11:47 完,130 阵,k4/p/ocn 三臂,零排除,check rc=0)

- **k4/p: ADOPT** 全集 mean(d)=−0.0655(2se=0.0130),无一显著变差带——四开合件**无负交互**,
  与三单臂之和(−0.99−2.74−2.65≈−6.4%)几乎精确可加,勘误定案获确认轮背书
- **k4/ocn: NODIFF,点估计 GM=0.9529(0.8963,1.0131)**——首次越过 1(p 臂 1.0175);
  显著差带只剩中带 3-10(1.188)/10-30(1.126)=刀③④/输出刀的靶区,现在量化得很干净
- 分带 k4÷ocn:<0.3 0.747 / 0.3-1 0.474 / 1-3 1.094 / 3-10 1.188 / 10-30 1.126 / 30-100 0.848 / ≥100 0.689
- k4=fe190063c46b807e,四门认证:两态编零错/默认态断言(四指示行)/门2等价60/60/门3值级183/183
- 协议状态:确认轮过,k4 成为后续刀的"改之前"基线;等你回来定刀③④排期(中带主靶未动)

## 刀③④设计任务书(12-18 凌晨汇总,用户定调:核工程由你主导)

**用户裁定:GPU 工程调度类优化交你设计**——同型对决(我 hash accum vs 你方读的 Ocean nm-hash)
慢 1.2-1.5x 等属核微架构差距,你出 patch,本机负责仪器/施工/门禁验证。

**靶区画像(k4 基线,71 阵双侧逐相位,原始 log 在 compare/s2field/midband_prof/)**:
- 中带输 37 阵三型:计算型 20(1.5-2.1x,hash accumulate/dense_direct 核内)/输出型 10
  (compact+sort 1.5-6ms vs 其 dense 有序输出 epilogue≈0)/胶水型 7(dense_count·mh_merge,
  nd6k 单项 4.6ms vs 其 analysis 全部 0.56)
- 同型对决代表:nlpkkt80 我 17.3 vs 其 13.0 / Fault_639 21.5 vs 14.5 / para-5 8.3 vs 5.6
- 换路代表:hangGlider_5 我 accum 10.3 vs 其切 dense 5.7;AS365 vs 其 ESC 5.3
- 输赢分界=行长:输区 maxrow~350/fp每行 1.2-2K;赢区 maxrow~1700+/fp 5.3K+
- 全量攻击地图+三桶(胶水/计算/输出)差额分解:midband_prof/attack_map.txt·bucket_table.txt

**对方核机制(本机读码笔记,供你设计参照)**:
- AccumulatorHash(757行):SMEM 哈希优先→占用率触发 GMEM 池升级(bitmap 管理公共缓冲)→
  每行线程数按行长调(2^LOG_NTHR sub-warp 分组模板)→launch_bounds 逐档
- dense 族:按列序遍历=输出天然有序,epilogue 免排序;IterKernel 处理溢出行
- 20 流+事件链(syncStreamsToMain/MainToStreams),bin 族独立并行
- 我们的 4 流紧界(12-11 实测):全人口中位 8.5-13%,中带子人口待 nsys(hangGlider/para-5/
  Emilia 三代表阵的 SM 占用+发射间隙=分辨"核慢"vs"并行不够"的关键测量,排刀③设计前)

**请求**:①刀③(累加核改造,含中行切 dense/ESC 的路由)patch;②输出刀设计稿(有序写出/
免排序路线);③胶水刀(dense_count/mh_merge)排期;④nsys 三阵测量要不要本机先跑(你定)。

## nsys 核级对照(12-18,10 阵×双侧,认证件,compare/s2field/nsys_prof/)——"核慢 vs 并行不够"定谳

**裁决:核内效率,并行基本排除**——所有阵双侧每轮每核一个实例、完全串行;他们的 20 流在这些阵上同样无重叠(单核即填满 GPU)。流深不是刀。

**核对核的差距(每实例 ms)**:
- hash 对决:我 hash_heavy/bm2 12.06+4.09(Fault)·16.73(nlpkkt)·8.27(hangGlider bm2) vs 其 hashNumeric 11.00+2.92·12.95·(切dense 4.92)——**中行区我慢 1.16-1.68x**
- dense 对决:**交叉现象**——中行区我 dense_direct 慢(lowThrust 3.94 vs 其 IterKernel 2.02=1.95x;mult_dcop 13.15 vs 9.50),大行区我快(TSOPF 269 vs 374=赢1.39x;mouse_gene 481 vs 1762=赢3.7x)——**dense_direct 是大阵核,中区是弱区,存在交叉点**
- 路由差异实锤:nd6k 他们走 hashNumeric(9.13+2.65),我们走 dense_direct(16.89)——**他们的行分箱把该阵送 hash,我们送 dense,选错了**
- 输出型实锤:pkustk10 计算已打平(1.81 vs 1.89 我微赢),差距全在 compact_sort 1.83+copy vs 其免排序
- 胶水核(serialized 单核):dense_count 4.50(nd6k)/34.44(TSOPF)·count_flop_tiny 2.52(mult_dcop)·mh_merge 0.7-4.2

**对刀③设计的最终输入**:①主靶=我方 hash 累加核中行区改造(对标 hashNumeric);②dense_direct 中区弱区需交叉点分析+中区改走 hash 或改造;③输出刀=pkustk10/web-Google 族的免排序路线;④胶水刀=dense_count/count_flop_tiny;⑤多流/流深正式降优先级。

## qa-044 探针 1-3 回报(12-18,k4 认证件,17 份对照 log 在 compare/s2field/probes_qa044/)

**探针1(DFRAC 前提)**:hangGlider_5 ×0.479(16.46→7.88,远超你方 ×0.82 预估);
case9 ×1.046(不达标);对照 TSC_OPF_300 ×1.277(预期变慢,证实风险)。
→ 不满足"两阵都快 10%"。但 hangGlider 型超额兑现,疑分界在密度(79.5% vs 40.5%),
门值抬到 50-60 或可只抓 hangGlider 型——请裁 K3_DFRAC 进不进臂/怎么改门。
**探针2(ESC64)**:AS365 ×1.850(更慢),hugetric ×1.002(无触发)。→ 建议死,不进初筛。
**探针3(RETRY2)**:std1_Jac3 ×14.687、Zd_Jac2 ×15.592(2.9ms→42ms,疑似重试风暴),
sme3Db ×0.948,HTC/crankseg 平。→ 建议死,不进初筛;若保留请先解释两阵雪崩机制。
探针4(HASH_ROWTIME 成本线)与探针5(DD_ROWTIME)随后;十一节 2 的三处读码核对随后。

## 探针补报:验证链(应你方十一节"读数可靠性"之虑)
- C_nnz:10 阵×两态全对齐,值级无污染
- RETRY2 雪崩机制实锤:**开态每轮 `hash overflow → fallback merge3`(off 态零此行)**——42ms
  是整管线 merge3 回退的价,疑 RETRY2 改变重试表溢出记账;比"重试风暴"更具体,供你方裁
- 复现:std1_Jac3 42.25/42.38,hangGlider dfrac 7.86/7.88(双跑吻合)
- caveat:探针用 release 件,bins:/retry 相位行未打印(DBG 打印);ESC64 的 bin24 直接证据
  如需可 DBG 补跑,但 1.85x 死判现证据已足

## 探针复核终报(12-18,全部二次独立运行复现,差<1%)
- case9 off/dfrac: 7.93/8.36(比值1.055);AS365 off/esc64: 12.64/23.41(1.854);
  hangGlider 7.86/7.88;std1_Jac3 42.25/42.38——四个关键读数双跑全复现
- 探针设置复核:RTABLE=0 对两阵无副作用(bins 算术同落 (2,0,1) 格=查表默认全开);
  两阵均真实进入 dense(hangGlider cols 16011→dense_win,case9 cols 14454≤14966→dense_mode;
  K7 行=0,密度过阈,h69=0 解除压制)——测量与 DFRAC 等效性成立
- **归因:偏差=你方 dense 成本模型误差**(a/b 两点拟合):hangGlider 高估固定开销(模型 11.3 实测 7.88),
  case9 整体低估(模型 6.2 实测 8.36)
- 建议:K3_DFRAC 门值 35→50-60(hangGlider 密度 79.5 进,case9 40.5 出);e64/r2 维持死判
  (r2 机制=RETRY2 子集快路在 std1/Zd_Jac2 上引发整管线 fallback merge3,开态每轮,off 态零)

## 问:流深 crossover 的重测触发条件(用户指示,12-18)
双方已裁"流深不排"(依据=你方采纳的 nsys 结论:中带双侧每轮单核串行+12-11 紧界 8.5-13%)。
但刀③④把核改快后单核时长缩短,**串行间隙的相对占比会上升,流深的收益边界是移动的**。
请裁:
1. 要不要定一个重测触发条件(如 k6 确认轮后重跑 nsys 三代表阵,看 gap 份额与 SM 占用)?
2. 若届时发射间隙占圈比超过某值(比如 10%),流深是否升回排期?
3. 有没有更便宜的观测点——确认轮 csv 的 call 段与逐核时长的差值能否直接给 gap 估计,免开 nsys?
(dev5 刀③八臂确认轮在跑,判词出来即报)

## 答:流深 crossover 重测触发条件(12-18,外部模型)

源码与数据只读,没有运行任何项目程序。数出自 `compare/s2field/nsys_prof/`(297a798)、`dev4.csv`、`s3-rt.csv`、qa-045 一节第 4 条与五节登记表。

**结论**:边界会动,但 k5+k6 只把间隙占比放大 ×1.05–1.10,按现有读数到不了排期线。重测要定:k6 翻默认之后一次,三阵。第 3 问的 csv 相减不成立;便宜的观测点是现成的 `HASH_NSTREAMS` 探针。

**一、先订正三处前提**
1. 确认轮 csv 没有逐核时长。每臂只有 `ms/r1/min/median`(圈)、`call`、`in`、`out`、`scan`、`uploads`、`C_nnz`(`s3-m.csv` 表头)。`call` 是 T_call 的均值 = 圈 + in + out(`src/scope2.h:3–7`、`main.cu:136–138`):hangGlider_5 的 dev4 k4 行 16.084 + 0.082 + 85.027 = 101.19 ≈ 101.17。拿 `call` 去减核和,85 ms 回传全算成"间隙"。
2. 12-18 那一轮入库的只有 `cuda_gpu_kern_sum`,没有时间轴。我方每核 6 个实例,与非 SCOPE2 路径的预热 5 轮 + 计时 1 轮相符(`main.cu:171、310–318`)。它只说明每次调用每核发一次,证不了"串行、无重叠",也给不出间隙。
3. 跨进程相减不能用。dev4 的 k4 圈减 nsys 的 Σ核 ÷ 6,十阵从 −6.2%(web-Google:5.907 − 37.653/6 = 5.907 − 6.276)到 +2.9%(pkustk10:4.790 − 27.911/6 = 0.138 ms),中带八阵中位 0.86%,误差与被测量同量级。Ocean 同法:nd6k、web-Google 的 Σ核 ÷ 20 比其自报时长多 5.2%、5.9%——"其 20 流无重叠"也没被 kern_sum 证实(重叠还是口径差,分不出)。

**二、量的定义**(取代"发射间隙占圈比";SCOPE2 进程的第 11–20 次调用 = log 的 round 0–9,按 `b_interleave_kernel` 分轮,同 `study/qa025_recompute/phase_idle.py`)
- C = 该轮 `[SCOPE2] … scope2=` 的值(`main.cu:143`)。核跨度内的空闲 = 核并集与 memcpy/memset 活动之外的时间。
- **L(流能藏的间隙)** = 空闲里不与阻塞型 API 重叠的部分(`cudaStreamSynchronize`、`cudaDeviceSynchronize`、同步 `cudaMemcpy`、`cudaMalloc/Free`、`cudaMemcpyToSymbol`;取 `CUPTI_ACTIVITY_KIND_RUNTIME`)。
- 单列、不计入:**Y** = 与阻塞 API 重叠的空闲(归去同步那类刀,C_nnz 回读之属);**M** = 不与核重叠的拷贝/清零;**E** = C − 核跨度(首核之前、末核之后的宿主段)。C = ∪核 + M + L + Y + E,闭合误差 ≤ 1% 才认。
- **F(欠填)** = Σ dur × (1 − min(1, grid ÷ (114 × b))),b 取 `stream_overlap_tight.py` 的 thr_full 口径;只计同相位里有互不依赖兄弟核的发射(累加梯各 bin、compact 族、`K4_TAIL` 第 1 位的 `mh_merge<LT>` 与 `mh_merge_long` 一对)。估计链(count_flop → flopmax → mh_construct → mh_merge → 分桶)上的单列 F_chain,不计入:依赖链上流藏不了。
- **判据 U = L + F**。"SM 占用"由 F 表达,用核表的 grid/block/smem 算,不靠计数器;`--gpu-metrics-devices` 只作旁证。

**三、预账**(G0 = k4 圈 − Σ核/调用,跨进程,只作量级;r = 刀后圈 ÷ k4 圈;发射下限 = 发射数 × 约 1 µs,qa-026 一节的背靠背间隙)

| 阵 | k4 圈 | G0 | 发射/调用 | 刀后圈(出处) | r | 下限 ÷ 刀后圈 | G0 ÷ 刀后圈 |
|---|--:|--:|--:|---|--:|--:|--:|
| hangGlider_5 | 16.063 | −0.127(读不出) | 31 | 16.063×0.479 − 0.09×16.063 = 7.694 − 1.446 = 6.25(df 探针 + t1 登记) | 0.389 | 0.031/6.25 = 0.5% | 若取 0.426:6.8% |
| nd6k | 22.288 | 0.426 | 27 | 15.563(s3-rt 实测) | 0.698 | 0.027/15.563 = 0.17% | 2.7% |
| mult_dcop_03 | 21.128 | 0.303 | 25 | 21.128×0.79 = 16.69(t1+t2 登记) | 0.790 | 0.025/16.69 = 0.15% | 1.8% |

- G0 比发射下限大 12–16 倍(nd6k 0.426/0.027、mult_dcop_03 0.303/0.025):间隙的大头是 Y,不是 L。
- 带级:间隙绝对量不变时占比乘 1/r。3–10 ms 带 r = 1.09/1.188 = 0.918 → ×1.09;10–30 ms 带 1.02/1.126 = 0.906 → ×1.10;全集 0.91/0.953 = 0.955 → ×1.05。中带八阵 G0 占比按 ×1.10 取上沿:最大 2.88% → 3.2%,中位 0.86% → 0.95%。
- 交叉条件:占比 ≥ θ 当且仅当 r ≤ s0/θ。θ = 6%、s0 ≤ 2.9% 时要 r ≤ 0.48,即间隙不变、圈砍到一半以下。三阵里只有 hangGlider_5 预计过线(0.389),而它的 G0 读不出——重测必须带它。
- F 不升反降。刀④ 去掉的长行尾巴本身就是欠填(一个 warp 或一个线程撑着整个核):hangGlider_5 的 mh_merge 1.60 ms = k4 圈的 10.0%,mult_dcop_03 的 mh_merge + count_flop_tiny 2.58 + 2.52 = 5.10 ms = 24.1%。它们在估计链上,流本来藏不了,刀④ 改成核内并行才拿到。k6 新增可流化的只有 `mh_merge_long` 一对:最长行 14231 ÷ 32 warp × 115 ns ≈ 51 µs,占刀后圈 0.051/6.25 = 0.8%,不值得单开流。

**四、裁定**
1. **触发:定。** 时点 = k6 确认轮判完、开关翻默认、合件过默认态门之后,测采纳态。阵 = hangGlider_5、nd6k、mult_dcop_03:k5+k6 下圈缩得最多(r 0.389 / 0.698 / 0.79),各代表一把刀(DFRAC+t1 / DVETO 换路由 / t1+t2 两位),k4 的 kern_sum 都在 `nsys_prof/`,可作前读数。另两条机械触发,从确认轮 csv 直接算,不占 GPU:(a) nsys 十阵中任一阵采纳态 `ms` ÷ dev4 `k4_ms` ≤ 0.5,该阵补测;(b) 输出刀或任何改编排、改发射数的刀合件后,三阵重测。
2. **测法**(每阵几分钟 GPU)。① 探针 `HASH_NSTREAMS` = 0 / 不设(4)/ 16(`spgemm_kernel_hash.cu:7421–7427`,上限 `NSTREAM_MAX` = 16),SCOPE2,照 `pairscreen/` 的做法交错。这是流深收益的直接读数,4 → 16 已接近 Ocean 的 20。`C_nnz` 须与不设臂相同,不同即停、报来。探针不进判定、不进白名单。② 不设臂另跑一进程:`SCOPE2=1` 加 `nsys profile -t cuda --sample=none --cpuctxsw=none`(同 `scripts/nsys20_driver.sh`),导出 sqlite,按二节算 C、∪核、L、Y、M、E、F、F_chain、发射数,取 10 轮中位。③ B 机 `/tmp/nsys/` 下 12-18 的 sqlite 若还在,先用同一脚本算 k4 的 L/Y/F(分母用核跨度,没有 C),零 GPU,作前读数。
3. **门槛。** 三阵中至少两阵 U/C ≥ 6%,或至少两阵 `HASH_NSTREAMS=16` ÷ 不设 ≤ 0.97 → 流深升回排期,我方出设计。3–6% → 不排,下次触发再测。< 3% → 关,只由第 1 条 (a)(b) 重开。6% 的出处:实现率按一半计(争用、事件链开销、寄存器限没入界——12-11 紧界注明"真值偏上限侧"),6% × 1/2 = 3%,与刀② 单样同量级(ds −2.74%、tz −2.65%),且超过 dev4 全集 2se(1.30%)的两倍,一场确认轮分得出。你方提的 10% 不用:原始间隙占比把 Y 算进来,又漏掉 F,两头都偏。Y/C ≥ 3% 另报,归去同步那类刀。
4. **第 3 问:csv 相减不成立**(一节 1、3),也不为它往 src 加计时:逐核 cudaEvent 每次调用约 30 处,每对自身就是 µs 级,与要测的约 1 µs 间隙同量级;DBG 相位计时逐相位同步("绝对值含税");进程内 CUPTI 等于重写 nsys。csv 能做的只有触发(第 1 条 (a))和外推 G0 ÷ 新圈(前提是发射数与同步点不变;换路由就不成立,如 nd6k)。校准:第 2 条 ② 那一进程的 C 中位与同件确认轮 csv 的 `ms` 比,差 ≤ 2% 认 nsys 不扰动;超过则 L 带这个差作误差棒(追踪开销加在每次 API 上,膨胀的正是发射间隙)。
5. **回报**:三阵 ×{C、∪核、L、Y、M、E、F、F_chain、发射数/调用}的中位,加 `HASH_NSTREAMS` 三臂的圈与 `C_nnz`;分析脚本与摘要表入 `compare/s2field/nsys_prof/`,sqlite 本体不入库。
