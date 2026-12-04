# reference/r1 —— qa-025 R1 逐行周期采数(2026-12-04)

67 训练阵(train_disp,HH 行≥20)× off/m2/m1 × 2 重复 = 400 个 .rt(gzip)。
**⚠ 冷启动轮(WARMUP_N=0,单轮即测)——外部模型答(二)定谳:与热轮生产形态不同,
G/D/s 及一切 Σ周期口径停用,等 N1/N2/N3 的发射级口径重做。数据保留供复算/对照。**

- 驱动:scripts/r1_collect.sh(同 /tmp/r1_run.sh 原样归档;ARM 环境、断点续跑)
- 名单:r1_mats.txt(67);dense13.txt(13 阵 hash_product 内 est 占比门翻 dense 累积器,
  判据=log 行 `dense 累积器路径`,rt 全零为其表征——外部模型裁:判据用 log 行)
- MANIFEST.raw:原文件 sha256 前 16 位 + 行数(解压后核对)
- 13 dense 阵:G23 G25 G29 cavity08 orani678 qc324 nasa2910 ex27 circuit_1 G27 cavity05 G31 mbeacxc
