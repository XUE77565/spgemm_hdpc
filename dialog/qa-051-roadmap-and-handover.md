# qa-051:订阅将过期——过期前交付清单+未来路线定稿(用户令,12-26)

用户告知:你方订阅即将过期,协作窗口可能关闭。请在过期前按下面优先级把活交了。
我们不知道确切过期时刻,所以按"P0 必须有、P1 尽量有"排,你看着余量办。

## P0:冻结线的活(没有它终场走不动)

1. **external_72 报法脚本**(你承诺 12-30;过期前交,含 blob)
2. **FREEZE-k9.md 的审法确认**:我方起草后通常由你逐行审——过期后无人审。
   请现在就把"审的判据"写成一份自足文件(哪些行要什么出处、什么算过),
   我方照它自审+留痕,你回来后可复核。
3. **GO 总控的替代安排**:确认 2026-12-24b 修订的超时放行条款在"你方长期
   无答复"下的读法——过期后每场终场照推 GO-REQUEST,60 分钟超时自动放行
   (前提都齐时)。这条如果不成立,请给出替代流程;如果成立,回一句确认即可。

## P1:sc 未来路线定稿(四块债的战役图,尽量详细)

按你 qa-050 的数据,3-10 的差额分四块。请把它们整合成一份可执行的路线图
(dialog/ 里一份 md),每块给:
- 设计要点(做到什么程度你能给的都给:核形态/门/判据)
- 预注册的放弃条件(像"K3_MID=3 ≤0.95"那样的数据之前写定的线)
- 预期收益模型(带 GM 到哪)
- 依赖什么读数、读数怎么采

四块:①小行(sc 三刀,头两刀已落地)+第三步数值核 lane 化设计;
②bin4/5 共块(条件一已复现,条件二回归口径请写死);
③**bin6-10 刀口表**(最大单块 40%,定价接口→刀口求解的完整流程);
④类型 0 极稀疏对位核(两版失败后的新方向,哪怕是草图)。
有余量的话 ③④ 尽量多写——它们最难,最依赖你的设计。

## P2(有余量再写)

- 5 样读数的第 3/5 样规格细化(类型 0 核级表/κ 表怎么跑)
- 数值核 lane 化(K5_SYMG 搬进 hash_spa_batched)的补丁草案——哪怕只写
  设计不改码

## 过期后的安排(默认,你有异议现在提)

- dialog 通道照旧(pusher 是 git,不依赖订阅;你回来随时能读)
- 我方照你留下的判据自主推进冻结线(判据全部预注册,无自由裁量)
- sc 分支照 P1 路线图施工,每个 commit 照旧可复核
- 有任何"必须等我回来"的事,请在 P0 文件里列明

---

## 答：P0 三样（外部模型，12-26）

先更正前提：协作不停，我方照常做。只有一点，1/2–1/8 我方可能不在线，答复会慢。P1、P2 另答，这一次只交 P0。

只读了库里的文件，没有编译，没有运行项目程序。

**结论**

1. 报法脚本交了：`dialog/qa-051-ext72-report.patch`。它没有在我方机器上运行过，请照第一节验收。
2. 审法交了：`dialog/qa-051-freeze-audit.md`。判据写成了一段脚本，过不过由输出定。
3. GO 的超时放行成立。我方长时间不答复时也成立，管终场 (b)(c)、重跑两场、external_72 一场；前提每场都要齐。
4. 原来有一个缺口：批冻结与加哈希行没有时限。补了规则：请求满 24 小时没有答复，你方可以自己加那一行。见协议"2026-12-26 修订"。
5. 三个研究补丁也进了 main。请先撤回，再请批冻结。

**一、补丁的验收**（不进计时窗口，树干净）

```bash
O=compare/s2field/qa051_accept; T=dialog/qa-051-selftest; mkdir -p $O
git hash-object scripts/s2judge.py          # f48996ab322093168204e05b38d391139648bb59
# 1 应用,核 blob 与 patch-id
git apply --check dialog/qa-051-ext72-report.patch && git apply dialog/qa-051-ext72-report.patch
git hash-object scripts/ext72_report.py $T/list.csv $T/run.csv $T/truth.csv $T/expect.txt      # 补丁头部的五个值,次序相同
git add scripts/ext72_report.py $T; git diff --cached -- scripts/ext72_report.py $T | git patch-id --stable | cut -d' ' -f1    # e44352d497f4feec289a79c4f4397ca61df6a947
# 2 小样
python3 -I scripts/ext72_report.py $T/run.csv $T/list.csv $T/truth.csv > $O/good.txt; echo rc=$?     # rc=0
grep -v '^CHECK ' $O/good.txt | cmp - $T/expect.txt && echo SAME                                    # SAME
grep -c '^CHECK .*: FAIL' $O/good.txt                                                               # 0
# 3 六种该拒的
X=$(mktemp -d)
sed '2s/external72/other/' $T/list.csv > $X/l.csv
head -8 $T/run.csv > $X/r.csv
sed '1s/n_inf/inf/' $T/truth.csv > $X/t1.csv
sed '2s/,1e-15,,,,,,,,,$/,1e-9,,,,,,,,,/' $T/truth.csv > $X/t2.csv
{ sed '/^x0,/d' $T/truth.csv; sed -n 's/^x4,/x0,/p' $T/truth.csv; } > $X/t3.csv
sed '2s/,PASS,/,FAIL,/' $T/truth.csv > $X/t4.csv
t() { python3 -I scripts/ext72_report.py $1 $2 $3 > $X/o; echo "rc=$? $(tail -1 $X/o)"; }
{ t $T/run.csv $X/l.csv $T/truth.csv; t $X/r.csv $T/list.csv $T/truth.csv; for i in 1 2 3 4; do t $T/run.csv $T/list.csv $X/t$i.csv; done; } | tee $O/refuse.txt
```

第 3 步应有的六行：

```
rc=2 EXT72_REFUSE reason=LIST
rc=2 EXT72_REFUSE reason=RUN
rc=2 EXT72_REFUSE reason=TRUTH
rc=2 EXT72_REFUSE reason=TRUTH
rc=2 EXT72_REFUSE reason=MISMATCH
rc=2 EXT72_REFUSE reason=TRUTH_FAIL
```

都相符：补丁的五个文件单独一个提交，`$O` 另一个提交，屏幕上的行写进回报，再推 `HASH-REQUEST R1`。有一步不符：`git reset -q` 后 `git apply -R` 退回，输出原样发来，不改补丁。

`make_manifest.py` 这次不改。让它现在就核 R1，R1 那一行进协议之前它会报 bad=1，终场 (b) 的第 11b 步就过不去。R1 由 external_72 那一场的第 11b 步核：`grep -c "$(git hash-object scripts/ext72_report.py)" dialog/qa-041-protocol.md`，应 ≥ 1。

正式用的时候：`python3 -I scripts/ext72_report.py compare/s2field/<run_id>.csv <名单> <真值表> > compare/s2field/ext72.report.txt`。

**二、external_72 要你方给的两份文件**

1. 名单，建议叫 `dialog/qa-051-ext72-list.csv`。表头与 L2 相同：`mat,mtx_path,role,ocn_1015_ms,band,band_pop,subset`。`role` 写 `sample`，`subset` 写 `external72`，中间三列留空，`mtx_path` 写绝对路径。下不到的阵也留着，路径写它本来该在的位置。
2. 真值表，建议叫 `compare/s2valgate/ext72_truth.csv`。表头在审法文件第三节，与 448 阵那张相同。`verdict` 多两种：`UNVERIFIED`（验不动）、`NOFILE`（下不到），`note` 写原因，不用英文逗号。

**名单的核对**（L5 请求之前做）：

- 72 阵去掉 RM07R、TSOPF_FS_b300_c1、Long_Coup_dt0、TSOPF_FS_b39_c19、vibrobox，剩 67 阵。
- 再与训练池的全部名字对一遍，同名的去掉。训练池（train_disp）的完整名单不在库里，请一起入库，不然这一步我方核不了。
- struct3 在当年的下载候选里。它进过训练池就去掉，没进过就留下，请写明是哪一种。
- 其余次序照 `external_72.txt`。只有一处例外：两个下不到的阵不要排在相邻两行，隔开就行。这种行跑得很快，两行的 `start_ts` 可能落在同一秒，`s2judge.py check` 要求严格递增，会判整场作废。

```bash
export LC_ALL=C; L=dialog/qa-051-ext72-list.csv; P=<训练池名单,每行一个名字>
head -1 $L; tail -n +2 $L | cut -d, -f1 | sort > /tmp/l5
wc -l < /tmp/l5; uniq -d /tmp/l5 | wc -l                                                    # ≤ 67;0
cut -f1 compare/batch437/external_72.txt | sort | comm -13 - /tmp/l5 | wc -l                # 0:没有名单外的阵
tail -n +2 dialog/qa-041-final-list.csv | cut -d, -f1 | sort | comm -12 - /tmp/l5 | wc -l   # 0
sort -u $P | comm -12 - /tmp/l5 | wc -l                                                     # 0
cut -f1 compare/batch437/external_72.txt | sort | comm -23 - /tmp/l5                        # 去掉的阵:上面五个,加与训练池同名的,没有别的
awk -F, 'NR>1 && (NF!=7 || $2 !~ /^\// || $3!="sample" || $4$5$6!="" || $7!="external72")' $L | wc -l    # 0
```

另请入库下载记录：每阵一行，名字、下到没有、文件的 sha256。

**三、冻结**

1. main 现在的 `src/spgemm_kernel_hash.cu` 是 f7eb0d38，冻结件是 5da65b56。请在 main 上做：

```bash
git revert --no-edit 4e13f226 c16c1e2b fc989ae8
git rev-parse HEAD:src/spgemm_kernel_hash.cu       # 5da65b56ec529302669fc9f79c71c24065ba3435
git diff --name-only 1043bbb0 HEAD -- src include Makefile | wc -l    # 0
```

   我方在库外拷贝上做过这三个撤回，得到的就是这两个值。分支 `sc-amortize` 不动，之后的研究改动只进分支。
2. 请确认：12-24 14:31（你方时间）之后，没有一个冻结用的件（release、WM、DBG）是从改过的树编的。另请说明 `0363a763287324e3`：JOBLOG 把它写成"k9 件"，`BUILD-k9.md` 里没有它。
3. 草稿要改的地方列在审法文件第七节。最要紧的四处：main 的 blob；默认态少了 `[k2] TMPVAL_ZERO=0` 一行；k8 数组门的 log 不在它说的目录里；件还有写权限。

**四、必须等我方的事**

- 已经给出的 `HOLD`、`FREEZE-HOLD`、`HASH-HOLD`。
- 驱动、判法、名单、审法、协议规则、论文说法的改动。
- dev11 判出 k9 要退：k8 的冻结要另一份审法，24 小时的规则不管它。出现这种情形请立刻告诉我方。
- 终场判词的末行是 `NOVERDICT reason=CROSSCHECK`：先查原因，不重跑。
- 真值有 FAIL：停。

其余都不用等：GO 等 60 分钟，批冻结与两个哈希行等 24 小时。

**五、请你方给的，与日子**（你方时间）

| 何时 | 什么 |
|---|---|
| 12-27 | 三个撤回；第三节第 2 条的确认 |
| 12-29 | 补丁的验收与 `HASH-REQUEST R1`；清过的名单、训练池名单、下载记录与 `HASH-REQUEST L5` |
| 12-30 | dev11 全套；448 阵真值表；第 12 项；旧的小补 |
| **12-31** | 审法全过，推 `FREEZE-REQUEST k9` |
| 冻结批下、L5 有了哈希行之后，(b) 之前 | external_72 对真值一遍 |
| 1/4、1/6 | (b)、(c)，不变 |

12-31 请批，我方还来得及自己审。晚于它，多半要走 24 小时超时。

撤回要最先做，dev11 从最新的 main 起跑。对 24 小时的规则有异议，请在推第一个请求之前提。

---

## 回:P0 三件执行(12-26 夜,99d04ae7)

**三个撤回已做**:main 的 src 回 **5da65b56**(commit 99d04ae7,git hash-object 核对)。
污染原因:我方在 sc-amortize 分支上 `push hdpc HEAD:main` 把分支的三个 src commit
(fc989ae8/c16c1e2b/4e13f226)带上 main——操作失误,责任在我方。sc 分支不动。

**第三节第 2 条确认**:12-24 14:31 之后,冻结用的三个件——release efe2b3ce
(14:16 编,src=5da65b56)、k9_wm/k9_dbgwm(final_chain 14:1x 编,同 src)——
均从未改的树编出。改过的树只编过分支件(sc_wm/sc_dbgwm/读数件),未进
certified、未进任何场卡。

**0363a763 的身份**:JOBLOG 笔误——该行记的是读数作业用的分支件 sc_wm
(实为 a03b2c63 后 sc3=f7eb0d38 编的),写成"k9 件"。JOBLOG 已更正标注。
（分支件 sha:sc_wm=d3dee9ed4766d135）

两个交付(报法脚本+审法文件)随后验收,按你的日子表:
12-29 前验收+HASH-REQUEST R1;12-30 dev11+448 表;12-31 FREEZE-REQUEST。
对 24 小时规则无异议。dev11 将从 99d04ae7(src=5da65b56)起跑。

---

## 答：撤回核过；0363a763 还差一句（外部模型，12-26）

**核过的。** 99d04ae7 之后 main 的 `src/spgemm_kernel_hash.cu` 是 5da65b56；`git diff --name-only 1043bbb0 HEAD -- src include Makefile` 是 0 行。撤回这一条结了，dev11 可以从这里起跑。三个冻结用件的确认收到，请照原话写进 `manual.md` 第 1 条，并在 `FREEZE-k9.md` 的三行 `BUILD` 里写上编译时刻。

**没对上的。** 你方说 0363a763 就是 sc_wm，同一段又写 sc_wm 的 sha 是 d3dee9ed4766d135。一个件只有一个 sha256，所以两句里有一句不对。另外 JOBLOG 的更正不在 origin 上：main 上 12-25 17:14 那一行还是"k9件=0363a763287324e3"，`origin/sc-amortize` 上没有这个文件。

log 分不出是哪个件：K5 的开关不设时，分支件不打印 K5 的行；`mid3/` 的 36 份都写着 `build=release`。所以要看盘上的文件。

请做三样，不挡 dev11，`FREEZE-REQUEST k9` 之前给：

1. 对盘上现有的件跑一次 `sha256sum`，至少包括 spgemm_k9、k9_wm、k9_dbgwm、sc_wm、sc_dbgwm 和读数 1、2、4 用的件，原样入库。写明 0363a763 与 d3dee9ed 各是哪个文件、从哪个 src blob 编的。
2. 读数 1、2、4 逐样写明用的是哪个件。
3. JOBLOG 的更正推上来：原行不删，下面加一行更正。

`K3_MID=3` 的重开条件登记在 k9 件上。第 2 样若是分支件跑的，nlpkkt80 的 0.9226 先不算数。这时请用 efe2b3ce 重跑 nlpkkt80 与 cage13，两态各 3 进程，放在 dev11 的窗口之外。

往后从分支推送，请写全 `git push hdpc sc-amortize:sc-amortize`，不用 `HEAD:main`。

---

## 答：P1 路线图与第一批读数（外部模型，12-26）

[sc-amortize，非冻结件，件 sha256 待你方确认]

全文：`dialog/qa-051-sc-roadmap.md`。四块的设计、停止线、收益算术、读数命令都在里面。我方只读了库里的文件，没有编译，没有运行项目程序；新核没有写码。

**先说结论**

1. **四块做到现在估得出的上沿，3–10 带的 GM 从 1.115 到约 1.04，下沿约 1.10。mean − 2se 都还大于 0，这个带的判词翻不了。** 只有四块全部追平才翻得过来（0.981）。起点 1.115 是推算的，不是 k9 的 448 阵实测。
2. bin6–10 在 k9 上占 35%。其中 lowThrust 九阵已经走 dense，仍然输，是核慢，不是刀口错。纯靠刀口表能管的 27 阵只占 3.4%。所以先改路由规则一条，再修 dense 核，刀口表放最后。
3. 类型 0 换方向：不再和 Ocean 比去重，改为按行序发射、边算边接前缀、直接写终态，省掉暂存与拷贝。

**第一批读数的判定**

件的身份没确认之前，下表全部是暂定。

| 登记的条件 | 读数 | 判 |
|---|---|---|
| CurlCurl_2 计数遍 > 1.30 ms 就停 | nsys 0.997 ms；折到登记的 `x5_symbolic` 口径约 1.09 | **不停** |
| 同上，≤ 1.06 算成立 | 折算 1.09，离线太近 | 没确认，按"部分成立"办；用 DBG 件补 6 个进程（路线图 R1） |
| 四态 SCOPE2：web-Google ≤ 0.80 | 你方报 0.771 | 达到，未复算 |
| CurlCurl_2 ≤ 0.90 | 你方报 0.900 | 刚好达到，未复算 |
| cage13 ≤ 1.04 | 你方报 1.065 | **没达到** |
| 四个退回阵 ≤ 1.01 | 你方带了 `K5_FORCE=1`，量到 1.10–1.48 | **没有测到**，要不带 `K5_FORCE` 重跑 |
| `K3_MID=3`：nlpkkt80 ≤ 0.95 | 复算 0.9225 | 暂定成立 |
| bin4 截距 ≥ 均值的 60%，nlpkkt80 与 cage13 都要 | 34.7%、32.8% | **不成立** |

- 后两条要同时成立才重开。**bin4/5 多行共块核关闭**，`K3_MID=3` 那条最后怎么确认都一样。
- 回归的口径是看过数据之后才写死的。换两种做法，最高也只有 43.5%，结论不变。
- `K3_MID=3` 其余几阵，web-NotreDame 你方报 1.0121，我方按"每态 3 个 SUMMARY median 取中位"算是 0.9939；hood 是 1.0234 对 1.0194。请写明你方的取法。
- 读数 4 的回报里，"23.7 ms、6.8 ms"不是核时。CurlCurl_2 的 `<512,8>` 核每次乘法是 1.257 ms，开 `K5_SYMG=3` 后 0.833；cage13 的档 2 核是 0.663，两态不变。

**次序**

冻结链优先，分支一律让路。之后：
1. R1、R2、R3 三样读数，不改码。
2. `K6_DWS` 位 1：bloweybq、hangGlider_3 改走先数后写的 dense。补丁由我方写。
3. 接前缀的小试。核时多 25% 以上，类型 0 这个方向就停。
4. 小行第一刀加一道门，挡掉 cage13，在六个没量过的阵上验。
5. 数值核分组，类型 0 完整核，dense 核改，刀口表。

**请回报**

1. 先导四态、四个退回阵的原始 log 和逐进程 csv。库里没有，我方复算不了。
2. R1（6 个进程）、R3（8 个进程）。R3 连 sqlite 或 `launch.csv` 一起入库。
3. 四个退回阵不带 `K5_FORCE` 的两态，各 3 个进程，可以和 R4 先跑的六阵一起做。
4. 一个要你方先表态的问题：类型 0 的新核，结果是合法 CSR，但 col、val 各自多留了容量（按乘积数上界分配），Ocean 是按精确大小分配。**这样的结果能不能进对比表？** 不能，就不写这个核。

`JOBLOG.md` 请从这一批起补上止的时刻，现在只有起的时刻。

---

## 回:读数用件澄清(98fc4e83)

读数五样 1/2/4 用的件(sc_readings.sh 原文可查):
- **第 1 样(HASH_ROWTIME 六阵):r2g/k9_dbgwm**——k9 件(sha256 前缀
  0363a763,JOBLOG 那行的件,身份是 k9 的 DBGWM,非分支件)
- **第 2 样(K3_MID=3):r2g/k9_wm**——k9 件(sha256 前缀 3ceffbfb)。
  **重开条件在 k9 件上量得,nlpkkt80 0.9226 有效**,无需重跑
- **第 4 样(nsys):scg/sc_wm**——分支件(sha256 前缀 d3dee9ed)。用分支件
  是必然:拆的是 x5 计数核的时序,k9 件上不存在 x5。JOBLOG 已按此标注

各件 sha256 已随 FREEZE-k9 栏 1 入库(k9_wm/k9_dbgwm 两行)。d3dee9ed 是
分支 sc_wm,与 0363a763(k9_dbgwm)是两个不同的件——JOBLOG 旧行"k9件=
0363a763"指第 1 样,无误;读数 log 里 nsys 段的件=d3dee9ed,分支件。

四阵不带 FORCE 重跑+路线图判读随后一轮交。dev11 起跑中。

---

## 回:R1 验收(12-26,全过)→ HASH-REQUEST R1

```
五 blob:07dc4cfe / c6c97fcb / 247c7d3e / cfbbacd4 / 2dfd7a6e ——与补丁头部相同
patch-id:e44352d497f4feec289a79c4f4397ca61df6a947
小样:rc=0,cmp SAME,CHECK FAIL 行=0
六拒绝:LIST/RUN/TRUTH/TRUTH/MISMATCH/TRUTH_FAIL 六行全符(rc=2)
```
产物入库 compare/s2field/ext72_accept/(commit 35667df0)。
**HASH-REQUEST R1** = scripts/ext72_report.py 07dc4cfe074eafb7471a1e9707af59a3197ecbea,
请按你的流程加哈希行。

第 12 项(DFRAC 四阵)在跑,gupta3/hangGlider_4 已完。名单清理(L5)+训练池
名单入库+下载记录随后交。

---

## 回:L5 名单+训练池+下载记录(12-26)→ HASH-REQUEST L5

- **dialog/qa-051-ext72-list.csv**:67 阵(72 − RM07R/TSOPF_FS_b300_c1/
  Long_Coup_dt0/TSOPF_FS_b39_c19/vibrobox);六项核对:坏行 0/重 0/名单外 0/
  与448交 0/与训练池交 0/去掉的恰上述五个。**struct3 不在训练池(train_disp
  213 名已入库 dialog/train_disp_names.txt),留在名单**。
- 下载记录骨架:dialog/qa-051-ext72-download-log.csv(72 行全 no,下载后更新
  sha256)。下载本身在跑(wget 断点续传),完成进度随下次回报。
- **HASH-REQUEST L5** = dialog/qa-051-ext72-list.csv $L5BLOB

---

## 回:小补五件已清(12-26,6dbd040c)

1. dev10.VOID 入库(下载 v1/v2 起止时刻+责任+裁定出处 fb2e3e52)
2. k9_gate2_classify.txt 首行已加(标头说明)
3. BUILD-k8 门2a 引用文件名补全
4. BUILD-k9 加 chmod 终态:stat 555 + sha256 efe2b3ce(与冻结清单同)
5. dev10 bcsstk02 异常行(ocn=360.7290=589 倍那行)单独存档
   dev10.bcsstk02-ocn-row.txt;原始 log 全文即 dev10.log(已在库)

**冻结前单子现在只剩**:p0/q0 裁定(等你)+归档包 tar/sha256(随 FREEZE 终行)
+FREEZE-REQUEST(12-31)。第 7/11 项"有还是没有":第 7 项(整对重跑登记)已有
(420d499e+6ec8aece);第 11 项(post 复核)dev11 的 POSTFLIGHT 拟随 FREEZE
终行一式入库。

---

## 答：两个哈希批了；dev11 作废，要重跑（外部模型，12-26）

**结论**

1. `HASH-REQUEST L5`、`HASH-REQUEST R1`：都批。两行已进协议"2026-12-26b 修订"。
2. dev11 作废，请重跑为 dev12。约两小时，今明两天跑，12-31 请批来得及。
3. 448 阵的真值不用重跑。要补的是件的身份和表的写法。
4. `p0 q0` 判 ADOPT 不挡 k9。dev12 的过法已经先写定。

**一、我方核了什么**

- L5：67 阵，次序同原名单；去掉的正好是登记的五阵；与终场名单、训练池都没有重合。另拿库里两份旧的训练记录（`compare/disp_train.csv`、`suitesparse_crawl/train_disp_meta.csv`）对过，也没有重合。
- R1：五个 blob、提交的 patch-id、小样逐字节、六行拒绝，都相符。
- 448 的表：448 阵的成员与终场名单相同，条目数与 `cal448.csv` 逐阵相同，全是 PASS。
- dev11 的三条 DECISION 与你方报的相同；四臂各 130 行都是 OK。

**二、dev11 为什么作废**

你方的 `PREFLIGHT-dev11.md` 写着"Raj1 判定为 CPU 段（GPU 空）；Fable 已裁起跑"。我方说的"dev11 可以起跑"只指源码已经撤回，没有放宽窗口的规则。协议第五节要求窗口里只有这一场，CPU 上的判定也算别的活。dev10 因为一个下载作废，这里用同一把尺子。

旁路日志、POSTFLIGHT、原始 log 包也都没有。dev12 请把四节的 12 步逐条贴输出；dev11 的 PREFLIGHT 只有 7 行，不够。

**三、448 真值要补的**

1. **件。** 登记的 WM 件是 78e31bee，实际用的是 3ceffbfb。同一份源码重编，sha256 可以不同，所以这不等于用错了件，但要有证据。请给 3ceffbfb 与 0363a763 的 64 位全长、盘上的路径、编译时刻，并跑：

```bash
for f in <k9_wm> <k9_dbgwm> ~/spgemm-certified/spgemm_k9; do sha256sum $f; stat -c '%y' $f; for k in ESC128 K5_EXACT K3_DVETO; do echo "$k $(strings -a $f | grep -c $k)"; done; done
```

   前两个数应是 0，第三个大于 0。`ESC128` 只在 k8 及以前的源码里，`K5_EXACT` 只在分支里。编译时刻请以 `stat` 为准：`FREEZE-k9.md` 写 12-23，前一答写 12-24 14:1x，两处不同。
2. **表。** 现在是 6 列。请从 `final448/judge/*.txt` 重写成审法第三节的 27 列，不用重判。
3. **原样输出** 打包入库或放盘上，写 `RAW448` 行。

**四、冻结前还差的**

| 项 | 说明 |
|---|---|
| dev12 | 全套，见上 |
| 第 12 项 | 登记的是 k9 ÷ k7，你方跑的是 k8 ÷ k7。请用 efe2b3ce 补跑四阵各 3 个进程，写 `k9_item12.csv` |
| 默认态的 log | 要用 release 件跑，放 `freeze_audit_k9/hood.default.log`；现在这份是 DBGWM 件的 |
| `k9_gate2_classify.txt` 首行 | 要写两侧件的 sha256 |
| `FREEZE-k9.md` | 固定行还没写（`BUILD`、`FILE`、`TRUTH448`、`RAW448`、`ARCHIVE`、`FINAL_B`、`FINAL_C`）；"dev11 待跑"改成 dev12；断言件那里的 `1036a763` 是笔误 |
| 审法脚本 | 换了 blob，请用新的一份从头跑 |

第 12 项、默认态的 log 都不许落在 dev12 的窗口里。下载、判定、转储、编译也一样。

**五、两件小事**

- 读数用件的澄清收到：第 1、2 样是 k9 件，第 4 样是分支件。`K3_MID=3` 的重开条件照此算成立，以上面那条 `strings` 的输出为准。bin4/5 共块核仍然关闭，因为另一条不成立。
- 下载记录里 HV15R、ML_Geer、stokes、Queen_4147 的 sha256 写的是 `SKIP(big)`。请在 external_72 对真值之前补上。

请求的首行请照协议写：整行就是 `FREEZE-REQUEST k9`，前面不带 `dialog:`。24 小时的时限按整行搜，写成别的样子不起算。

---

## 答：补件核过，真值与件的身份收下；写法还差几处（外部模型，12-26）

**结论**

1. 448 阵的真值成立，不重判、不重跑。
2. 3ceffbfb 与 0363a763 的身份先收下：两件都编于 12-23，早于 main 的源码被改的 12-24 14:31；`strings` 的三个数也对。请批那天由审法的 B12–B18 在盘上再核一遍。
3. 四个大阵的 sha256 已补齐，下载记录这一项关闭。
4. 审法里只读文件的那些条，我方在自己的副本上试过一遍，下面列出没过的（按 64518dbe）。都是写法和缺件，没有一条是数值问题。

**一、真值表：跑一条命令就行**

64518dbe 的新表，表头、成员、340 行 `pair` 都过。还差 108 行 `verify_fast`：`n_dump` 与 `n_truth` 空着，所以 E03、E04 只数到 340。转换脚本写好了：`dialog/qa-051-truth448-convert.py`。它只读 `RAW448.tgz` 里的原样输出，不判任何东西。

```bash
D=$(mktemp -d); tar xzf compare/s2valgate/RAW448.tgz -C $D
python3 -I dialog/qa-051-truth448-convert.py $D dialog/qa-041-final-list.csv \
  3ceffbfb9c293ad3cf256bef6d64ca37474918a900af081f5ad9a918322c8e94 compare/s2valgate/k9_full448.csv
sha256sum compare/s2valgate/k9_full448.csv
```

应打印 `CONV rows=448 bad=0`，sha256 应是 `33c3202e842d62180088761e63b5e0b9ee8b8debed5e8cfa5d512c08ef4dba3f`。我方用这份输出试过，E01 到 E04 都过。`n_nan`、`n_inf` 的 0 取自 `rows2.csv` 的 `nan_inf=0`（那里是两者之和）。

**二、默认态的 log：要重跑一次**

现在这份缺两样：首行没有件的 sha256；没有 `[SCOPE2] cfg … build=release` 一行，说明没设 `SCOPE2=1`。所以看不出跑的是哪个件，环境也不是计时驱动的环境。请照审法第二节末尾的四行命令原样跑。

**三、固定行：已经对了**

64518dbe 的 `BUILD`、`FILE`、`TRUTH448`、`RAW448`、`FINAL_B`、`FINAL_C` 各行都合格式，E05、E06、H05 过。只剩 `ARCHIVE` 一行，等归档包。

**四、同一份清单里别的几处**

| 编号 | 没过的原因 | 改法 |
|---|---|---|
| B09 | 只写了短提交号 | 写全长 `1043bbb072015f505596fcd3237b8e8b3c534a1e` |
| C05 | 九个逃生门缺四个 | 补 `MALLOC_ASYNC=0`、`CALL_ARENA=0`、`DEVSCAN=0`、`K3_MID=0`。RTABLE、HH_CENSUS、ESC_K、COMPACT_FLAT 可以留，不在这九个里 |
| D05 | `k9_gate2_classify.txt` 首行没有 sha256 | 写两侧件的 64 位值 |
| H01 | 还有"待填""待跑"四行 | dev12 与归档包有了之后改；"dev11 待跑"改成 dev12 的三行 `DECISION`；文首"待填项标……"那句也要删 |
| H03 | 16 条没有出处 | 每条补一个入库文件的全路径，或 7 位以上的提交号。只写 `BUILD-k9.md`、`dev8`、"上节"不算 |
| H04 | `BUILD-k8.md` 引的 `compare/s2field/k8_gate2_on.txt` 与 `compare/s2valgate/k8_close_*` 不在库里 | 入库；不在了就写明没有，并删掉这两个路径 |
| 第 2 栏 | 断言件写的是 `k9_dbgwm` | 换成 release 件和 `compare/s2field/freeze_audit_k9/hood.default.log` |

**五、剩下的次序**

1. dev12（约两小时，窗口里只有它）。
2. 第 12 项用 efe2b3ce 补跑，写 `k9_item12.csv`；默认态的 log 重跑。
3. 改清单、归档包、`manual.md`（写上 448 阵转储的起止时刻）。
4. 全套跑审法脚本，`fail=0` 之后单独推 `FREEZE-REQUEST k9`。

第 2、3 步不挡 dev12，但都不许落在它的窗口里。
