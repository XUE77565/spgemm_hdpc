# reference/r1v2 —— qa-025 合成 v2/v2.1 逐行周期采数(2026-12-04)

- 生成器:tools/train_synth/gen_synthv2.py(v2 两级结构;v2.1 列池 P——est=min(1.8×distinct,flop) 定谳后)
- 池化 21 格(r1v2_mats.txt)+ 第一遍自落格(N/W2/W12/W14/W15 等)+ S3b(废,bin13)
- ⚠ 同 R1:冷启动轮,Σ周期口径停用
- ⚠ W 族格点坐标取自 nd24k/torso1 特征(437/434/65000/2840;2300/783/104000)——外部模型裁"越线";
  测试账纯净归用户裁决,裁前 W 族数不进拟合(S2p/S3c gated 格与 N 族不受此限)
- 第一遍非池化宽格(W3-W11,W16 前身)聚合行落 bin13 不进两遍式域,只有重行自身(est~4.4K/bin8/span~64K)可用
