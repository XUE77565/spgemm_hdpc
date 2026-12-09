#!/usr/bin/env bash
# FX 翻转 confirm:test_428 全集(456 阵),新旧二进制配对,各 1 遍计时
cd /tmp/mainwt
W=/tmp/fxc428; mkdir -p $W
for f in ~/spgemm-challenge/data/test_428/*.mtx; do
  m=$(basename "$f" .mtx)
  for arm in old new; do
    o=$W/$m.$arm.log
    [ -s $o ] && [ $(grep -c 'Time:' $o) -gt 0 ] && continue
    BIN=./spgemm_c23
    [ $arm = new ] && BIN=./spgemm_test
    { echo "BIN=$arm SHA=$(sha256sum $BIN | cut -c1-16) T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg)"; } > $o
    env CUDA_VISIBLE_DEVICES=0 WARMUP_N=3 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive \
      $BIN "$f" >> $o 2>&1
  done
done
echo FXC428_DONE $(date -Is) $(ls $W/*.log | wc -l) >> $W/progress.log
