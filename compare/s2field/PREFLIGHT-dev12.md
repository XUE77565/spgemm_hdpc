# PREFLIGHT-dev12(照协议四节 12 步;审法 G01-G05 要全档)
1. 卡:cards/dev12.json(=dev10 卡只换 run_id,G02)
2. sha 三件核:q0=6c6573c7… p0=2853d44d… p=efe2b3ce…(certified,stat 555)
3. 名单:L1 130 阵(blob 84029300)
4. main 最新(源=5da65b56,99d04ae7 后无 src 改动)
5. 机器态:GPU/CPU 空(Raj1 已判毕,nanny/keepalive/sc 读数全部停)
6. 窗口纪律:从本提交起到 POSTFLIGHT,机器上只有本场(第 12 项/默认态 log/
   下载/判定/转储/编译均已在窗口外完成)
7. 预登记(2eff7bd6 写定):三对 p/q0、p0/q0、p/p0 过法=NODIFF 或 ADOPT;
   0.3-1 带规则同 dev11;p/p0 全集不 WORSE(否则退 k8)
8. 判法:D2=f48996ab(T3 已入修订,qa-048 六步验收过)
9. 驱动:s2run.py 752e296e
10. watch:旁路日志全程(每 60s 整机进程快照,other=0 要求)
11. 预计 130 阵四臂约 2.5h
12. POSTFLIGHT:csv/log/watch.log/judge 三份/rawlogs 包 全套入库
