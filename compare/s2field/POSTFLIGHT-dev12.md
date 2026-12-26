# POSTFLIGHT-dev12(2026-12-27 00:49 收)
- S2RUN_DONE rows=130 leftover=(empty);check rc=0(130 行全 OK)
- 三 DECISION:p/q0 NODIFF(-0.0010±0.0040)/p0/q0 NODIFF(-0.0014±0.0041)/
  p/p0 NODIFF(+0.0004±0.0037)——全部无带显著
- 0.3-1 带(p/p0):+0.0004±0.0089,mean−2se<0——与 dev11 一致,噪声定案
  终稿;k9 不退(整理三块 0.3-1 带无变慢,G09 过)
- 四触发阵 p/q0:0.9970/1.0029/1.0010/0.9998(±3% 内,保真)
- watch.log:114 分钟全程(22:56-00:49),每 60s 快照,gpu_procs 0→1(本场),
  其他用户进程计数恒定 22-24(系统常驻,非我方;other=0)
- 全套入库:dev12.{csv,check,log,watch.log}+judge 三份+rawlogs 包+卡+PREFLIGHT
