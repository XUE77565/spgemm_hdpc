# tools/train_synth —— 合成训练阵(两遍式行门 HH_BM2_FX 的标定来源)

- **是什么**:`gen_synth.py` 按固定参数表和固定种子生成 14 个方阵(W ∈ {112, 224, 448, 900, 1800, 3600, 7200} × 步长 s ∈ {1, 16}),
  把"每行乘积数 flop ÷ 哈希表长 HT"这个量铺到 1…192。参数表、结构与种子都写在脚本文件头里。
- **为什么**:`data/train_disp` 的真实训练阵在这个量上只到 8 左右,两遍式对哈希的逐行周期比到头时贴近 1 还没越过;会输的行在 10 以上。
  门值不能看着测试账(428 / flex142 / external_72)定,所以用受控结构把量程补上(dialog/qa-013,B 端批准)。
- **纪律**:合成阵是训练数据,不属于任何测试账;只在作业目录里现生成(`$JOB_DIR/train_synth/`),用完即删,**不进 git、不放进测试账的数据目录**。
  要复现,用同一版脚本重跑即可(种子固定)。改了参数表就是另一批训练阵,要在这里和 study/69 里记一笔。
- **为什么放在 tools/ 而不是 data/train_synth/**:作业开跑时会把仓库根下的 `data` 建成指向 C 上数据目录的符号链接;
  仓库里若有一个真的 `data/` 目录,这个链接会建歪。所以生成器放 `tools/train_synth/`,产物放作业目录。
- **用它的作业**:`syn_c1`(逐行配对标定 → `scripts/bm2_gate_cal.py` → `scripts/bm2_fx_cross.py` 出 R(flop/HT) 曲线与 R=1 交点)。
- **syn_c1 的结果与结论(2026-11-30)**:这一版合成阵**没有通过**"与真实训练池在重叠段接得上"的核对,交点不能用。
  按步长拆开看:s=16 的行,两遍式比哈希快 3–8 倍——那是基线散列取乘积低位、列号同余于 16 时成串冲突造成的(素数表的 bin9 没有这个现象);
  s=1 的行是哈希零冲突的最顺情形,比真实行悲观(同格 R 0.95–1.2 对真实 0.72–0.98)。`g3_fx.txt` 里的最小交点 2.02 是两族混在一格里的读数。
  `HH_BM2_FX=131` 当时按"0.65 × 2.02"写进了默认,现在的依据改述为:落在真实训练池赢区之内(训练池到 flop/HT≈5.7 才持平),并在 428 上只作评测地验过。
  细节见 study/69 §三十八、dialog/qa-018 的答。
- **v2 要改的**:列落点用随机位置与短连续段,不用规则步长;先在 bin4/5 与真实训练池对上(R 相差 ≤10%),对上了才读 bin7–9。

## gen_synthv3.py 混合阵(MX)生成命令(答五回执欠件,12-06 补记;未改码)

- 入口是 `gen_mixed()`(tools/train_synth/gen_synthv3.py:201,无 CLI 入口)。现库四阵的复现命令:

  ```bash
  git show 57d25e6:tools/train_synth/gen_synthv3.py > /tmp/gen_synthv3_57d25e6.py   # 现库四阵出自该版(答八§一);不动工作区
  python3 -I -c "import sys; sys.path.insert(0, '/tmp'); import gen_synthv3_57d25e6 as g; g.gen_mixed()"
  ```
  (HEAD 的 `gen_mixed()` 生成 8192 行/格——答五修后;现库四阵是 8191,别用 HEAD 复现。`gen_mixed()` 的 OUT 相对 `__file__`,在 /tmp 运行产物落 /tmp 上两级——先 `sed -i 's|HERE.parent.parent|Path(".")|' /tmp/gen_synthv3_57d25e6.py` 或手动挪件。)

  SEED=20261205、`build_multi(seed=SEED+999)`;输出 `data/synth_v3/synv3_{MX1_b4b8,MX2_b7b9,MX3_b5b8,MX4_split}.mtx`。
- 规格(源码 210–220 行):MX1=[bin4,bin8]、MX2=[bin7,bin9]、MX3=[bin5(sr=.98), bin8(dup=64)]、
  MX4=bin8 两批不同 L 重行(HT×0.9 / HT×4.7),各格 naggr=8192。
- 采集驱动:tools/costmodel/mxnsys_collect.sh(.rt 两重复 WN=1 + nsys 三臂两循环 WN=6 + sqlite 导出)。
- **现库四阵的出处(答六 §四更正)**:它们出自 **57d25e6 时代**的生成器(聚合行 indptr 从 `hp[-1]+0` 起,
  每格首条聚合行为空行,有效 8191 行;采集的 12+12 件 .rt 与 24 件 nsys 都对这批件)。sha256 前 16 位:
  MX1 `1bac633b5afdbc91`、MX2 `bc699acd79c1039f`、MX3 `a7bd62babf4a8d62`、MX4 `c5f0fbcc36857a2f`。
- HEAD 的 `gen_mixed()` 已按答五回执修 indptr(`hp[-1] + np.arange(Lp, naggr*Lp+1, Lp)`,8192 行);
  **MX 不重生成**(答六同意)。批的范围说明:该修随用户 12-06 批的 v3 重生成批入库(cb64fab),
  12-07 用户追认"按答六做"。下次重生成生效。
