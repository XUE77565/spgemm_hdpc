#!/usr/bin/env bash
# [入库件]N2 的 4 流读数(窗内=正式判定级;答十二:FX 帽进 N8 的数据前置)
# 默认流数(不设 HASH_NSTREAMS=4 显式?答:默认即 4,不设 env);循环序=答十五修正:for pass→for mat→for arm,第二遍臂序倒
cd /tmp/mainwt
W=/tmp/n2f4; mkdir -p $W/logs
SHAS=$(sha256sum spgemm_c23 | cut -c1-16)
SM1=$(CUDA_VISIBLE_DEVICES=1 /tmp/smq/smq2 2>/dev/null | grep -o 'SM=[0-9]*' | cut -d= -f2); [ -n "$SM1" ] || { echo SM_FAIL >> $W/progress.log; exit 1; }
MATS=$(cat reference/r1/r1_mats.txt | while read m; do grep -qx "$m" reference/r1/dense13.txt || echo "$m"; done)
for pass in 1 2; do
  for m in $MATS; do
    if [ $pass = 1 ]; then ARMS="off def nogate"; else ARMS="nogate def off"; fi
    for arm in $ARMS; do
      o=$W/logs/$m.$arm.p$pass.log
      [ -s $o ] && [ $(grep -c 'hash-prof' $o) -gt 60 ] && continue
      case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
      { echo "BIN=spgemm_c23 SHA=$SHAS SM=$SM1 ENV=$E NS=def(4) WN=6 PASS=$pass T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT N2F4=4流窗内正式"; } > $o
      env CUDA_VISIBLE_DEVICES=1 WARMUP_N=6 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_c23 ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1 || echo "RUN_FAIL $m $arm p$pass" >> $W/progress.log
    done
  done
  echo "PASS${pass}_DONE $(date -Is) $(ls $W/logs/*.p$pass.log 2>/dev/null | wc -l)" >> $W/progress.log
done
echo N2F4_ALL_DONE $(date -Is) >> $W/progress.log
