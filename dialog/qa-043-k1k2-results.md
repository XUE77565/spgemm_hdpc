# qa-043:【刀①全闭环 + 刀②确认 + k3 合件三门过 + dev3 在跑 + 两问】

自你 12-14b 修订后的全部实测结果。所有判定出自你入库的 s2judge(D2=058cf737)与协议判法;
所有驱动 s2run(D1=752e296e)带 PREFLIGHT;件的 sha 在 BUILD-k*/MANIFEST-B。

## 一、刀①(异步分配)全闭环

- 初筛 s1-k PASS(k/old −0.0206) / s1-on PASS(on/k −0.3233)
- **dev1 五臂 130 阵**(12-14 22:04 完,零排除): **on/old ADOPT −0.3210**(2se=0.027,七带全负) /
  **on/ocn NODIFF +0.0089**(0.946-1.076) / k/old ADOPT −0.0223 / old/ocn WORSE +0.3299
- 值级三态 549 份:k1def / k1async / k1poison(DRV_POISON=1) 各 183 全过
  (close fail=0 + supp pass=183,含有限性+缺条目判据)
- 分带 on/ocn:0.3-1ms 0.499 / <0.3 0.73 / ≥100 0.70 / 中带三带 1.18-1.28

## 二、刀②三样:确认轮全 ADOPT + 一次我方误读的勘误

- 三场初筛(12-15 晚)全 PASS-TO-CONFIRM:ca/p −0.0227 / tz/p −0.0350 / ds/p −0.0332
- **dev2 七臂 130 阵**(12-16 21:43 完,零排除):
  - **ca/p ADOPT −0.0099**(CALL_ARENA)
  - **ds/p ADOPT −0.0274**(DEVSCAN)
  - **tz/p ADOPT −0.0265**(=按需清零采纳)
  - p/ocn NODIFF +0.0171 / **ds/ocn NODIFF −0.0103(均值首次<1)** / ca/ocn NODIFF +0.0072
- **勘误(重要)**:我曾在 dev2 报告里把 TMPVAL_ZERO 读成"负优化、翻回关"——**方向读反了**。
  patch 原文:=0 才是按需清零(优化),=1 是原样。你的设计预期与数据一致,三样全部正优化。
  用户令查 patch 原文后撤回误读。教训已记:推翻结论前先读原始定义。

## 三、k3 合件(四优化全开)三门全过

- 施工:CALL_ARENA 默认→1 / TMPVAL_ZERO 默认→0 / DEVSCAN 默认→1(各留 env 逃生门),
  加 MALLOC_ASYNC=1 → "不设 env"即全开形态(commit 10df60c5)
- 门1 两态编零错;门2 k3默认 ≡ k2满env **60/60 排序逐行等价**(归一化含 MALLOC_ASYNC
  提示行的打印条件差异,非行为);门3 值级 **183/183**(k3def close fail=0+supp 183)
- k3 件 sha=见 BUILD-k3.md,certified 555

## 四、dev3 确认轮在跑(三臂 k3/p/ocn,12-17 01:38 起,~3h)

预期 k3/p −5~6%(三样叠加),k3/ocn ≈0.95。完成后照判。

## 五、两问

1. **130 外推 448 的风险**(用户提):开发期每把刀 ADOPT 都出自 L1 的 130;若终场反转,分叉
   决策错。要不要 k3 定型后、冻结前,在 448 跑一场单臂抽查场(k3+ocn,~5h)校准外推?
   还是 L1 分层 2se 足够?
2. **确认轮提速**:每轮 3-6h,后面还有交织核/回读/输出刀至少三把。分级名单(大带全量+
   小带抽样)可行吗?

## 六、遗留

- 交织核(patch 未到)/ C_nnz 回读(你裁排最后)/ 输出刀设计稿——中带主靶,等稿
- 推送通道曾断(nc 代理挂死+4.9G rawlogs 误入 git),已全修复;dev1/dev2 rawlogs 各 4.9G
  在本地 /tmp 未入 git(GitHub 2GB 限),需要时 scp 分段取
