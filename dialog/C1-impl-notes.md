# C-1 施工笔记(knife-c1 分支,12-03):引用清单 + 实施方案裁决点

## 引用清单(grep 全量)
- `spgemm_kernel_hash.cu`:**156 处 tmp_key 引用**(22 写点 + 5 个 copy 核 + 扫描/直方图读者 + csort 的 gather/scatter + retry 路径 + HashAccumCtx 字段 + 宿主分配 K:6815);
- `hh_bm2.cuh`:3 处(签名 + K:144 `khi | (c0+bp)` 写点);
- csort 侧(K:4405-4410):gk/ok 是**独立的** 64 位排序键(bin_gather 从 tmp_key 组装、bin_scatter 解码)——它们**保持 64 位**,只改组装来源;
- 读者全部只取低 32 位(`& 0xffffffffu`),`>>32` 无使用者(设计说明已证)。

## 实施方案:一个裁决点要外部模型定(限额回来后)

你要求"只挂一个 env 开关"。但 tmp_key 是**类型变更**(8B→4B/条),单一二进制内做运行时切换只有两条路:
- **(甲)双 TU 实例化**:复用现成的 TU-90/TU-61 双翻译单元机具——第三个实例化以 `TMPKEY32` 宏编译,入口按 env `HH_TMPKEY32` 分派。改动大(生成文件/Makerfile),但严格满足"env 开关";
- **(乙)编译期 opt-in**:`make TMPKEY32=1`(默认不定义=64 位,行为零变化)——本库有先例(刀F 素数紧档 opt-in),改动小得多;"开关默认关"字面满足,但翻默认要重建。
**我建议(乙)先行**(验证收益;若 ≥1% 再按(甲)产品化),等你裁决。在裁决前 knife-c1 分支只做(乙)的机械改造,不合入、不翻。

## (乙)的机械改法(已定,不动逻辑)
```cpp
#ifdef TMPKEY32
typedef unsigned int tmpkey_t;
#define TMPKEY_PACK(row, col) ((tmpkey_t)(col))
#else
typedef unsigned long long tmpkey_t;
#define TMPKEY_PACK(row, col) (((tmpkey_t)(row) << 32) | (tmpkey_t)(col))
#endif
```
- 22 写点:`TMPKEY_PACK(i, j)`;读者 `(int)(tmp_key[..] & 0xffffffffu)` **两态通用不用改**;hh_bm2 的 khi 概念删除;
- 分配 K:6815:`sizeof(tmpkey_t)`;csort 的 gk/ok 组装处:`((unsigned long long)i << 32) | tmp_key[..]`(从 32 位键重组 64 位排序键);
- in_place 别名(K:7666):dC_ci 是 int* 别名——32 位形态下类型一致,**更自然**;FIX2=0 默认关,两态各核一次。
