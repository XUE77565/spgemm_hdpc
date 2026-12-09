# T̂ 路由器转正(HH_TROUTER)施工图

> 2026-12-10 深夜。用户批("可以,开始吧")。目标:把 N7 v4 + T̂ 三方案裁决编进生产
> binning 路径,替换 FX 判式的**裁决权**(FX 判式保留为 G 选项的基线定义)。

## 结构(设备端链,零新增同步)

```
scatter_rows(行按 bin 排序)
  ↓
hh_router_decide_kernel<<<N_BINS,256>>>        ← 新增,每 block 一 bin(4..9 且 bins_mask 内)
  特征(flop,cw,est) → N7 v4(kN7 表,冻结自 n7_fit4.csv@d02e236)
  → Σ/max 归约(18 槽:12 sum + 6 max)
  → T̂H = that(n_all, Σh_all, mx_h_all, B_hash)
    T̂M = 合格行 bm2 腿 + 不合格行 hash 腿(legacy 翻转 bin:M=∞)
    T̂G = 门劈开两腿(判式与现役逐位同源:hh_bm2_fits+FX/CX+legacy 规则)
  → argmin(严格赢 0.1% 才换,并列从 G 保守)
  → rt[bin] ∈ {0=H 全哈希, 1=M 免门全两遍式, 2=G 维持门}
  ↓
hh_census_part_kernel / hh_bm2_part_kernel      ← 改:读 rt_dec
  H → bin 退两遍式人口(普查 g 照算);M → fxb=0(=R1 FXM 语义);
  G/null → 现役判式逐位不变(HH_TROUTER=0 时 rt_dec=null,零行为差)
```

## 关键决策记录

1. **裁决只许动 take,不动 census**:H 的行仍进 g 累加(普查保真)
2. **M 语义 = R1 FXM 语义**(只免 FX,CX/SMEM fits 照旧)——与实测过的 R1 臂逐位一致
3. **并列从 G**:argmin 用 0.999 严格赢线(离线"真变化"判准的设备版)
4. **bins_mask 不增位**:路由只在现役启用集内裁(H 与 R1 的 BINS 摘位语义一致,绝不启新 bin)
5. **legacy bin 的 M = 禁**(离线路由器同款:legacy 翻转 bin 的合格集为空,M 退化为 H 比较)
6. N7 系数 **编进设备常量表**(kN7),出处 commit 标注;B 表/NSM/f/T0/κ 全部具名 define

## 验证协议(施工后逐项)

| # | 项 | 线 |
|---|---|---|
| V1 | **裁决对拍**:HH_TROUTER=1 HH_TRT_STAT=1 跑 r1 阵集,[trouter] 行 vs t_router_v4.csv | 决策一致率报告(边缘行 fits_src≈hh_bm2_fits 允许小差,量化) |
| V2 | **值级门**:TROUTER 0 vs 1 双臂 61 阵电池 | 容差判定(位置同+好条目 rel≤1e-10;被改路由 bin 的行位置**允许变**——路由改了合格集!判定改为:C_nnz 同 + 逐行值在真值容差内) |
| V3 | **配对计时**:16 R1 阵,arm=TROUTER 0/1 | 与 R1 实测对照(GM≈0.984 量级),A/A 分带 |
| V4 | **默认关零差**:HH_TROUTER=0 全电池 vs 现役 | 逐位同(rt_dec=null 路径) |

## V2 的特殊性(重要)

路由器改了行→核的分配,**输出条目的位置集合会变**(M 把原被门挡的行送进两遍式,
它们仍产出同样的列集合——SpGEMM 输出与路由无关!输出矩阵 C 是数学对象)。
→ 输出应当**逐位相同**(路由只改计算路径不改结果)。值级门就是标准差分:
TROUTER 0 vs 1 输出应逐条一致(容差内)。

## 逃生门

- `HH_TROUTER=0`(默认)= 现役行为逐位;`=1` 启用
- FX/FX2/FXM/BINS 全部照旧可用(路由器与 R1 旋钮正交)
