#!/usr/bin/env bash
# R1-v2:合成 30 阵逐行周期(off/m2/m1 × 2 重复)+ DUMP_ROUTING(est/bkid 由二进制算)
cd /tmp/mainwt
W=/tmp/r1v2; mkdir -p $W
for m in $(ls ~/spgemm-challenge/data/synth_v2/*.mtx | xargs -n1 basename | sed 's/\.mtx//'); do
  p=~/spgemm-challenge/data/synth_v2/$m.mtx
  for arm in off m2 m1; do
    case $arm in
      off) E="HH_BM2=0";;
      m2)  E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";;
      m1)  E="HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0";;
    esac
    for rep in 1 2; do
      [ -s $W/$m.$arm.$rep.rt ] && continue
      env CUDA_VISIBLE_DEVICES=0 HASH_ROWTIME=$W/$m.$arm.$rep.rt \
        DUMP_ROUTING=$W/$m.dmp.bin USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive WARMUP_N=0 $E \
        ./spgemm_c23 "$p" > $W/$m.$arm.$rep.log 2>&1
    done
  done
done
echo R1V2_DONE
