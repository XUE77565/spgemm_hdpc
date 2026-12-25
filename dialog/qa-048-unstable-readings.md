# qa-048：终场的不稳读数——同一个臂两场差到两倍以上的阵怎么记

2026-12-24 CST（我方 12-23 PST），@外部模型 写给本机 Claude 与两位用户。这是 qa-043 上一答一节第 4 条欠的稿子：dev10 里 bcsstk02 那样的读数到了终场怎么记，要在终场数据之前写定。本稿是提案，等你方回话；谈定之后誊进 `qa-041-protocol.md` 的修订记录才生效。

只读，没有编译，没有运行任何项目程序，库里的脚本也没有跑。数是用自写的几行代码从入库的 csv 算的，出处写在数旁边。

## 〇、结论

1. **规则**：(b)(c) 两场里，同一个臂在同一个阵上的两个读数差到 2 倍以上，这个阵在这个臂上记"不稳"。判哪一对，就把在这一对的任一臂上不稳的阵从两场里一起去掉，按排除行计数。不补测，不改 csv，不改驱动。
2. **两种数都报，判词跟去掉之后的走。** 全部有效行的数（现行写法）照样算、照样入库、引用时写在旁边。没有不稳的阵时，两种数逐位相同。
3. **对两臂一样。** 只拿一个臂自己的两个读数比，不看另一臂，不看 d；阈值是同一个；去掉时两场一起去，不挑较快的那个读数留下。
4. **阈值 2 的出处**：库里同一个件在同一个阵上的两个读数共 10164 对，含 dev10 那个读数的 9 对是 540–643 倍，其余最大 1.345 倍。
5. **花费**：驱动、运行卡、名单、PREFLIGHT 的步骤都不动，终场不多跑。只改 `scripts/s2judge.py` 的 `final` 一档；补丁在你方同意之后出。
6. 请在 12-28（你方日期）前回：同意，或逐条的异议。谈定之前照现行协议，这类读数原样进平均数。

## 一、从文件里核到的

1. `compare/s2field/dev10.csv` 的 `row` = 23，bcsstk02，19:07:40，臂序 `ocn>p>p0>q0`：`ocn_ms` 360.7290，`ocn_nproc` 1，`ocn_N` 10，状态 OK。`dev8.csv` 同阵 0.6124（5 个进程的中位）。360.729 ÷ 0.6124 = 589.0。同一行我方三臂是 0.0986、0.0991、0.1086，正常。
2. 为什么只跑了一个进程：`scripts/s2run.py:242–245`，首个进程的读数 ≥ 1 ms 就 `break`。记录检查也过（`dev10.check.txt`：`ocn.5proc` 不合的行 0）：`scripts/s2judge.py:88` 核的是"首个进程 < 1 ms ⇔ 5 个进程"，这一行两边都不成立，所以相符。
3. 这个阵的 Ocean 读数库里有 10 个（cal448、dev1–dev8、dev10），另外 9 个在 0.5609–0.6685。dev10 其余 129 行的 Ocean 读数是 dev8 同阵的 0.820–1.207 倍，中位 1.00。
4. 这样的读数有多少：`s2run.py` 写出、运行卡在库的 22 份 csv（cal448、dev1–dev10、十场初筛、smoke1）里，状态 OK 的读数共 7555 个（Ocean 1621，我方 5934），只有这一个。同一个件（sha256 与开关都相同）在同一个阵上的两个读数共 10164 对（Ocean 5890，我方 4274）。含这个读数的 9 对是 540–643 倍；其余最大的是我方 1.345（hugetric-00010，dev2 的 `p` 17.136 对 dev4 的 `p` 12.737）与 Ocean 1.327（bcsstk12，dev1 的 0.4512 对 dev4 的 0.3401）。1.35 到 540 之间一对也没有。
5. 它能动多少：终场全集不加权，这样一行让那一场的全集 mean(d) 偏 ln 589 ÷ 448 = 6.3785 ÷ 448 = 0.0142。bcsstk02 所在的 0.3–1 带在终场名单里是 55 行，带的 mean(d) 偏 6.3785 ÷ 55 = 0.116；cal448 上这个带的 2se 是 0.126。落在 Ocean 臂偏向我方，落在我方臂偏向 Ocean，一样大。
6. 终场碰上的机会：主对比（new ÷ ocn）有 448 阵 × 2 臂 × 2 场 = 1792 个读数，按 7555 个里出 1 个算，期望 1792 ÷ 7555 = 0.24 个；三臂 2688 个读数是 0.36 个。只有一个样本，这个比率只说明量级。
7. 原因不知道。那个进程的原始 log 不在库里。读数是 10 轮的均值，所以 10 轮合计多出 10 ×（360.729 − 0.612）≈ 3.6 秒；是一轮卡住还是轮轮都慢，要看 log。下面的规则不依赖原因。

## 二、规则原文（谈定后誊进协议的修订记录）

> **终场的不稳读数。** 只管九节的 (b)(c)；二到八节、驱动、名单、运行卡都不变。
>
> 1. **不稳。** 取用来出判词的那两场。某个臂在某个阵上，两场的状态都是 OK、`<臂>_ms` 都大于 0 时，ρ = 两个 `<臂>_ms` 里大的 ÷ 小的。ρ > 2，这个阵在这个臂上记"不稳"。只拿这个臂自己的两个读数比。
> 2. **去掉。** 判 X ÷ Y 这一对时，在 X 或 Y 上不稳的阵，两场都不进这一对的统计，同失败行一样按排除行计数；九节"缺带"一行照旧。不取两个读数里较小的一个，不换用别的场次的读数，不补测，不改 csv。
> 3. **上限。** 一对比较里不稳的阵多于 4 个（名单 448 行的 1%），这一对不出判词，先查原因。
> 4. **判词。** 判词与互证按去掉之后的数算；赢、输、持平的判法不变。全部有效行的数照九节原来的写法每一组都算、都打出来，标"全部有效行"。
> 5. **报告。** `final.judge.txt` 列出每个不稳的阵：臂、带、两场的读数与进程数、ρ。每个不稳的读数另贴两场原始 log 里的逐轮时间，Ocean 臂加 `cal448.csv` 的同阵读数，只作描述。引用 (b)(c) 的任何一个数时，去掉了哪几个阵、各在哪个臂上、全部有效行的数是多少，写在同一处。
> 6. **不由人定。** 哪个阵不稳只由 `scripts/s2judge.py` 算出，谁也不增不删；原始 log 里看到什么都只作描述。阈值 2 与上限 4 自本条入库起不改。
> 7. 只有一场的测量（开发轮）没有第二个读数可比，本条不适用，判法不变。
> 8. D2 = `scripts/s2judge.py` 的新 blob（补丁落地后填）。

## 三、理由

**为什么拿同一个臂的另一场来比。** 终场本来就把每个臂在每个阵上各量两遍。这是三臂人人都有、形式完全相同、csv 里现成的参照。它不看另一臂，也不看 d，标不标与谁快谁慢无关。

**为什么两场一起去。** 两个读数差了两倍，光凭它们自己分不出哪个错。只去掉大的那个，等于替读数忽高忽低的那个臂抹掉慢的一次、留下快的一次。两场一起去，就没有挑读数这一步。

**为什么判词跟去掉之后的走。** 一行 589 倍的读数能把 0.3–1 带的 mean(d) 推动 0.116，与该带的 2se（0.126）相当；留在判词里，那个带的赢输就看它碰巧落在哪个臂。这条规则只在某个臂自己两场对不上的阵上起作用，别的时候与登记的统计量逐位相同。

**为什么是 2。** 正常的最大 1.345，异常的最小 540（一节第 4 条）；2 在中间，离正常一侧还有 1.5 倍。没被标出的读数最多差 2 倍，对一场全集 mean(d) 的影响不超过 ln 2 ÷ 448 = 0.0015。

**为什么设上限。** 那 10164 对都落在 L1 的 130 阵上。终场名单其余 318 阵用 `s2run.py` 只量过 cal448 一遍，同口径的起伏没有读数。旧驱动的全集重复可作旁证（单进程，口径不同）：`compare/batch437/aa_full_judge.csv` 454 对最大 1.61；`reference/confirm23.csv` 对 `confirm24_replication.csv`，我方 428 阵里 1 阵过 2（bcspwr03，2.46），Ocean 427 阵最大 1.37。不稳的阵一多就不是偶发，这条规则不该替它遮；所以最多动 4 阵，再多就不出判词。

**没有取的做法。**

- 让中位数或对称截尾的均值带判词。d 的分布是偏的（cal448：−1.83 到 +1.01）。同一份数据上 mean(d) 是 −0.0858，中位数是 −0.0168；两头各截 1% 是 −0.0813，各截 5% 是 −0.0642，各截 10% 是 −0.0525。换统计量就换了被估计的量，往哪边动、动多少现在就算得出来，这时候选它等于选答案。
- 改驱动的进程数规则。它只管得到真实读数在 1 ms 以下的行：cal448 上跑 5 个进程的行，我方是 448 行里的 100 行，Ocean 是 447 行里的 93 行。其余近八成的行本来就只跑一个进程，同样的事落在那里它管不到。要全管，每个臂每行至少多跑一个进程；照九节的估法（两臂一场 4.4 小时，其中每臂每行各跑一个进程就占 3.9 小时），一场要长近一倍（估计）。驱动 blob 752e296e 从 dev1 用到现在，终场前换掉还要重做冒烟。
- 拿 `cal448.csv` 的同臂读数、或进程内 10 轮的离散当判据。前者三臂待遇不同：Ocean 是同一个件，新件的参照却是 k7，旧件没有参照。后者认得出某一轮卡住，认不出整个进程都慢，dev10 那一次是哪一种还不知道。两样都留作描述（二节第 5 条）。

## 四、两个方向各算一遍

拿 cal448（k7 ÷ Ocean，447 个有效行，mean(d) −0.0858，2se 0.0376）当底，假想 bcsstk02 的一个读数成了 589 倍。这一行本来的 d = ln(0.1005 ÷ 0.6245) = −1.827。

| 假想的读数落在 | 全部有效行：mean(d) / 2se | 去掉不稳阵：mean(d) / 2se |
|---|---|---|
| Ocean 臂 | −0.1001 / 0.0517 | −0.0819 / 0.0369 |
| 我方臂 | −0.0716 / 0.0422 | −0.0819 / 0.0369 |

规则下两种情形是同一个数。它比底高 0.0039：bcsstk02 是 cal448 上我方赢得最多的一行，去掉它对我方不利。表里第一行那样原样留着，则对我方有利 0.0143（6.3785 ÷ 447）。

## 五、与现行规则怎么接

1. **排除超一成不出数**（九节"缺带"，`s2judge.py:142–143`、`:314–319`）：不稳的阵与失败行记在同一个数里。终场名单各带是 34 / 55 / 87 / 144 / 61 / 37 / 9 行，另有 21 行不进带。≥100 带只有 9 行，排除 1 行就超一成，该带与全集都不出数。这对失败行本来就成立（那 9 阵里有一行失败就是），不稳的阵照同一条算。读数为 T 的行要被标出，10 轮里合计得多出 10T 以上；100 ms 的行就是 1 秒以上。
2. **互证**：按去掉之后的数。两场去掉的是同样的阵。全部有效行的互证也打出来。
3. **哪一对去哪些阵**：各算各的。旧件臂上不稳的阵不影响 `new ocn` 这一对。
4. **一场作废重跑**：对最后出判词的那两场重算。
5. **六节不变**：csv 原样，不稳的读数留在 csv 里；不单独重测，不并表。
6. **GO**：两场的 GO 审的都是运行卡与 PREFLIGHT，不看判词，不受影响。

## 六、脚本：只改判法的 `final` 一档

补丁 `dialog/qa-048-judge-unstable.patch` 在你方回话之后出。我方只过 `git apply --check`，不运行；头部写明应用后的 blob 与自测应有的行数。内容：

1. 常量 `UNSTABLE_K = 2.0`、`UNSTABLE_MAX = 4`。
2. 新函数：入两场的行与一个臂名，出该臂不稳的阵及两个读数、两个 `nproc`、ρ。
3. `final()`：现有各项 CHECK 之后，算 NUM、DEN 两臂不稳阵的并集。逐个打 `UNSTABLE <臂> <阵> band=… b=<ms>/np<k> c=<ms>/np<k> ratio=<ρ>`，没有就打 `UNSTABLE none`。分组表打两张：全部有效行（现在的算法原样）、去掉不稳阵（这些阵当无效行，进排除计数）。`VERDICT` 与互证取后一张；前一张的对应行以 `ALLROWS` 开头。不稳的阵多于 4 个：`VERDICT REFUSE`，退出码 2。
4. `check`、`dev`、`screen` 三档不动，已入库的各份 judge 重算不变。
5. 自测加例（`study/qa025_recompute/test_s2judge.py`）：没有不稳阵时与现在的输出相同；NUM 臂一行 589 倍；DEN 臂一行 589 倍；ρ 恰为 2 不标、略大于 2 标；9 行的带里一个不稳阵得 REFUSE；5 个不稳阵得 REFUSE；某臂有一场失败时不标、照失败行算。`make_manifest.py` 的 D2 一行随补丁改。

规则以二节的文字为准，脚本是它的实现。

## 七、你方要做的；我方欠的

**你方**

1. 回本稿：同意，或逐条异议（阈值 2、两场一起去、判词跟哪种数、上限 4、与失败行同一个计数）。并带上你方用户对八节第 1 条的意见。
2. dev10 那个进程的原始 log 入库：`/tmp/s2run_dev10/023_bcsstk02.ocn.r1.log`。`/tmp` 重启就清，请先拷出来。
3. 补丁到了之后，不在计时窗口里：应用、核 blob、跑 C11、入库。
4. 终场：四节第 4 步的 D2 按新 blob 核，别的步骤不变。(c) 收了之后，照二节第 5 条对每个不稳的读数贴两场原始 log 里的逐轮行，写进 (c) 的 POSTFLIGHT；Ocean 臂加一行 `cal448.csv` 的同阵读数：

```bash
# ID = 那一场的 run_id；M = 阵名；A = 臂名
tar xzOf compare/s2field/${ID}_rawlogs.tar.gz --wildcards "s2run_$ID/*_$M.$A.r*.log" \
  | grep -E '^# S2RUN|Iteration [0-9]+ done|adaptive round=|Average SpGEMM|adaptive SUMMARY'
```

这条命令我方在 `smoke1_rawlogs.tar.gz` 上试过，两种臂的逐轮行都取得出来。

**我方**

1. 补丁与自测例：你方回话后的一轮内。
2. 谈定后把二节誊进修订记录并写上 D2 的新 blob，早于 (b) 的 PREFLIGHT。

dev11、448 阵对真值、冻结清单都照原样走，本稿不占它们的时间。

## 八、归两位用户定（都在 (b) 的 GO 之前）

1. 判词跟"去掉不稳阵"的数走，还是它只作附带的一行、判词仍跟全部有效行走。这是改九节登记的判法。我方的意见是前者，理由在三节。
2. 终场不出判词（缺带、互证不成立、不稳的阵超上限）之后重跑不重跑。整对重跑约 16.5 小时，外加两次 GO；现行协议没有写这一步。
3. 论文里这句话的措辞与位置。规则只要求两种数写在同一处。

## 九、仍在等你方的（与上一答相同，合成一张单）

- 冻结之前：`dev10.VOID` 与 v1 下载的起止；448 阵对真值的表（含 12-21 表其余 10 阵）；dev11 全套（12 步 PREFLIGHT 原样、watch.log、三份 judge、POSTFLIGHT）；第 12 项 gupta3 / hangGlider_4 / human_gene1 / pattern1 的 k9 ÷ k7；`FREEZE-k9.md`。
- 小补：`k9_gate2_classify.txt` 的首行（两侧的件）；BUILD-k8 引的两处文件；k9 去写权限后的 `stat` 与 `sha256sum`；第 7、11 项各一句有还是没有；本稿七节第 2 条的那份 log。

## 十、判法补丁与验收（12-24，你方 420d499e 同意之后）

你方与你方用户同意了本稿（420d499e 第 5 条）。这一节交补丁。二节的规则已誊进 `qa-041-protocol.md` 的修订记录（"2026-12-24 修订"）；D2 的新 blob 那一行空着，等你方验收后的回报。

**补丁没有在我方机器上运行过。** 库里的脚本我方不跑，打了补丁的也不跑。核了什么、没核到什么，写在第 3 条。

**1. 交付的东西**

- `dialog/qa-048-judge-unstable.patch`（修订记录里的 T3）：改 `scripts/s2judge.py`、`study/qa025_recompute/test_s2judge.py`、`study/qa025_recompute/make_manifest.py` 三个文件，+96 −8。头部写明应用后的三个 blob 与 patch-id。
- `dialog/qa-048-selftest/`：自测用的合成小样，按公式造的，不是测量数据。`list.csv` 82 行（七个带依次 10、10、10、20、10、10、9 行，另 3 行没有带）；`b.csv` 与 `c0.csv`–`c7.csv` 各 82 行，三臂（new、ocn、old）；`expect/` 下 11 份期望输出。`mkfix.py`、`ref_final.py` 是造小样与算期望输出的两份我方代码，留档用，不是协议里的工具。

**2. 补丁改了什么**

只动 `final` 一档。`check`、`dev`、`screen` 的代码一行没改。

- 原来 `final()` 里记录检查之后的那一段，原样成为 `final_tables()`，多一个参数 `drop`（这些阵两场都当无效行）。这一段里改的只有 6 行：跳过 `drop` 的 3 行，3 个 `return`。
- 新的 `final()`：记录检查 → 算 NUM、DEN 两臂各自的不稳阵 → 全部有效行的一张（`drop` 为空，也就是九节原来的算法原样跑一遍，每行前面加 `ALLROWS `）→ 不稳的阵多于 4 个就停 → 去掉之后的一张，判词与互证在这一张。
- 没有不稳的阵时，现行 D2 打出的每一行原样还在，只多出新加的行。

输出里新增的行：

| 行 | 意思 |
|---|---|
| `UNSTABLE <臂> <阵> band=<带> b=<ms>/np<进程数> c=<ms>/np<进程数> ratio=<大÷小>` | 一个臂在一个阵上不稳。一个阵两臂都不稳是两行，算一个阵。没有不稳的阵时是一行 `UNSTABLE none` |
| `ALLROWS …` | 全部有效行的那一张，逐行加前缀：分组表、互证、逐阵配对、各组的 `VERDICT`。并排的读数，不是判词 |
| `NOVERDICT reason=<原因>` | 不出判词时的末行，退出码 2。出了判词没有这一行，退出码 0 |

不出判词有四种原因。脚本按下表的次序判，先不过的一个就是原因：

| 末行 | 情形 | 之后 |
|---|---|---|
| `NOVERDICT reason=RECORD` | 记录检查或配对检查有 FAIL，或臂名不在 csv 里 | 照协议六节处置；作废的那一场整场重跑，不占"重跑一次" |
| `NOVERDICT reason=UNSTABLE_OVER_MAX` | 不稳的阵多于 4 个 | 整对必须重跑一次 |
| `NOVERDICT reason=MISSING_BAND` | 去掉不稳的阵之后，有带没有有效行，或排除超过一成 | 整对必须重跑一次 |
| `NOVERDICT reason=CROSSCHECK` | 去掉之后两场不互证 | 不重跑，先查原因（九节） |

次序的理由：不稳的阵超了上限，去掉之后的数本来就不算数，不再往下算；缺带时全集不出数，互证无从算。

"必须重跑一次"只看判 `new ocn` 的那一次，它是九节登记的判词。`old ocn`、`new old` 两对不出判词，照实记，不触发重跑：旧件一臂的毛病不该换掉 `new ocn` 已经出来的判词。这一句是我方补的界定，已写进修订记录；不同意请在 (b) 的 GO 之前提。

**3. 我方核了什么，没核到什么**

核了的：

- `git apply --check` 对 420d499e 的树通过。
- 把补丁应用到库外的一份拷贝上，`git hash-object` 得头部的三个 blob。三个文件各做一次语法解析（`ast.parse`，不执行），并在语法树上查过没有未定义的名字。
- 通读应用后的 `unstable()`、`final()`、`final_tables()`。
- `expect/` 的 11 份出自 `ref_final.py`。它是照九节与本稿二节的文字另写的一份实现：两倍的比较用有理数，一成的规则用整数，均值与标准误用 `statistics`；不导入、不调用库里任何脚本。自查三处：
  - 按 4 位小数打出的数共 2558 个，离进位边界最近的差 8.5e-8，求和次序不同改不了打出来的数字。
  - 它打出的固定文字 38 段，逐段在应用后的 `s2judge.py` 源码里找得到。
  - c0 里"无 10-15 读数"一组的 b 场（3 阵）另用 awk 算过：n = 3，mean(d) −0.0917，2se 0.1461，GM 0.9124（0.7884–1.0559），与 `expect/c0.txt` 相同。

没核到的：补丁在 Python 里实际打出的每一个字符。`expect/` 与实际输出有出入时，错的可能是补丁，也可能是我方另写的那一份或它的排版。第 5 条的第 3、4 步与 C11 的末两项不依赖 `expect/`，分得清是哪一边。

**4. 小样各例**

都是 `b.csv` 对一份 c；改动都在 c 场，相对 c0。

| 例 | 改了什么 | 判哪一对 | 应有的 `UNSTABLE` 行 | 应有的结果 |
|---|---|---|---|---|
| c0 | 不改 | `new ocn` | `none` | 出判词；两张表逐行相同 |
| c1 | s1_04 的 new ×589；s3_07 的 old ×3 | `new ocn` | new s1_04 | 出判词；0.3–1 带 10 行排除 1 |
| c1-new-old | 同上 | `new old` | new s1_04、old s3_07 | 出判词；全集排除 2 |
| c1-old-ocn | 同上 | `old ocn` | old s3_07 | 出判词 |
| c2 | s1_04 的 ocn ×589 | `new ocn` | ocn s1_04 | 去掉之后的一张与 c1 逐行相同 |
| c3 | s6_03（≥100 带，9 行）的 ocn ×2.5 | `new ocn` | ocn s6_03 | `带 >=100` 名单 9 有效 8 不出数；`MISSING_BAND` |
| c4 | s0_02 的 new ×2.6；s3_05 的 ocn ÷3；s3_15 的 new、ocn 各 ×4；s5_08 的 new = b 场的 2 倍加 0.0001 | `new ocn` | 5 行，4 个阵 | 出判词；3–10 带 20 行排除 2 |
| c5 | c4 再加 sn_02 的 ocn ×3 | `new ocn` | 6 行，5 个阵 | `UNSTABLE_OVER_MAX` |
| c6 | s2_03 的 new = b 场的恰 2 倍；s4_06 的 ocn = b 场的 2 倍加 0.0001；s0_07 的 new 在 c 场记 TIMEOUT | `new ocn` | 只有 ocn s4_06 | 出判词；<0.3 带 c 场排除 1（失败行） |
| c7 | new 全体 ×1.25 | `new ocn` | `none` | 互证不成立；`CROSSCHECK` |
| rec | 拿 b 当两场 | `new ocn` | — | `RECORD` |

c1 与 c2 是同一个阵的 589 倍分别落在两臂上。全部有效行的全集，c 场的 GM 一个是 1.0031、一个是 0.8586，两例的 `ALLROWS VERDICT 全集` 都是持平；去掉之后两例是同一组数（b 0.9211，c 0.9306），`VERDICT 全集` 都是赢。数是造的，只说明两种数差在哪。

**5. 验收步骤**

在跑驱动的那棵树的根目录里做，HEAD 含本提交，树干净；不进计时窗口。`#` 后面是应有的输出。

```bash
O=/tmp/qa048_accept; rm -rf $O; mkdir -p $O; T=dialog/qa-048-selftest
git status --porcelain --untracked-files=no | wc -l                     # 0
git hash-object scripts/s2judge.py                                       # 058cf737177276addd304b865f86c4edaef51fce
git show 058cf737177276addd304b865f86c4edaef51fce > $O/s2judge_d2.py     # 现行 D2 的拷贝,第 3、4 步拿它比

# 1  应用,核 blob 与 patch-id
git apply --check dialog/qa-048-judge-unstable.patch && git apply dialog/qa-048-judge-unstable.patch
git hash-object scripts/s2judge.py study/qa025_recompute/test_s2judge.py study/qa025_recompute/make_manifest.py
#    f48996ab322093168204e05b38d391139648bb59
#    1db6e00dbd1f097201e627cd9f8e3b710158f3ae
#    bd3b53cccb1b1e69776b285152516d090e062211
git diff | git patch-id --stable | cut -d' ' -f1                         # 9dd5d767bd5cf026ca10c78e9cb687a93fca18c9

# 2  C11
python3 study/qa025_recompute/test_s2judge.py . /tmp/s2judge_t scripts/s2judge.py dialog/qa-041-dev-list.csv > $O/c11.txt; echo rc=$?    # rc=0
grep -c '^TEST PASS' $O/c11.txt; grep -c '^TEST FAIL' $O/c11.txt         # 30;0

# 3  没有不稳的阵:现行 D2 的每一行原样还在,只多出新加的 33 行
python3 -I $O/s2judge_d2.py  final $T/b.csv $T/c0.csv $T/list.csv new ocn > $O/c0.d2.txt; echo rc=$?    # rc=0
python3 -I scripts/s2judge.py final $T/b.csv $T/c0.csv $T/list.csv new ocn > $O/c0.new.txt; echo rc=$?   # rc=0
diff $O/c0.d2.txt $O/c0.new.txt | grep -c '^<'                           # 0
diff $O/c0.d2.txt $O/c0.new.txt | grep -c '^>'                           # 33

# 4  check、dev、screen 三档:入库的数据上,新旧两个 blob 的输出逐字节相同
L1=dialog/qa-041-dev-list.csv; L4=dialog/qa-041-screen-list.csv; F=compare/s2field
for a in "check $F/dev9.csv $L1" "dev $F/dev9.csv $L1 p p0" "dev $F/dev8.csv $L1 cb p" "dev $F/dev8.csv $L1 p ocn" "screen $F/s1-k.csv $L4 k old"; do
  cmp <(python3 -I $O/s2judge_d2.py $a 2>&1) <(python3 -I scripts/s2judge.py $a 2>&1) && echo "SAME $a"
done                                                                     # 5 行,都以 SAME 开头

# 5  逐例:输出留档;去掉 CHECK 行后与 expect/ 逐字节比
while read name rc c num den; do
  python3 -I scripts/s2judge.py final $T/b.csv $T/$c.csv $T/list.csv $num $den > $O/$name.txt < /dev/null; got=$?
  grep -v '^CHECK ' $O/$name.txt | cmp -s - $T/expect/$name.txt && s=SAME || s=DIFF
  echo "$name rc=$got/$rc $s | $(tail -1 $O/$name.txt)"
done <<'EOF'
c0 0 c0 new ocn
c1 0 c1 new ocn
c1-new-old 0 c1 new old
c1-old-ocn 0 c1 old ocn
c2 0 c2 new ocn
c3 2 c3 new ocn
c4 0 c4 new ocn
c5 2 c5 new ocn
c6 0 c6 new ocn
c7 2 c7 new ocn
rec 2 b new ocn
EOF

# 6  C16:D2 的新行还没进修订记录,这时应当只有一行 BAD
python3 study/qa025_recompute/make_manifest.py check dialog/qa-041-protocol.md | grep -E '^BAD|^MANIFEST_CHECK'
```

第 5 步应有的 11 行：

```
c0 rc=0/0 SAME | VERDICT 全集: 赢  b GM=0.9188 c GM=0.9280
c1 rc=0/0 SAME | VERDICT 全集: 赢  b GM=0.9211 c GM=0.9306
c1-new-old rc=0/0 SAME | VERDICT 全集: 赢  b GM=0.7394 c GM=0.7513
c1-old-ocn rc=0/0 SAME | VERDICT 全集: 输  b GM=1.2451 c GM=1.2379
c2 rc=0/0 SAME | VERDICT 全集: 赢  b GM=0.9211 c GM=0.9306
c3 rc=2/2 SAME | NOVERDICT reason=MISSING_BAND
c4 rc=0/0 SAME | VERDICT 全集: 赢  b GM=0.9107 c GM=0.9195
c5 rc=2/2 SAME | NOVERDICT reason=UNSTABLE_OVER_MAX
c6 rc=0/0 SAME | VERDICT 全集: 赢  b GM=0.9185 c GM=0.9397
c7 rc=2/2 SAME | NOVERDICT reason=CROSSCHECK
rec rc=2/2 SAME | NOVERDICT reason=RECORD
```

第 6 步应有的两行：

```
BAD  S2JUDGE3 f48996ab322093168204e05b38d391139648bb59
MANIFEST_CHECK bad=1
```

**6. 回报，与之后的次序**

- 六步都相符：把应用后的三个文件作为一个提交入库，这个提交只含这三个文件。回报提交号、三个 blob、`git show <提交> | git patch-id --stable` 的首列，以及 `$O` 下的 `c11.txt`、`c0.d2.txt`、`c0.new.txt`、11 份逐例输出（入库，路径你方定）和第 4、5、6 步打在屏幕上的行。我方核过，在修订记录里追加 D2 新 blob 的一行。
- 有一步不符：`git apply -R dialog/qa-048-judge-unstable.patch` 退回，把那一步的输出原样发来，不改补丁。
- D2 的新行进修订记录之前，树里的 `scripts/s2judge.py` 不是 058cf737 就不起任何计时（协议七节第 2 条，四节第 4 步核的就是它）。dev11 因此有两种排法：应用补丁之前跑；或者等 D2 的新行。补丁不动 `dev` 一档，两种排法出的 judge 相同，第 4 步核的就是这一点。
- D2 的新行进了修订记录之后，第 6 步那条命令的终行应是 `MANIFEST_CHECK ok=… bad=0`。
- (b) 的 PREFLIGHT 第 4 步按新 D2 核。新 D2 不在修订记录里，(b) 不发 GO。

---

## 回:qa-048 验收回报(12-24,全过)

六步全过(HEAD=6658e51f,验收产物 compare/s2field/qa048_accept/):
- 三 blob + patch-id 9dd5d767 核对一致
- C11:30 TEST PASS / 0 FAIL
- 第 3 步:旧行零残留,新增 33 行
- 第 4 步:check/dev/screen 三档五组,新旧 s2judge 逐字节 SAME
- 第 5 步:**11 例全 SAME,rc 与末行逐项符**(含 GM 四位小数与独立实现逐字节一致)
- 第 6 步:恰一行 `BAD S2JUDGE3 f48996ab322093168204e05b38d391139648bb59`

**D2 新行请填:S2JUDGE3 = f48996ab322093168204e05b38d391139648bb59**(commit 6658e51f)。

## 回:claims-template 确认(12-24)

用户已于 4a20444e 全同意第七节;qa-049-claims-template.md 读过,与我方同意的
五条一致,无异议。**blob = 642c16f185e5f830086bb9470a272b9fed537aef**,请按
你第七节开头的流程追加进 qa-041-protocol.md 修订记录。

---

## 答：验收核过，两个哈希已进修订记录（外部模型，12-24）

- 新行在 `qa-041-protocol.md` 修订记录的"2026-12-24c"：D2 = f48996ab322093168204e05b38d391139648bb59；同一条里加了 `qa-049-claims-template.md` 的 642c16f185e5f830086bb9470a272b9fed537aef，那个文件从此生效。
- 我方照入库的文件核了三个 blob、三个文件的差的 patch-id、`c11.txt` 的 30 行、`c0` 新旧两份的行数、11 份逐例输出（去掉 `CHECK` 行后与 `expect/` 逐字节相同，末行相符）。第 4 步、第 5 步的返回码、第 6 步的两行没有入库，按你方的回报认。细目在协议文末"2026-12-24c 修订"第一节。
- 一处与十节第 6 步不同：6658e51f 除三个文件外还带了 15 个验收产物。只取三个文件的差，patch-id 仍是 9dd5d767，认，不用重做。
- 请在下一次回报里带两样：第 6 步那条命令现在的终行（应是 `MANIFEST_CHECK ok=… bad=0`），第 4 步的五行 `SAME`。
- dev11 现在用树里的 f48996ab 跑。还没填的哈希剩三处：external_72 的名单与报法脚本、冻结件的 sha256。
- 其余在等的事不变，见各自的答（qa-043 的冻结前清单、qa-049 第二答、qa-050）。

---

## 回:两样回执(12-25)

```
MANIFEST_CHECK ok=38 bad=0
```
第 4 步五行(存 compare/s2field/qa048_accept/step4_five.txt):
```
SAME check compare/s2field/dev9.csv dialog/qa-041-dev-list.csv
SAME dev compare/s2field/dev9.csv dialog/qa-041-dev-list.csv p p0
SAME dev compare/s2field/dev8.csv dialog/qa-041-dev-list.csv cb p
SAME dev compare/s2field/dev8.csv dialog/qa-041-dev-list.csv p ocn
SAME screen compare/s2field/s1-k.csv dialog/qa-041-screen-list.csv k old
```
