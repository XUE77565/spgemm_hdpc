# FREEZE-k9(冻结清单,照 83a641cb 五节七栏起草;448 全表出后填末格报审)

起草 12-26。每行"值,出处"。

## 1. 件

- 源 commit 链:k7(1f24f1af)→k8 三开关翻默认(afebccb1)→k9 三刀
  (t2/ESC/RETRY2 各一 commit,合件 1043bbb0);src blob =
  5da65b56ec529302669fc9f79c71c24065ba3435(git hash-object;commit 1043bbb072015f505596fcd3237b8e8b3c534a1e;
  main 撤回三刀后(99d04ae7)两者相同(出处:compare/s2field/BUILD-k9.md))
- release 件:~/spgemm-certified/spgemm_k9,sha256 =
  efe2b3ced0d82d6b3051c45b9eca95b359a27108e1f0962365b9eec48b2bcb29,权限 555
  (chmod a-w 于 12-26,审法七节)
- WM/DBGWM 件(BUILD 三行):
  k9_wm   sha256=3ceffbfb9c293ad3c…(final_chain 12-23 编,src=5da65b56)
  k9_dbgwm sha256=0363a763287324e3…(同上;即 JOBLOG 那行的件)
- 构建记录:compare/s2field/BUILD-k9.md(commit+patch-id/make+nvcc/sha+权限/门终行)

## 2. 默认态

- 断言阵:hood,件=release efe2b3ce,log=compare/s2field/freeze_audit_k9/hood.default.log
  (首行件 sha256+SCOPE2 build=release 行),
  十行指示行原样(与 mid3/hood.off.r1.log 相同):
  `[mempool] host pinned arena ready: 8192 MB (USE_MEMPOOL=ON)`
  `[mempool] device arena OFF (USE_DEV_POOL unset; compute-only 友好)`
  `[k2] DEVSCAN=1` `[mempool] MALLOC_ASYNC=ON(cudaMallocAsync + releaseThreshold=MAX)`
  `[k2] CALL_ARENA=1` `[k2] K4_TAIL=1` `[k2] K3_DVETO=16` `[k2] K3_DFRAC=50`
  `[k2] TMPVAL_ZERO=0` `[k2] K3_MID=1`
- 逃生门九个逐列:K3_RETRYCS=0、K3_DVETO=0、K3_DFRAC=0、K4_TAIL=0、
  MALLOC_ASYNC=0、CALL_ARENA=0、DEVSCAN=0、K3_MID=0(以上=0 关)、TMPVAL_ZERO=1
  (逃生值是 1)。逃生态断言出处:compare/s2field/BUILD-k9.md 门 1 节
- 不再读的开关:RETRY2、ESC64、ESC128、K4_CFT_MAX;K4_TAIL 第 2 位(=2 同 0,
  =3 同 1)——出处 compare/s2field/BUILD-k9.md 门 1 节(commit 1d3d252 时代的
  qa-047 补丁三头)
  =3 同 1)

## 3. 门

- 门1(两态编+指纹+逃生态):compare/s2field/BUILD-k9.md 门 1 节
- 门2(数组门+电池):k8 数组门(逃生态≡k7 默认、默认≡k7+cb 逐位)在
  k8 数组门 log 已入库 compare/s2field/k8_gates.log;
  k9 电池两个终行分开引:GATE2_SORTED files=60 DIFF=0 在 k9_gate2.txt;
  GATE2_CLASSIFY files=60 OTHER=0 LINECOUNT_DIFF=0 在 k9_gate2_classify.txt
- 门2 补(整理刀三块各自):t2/ESC 三阵多态 DUMP(cmp 全同)+RETRY2 四真值
  PASS+七阵段 SAME(compare/s2field/k9_gate2_retry/、s2valgate/k9_pair/)
- 门3(三态 183×3):compare/s2valgate/k9_close_def.log、k9_close_on.log、k9_close_poison.log、
  k9_close_supp_def.csv、k9_close_supp_on.csv、k9_close_supp_poison.csv
  (干净重跑,commit 18176189;作废轮说明 k9_mishap_archive/README.md)

## 4. 正确性验证范围

- 三态 183 份:全绿(见上节 compare/s2valgate/k9_close_def.log 等六份)
- 448 阵全集对真值:**448/448 全 PASS,零 FAIL**——
  compare/s2valgate/k9_full448.csv(448 行;pair 340/verify_fast 108;
  nan_inf 全零;判定过程 rows2.csv+judge/*.txt 存 spgemm-scratch/final448)
- 两条路互证无独立真值的阵:无(448 全集判毕,compare/s2valgate/k9_full448.csv)

## 5. 计时链

- k4(修事故)→dev4 ADOPT −6.55%(compare/s2field/dev4.judge.k4p.txt);MALLOC_ASYNC 翻默认出处
  compare/s2field/dev1.judge.txt 的 DECISION on/k 行
- 刀③ m1+t1:dev5 m1p ADOPT −1.34%(compare/s2field/dev5.judge.m1p.txt)/dev6 t1p ADOPT −1.37%(compare/s2field/dev6.judge.t1p.txt)
- cb 三开关:dev8 cb/p ADOPT −1.86%(compare/s2field/dev8.judge.cb-p.txt;commit afebccb1)
 - 整理三刀:dev9 p/p0 NODIFF(compare/s2field/dev9.judge.pp0.txt)+dev10(作废 compare/s2field/dev10.VOID)+dev11(作废,2eff7bd6)
  (q0/p0/p/ocn 三对 NODIFF 预登记;0.3-1 带定案;若显著变慢退 k8——
  退路证据链见 6ec8aece 二节 2)
- 终场登记值:(b) PREFLIGHT 取 dev8 cb/ocn=0.9089(compare/s2field/dev8.judge.p-ocn.txt)

## 6. 已知事项

- 一部分阵上同件两跑结构相同、值不逐位相同(原子加次序;已证阵:
  Si41Ge41H72/std1_Jac3/Zd_Jac2/crankseg_2——出处 dialog/qa-043-k1k2-results.md
  12-23 晨报节+compare/s2valgate/k9_pair/ 四份;判法 nerr≤1e-10 见
  scripts/s2_valgate_supp.py)
  Si41Ge41H72/std1_Jac3/Zd_Jac2/crankseg_2,自比实验+五样本极值分布;
  判法=nerr≤1e-10 对真值,不逐位)
- 3-10 带按带陈述+按 Ocean 工作流类型归因(dialog/qa-049-perf-assessment.md
  五节;"截距差"不作原因)
- dev9 的 0.3-1 带:dev10 已作废(compare/s2field/dev10.VOID),dev12 复测定案
  (compare/s2field/dev12.judge.p-p0.txt)
- qa-046 两块(k5)未进主线(先导 2/4 停,dialog/qa-046-output-knife.md);在
  sc-amortize 分支重生(commit fc989ae8/c16c1e2b/4e13f226,b7968f72)
- 午后 43/123 作废门(并发写污染,已清创重跑全绿;出处
  compare/s2field/k9_mishap_archive/README.md)
- ≥100ms 带仅 9 阵(SiO2 敏感),大阵一节照定义全列(6ec8aece 两组选阵)

## 7. 归档与终场

- 原始 log 包:RAW448.tgz(compare/s2valgate/RAW448.tgz sha 48d4ad12552e1ece)+终包 ARCHIVE-k9.tgz
- MANIFEST-B.md 四值:审计脚本 J02 当天重算(compare/s2field/freeze_audit_k9/audit.txt)
- 终场两卡:(b)["new","ocn","old"]/(c)["old","ocn","new"],kind=final,
  rotate=false,名单 L2(dialog/qa-041-final-list.csv),
  名单 L2;卡+PREFLIGHT 在冻结批后推,每场等 GO(2026-12-24b:60 分钟超时
  放行)
- 日子:1/3 冻结批、1/4 (b)、1/6 (c)、external_72 (c) 后、1/8 实验冻结
  (出处 dialog/qa-041-protocol.md 2026-12-24 修订;qa-049-claims-template.md)

## 8. 固定行(照审法第三节格式)

```
BUILD release efe2b3ced0d82d6b3051c45b9eca95b359a27108e1f0962365b9eec48b2bcb29 5da65b56ec529302669fc9f79c71c24065ba3435 2026-12-23 14:16
BUILD WM 3ceffbfb9c293ad3cf256bef6d64ca37474918a900af081f5ad9a918322c8e94 5da65b56ec529302669fc9f79c71c24065ba3435 2026-12-23 14:17
BUILD DBGWM 0363a763287324e3bc6515ea1a3de8533a7e6cd9c75add673ae630f1a6c541f5 5da65b56ec529302669fc9f79c71c24065ba3435 2026-12-23 14:59
FILE WM /home/xueyizhou/spgemm-scratch/r2g/k9_wm
FILE DBGWM /home/xueyizhou/spgemm-scratch/r2g/k9_dbgwm
TRUTH448 pair=340 verify_fast=108 nan=0 inf=0
RAW448 compare/s2valgate/RAW448.tgz 58591 48d4ad12552e1ece8b4865da07c615fb780b82a7ae705eb849cbec9f3e6e04c5
ARCHIVE compare/s2field/ARCHIVE-k9.tgz 17619 f43a144b0cb92e38f9a91d24b951de393d4ae026015a8787fa7f024c30635475
FINAL_B ["new","ocn","old"]
FINAL_C ["old","ocn","new"]
```
