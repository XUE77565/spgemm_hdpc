# study/72:白盒成本模型 v1 —— roofline 形公式 + 影子 428 一致率(2026-11-30 凌晨,本机)

> BRIEF-2025-11-26 字面要求的第一版落地:`T_kernel = max(I/P_inst, B_L2/P_L2, …) + 固定项`,输入行签名,
> 输出预测时间比。全程零 GPU:K3 ncu(prof_p1,5 阵)+ DUMP_ROUTING 357 阵行签名 + CPU 精确 U(新算)。
> 外部模型周限额期间本机代做;它醒来后按本档 §7 的抽样设计接手优化(qa-018 Q3b)。
> 工具:`tools/costmodel/{symcsr,rowu_cpu,wb_prep,wb_regress,wb_predict}.py`。

## 〇、一句话

**白盒公式建起来了,三件里两件硬**:架构常数 P_I 与 L2 需求模型留一误差 ≤5%,指令模型 K3 内 ≤2-8%;
但 **★"翻到 L2 → 输"判据在影子上被证伪**(47 个翻转阵里 34 赢 11 平 2 输),且小行/巨行人口外推失效
——K3 只有 5 阵大行,辨识不了表长项与延迟地板。下一刀 = 按人口类型分层的 ncu 抽样(§7),不是调系数。

## 一、链

```
逐 bin 行签名(ΣF 乘积 / ΣU 唯一列 / Σa_len A 元素 / rows·HT 表槽)
  inst_hh  = 206·tbl + 34.6·F + 637·U + 1270·alen     warp-inst,各量按 /32 单位
  inst_bm2 = 28.8·F + 557·U + 1530·alen
  D_SM = inst / P_I            P_I = 4.97e11 warp-inst / peak-SM·s
  D_L2_hh  = 5.65e-8·F + 1.51e-6·U   (ms)      D_L2_bm2 = 2.29e-7·F + 1.13e-6·U
  T_arm = κ·max(D_SM, D_L2)    κ ≈ 1.58(两臂同,算比值抵消)
  R_pred = (t_off实测 − T_hh + T_bm2)/t_off实测     (非 HH 相位用影子 off 臂实测锚定)
```

## 二、数据对齐中的三个事实

1. **A·A 恒等式**:C = A·A,A = file ∪ file^T(去重对称化);dump 的 a_len/flop 与之逐行核对
   4000/4000(4 阵)——于是 U/maxbl/列重数可在 CPU 精确算(`rowu_cpu.py`,~14M 乘积/s,
   全库 357 阵 ~1h)。副产品:dump 的 `est` = 1.8×U 精确(中位),即 est 是输出行 nnz 的估计。
2. **P_I 常数**:K3 全部 30 个 launch(两族核、bin 4-8)`smsp__inst_executed / (sm__throughput%·T)`
   = 4.85–5.07e11——`sm__throughput` 就是指令发射吞吐,SM 需求 = inst / 4.97e11,无需再标定。
3. **K3 覆盖缺口**:(a)msc10848 的时长列单位标 ms 实为 µs(inst/P_I·T 一致性判定);(b)K3 每个 NT 实例
   只抓了大 launch(bin 6 素数档实例 <9,2719> 根本没抓;msc10848 bin7 行数与现分 bin 差 276)——
   可用 (阵,bin) 对只有 12 个/臂。**下次 ncu 必须 --launch-count 全抓并记 grid_size。**

## 三、三个模型(K3 12 点/臂,NNLS + 留一)

| 模型 | 形式 | R² | LOO 中位 | 物理解读 |
|---|---|---|---|---|
| hh 指令 | tbl+F+U+alen | 1.000 | **1.2-1.9%** | 每乘积 ~1 warp-inst(探测);每唯一列 ~20(CAS 插入+提取写);每 k ~40(循环/B_rp/分组);每表槽 6.4(清+两扫) |
| bm2 指令 | F+U+alen | 1.000 | **8.1%** | 每乘积 0.9(两遍);每唯一列 17(位图置位+键写+前缀);每 k 48(两遍 k 循环) |
| hh L2 需求 | F+U | 0.998 | **5.2%** | 每乘积 1.8e-9 ms(B16 读),每唯一列 4.7e-8(输出写:键+值两次部分扇区写) |
| bm2 L2 需求 | F+U | 0.999 | **4.6%** | **每乘积 7.2e-9 = hh 的 4×**(Pass1 读 + Pass2 二次读 + 逐乘积全局 RED);每唯一列 3.5e-8 |

- **L2 税的解析式**(★机理的定量化):bm2 把 L2 忙时从"按唯一列计"改成"按乘积计",每乘积 4×;
  hh 的 L2 忙时几乎全是输出写(TSOPF b8:U 项 1.20 / 总 1.30 ms)。这是"翻到 L2"的来源。
- **Σm² 争用项不需要**:模型搜索里 Σm² 从不进最优;TSOPF 争用最低(Σm²/F=2.4)却 inst/F 最高(36),
  真凶是短 B 行的每 k 开销(a_len/F=0.167)。"δ 争用项"在此数据里 = 每 k 固定开销的伪装。
- **表长项不可辨识**:tbl 与 U/alen 在 K3 内共线。把 tbl 钉到代码物理值(清+两扫 ≈ 11/单位)后
  LOO 24%、影子 ρ 0.42——K3 偏好 206,但它不是物理量,是"每行固定成本随表长"的混合体。
  **必须在有小行/巨行人口的 ncu 点上重标。**
- 时间模型:T = κ·max(D) κ=1.58,两臂相同(off 1.54 / cm2 1.64;给 bm2 单独 ×1.3 影子方向一致跌到 45%)。
  重叠系数 λ(T=κ(max+λ·min))K3 不敏感(λ∈[0,1] R² 0.891-0.896)。小 launch(81/234 行)T/D=6-29
  = 延迟地板,未建。

## 四、影子 428 验证(n=64 子集,U 库跑到 75/357 时的数字;全集终版见 §四')

- 标签:影子无门 cm2/off 中位比 r,<0.97 赢(39)/ >1.05 输(3)/ 其间平(22)
- 两遍式行集:按生产门 cw ≤ 该 bin 位图词数({8:4096,9:8192},其余 2048),超的留哈希

| 指标 | λ=0(纯 roofline) |
|---|---|
| Spearman ρ(log R_pred, log r) | **0.63** |
| 方向一致(R<1 vs r<1) | 73% |
| 三分类一致 | 73% |
| 赢家召回(预测赢→实测赢) | 80%(n=41) |
| 输家召回(预测输→实测输) | 33%(n=6;实测输 3 个抓到 2) |
| GM 实测 / 预测 | 0.935 / **0.858**(动态范围过宽) |
| log 误差中位 | 0.071 |

失效模式(逐阵表):
1. **小行人口外推失效**:atmosmodd/atmosmodj/thermal2/offshore/m14b/pf2177 的 T_hh 预测 > 实测总时间
   (frac_hh 1.3-1.7)——tbl 项把百万小行算爆;真机制是每块延迟地板(~3-7 µs/块),不是指令;
2. **赢家过乐观**:sinc18 0.76→0.43、sparsine 0.85→0.25、TSOPF 0.92→0.44:低 dup 大赢家被预测得赢太多;
3. **高 dup 族误报**:msc10848 0.973→1.23、nemeth01 0.995→1.15、s3dkq4m2 0.994→1.13、pkustk02 0.938→1.11。

## 五、★ L2 翻转判据判决:机理成立,推论不成立

- 机理(§三):bm2 的 L2 需求每乘积 4× hh——**成立**,R² 0.999;
- 推论"翻到 L2 主导 → 输":47 个翻转阵里 **34 赢 / 11 平 / 2 输**;未翻转 17 阵里 5 赢 11 平 1 输——
  **翻转与输赢几乎无关**。K3 自己就有反例:cfd2 翻到 L2 76% 照样 0.815 大赢;
  msc10848(67.6%)实测 0.973 是平不是输;s3dkq4m2(82.5%)0.994 平。
- 结论:study/71 §v1-③ 的"论文级"**降级为机理级**;"落点离 L2 峰的距离"不是路由判据,
  至少在 flop/HT ≤ 1.31 的人口里不是。输家的真机制要在输家自己的 ncu 点上找(§7e)。

## 六、这版的价值(老实账)

- 能用的:P_I 常数;L2 需求公式(两核);指令公式(大行人口内);方向一致 73% 的零 GPU 预筛;
  **CPU 精确 U 全库**(dup 回归 v2a 的数据直接有了,ΣF/ΣU 逐阵精确);
- 不能用的:绝对时间(κ/延迟地板);小行/巨行人口;输家判别(33%);"翻转→输"叙事。
- 对路线② 的直接含义:pkustk12 类(空带 (2.4,10))的收益账仍只能靠影子无门比实测,模型暂不可代。

## 七、下一刀:分层 ncu 抽样(回答 qa-018 Q3b;外部模型可改名单)

**目标**:把 K3 从 5 阵 12 点扩到 ~45 阵 ~150 点,覆盖 K3 缺的人口类型,辨识 tbl 项与延迟地板。
**不按赢家/输家抽,按人口类型抽**(输家的机制要在输家上看,但辨识模型要靠结构多样性):

| 层 | 选法(dump 可算) | n | 候选 |
|---|---|---|---|
| a 小行 | rows ≥ 5e5 且 a_len 均值 < 10 | 6 | atmosmodd/j/m, thermal2, offshore, m14b, germany_osm |
| b 巨行 | HH 行 ≤ 1e4 且 ΣF/行 ≥ 1e5 | 5 | c-big, CurlCurl_3, StocF-1465, pkustk12, hangGlider |
| c 短 B 行 | a_len/F ≥ 0.08 | 5 | TSOPF 族 ×3, sinc18, sparsine |
| d 高 dup | dup = ΣF/ΣU ≥ 20 | 5 | msc10848, nemeth01/18/19, s3dkq4m2 |
| e 影子输家 | r > 1.05 全部(与上重叠去重) | ≤22 | 逐阵 |
| f 空带 | 1.31 < flop/HT ≤ 10(路线② 目标) | 4 | pkustk12, net50, … |
| g K3 复测 | 原 5 阵 | 5 | 对齐新旧分 bin |

**必采计数器**(ncu 2025.1.1,每阵两臂各 1 发,计数器不需多轮不怕吵日):
`smsp__inst_executed.sum`;`sm__throughput`/`lts__throughput` pct_of_peak;**扇区级**:
`lts__t_sectors_op_{read,write,atom}.sum`、`lts__t_requests_srcunit_tex_op_read.sum`;
`dram__bytes_{read,write}.sum`;SMEM 原子/冲突:`l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_atom.sum`、
`l1tex__data_pipe_lsu_wavefronts_mem_shared_op_atom.sum`;**停顿**:`smsp__warp_issue_stalled_{long_scoreboard,barrier,short_scoreboard,membar,wait,not_selected,mio_throttle,lg_throttle}_per_warp_active.pct`;
`sm__warps_active.avg.pct_of_peak_sustained_active`;`launch__{grid_size,block_size,occupancy_limit_*,shared_mem_per_block_dynamic}`;
`gpu__time_duration.sum`。`-k "hash_heavy_kernel|hash_bm2_kernel" --launch-count 1000`(全抓)。
GPU1,~1-2 h;噪日可跑;报错即停。

**模型补项(数据到手后)**:①tbl 项重标(小行层给下界);②延迟地板 T_floor = rows/blocks_per_wave × t_block
(小 launch 的 T/D=6-29 直接给 t_block);③停顿分解验证"短 B 行 = long_scoreboard/barrier";
④扇区级 L2 字节替代 busy-time,D_L2 变成真正的字节/带宽 roofline。

## 八、复现

```bash
nice -n 19 python3 -I tools/costmodel/rowu_cpu.py /tmp/sigdump_u          # 全库 U(先 K3 五阵)
python3 -I tools/costmodel/wb_prep.py      # K3 对齐表
python3 -I tools/costmodel/wb_regress.py   # 三模型 + LOO
python3 -I tools/costmodel/wb_predict.py   # 影子验证
```

## 九、路线② 零 GPU 预账(qa-018 Q1,`tools/costmodel/route2_preaccount.py`)

门是行级的:flop/HT ≤ FX/100 的行进两遍式。逐行算 357 阵(dump 即可,不需 U):

- **空带 (1.31, 10] 在行级不空**:273 阵有行落在里面;FX=500 新放进 ≥20% HH 乘积的阵 **~160 个**,
  其中影子赢 ~150 / 平 / 输 3。pkustk12 新放 96%(r=0.612)、case9 100%(0.712)、TSOPF_FS_b9_c6 100%(0.721)、
  pkustk04 88%(0.770)、af_* 族 100%(0.85)、bone010 99%(0.906)、nlpkkt120 95%(0.919)、Flan_1565 99%(0.988)……
- **全集 GM 乘子**(R_partial = 1 − (1−r)·新放占比,影子无门比 r 作代理):
  **FX=400 → 0.9675;FX=500 → 0.9656**。0.9063 → ~0.876(吵日口径)。与 cm2 翻转的预测 −4.4%/实测 −3.8% 同量级,可信。
- **风险**:受影响 205 阵里实测输的只 3 个:Stanford_Berkeley(1.062,新放 22%)、Zd_Jac3_db(1.084,53%)、
  nemeth19(1.060,54%)——损失 6-8%,且 FX=400 比 500 少放一点。11 个影子输家 flop/HT ≥ 10,FX=500 碰不到,**无需双边门**。
- **兑现前必过**:①新增阵值级三判(nnz/值/签名,对照 FX=131)——大阵优先(bone010/nlpkkt120/Flan_1565/dielFilterV3*/
  audikw_1/Long_Coup_dt6/Cube_Coup_dt0/Bump_2911);②安静窗口配对计时(吵日只能 A/A 自证标带);③confirm 复测。
- 这是比瘦身/想法三都大的在手增量,且只是 env 常数——**建议 FX=500 为主、400 为对照臂**(0.9656 vs 0.9675 差 0.2%,
  500 多收 pkustk11/06/05 那批 3.2-3.4 的阵)。

## 四'、影子验证终版(n=327;U 库 339/357,18 阵读取器不兼容;中期 n=298 数字 ρ 0.48/方向 75.5%/输家 15 抓 10)

| 指标 | n=327(赢 173 / 平 133 / 输 21) |
|---|---|
| Spearman ρ | **0.504** |
| 方向一致 | 75.2% |
| 三分类一致 | 60.6% |
| 赢家 | 预测赢 234 中 66% 实赢 |
| 输家 | **21 个实测输抓到 16(召回 76%)**;预测输 51 中 16 真输(精确 31%) |
| 预测失效 R≤0 | 28/327(小行人口,T_hh 预测 > 实测总时间) |
| GM 预测(截断 0.05) | 0.619 vs 实测 0.939 → 动态范围严重过宽 |
| ★ 翻转判据 | 288 翻转阵 = 167 赢 / 101 平 / 20 输;未翻转 39 = 6/32/1 → **全集再证伪** |

### 中期数字(n=298,U 库 310/357 时)

| 指标 | n=298(赢 166 / 平 117 / 输 15) |
|---|---|
| Spearman ρ | **0.48**(n=64 小子集时 0.63——大阵进来后小行/巨行失效拉低) |
| 方向一致 | 75.5% |
| 三分类一致 | 60.7% |
| 赢家召回 / 精确 | 67% / 预测赢 223 中 166 实赢 |
| 输家召回 / 精确 | **15 个实测输抓到 10(67%)**;预测输 40 中只 10 真输(精确 25%,高 dup 族误报) |
| ★ 翻转判据 | 259 翻转阵 = 160 赢 / 85 平 / 14 输;未翻转 39 = 6/32/1 → **再证伪** |

判读:v1 有**粗排序力**(方向 3/4 对、输家召回 2/3),但动态范围过宽、人口外推失效,**不能当路由器用**;
作为"哪些阵值得进 ncu/值级验证"的零 GPU 预筛够用。失效与 §四 一致,靶在 §7 的分层抽样。
