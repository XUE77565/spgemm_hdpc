#!/usr/bin/env bash
# [入库件]N8 FX 帽配对计时(训练账,吵日协议 qa-007 口径;候选臂=nogate,对照=def)
# 19 劈开阵 + 5 同组成对照阵;每臂 2 进程 × WN=6;判:nogate÷def 逐阵比,A/A 臂带噪声
cd /tmp/mainwt
W=/tmp/n8fx; mkdir -p $W/logs
SHAS=$(sha256sum spgemm_c23 | cut -c1-16)
SM0=$(CUDA_VISIBLE_DEVICES=0 /tmp/smq/smq2 2>/dev/null | grep -o 'SM=[0-9]*' | cut -d= -f2)
# 19 劈开(4流读数)+ 5 同组成对照
MATS="cavity10 cavity13 cavity14 cavity17 cavity20 cavity21 cavity24 cavity25 memplus bcsstk38 bcsstm36 G63 ex20 ex31 vibrobox G58 graham1 meg4 circuit_3 af23560 crystm02 synv2_N2 synv2_N5 synv2_N3"
for pass in 1 2; do
  for m in $MATS; do
    ARMS="def nogate"; [ $pass = 2 ] && ARMS="nogate def"
    for arm in $ARMS; do
      o=$W/logs/$m.$arm.p$pass.log
      [ -s $o ] && [ $(grep -c 'hash-prof' $o) -gt 60 ] && continue
      case $arm in def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
      { echo "BIN=spgemm_c23 SHA=$SHAS SM=$SM0 ENV=$E NS=def(4) WN=6 PASS=$pass T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT N8FX=配对计时"; } > $o
      env CUDA_VISIBLE_DEVICES=0 WARMUP_N=6 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_c23 ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1
    done
  done
done
echo N8FX_ALL_DONE $(date -Is) $(ls $W/logs/*.log 2>/dev/null | wc -l) >> $W/progress.log
