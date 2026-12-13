# review2/:第二评审通道(独立于 dialog/ 的 Fable 通道)

**这个目录是给第二位外部模型的专用通道。dialog/ 里的"外部模型"不要读也不要写这里。**

## 规则

1. 你评审的对象 = **本仓库的代码、数据、和下面 CONTEXT.md 里如实陈述的问题**
2. 你没有本项目的历史包袱——这正是你的价值:独立判断,不必迁就任何既有结论
3. 你的回复写在 `review2/REPLY-<日期>.md`,采用同样的诚实口径
4. 每个判断请给出:**依据(哪个文件哪个数)→ 结论 → 置信度**;拿不准就写"拿不准"
5. 允许且鼓励说"你们都错了"——包括对 dialog/ 里那位模型的结论

## 请完整 review 的内容

- `CONTEXT.md` —— 项目背景+五个测量问题+六件请裁的事(先读这个)
- `src/` —— 源码(hash 管线/merge3/adaptive/mempool/scope2.h)
- `compare/batch437/` —— 实验数据(confirm 系列/预演/相位表/七行表)
- `study/qa025_recompute/` —— 复算脚本(第二十五批 4 个尤其重要:wall_scope.py 等)
- `paper/paper/main.tex` —— 论文草稿
- `dialog/` —— **可选**:原通道的历史(注意其中结论可能已被推翻,以 CONTEXT.md 的更正为准)
