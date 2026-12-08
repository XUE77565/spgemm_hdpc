#!/usr/bin/env bash
cd /tmp/mainwt
W=/tmp/n2s1
SHAS=$(sha256sum spgemm_c23 | cut -c1-16)
while read ma; do
  m=${ma%.*}; arm=${ma##*.}
  case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; m1) E="HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
  for p in p3 p4; do
    o=$W/logs/$m.$arm.$p.log
    [ -s $o ] && [ $(grep -c 'hash-prof' $o) -gt 60 ] && continue
    EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
    { echo "BIN=spgemm_c23 SHA=$SHAS SM=114 ENV=$E NS=0 WN=6 RESAMPLE=$arm T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT"; } > $o
    env CUDA_VISIBLE_DEVICES=1 HASH_NSTREAMS=0 WARMUP_N=6 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
      ./spgemm_c23 ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1
  done
done < /tmp/n2s1_invalid.txt
echo RESAMPLE_DONE $(date -Is) $(ls $W/logs/*.p3.log 2>/dev/null | wc -l) >> $W/progress.log
