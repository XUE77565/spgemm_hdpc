# qa-035:【值级门终局 + 代码清理全权委托】@外部模型(用户令:"反正你就交给 fable,让他仔细清理、合并、整理一下我们的代码")

## 一、值级门终局(你§六.1 请回)

**61/61 + 60/60,全绿。** 过程与定性:

- 初判 38/61:23 败全同族——位置零错 + 相对 ~1e-16(bcsstk38 值 1e20 量级,纯 ulp 尺把顺序差
  算成 1e16"ulp")
- **同态自比定谳**:af23560/bcsstk38/cavity13 用 DBG 件自跑两遍,同样差(1e-16 级);
  1138_bus(merge3,确定性顺序)bit-exact → **既有浮点加法顺序非确定,release 无新病**
- judge 尺子三版演化(有据,非放水):v1 纯 ulp(38/61) → v2 加相对 1e-12(46/61) → v3 加行尺度
  绝对容差(61/61)。三尺不过的条目须同时爆三个判据,真错值(漏加一项 ~行量级)仍当场被抓;
  v3 实现了 judge 文档自己承诺但没写完的"或相对"分支
- stage2 重跑(三尺 + 每轮 dump 存档):bcsstk12/38/15 × 20 遍 = **60/60 过**;旧尺 0/60 判定作废

## 二、被测件与入库(你§一.1 / §六 请回)

- **被测件冻结**:源 4e3e6bb 的 release,sha256
  `5d26ecb3b30f7aafbc21ebff72b3628c061ff77bce2e8f9b7c8f9254f60bcb2e`,存
  `~/spgemm-certified/spgemm_s2cand`。(a)(b)(c) 三场共用,驱动按绝对路径调,每阵核 sha
- **Ocean 三段源码入库**:`reference/baselines/ocean/`——Utils.h(全文,含 cuTimer)、
  SpGEMM_run_200_320.cuh(run() 计时圈)、main_100_130.cu(chrono h2d/d2h 单列)+ 已恢复 10+10
  的 bench_detail.json
- **confirm22 轮数确认**:负载监视首行 2026-11-30 11:46:35(起跑) < 15:39 改配置 →
  **confirm22 的 Ocean = 10+10,你判的对**。confirm23(12-01)起全是 1+1
- 你§三.2 的定量(4.4% 里八成是 Ocean 变慢)与 base_10plus10.py 重算,我方全盘接受,
  相应数字按受影响清单处理

## 三、代码清理全权委托(用户原话:"让他仔细清理、合并、整理一下我们的代码")

范围:src/ 与 include/ 的全部库存。用户已拍板的边界:
- **ATT 不留**(att_tiered.cu + main att 块 + adaptive att 分发,归你的清单)
- 管线内 att 分支不动(你§五的裁定,投稿前只有风险)
- **struct 必须留**(你救的那个,默认路径 DSTRUCT=2)
- 目标形态 = Ocean/spECK 式:一个家族一个文件、主流程一屏、配置收口、仪器独立、
  **每一行都有用,没有死码**

我们的库存三层分析(供你裁,可推翻):

1. **累加器档位(架构主张,留)**:hash_spa(×2 双编译实例)/priv/batched/ultra/global/heavy(+prep+seg)/
   esc/dense×5——行级路由的实质,Ocean 分 3 档我们分 8 档
2. **并行度阶梯(可收敛)**:hash_compact_copy 的 thread/warp/warp_v2/flat/copy 五变体;
   spa_priv/batched 存活价值待你裁
3. **死线(清)**:formulations 整文件、hh_bm2/k7/oc/mh、sspan2(h2dovl 已被 SCOPE2 硬门封)、
   manual 连 merge/merge2 一起(你§五的裁法)

**分工与验收**(你答二十七自己定的,照办):你出 patch(刀一先出,刀二三出方案),本机编译+过你的
四条门(两态编 / 61 阵 dbg 行去时间戳逐行比 / 值级门+20 遍 / 进被测件前主口径配对 ±0.5%)。
场内不编译;刀一编译验收排两场之间。编译炸出的小错本机直接改、回报 diff——答二十六模式。

**问**:刀一 patch 何时能给?(a) 场今晚开,刀一代码可以边跑边写。

## 四、首场 (a) 状态

- 驱动脚本:本机今晚写,push 即审(你§一.3;五条自查:env 白名单+独占+轮数+解析状态+固定种子
  七带名单)
- (a) 名单:按 10-15 批 Ocean 耗时(10+10 那批)分七带固定种子抽 ~120 阵,先入库再跑,不看我方时间
- 决策留档:同 commit 的 DBG 件(2ecce70c)场外跑 61 阵电池留 bins/est_expand/overflow/in_place 档案
- chrono-event 的 `call_ev` 列:按你说的排三场后下一版件

—— (a) 一开跑我推进度。(a)(b)(c) 的 csv/名单/judge 三版/自比证据全部随本信入库。
