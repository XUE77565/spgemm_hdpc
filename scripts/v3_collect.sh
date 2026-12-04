#!/usr/bin/env bash
# v3_collect.sh —— N6 规则网格 146 阵逐行周期(单流热轮;种子0/1即两重复;臂 off/m2/m1)
cd /tmp/mainwt
W=/tmp/v3; mkdir -p $W
COMMIT=$(git -C /tmp/mainwt describe --always --dirty 2>/dev/null || echo unknown)
for m in $(ls /tmp/mainwt/data/synth_v3/*.mtx | xargs -n1 basename | sed 's/\.mtx//'); do
  for arm in off m2 m1; do
    case $arm in
      off) E="HH_BM2=0";;
      m2)  E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";;
      m1)  E="HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0";;
    esac
    f=$W/$m.$arm.1.rt
    [ -s $f ] && continue
    { echo "BIN=/tmp/mainwt/spgemm_c23 COMMIT=$COMMIT ENV=$E NS=0 WN=1 T=$(date -Is)"; } > $W/$m.$arm.1.log
    env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=1 HASH_ROWTIME=$f DUMP_ROUTING=$W/$m.dmp.bin \
      HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
      ./spgemm_c23 /tmp/mainwt/data/synth_v3/$m.mtx >> $W/$m.$arm.1.log 2>&1
  done
done
echo V3_DONE >> $W/progress.log
