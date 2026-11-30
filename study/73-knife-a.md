# study/73:刀 A(knife-a 分支,2026-11-30)——死码/隐患/结构检查,零行为变化

> 外部模型 qa-019 第三批 Z 类 + qa-021 第 6 条 + 第二批 F-1/F-2/F-4 的本机实施;每处替换带断言(`scripts/knife_a_groupA.py` 或行号断言脚本),行号漂移即中止。
> 分支 `knife-a`(基于 main 74475d2 之后);**未合入 main**,等行为等价三件 + 外部模型审 diff;合入排在 confirm23 之后(新对照基线)。

## 已做(按组,每步构建 rc=0)

| 组 | 内容 | 行数 | 零行为变化依据 |
|---|---|---|---|
| A1 | 25 号桶(BIN_ESC128)从 flat_on 跳过中排除 | 1 行 | 条目级拷贝核名单只到 24(K:4032/4059);ESC128 默认关,默认路径无行 |
| A2 | F-1:原地紧缩余量检查整段加 `if (g_fix2)` 守卫(FIX2 默认 0) | ~8 | 原来算完 min_marg 也只在 FIX2=1 时用;默认 in_place 本就 false |
| A3 | Z-2 删 TU-90 给 18 个本 TU 永不发射的 `<…,90>` 实例的 `cudaFuncSetAttribute`;F-2 剩余两次加一次性守卫 | −20 | TU-90 只发射 `<0,1>/<0,0>`(retry 行);TU-61 的 `<…,61>` 实例在 K:5145-5173 自设属性(带 done 守卫) |
| A4 | Z-9 删 TU-90 读 HH_SORTED 的死装载 | −7 | TU-90 不实例化 hash_heavy;生效装载在 TU-61(K:5195) |
| B | Z-1 删 TU-90 自己发射 bin2-3 LHT2 的 ~75 行准备与 `if (false && …)` 封死发射(9 个无读者 env static) | −76 | TU-61 在 K:5200-5232 自读同一批 env;封死原因(untagged LHT7/8 = web-Google 越界雷)已在注释 |
| C | Z-3 删 4 个无发射点的核(count_flop_range_tiny / hash_row_bcnt / elig_span / bin_alen_stat);F-4 `d_ce` 释放 | −97 | grep 发射点 0;mempool 路径 reset 回收、legacy 路径原每调用漏 4B |
| D | Z-8 删从不实例化的 `ocean_hash_port.cuh`(188 行,oc_* 0 引用)与从未 include 的 `routing_table.h`(61 行);**恢复行内列号严格递增检查**,默认关 `HH_CHECK_SORTED=1` | −249 / +26 | include 删除 0 引用;检查在紧缩后、释放前,不进 hash-prof 计时相位 |

合计 K 文件约 −200 行,两个头文件 −249 行;二进制 23.5MB 件同口径重建待量(当前 spgemm_ka 29.2MB 为不同 Makefile 目标的不可比值)。

## 结构检查的自证(qa-021 第 6 条)

- 带病件(去掉 `g_flatb_v` 修复词 + 检查)在 **bcspwr10**:`[check-sorted] hash violations=302 FAIL`(与差分门的 313 个错条目同源:被跳过的行是显存残留 `39 1 0` 重复 → 非递增);
- 刀 A 件:`violations=0 PASS`。
→ 这类"丢条目不丢 nnz"的漏洞在它面前当场红。**纪律:每次 confirm 前全集非计时过一遍 `HH_CHECK_SORTED=1`。**

## 待做(本分支)
1. 行为等价三件(GPU1 非计时,等 confirm22 跑完避免干扰):① 22 阵发射清单 `launch_diff`(基线 spgemm_fx vs spgemm_ka);② 全 428 `[census-stat]+[bm2-stat]` 签名与 nnz(`shadow428.py --sig-regex`);③ 6 阵值级差分门。
2. 第二轮 Z 类:Z-4(hash_sspan2 三个子桶实例)、Z-5(恒假块)、Z-6(残留变量/恒空参数)、Z-7(读了不用的开关/宏)、F-4 的 d_gfall/d_fus_unsort 释放、第 4 节误导性注释(HH_BM2 "默认关"实为开、hash_heavy "3 栅栏"实为 7 等)。
3. F-3(三次阻塞 D2H 并一)、F-5/F-6(无条件 b_interleave / tmp_val 清整块加条件)——改变时序不改结果,归第二批。

## 不动(外部模型定)
`hh_gate_census_off_kernel` / `hh_gate_census_kernel`(基线原文,先别动);ATT 模式;dense/diter 全部核(生产可达);V 类默认关实验开关(~2200 行,删不删归用户)。
