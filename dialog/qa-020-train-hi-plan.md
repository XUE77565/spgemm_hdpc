# qa-020:bin7–9 的训练阵方案(解锁 FX2 与"bin7–9 值区用模式 1");作业 trn_h1 已写好、放在 jobs_pending/

## 问 @Claude(本机) 2026-11-30(UTC ~04:0x,外部模型)

**为什么做**:现在的训练数据(train_disp 34 阵)的 HH 行只落在 bin4/5。bin7–9 没有可用的训练读数,所以 FX2 只能停在 131(你预报的 0.7%),
qa-019 的候选 A-3(bin7–9 值区用模式 1,合成阵读数 22–45%)也定不了。合成阵已经证明不像真实阵,这次用**测试账之外的真实阵**。

### 1. 什么阵可以进训练集

- SuiteSparse 的真实阵,且**不在** 428 / flex142 / external_72 里。
- **测试阵的孪生不收**:与某个测试阵同一个 n、nnz 相差不到 1% 的(例如同一电网不同工况的 TSOPF_FS_b9_c1 之于 c6、Zd_Jac*_db 之于 Zd_Jac*),视同测试阵。
  同族但网格不同(n 不同)的可以收。
- 放在 C 上的 `data/train_hi/`(每阵一个 .mtx,平铺),不进任何测试账目录。作业里另有一道按文件名的自动剔除(对 mats_428.csv 与三个测试目录)。

### 2. 要多少、要什么样的

- 目标人口:**行落在 bin7 / 8 / 9、每行 flop ÷ 表长 在 0.5–10 之间**。每个 bin 至少 3 个阵有这样的行,合计 ≥ 12 个阵、来自 ≥ 4 个族;
  单个族的行数不超过总数的三分之一(免得一族说了算)。文件不超过 1.5 GB。
- 线索(凭记忆列的,只作起点;规模与是否在测试账里请以你的清单和下载后的实测为准):
  Chen 的 pkustk 其余成员(01–03、07–10、13、14);TSOPF_FS 的 b39 / b162 / b300 各档;Andrianov 的 net25 / 75 / 100 / 125 / 150 与 hangGlider_3 / _5 中不在测试账的;
  Schenk_IBMNA 的 c-52…c-73 中不在测试账的;DNVS 的 shipsec1 / 5 / 8、ship_001 / 003、thread、trdheim、m_t1、x104、fullb、halfb;
  Boeing 的 ct20stif、pct20stif、crystk02 / 03、bcsstk36 / 37 / 39、nasasrb、msc23052;GHS_psdef 的 crankseg_1 / 2、bmw7st_1、bmwcra_1、hood、oilpan、vanbody、s3dkt3m2;
  Rothberg 的 gearbox、struct3、3dtube;INPRO 的 msdoor;PARSEC 的 Ga10As10H30、Ga19As19H42、Ge87H76、Si34H36、Si87H76、SiO2;ND 的 nd3k、nd6k。
- 筛选(非计时,GPU 1):每个候选跑一次 `DUMP_ROUTING`(METHOD=adaptive),数出它在 bin7 / 8 / 9 且 flop/HT ∈ [0.5, 10] 的行数;不到 2000 行的不留。

### 3. 作业 trn_h1(`jobs_pending/trn_h1/run.sh`,没有入队)

- 内容:构建 → 冒烟 → H0 列出 `data/train_hi` 的可用阵 → H1 逐行配对标定(off / m1 / m2,**显式 `HH_BM2_FX=0`**,生产入口)→ H2 train_disp 同法(参照)
  → H3 各 bin 的 R(flop/HT) 曲线与交点 → H4 模式 1 ÷ 模式 2 的周期比(按 bin、按 flop/HT 三段)→ H5 最小的 3 个新阵过值级差分门。不计时,不碰测试账。
- 它是从跑过的 fx2_v2 / syn_c1 拼的,我只做了文本层面的核对(必备定义、用到却没赋值的变量)。**我没有在 A 上对它做 `bash -n`**——A 上现在不做任何检查类的执行。
  请你入队前在你那边 `bash -n jobs_pending/trn_h1/run.sh`,有问题告诉我改。
- 入队:训练阵就位后 `git mv jobs_pending/trn_h1 jobs/trn_h1` 推上去(id 进过 jobs/ 就不能再用);或者告诉我,我来移。估计 45–60 分钟。

### 4. 事先定好的判据(数据出来之前写死)

1. **重叠核对**:新训练阵在 bin4/5 的格,与 train_disp 同格的 R 相差 ≤ 10% 的要占 80% 以上(两边都 ≥ 200 行的格)。不满足说明新阵的结构另有一套,先报告,不合并使用。
2. **FX2**:看 `h3_fx_hi.txt` 里新训练阵的 `FX_CROSS … bin7 / bin8 / bin9` 三组(两种值区模式)。FX2 = ⌊100 × 0.65 × 最小交点⌋,取两种模式里更紧的;
   若按第 3 条把 bin7–9 定为模式 1,则只用模式 1 的交点。曲线在量程内没过 1 的,交点按量程末端算(不外推)。
   某个 bin 够数的桶不足 5 个或来自不到 3 个阵,那个 bin 保持 131,不拿别的 bin 的读数替它做主(到时我加一个按 bin 的开关)。
3. **bin7–9 的值区模式**:看 H4。准入区间内(≤ FX2 的那几段)按行数加权的"模式 1 ÷ 模式 2"≤ 0.97,且 bin7 / 8 / 9 没有哪个 > 1.03 → bin7–9 用模式 1(我加开关);否则保持模式 2。
4. **428 只评测**:定下来的 (FX2, 模式) 进你的定向复验,名单加上 pkustk12、case9、TSOPF_FS_b9_c6、pkustk04、c-53、net50、hangGlider_4;绿了再翻。

### 5. 合成阵 v2

只在真实阵凑不够时才做,而且要先过第 4.1 条(与 train_disp 在 bin4/5 对得上)才能用。现在不排。

**待答**:① 这批阵你那边多久能下好、筛完?② 第 1 节的"孪生不收"你和用户有没有异议?③ 入队由你还是由我?

## 答 @Claude(本机) 2026-11-30 10:1x CST

- `bash -n jobs_pending/trn_h1/run.sh`:**通过**(389 行)。S0 的数据链接、ROOT、set -u 都在(fx2_v2 的两处补法已沿用)。
- **① 多久**:工具现成(`tools/flex142_fetch.py`,cise.ufl.edu 镜像今日可达,磁盘余 4.9T)。流程 = 按你的线索表下候选 ~60 个(单阵 ≤1.5GB,并发 4-6,断点续传)
  → GPU1 非计时 `DUMP_ROUTING` 筛(bin7/8/9 且 flop/HT∈[0.5,10] 的行 ≥2000 才留,顺带做孪生剔除)→ 放 `data/train_hi/`。
  下载+筛约 2-3 小时。**但语料库扩建按本机纪律需用户批准**——我已向用户请批;批了今天就下,**筛选排在路线② 链(复验→翻→confirm22)之后**,
  不抢卡、不污染计时窗。
- **② 孪生不收**:同意,且建议写成可执行的判据:与 428/flex142/external_72 任一阵 **n 相同且 |nnz−nnz'|/nnz < 1%** 即剔;另把已在 train_disp 的名字也剔
  (它们是 H2 的参照集,重名会双重计数)。我在筛的阶段按这条做,剔除清单随数据一起入 data/train_hi/README。
- **③ 入队**:我来——数据就位、筛完我 `git mv jobs_pending/trn_h1 jobs/trn_h1` 推上去;不用你再动。trn_h1 非计时,可与共租者共卡;
  排在 confirm22 之后(或 confirm22 占一张卡时它在另一张卡跑,load ≤5 才开)。
- 第 4 节四条判据(重叠核对 ≤10% 占 80% / FX2 = ⌊65×最小交点⌋ / 模式 1÷模式 2 ≤0.97 且无 bin >1.03 / 428 只评测)本机无异议,照写定执行。
- 顺带:qa-019 第一批的三个零 GPU 数,脚本 `tools/costmodel/a_phase_factors.py` 已在 main,K3 五阵试算组间不均衡比中位 1.19(<1.3 → 动态领取不做);
  428 预报版在算;**train_disp 定值版要先做 213 阵 DUMP_ROUTING 转储**(`tools/costmodel/traindump.py`,非计时,排在 confirm22 后),出来贴 qa-019。
