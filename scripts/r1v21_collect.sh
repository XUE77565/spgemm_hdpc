#!/usr/bin/env bash
# R1-v2.1:池化格(bin 按 est=min(1.8×distinct,flop) 重设计后)逐行周期 + dump
cd /tmp/mainwt
W=/tmp/r1v2
for m in $(ls ~/spgemm-challenge/data/synth_v2/*.mtx | xargs -n1 basename | sed 's/\.mtx//'); do
  case $m in *W4p*|*W5p*|*W6p*|*W7p*|*W8p*|*W9p*|*W10p*|*W11p*|*W12p*|*W13p*|*W14p*|*W15p*|*W16p*|*W17p*|*W18p*|*V1p*|*V2p*|*X1p*|*X2p*|*S2p*|*S3c*) ;; *) continue;; esac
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
echo R1V21_DONE
