# reference/r1 —— qa-025 R1 逐行周期采数(2026-12-04)

67 训练阵(train_disp,HH 行≥20)× off/m2/m1 × 2 重复 = 400 个 .rt(gzip)。
**⚠ 两条独立的停用理由(答三分拆定谳)**:①冷启动轮(WARMUP_N=0)作废的是**时间**读数
(答二:R0-b 时间为冷轮);②Σ行周期停用是因为**代理有效性未过**(答二.5:nogate÷def 实测 0.938
vs 预测 0.997)——冷启动对**周期比**影响实测仅 ~1%(答三:R1 对 syn_c1 G2 热轮 |ln| 中位 0.0135)。
数据保留供复算/对照。另:vibrobox 缺 m1 两件(67×6−2=400);N1.m1.2/O1.off.2/W16.off.2/W3.off.1
尾部有残行、前 n 行完整(答三 manifest_check)。入账 52 阵(bcsstk38 42 行/mark3jac020sc 32 行
被 <50 挡)。

- 驱动:scripts/r1_collect.sh(同 /tmp/r1_run.sh 原样归档;ARM 环境、断点续跑)
- 名单:r1_mats.txt(67);dense13.txt(13 阵 hash_product 内 est 占比门翻 dense 累积器,
  判据=log 行 `dense 累积器路径`,rt 全零为其表征——外部模型裁:判据用 log 行)
- MANIFEST.raw:原文件 sha256 前 16 位 + 行数(解压后核对)
- 13 dense 阵:G23 G25 G29 cavity08 orani678 qc324 nasa2910 ex27 circuit_1 G27 cavity05 G31 mbeacxc
