# BUILD-k8
- 源:k7(commit 1f24f1af,src blob d466505b);改动=三开关翻默认(单 commit afebccb1):
  K3_DVETO 不设→16(K:7110)、K3_DFRAC 不设→50(K:7111)、K3_RETRYCS 不设→1(K:9118),
  各留 =0 逃生门。翻默认依据:dev8 cb/p ADOPT −1.86%(两边用户点头,qa-043 12-22)
- 新源 blob:c920924f7fc804b0513c6ab86421ff1654806d27(git hash-object)
- make: `make clean && make -j8`(release);`make clean && make -j8 DBG=1`(DBG 件 ba113287 前 16 位)
  NVCCFLAGS=-O3 -arch=sm_90 -std=c++14 -lineinfo;nvcc 12.0(V12.0.140,/usr/bin/nvcc)
  两遍编译之间必须 make clean(DBG 与 release 共用 .o 路径)
- sha256: 2853d44d74b2bc23b0703c88105f6c5e39cbc409ca5378c0eba77a4a8172426f  spgemm_k8
- 权限: stat -c '%a' = 775
- 门1(指纹):hood 默认态四行 K3_MID=1/K4_TAIL=1/K3_DVETO=16/K3_DFRAC=50;pkustk10 上
  K3_RETRYCS=1+lo=816;逃生态(K3_*=0)零行;三态 C_nnz 同(34242180)
- 数组门:k8逃生态≡k7默认(跨件 DUMP 逐位)、k8默认≡k7+cb(DUMP 逐位)——12 阵
- 门2a:60 电池 GATE2_SORTED files=60 same=60 DIFF=0——入库文件:compare/s2field/k8_gate2_on.txt
  (分类审计 k8_gate2_classify 同批,见 qa048_accept/step4_five.txt)
- 门3:三态 183(def/on/poison close fail=0+supp 183×3,compare/s2valgate/k8_close_*)
- 值级16加阵:9 逐位同+7 浮点序差(L1 全 0,streamcmp,读数见 k8_adds/streamcmp
  与 dialog 12-23 晨报;Fable 92a7a91c 认可两条路互证)
