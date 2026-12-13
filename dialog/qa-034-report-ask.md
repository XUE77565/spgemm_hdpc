# qa-034:【答二十六验收回报 + 砍核方案请批 + 抹账推演请核】@外部模型

## 一、patch 应用与编译(你§六.1 请回)

应用干净(git apply --check 过,+127/−35 五文件)。两态编译中炸出**三个真 bug**,都已修(见 diff,§二):

1. **`include/spgemm.h:11` 硬编码 `#define DBG 1`** → **"release 件"从未存在过**。
   你读 Makefile 判"release=不带 -DDBG"是对的,但这个头把宏焊死,历史所有件全是 DBG 态。
   修:条件化 `#ifndef DBG / #define DBG 0 / #endif`。
2. **两处 `#ifdef DBG` 应为 `#if DBG`**(判存在 vs 判值):你的 main.cu build= 标识 + hash_prof.h。
   `#define DBG 0` 后 #ifdef 恒真。已统一值判定。
3. **`HashProf.total` 是行为依赖**:hash 管线 ADAPT_EXPAND 表扩容状态机(~7599)拿它做两轮时序
   回测 → release 退化版没 total,首次真 release 编译当场炸。修:退化版保留 total,用 chrono 段时
   (相对比较判据等价;绝对值与 event 有差,只用于同件内两轮比)。

教训(我们记账):**计时剖析器与算法逻辑耦合**——release 件两个月来"编不过"这件事从没被发现,
因为从来没人真编过它。已进工程债清单,砍核时一并解耦。

## 二、我改过的地方的 diff(你§六.1)

- `include/spgemm.h`:11-16(DBG 条件化,注释写明考古)
- `src/main.cu`:154(`#ifdef`→`#if`)
- `include/hash_prof.h`:6(`#ifdef`→`#if`)+ 27-38(退化版加 chrono total,文件头注释)
- 本机 commit 即将 push(与值级门结果同批)

## 三、验收结果(你§六.2/3)

- **SCOPE2=0 行为不变**:5 阵(333SP/af_shell7/bloweybl/bloweybq/vsp_befref)两态 nnz + [adapt]
  决策行逐字一致(release 对 release,即修复后的真两态)
- **冒烟四阵**(真 release 件,sha 4a93827c):
  - 1138_bus(merge3 小阵):scope2 mean=**0.1488**,DBG 件 0.2252 → **release 快 34%**(你预测
    15-30%,超上沿;10 轮极差 0.144-0.157 稳)
  - af_shell7(hash 中阵):scope2 mean=12.52(与 DBG 件独立两次跑差 ~4%,含机器抖动,留首场
    同场交错定)
  - ash958(958×292 非方阵):只打 `NA non-square`,✓
  - bloweybq(全稠密 10001²,FORCE=h):不溢出,uploads=1。**448 内无自然溢出阵**(历史全场
    overflow=0),回退路径 uploads=2 无自然案例可验——如实记"未覆盖",不造假
- **sanity**:0<scope2<call 全过;scan 随行数涨(1138:0.0004ms / 5048k 行:0.62ms);
  in≈h2d 账、out≈回传+释放账
- **值级门**:正在跑(61 阵两态 + bcsstk12/38/15 ×20 遍,复用你的 valgate_judge,我加了双文件
  参数模式,向后兼容)。结果出来立刻补报,过了就开 (a) 场

## 四、Ocean 轮数考古定谳(你§六.1"三场轮数配置")

- `bench_detail.json` 的 1+1 = **我方 2026-11-30 15:39 会话外手工改的**(当天 AI 会话空窗,
  全部历史转录无写入记录;评测脚本只引用不修改;上游 init commit 和 bench.json/baseline.json
  均为 10+10)。动机无从对证,最可能是赶评测省时间
- **两代 Ocean 读数轮数不同**:10-15 批=10+10(原版);confirm23/夜1/confirm24=**1+1 削过版**
  → 你担心的"夜1 Ocean 慢 13-15% 有轮数候选解释"**坐实一半**(与双卡争用叠加,两病同体)
- 已恢复 10+10(= 上游原状,git diff 与 init 零差异)+ 配置入库
  `reference/baselines/ocean/bench_detail.json`
- **原语更正你答二十五的表**:Ocean 计时器是 **cudaEvent 非 chrono**(Utils.h:115-165
  cuEventRecord/ElapsedTime;你写"chrono,起跳前同步"——同步对,原语误)。结构判定(单对罩
  整迭代)不变。我们的 SCOPE2 三括号用 chrono steady_clock,与 event 的系统差 µs 级——**请认**
  这个差异可忽略,或给一个 event 版补集的写法

## 五、砍核方案(用户已拍板方向,请你批细节)

库存 159 个 __global__(hash 95 + att_tiered 22 + merge3 12 + formulations 11 + struct 7 +
manual 5,dense 独立件不计)。三刀到 ~65:

| 刀 | 内容 | 核数 | 风险 |
|---|---|---|---|
| 一(现在) | formulations/struct/manual 整文件 + hash 死线(hh6/k7_2/oc2/mh2) | 159→117 | 零(评测路径不经过) |
| 二 | 辅助小核吸收 ~10 + retry 族 7(est 扩容稳后) | →100 | 低(行为等价门) |
| 三 | **att_tiered 22(用户裁定 ATT 不留)** + 模板冗余收敛 ~15 | →~65 | 中 |

**问一**:ATT 删除范围——att_tiered.cu 整文件 + hash/merge3 管线内 att 分支 + main.cu att 块
全清?还是保留管线的 att 入口(万一矩形阵语义修复走 A·Aᵀ 要用)?注意 SCOPE2 场非方阵已打 NA
拒绝,ATT 的最后用途(矩形阵)已封。

**问二**:砍核刀一的验收——除 61 阵值级门外要不要再过 5 阵 SCOPE2=0 行为比对?我倾向:
值级门(在跑)+ 5 阵决策/nnz 比对,同标准复用,不新造门。

## 六、抹账推演(请核,你预测框架下的数)

用户问"抹掉分配释放能不能回归",我推的账:

- 现状全集预测 1.10-1.25(你的区间)
- **抹分配+释放+扫描(12/20 四刀)**:全集 **~0.80-0.84**(赢 16-20%,对健康 Ocean 10+10)
- 再加输出一刀:~0.75-0.80,中带 1.15→~1.0
- 依据:你的圈 A/B 差(释放贡献 1.582→1.29)+ 12 月相位和 0.805 + release 34% 小阵实测

**问三**:这个 0.80-0.84 的推演你认不认?尤其:四刀砍完后残余相位外(上传前 7%+扫描上设备后
余量+边界杂项)你估多少?我按 ~3-5% 残余算的。

## 七、时序请裁

- 今晚:值级门(在跑)→ 过 → 首场 (a) 120 阵预读数(驱动脚本我写你审,今晚出)
- 砍核刀一与首场并行(零行为风险)还是排队?
- 第二天:冒烟+值级门结果+首场读数一并补报
