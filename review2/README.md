# review2/:第二评审通道(独立于 dialog/ 的 Fable 通道)

**这个目录是给第二位外部模型的专用通道。dialog/ 里的"外部模型"不要读也不要写这里。**

## 你的任务(两件)

1. **Review 我们的代码**:src/ 下的源码——架构、性能、正确性、可维护性,
   像一个严格的 senior reviewer 那样指出问题(哪里写得好也请说,我们要知道什么该保留)
2. **告诉我们下一步该怎么做**:基于你的 review + CONTEXT.md 里的现状,
   给一份可执行的行动清单(优先级排序,每项说清楚为什么)

## 规则

- 你评审的对象 = **本仓库的代码、数据、和 CONTEXT.md 里如实陈述的问题**
- 你没有本项目的历史包袱——这正是你的价值:独立判断,不必迁就任何既有结论
- 回复写在 `review2/REPLY-2026-12-13.md`,格式:
  - 第一部分:代码 review(按文件/模块,每条给严重度)
  - 第二部分:下一步行动清单(优先级排序,每项:做什么→为什么→预期效果)
  - 每个判断:依据(哪个文件哪个数)→ 结论 → 置信度;拿不准就写"拿不准"
- 允许且鼓励说"你们都错了"——包括对 dialog/ 里那位模型的结论
- 可以跑零 GPU 复算(库内 csv/log/json 随便读);不要跑 GPU、不要改代码

## 请读的文件

- `CONTEXT.md` —— 先读:项目背景+五个测量问题+六件请裁的事
- `src/` —— 源码(重点:spgemm_kernel_hash.cu / spgemm_merge.cu /
  spgemm_adaptive.cu / mempool.cu / scope2.h)

## 实验数据(三个目录,共 ~2.1GB,全在库)

**`compare/batch437/`(142 件)—— 主数据区**:
- confirm 系列 csv(confirm10→24,历次认证场的逐阵读数)
- prevconf/(预演四臂同夜场,454 阵逐阵 csv + 判定全文)
- knife_rt_*(发射线五刀电池:逐阵 csv + 判定全文)
- hmerge_n1_phase_permat.csv(夜1 逐阵逐相位 µs,中带分解的原料)
- sota456_table.txt(七行表终版)+ baseline_{flex,hsmu,tilespgemm}.csv
- conf_final/(两场正式 confirm 判定)
- CALIBRATION.md(10-15 口径对齐表,答二十四发现有漏项的那份)

**`reference/`(332MB)—— 原始件**:
- confirm20-24.csv / truth_A_layer.csv / truth_B_layer.csv(逐阵认证)
- n2hot/(162 件,N2 认证的热轮相位)/ n2f4/ / r1/ / r0b/ / r0c/ / trv/ 等
- 各历史实验的原始 log 与 csv

**`study/qa025_recompute/`(24MB)—— 复算脚本**:
- 第二十五批 4 个(wall_scope.py / ocean_phase_sum.py / midband_decomp.py /
  output_roof.py,答二十四的核心读数全出自它们,可以直接跑验证)

**实验 review 的重点**:数据质量(有没有第六个测量伪影)、口径一致性
(哪份 csv 用的哪个口径,标清楚了吗)、复算性(拿脚本能不能跑出同样的数)。

- `paper/paper/main.tex` —— 论文草稿
- `dialog/` —— **可选**,原通道历史(结论可能已被推翻,以 CONTEXT.md 为准)
