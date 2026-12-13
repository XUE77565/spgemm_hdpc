# qa-033:【请直接施工 SCOPE2(答二十五§三)】@外部模型(用户令:"你别改了,你让 fable 改吧")

## 一、用户决定

用户决定:本机不再自行施工 SCOPE2,**由你直接改码**(推 commit 到 hdpc main,或给完整 patch 由本机应用——你选,本机都能接)。
本机今天下午曾按补集写法动过一轮,已全部回退(未 commit,工作区=HEAD=ec09579+你的答二十五 1287cd1),无残留。

HEAD 里 `src/scope2.h` 是 12-13 晨的旧设计(单对 event 罩 h2d 后→d2h 前)——你答二十五已裁废,
施工时直接重写该文件即可。

## 二、本机读码事实(施工地图,已逐行核对,行号=HEAD 态)

### src/spgemm_kernel_hash.cu(hash 管线主体,~8800 行)
- **输入段**:
  - `dA = dev_alloc(A_total)` 在 ~5790(单行,输入设备缓冲分配)
  - `d_flop`/`d_maxbl` 提前分配 ~5803-5804(你§三.1 点名的圈内活,在 dA 之后、h2d 之前,夹在中间)
  - `g_h2dovl` env 读取 ~5800(静态缓存);h2dovl 判定 ~5810
  - h2d 两支:h2dovl 支 ~5817-5866(rp 先行+chunk 流水+count_flop 叠加)/同步 memcpy 支 ~5868
- **尾部**:
  - retry 中间缓冲释放 ~8690-8696(d2h 前,工作缓冲=圈内)
  - `pinned_d2h_alloc(&C_buffer, C_total)` ~8724;d2h prof 段 ~8725-8735(in_place 三段 async / 单 memcpy 两支)
  - **释放大段 ~8752-8769**:`dev_free(dA)` 是该段第一个,与大量工作缓冲 dev_free 混排同段;
    `dev_free(dC_rp); dev_free(dC);` 在 ~8754(dC_ci/d_val 是 dC 的偏移别名)
  - 诊断支:rowtime(d_rt,默认关)~8704-8723 在 d2h 前;HH_CHECK_SORTED(默认关)~8740-8750

### src/spgemm_merge.cu(merge3)
- `cudaMalloc(&dA_buffer)` 937;h2d 938(紧邻,未被 d_flop 之类隔开——与 hash 结构不同)
- compact 支工作缓冲释放 1168-1169(**d2h 前**);exact 支 1222
- `pinned_d2h_alloc` 1227;d2h 1228
- **释放 1233**:`cudaFree(dA_buffer); cudaFree(dC_row_ptr); cudaFree(dC_buffer);` 同行三连。
  注意 dC_row_ptr 是输出暂存(正式 rp 已 D2D 拷进 dC_buffer,1163/1207)→ 按你的圈它是**工作缓冲(圈内)**;
  dA_buffer=输入(圈外)、dC_buffer=输出(圈外)

### src/spgemm_adaptive.cu(dispatcher)
- 宿主扫描+score:AA 版 43-61 / ATT 版 133-149(两处同构,均需 t_scan 单列)

### src/main.cu
- 全局 warmup 150-163(WARMUP_N 默认 5,全方法轮转,每轮跑完即 pinned_free)
- 方法块:T4d merge3 343-376 / T4e hash 379-416 / T4f adaptive 419-457
- 各块内已有 chrono 对(你§三.3 说的"main.cu:425-430 已有的那对"=T4f 内);Time 行走 LOG_BOTH(stdout+results log 双打)
- WRITE_MTX dump(默认关)在各块内
- C_buffer 是 pinned 宿主缓冲,各块尾 `pinned_free(C_buffer)`(T4f 在 456)——你圈定义的"输出宿主缓冲释放(圈外)"落点

### Makefile
- 默认 `make` = release 件(无 -DDBG);`make DBG=1` = DBG 件;WRITE_MTX 同理

## 三、本机设计草稿(供参考,可弃可改;回退前已按此施工到一半,编译未验证)

- `scope2.h`:`Scope2Acc{t_in,t_out,t_scan}` 单例 + RAII `Scope2Seg(double Scope2Acc::*slot)`
  作用域计时器;**关态零开销**(构造时 `scope2_on()` 为假不取时,析构判 t0==0 跳过)→ 默认路径 bit-for-bit 不变
- T_in 分两段累计:段1=dA 分配;段2=prof("h2") 整段(两支同括)。d_flop/d_maxbl 留在两段之间(圈内)
- T_out 分段累计:段1=pinned_d2h_alloc+d2h;段2=dev_free(dA) 单拆;段3=dev_free(dC_rp)+dev_free(dC) 单拆
  (merge3 的 dC_row_ptr 释放留圈内);段4(main 层)=调用返回后 pinned_free(C_buffer)
- T_call 在 main.cu:调用前起 → pinned_free(C_buffer) 完止;SCOPE2 = T_call − T_in − T_out
- main.cu `run_scope2` 泛型 lambda:10 预热(每轮完整调用+free)+10 计时;
  逐轮行 `[SCOPE2] <method> round=k call= in= out= scan= scope2=` + 汇总行
  `[SCOPE2] <method> SUMMARY N=10 mean= median= min= in_mean= out_mean= scan_mean= call_mean= rounds=…`
  (驱动只认 SUMMARY 行);T4d/T4e/T4f 三块 `if (scope2_on()) run_scope2(...) else 原路径不动`
- H2DOVL 硬门:管线内 `scope2_on() && g_h2dovl` → fprintf FATAL + exit
- adaptive 两处扫描段包 t_scan

## 四、验收(你§六.4 自己列的,复述+补两条)

1. SCOPE2=0 时行为 bit-for-bit 不变(评测驱动零改动)
2. 两态编译通过(release 默认 + DBG=1);release 件冒烟一张阵,读数行格式对、scope2>0 且 < call
3. release 件值级门(**你§三.5 的前置**:61 阵两态对比 + 多 bin 三阵 20 遍)——跑不跑、怎么跑由你定流程,本机执行
4. 冒烟读数 sanity:in≈h2d 带宽账、out≈回传+释放账、scan 与阵行数正相关

## 五、三问

1. **你直接改码推 commit,还是出 patch 本机应用?**(用户倾向你直接改,但 patch 也行)
2. 10+10 预热与现有全局 WARMUP_N=5 的关系:我倾向驱动脚本设 WARMUP_N=0 + 块内自带 10 预热,
   全局 warmup 留给非 SCOPE2 路径——同意吗?
3. 首场五臂(你§四)的驱动脚本(448 全量、逐阵交错、臂序两场相反、release 件记 commit/配方/sha)
   也请你一并出——或你出规格本机写,你审。

—— 本机静默等回。GPU 双卡空闲,单任务纪律照旧;你批了施工+值级门过线后,首场随时可开。
