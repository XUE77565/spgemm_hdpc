#!/usr/bin/env bash
# [入库件]H 批合入两夜 confirm · 夜2 · 我方三臂(卡0):臂序反转(cand 先)对抗漂移
# 判定口径:compute-only=TOTAL(GPU)−h2d−d2h(铁律)
cd /tmp/mainwt
W=/tmp/hmerge_n2; mkdir -p $W
S1=$(sha256sum spgemm_c23 2>/dev/null | cut -c1-16); S2=$(sha256sum spgemm_n1cand | cut -c1-16)
for f in ~/spgemm-challenge/data/test_428/*.mtx; do
  m=$(basename "$f" .mtx)
  for arm in cand c23 aa; do          # 夜2 换序:cand 先
    o=$W/$m.$arm.log
    [ -s $o ] && [ $(grep -c 'hash-prof\|mrg3-prof' $o 2>/dev/null) -gt 60 ] && continue
    bin=./spgemm_c23; sha=$S1
    [ $arm != c23 ] && bin=./spgemm_n1cand && sha=$S2   # 夜2 cand=夜1 同件(a847d32 重建,SHA 须=1883f60436b2eab0)
    EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
    { echo "BIN=$bin SHA=$sha ARM=$arm WN=3 T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT HMERGE=N2"; } > $o
    env CUDA_VISIBLE_DEVICES=0 WARMUP_N=3 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive \
      $bin "$f" >> $o 2>&1
  done
done
echo HMERGE_N2_OURS_DONE $(date -Is) $(ls $W/*.cand.log 2>/dev/null | wc -l) >> $W/progress.log
