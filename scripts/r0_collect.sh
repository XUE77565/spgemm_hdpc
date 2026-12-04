#!/usr/bin/env bash
# r0b/r0c 采数驱动归档(答三 N0 欠件;原样记录当时用法,当时无 BIN=/COMMIT= 首行纪律)
# r0b:12 阵 × off/m2(FX=0 FX2=0) × 2 重复;HASH_ROWTIME 逐行周期;⚠ WARMUP_N=0=冷启动轮(时间读数作废,答二)
r0b() {
  for m in $(cat reference/r0b_mats.txt); do
    for arm in off m2; do
      [ $arm = off ] && E="HH_BM2=0" || E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0"
      for rep in 1 2; do
        env CUDA_VISIBLE_DEVICES=0 HASH_ROWTIME=/tmp/r0b/$m.$arm.$rep.rt USE_MEMPOOL=1 MP_HOST_MB=8192 \
          D6EXP=0 METHOD=adaptive WARMUP_N=0 HASH_NSTREAMS=0 $E ./spgemm_c23 data/train_disp/$m.mtx \
          > /tmp/r0b/$m.$arm.$rep.log 2>&1
      done
    done
  done
}
# r0c:154 log = 11 阵 × {off,def,nogate,b4,b5,b7 单开} × 7 轮 × 2;计时读数(⚠ 冷启动,答二作废;单开臂未生效,答二.2)
r0c() { echo "见 reference/r0c/ 的 154 log;驱动变量同上,臂名在文件名" ; }
