#!/usr/bin/env bash
# [入库件]428 T̂ 路由器双臂 confirm(吵日预读数;正式=安静窗两夜同款)
# 协议:每阵 4 件 = def/trt × 2 pass(pass2 换序);同二进制 spgemm_test(H批+R1+TRT);
# 断点续跑;头记 load+外来进程。判定:逐阵 trt÷def 两遍几何均,A/A 分带对照。
cd /tmp/mainwt
W=/tmp/trt428; mkdir -p $W
SHAS=$(sha256sum spgemm_test | cut -c1-16)
for f in ~/spgemm-challenge/data/test_428/*.mtx; do
  m=$(basename "$f" .mtx)
  for pass in 1 2; do
    ARMS="def trt"; [ $pass = 2 ] && ARMS="trt def"
    for arm in $ARMS; do
      o=$W/$m.$arm.p$pass.log
      [ -s $o ] && [ $(grep -c 'hash-prof' $o 2>/dev/null) -gt 60 ] && continue
      case $arm in def) E="";; trt) E="HH_TROUTER=1";; esac
      EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
      { echo "BIN=spgemm_test SHA=$SHAS ENV=$E NS=def(4) WN=3 PASS=$pass T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT TRT428=路由器双臂"; } > $o
      env CUDA_VISIBLE_DEVICES=0 WARMUP_N=3 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_test "$f" >> $o 2>&1
    done
  done
done
echo TRT428_DONE $(date -Is) $(ls $W/*.log 2>/dev/null | wc -l) >> $W/progress.log
