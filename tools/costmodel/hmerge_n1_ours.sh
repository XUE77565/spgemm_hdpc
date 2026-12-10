#!/usr/bin/env bash
# [入库件]H 批合入两夜 confirm · 夜1 · 我方三臂(卡0):c23 认证线 / cand=spgemm_test(H批+R1 默认) / A-A
# 判定口径:compute-only=TOTAL(GPU)−h2d−d2h(铁律);夜2 换序(cand 先)
cd /tmp/mainwt
W=/tmp/hmerge_n1; mkdir -p $W
S1=$(sha256sum spgemm_c23 | cut -c1-16); S2=$(sha256sum spgemm_test | cut -c1-16)
for f in ~/spgemm-challenge/data/test_428/*.mtx; do
  m=$(basename "$f" .mtx)
  for arm in c23 cand aa; do
    o=$W/$m.$arm.log
    [ -s $o ] && [ $(grep -c 'hash-prof' $o 2>/dev/null) -gt 60 ] && continue
    bin=./spgemm_c23; sha=$S1
    [ $arm != c23 ] && bin=./spgemm_test && sha=$S2
    EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
    { echo "BIN=$bin SHA=$sha ARM=$arm WN=3 T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT HMERGE=N1"; } > $o
    env CUDA_VISIBLE_DEVICES=0 WARMUP_N=3 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive \
      $bin "$f" >> $o 2>&1
  done
done
echo HMERGE_N1_OURS_DONE $(date -Is) $(ls $W/*.c23.log 2>/dev/null | wc -l) >> $W/progress.log
