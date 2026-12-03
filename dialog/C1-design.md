# 刀 C-1 设计说明:暂存键 64 → 32 位(PLAYBOOK §A.1,qa-024 刀 1)

## hypothesis(机理,源码位置)

暂存区 tmp_key 的键 = `(row << 32) | col`(unsigned long long)。但**行号是冗余的**:每个条目按
`base = row_off[row] + rank` 寻址,行身份已由槽位决定;所有消费方都只取低 32 位:
- `hash_compact_copy_kernel`(K:3633)、`_thread_`(K:3922)、`_warp_`(K:3952)、`_warp_v2_`、flat 版(K:4044 一带):
  `out_col[dst+t] = (int)(tmp_key[src+t] & 0xffffffffu)` —— **读 8B 只用 4B**;
- 扫描/直方图类读者(K:1765 一带):同样 `& 0xffffffffu`。

写侧 22 处(K:686/752/834/916/1736/1878/2356/2494/2502/2531/2614(宏)/2757/2767/2828/2921/3005/
4631/4654/4677/4691 + hh_bm2.cuh:144 的 `khi | (c0+bp)`,其中 khi 是预移位行号)。
**没有任何读者用 `>> 32` 取行号**(全 grep 证实)。

改法:`tmp_key` 改 `unsigned int*`,只存列号。开关 `TMPKEY32`(默认 0 = 旧行为;1 = 32 位)。
例外与风险点(全部列出,逐个处理):
1. **BIN_HEAVY/retry 路径**:retry 区与主区同布局,同改;`ovf` 重试核的写点在 2494-2531 一带;
2. **K:4677** `| (unsigned long long)my` —— my 是列号但类型宽,同改;
3. **hh_bm2.cuh:144**:`khi` 预移位(构造时 `row<<32`),改构造处直接传 0/去掉 khi 概念;
4. **in_place 别名**(K:7666 一带):dC_ci 是 d_tmp_key 的偏移别名——in_place 分支要求 int 列数组,恰好就是 32 位,**别名在 32 位形态下更自然**;但 in_place 默认关(FIX2=0),仍需核对该分支在开关两态下的行为;
5. **MH_EMPTY=0xffffffffu**(K:316):MinHash 表空标记与键同域——若 tmp_key 与 mh 表共享类型/哨兵,需确认哨兵在 32 位键下仍不与合法列号冲突(列号 < 2^31,0xffffffff 不冲突,但要 grep 依赖 64 位宽度的哨兵比较)。

## prediction(训练账算术;数字待 train_disp 读数填入,动码前必填)

字节账(源码推算):暂存条目 16B(key8+val8)→ 12B(key4+val8):
- accumulate 写暂存字节 **−25%**;
- 紧缩读暂存 16B→12B、写 CSR 12B 不变 → 紧缩总流量 28→24B,**−14%**;
- L2 压力同步下降(暂存区驻 L2 的阵受益更大)。

预期收益 = train_disp 上拷贝重的阵的 compact_copy 相位占比 × 14% + accumulate 内暂存写占比 × 25%。
**已填(12-03,train_disp nsys 19 阵,seed=42,数据 /tmp/train_nsys_out → 入库 compare/batch437/train_nsys19/)**:
- 拷贝族池化 10.4%(中位 7.8%);**拷贝重 top8 阵(G6/onetone2/mark3jac040/G23/G25/cavity13/cavity20/nasa2910)拷贝占比中位 16.6%**;
- **prediction(拷贝重阵)**:紧缩流量 −14% × 16.6% 拷贝占比 ≈ **−2.3% 核时间**;叠加 accumulate 暂存写 −25%(暂存写在 accumulate 内,保守计一半带宽收益 ≈ 再 −1%)→ **拷贝重阵合计预期 −2~3%,train_disp 全池 ≈ −1.0~1.5%**;
- 估计器族(刀 2 的门):train_disp 池化 7.3% / 中位 3.2% —— **中位未过 8% 线,但池化 7.3% 接近;按你的判法"mh_merge>0 的阵单算"需 dump 侧配合,下一步给逐阵数**。
(428 的拷贝族 16.5% 只作"该看这里"依据,不进 prediction——红线 1。)

## kill criterion(判死线,抄 qa-024 刀 1)

- 输出不逐位相同(代表阵转储 md5 不一致)→ 立刻停;
- train_disp 配对计时:拷贝重的阵收益 <1%,或任何一阵回归 >1% → 弃。

## 验证(照 PLAYBOOK 四道门 + 行为等价三件)

1. 逐位相同:3 代表阵(WRITE_MTX 件,开关两态)转储 md5 一致;
2. 行为等价三件:22 阵发射清单 launch_diff 相同;全 428 `[census-stat]+[bm2-stat]` 签名与 nnz 全同;6 阵值级差分门;
3. 开关开态:A 层 338 官方校验 + 全集 HH_CHECK_SORTED;
4. train_disp 配对计时(带 A/A 臂,拷贝重阵 ≥15 个)。

## 施工单

- 分支 `knife-c1`(基 main 415cb61 系);一个开关 `TMPKEY32` 一个 commit;
- 改动:tmp_key 类型与 22 写点、5 个 copy 核签名、扫描读者、hh_bm2.cuh 构造;**不动任何逻辑**;
- 施工顺序:先 grep 全部 `tmp_key` 引用清单入库 → 逐点改 → 构建 → 逐位门 → 三件 → A 层。
