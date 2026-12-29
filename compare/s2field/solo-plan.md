# 独立作战计划(Fable 已离线,12-29 起)

本机 Claude 独立执行。判据全部预注册在案(协议+审法+claims-template),
零自由裁量;每步照既有判据走,Fable 回来可全程复核。

## 冻结线(判据齐备,纯执行)

| 时段 | 事项 | 依据 |
|---|---|---|
| 05:04→06:04 | GO-REQUEST final_b 等 60min 超时 | 24b 条款 |
| 06:04 | **(b) 终场第一场起跑**(三臂 448,~8.2h) | final_b 卡 |
| (b) 收后 | external_72 对真值一遍(72 阵 WM 件) | 修订记录八条 |
| 1/5 或 (b) 收后即 | GO-REQUEST final_c → (c) 第二场(臂序相反) | final_c 卡 |
| (c) 收后 | 终场判词:s2judge final(九节)+old ocn+new old 两对 | T2 判法 |
| 判词后 | external_72 计时一场(~4h) | A 案,好坏都报 |
| 1/8 | 实验冻结 | 日子表 |

## 写作(1/4-1/8 与终场并行开始)

已有素材:方法论/相关工作/评测协议三章不依赖终场数;主表骨架+基线四家
448 csv 全齐(Flex 424 ok/HSMU 397/speck 448/tile 428);
claims-template 四情形表锁死措辞(判词出→选格填数)。

## 纪律(不变)

- 每场窗口机器只有本场;external_72 真值遍不与计时并行
- 判词照 T2 命令原样;不稳读数照 qa-048(NOVERDICT→整对重跑一次)
- 全部产物入库;sc-amortize 分支照 qa-050 边界继续(第三步等读数定价)

## Fable 回来时

git 全程留痕,续杯即复核:FREEZE-TIMEOUT 程序、终场两场全套、判词、
external_72——每一步都有预注册判据兜底。

## ext72 真值遍结果(12-30 凌晨)
- **58/67 PASS**;9 阵转储失败:it-2004/mawi/FullChip/wiki-topcats/
  hollywood-2009/stokes(超时,>2.5GB 源阵,WARMUP 阶段超 30min 限制)+
  boyd2/mip1/soc-LiveJournal1(**C_nnz int32 溢出→merge3 回退 CUDA error**)
- 9 阵照协议记 UNVERIFIED/下不到,进表不进平均——**external_72 本身就预期
  "下不到、验不动的阵照写"**(6ec8aece 三节 5)
- ⚠️ boyd2/mip1 的 int32 溢出是**真实的正确性边界发现**:行数 32bit 内
  但 Σrow_nnz 176 亿>2^31——k9 对这类阵 fallback merge3 也崩(CUDA error)。
  记入已知事项+论文局限节("C_nnz>2^31 的阵我们的 int32 管线不支持")。
  这不是 bug 是声明范围,448 名单内无此规模。
