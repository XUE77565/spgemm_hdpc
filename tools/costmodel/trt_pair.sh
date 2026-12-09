#!/usr/bin/env bash
# [入库件]V3:T̂ 路由器转正配对计时——16 R1 阵,arm=trt(HH_TROUTER=1)/def(=0),2 pass 换序
# 期望 ≈ R1 实测(GM~0.984):生产路由器应复现 R1 强制臂的路由
cd /tmp/mainwt
W=/tmp/trt_rt; mkdir -p $W/logs
SHAS=$(sha256sum spgemm_test | cut -c1-16)
while read -r m envstr; do
  [ -z "$m" ] && continue
  for pass in 1 2; do
    ARMS="def trt"; [ $pass = 2 ] && ARMS="trt def"
    for arm in $ARMS; do
      o=$W/logs/$m.$arm.p$pass.log
      [ -s $o ] && [ $(grep -c 'hash-prof' $o 2>/dev/null) -gt 60 ] && continue
      case $arm in def) E="";; trt) E="HH_TROUTER=1";; esac
      EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
      { echo "BIN=spgemm_test SHA=$SHAS ENV=$E WN=6 PASS=$pass T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT TRT=转正配对"; } > $o
      env CUDA_VISIBLE_DEVICES=0 WARMUP_N=6 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_test ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1
    done
  done
done < /tmp/r1_cases.txt
echo TRT_V3_DONE $(date -Is) $(ls $W/logs/*.log 2>/dev/null | wc -l) >> $W/progress.log
