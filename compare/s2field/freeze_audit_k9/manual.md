# 三条人工核对(审法五节)

1. dev12 的 G07/G08:三对 DECISION 全 NODIFF(与入库 judge 逐字同,audit G08 PASS);
   G09 0.3-1 带 p/p0 无显著变慢(audit PASS)。无退 k8 情形。
2. 448 真值无 FAIL(k9_full448.csv 448/448 PASS,CONV rows=448 bad=0,sha 33c3202e)。
3. 判据无错漏(逐条跑过 66 项 PASS;无一行输出与审法脚本应有值不符)。

448 阵转储起止:2026-12-22 20:36 至 12-26 17:29(断点续,keepalive/nanny
自愈;单 WM 件 3ceffbfb 默认态)。
