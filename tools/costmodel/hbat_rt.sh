#!/usr/bin/env bash
# [入库件]H 批(9aac977..f24eaa5).rt 行周期不变检查采集
# 阵:H1 七阵(h1check 基线)+ hcircuit(legacy 翻转+ovf,答十七补的路径)+ G58(ovf)+ synv2_N3(ovf 主力)
# 臂:off(HH_BM2=0,与 h1check/n2hot/r1 基线同臂同命名);二进制 spgemm_test(fc0923aa+H 批+R1)
cd /tmp/mainwt
W=/tmp/hbat; mkdir -p $W/rt
SHAS=$(sha256sum spgemm_test | cut -c1-16)
declare -A MDIR=(
  [af23560]=train_disp [memplus]=train_disp [bcsstk38]=train_disp [circuit_3]=train_disp
  [vibrobox]=train_disp [graham1]=train_disp [bcircuit]=train_disp [hcircuit]=train_disp [G58]=train_disp
  [synv2_N3]=synth_v2
)
for m in af23560 memplus bcsstk38 circuit_3 vibrobox graham1 bcircuit hcircuit G58 synv2_N3; do
  f=$W/rt/$m.off.1.rt
  [ -s $f ] && continue
  d=${MDIR[$m]}
  src=~/spgemm-challenge/data/$d/$m.mtx
  { echo "BIN=spgemm_test SHA=$SHAS ENV=HH_BM2=0 NS=0 WN=1 T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) HBATRT=H批周期不变"; } > $W/rt/$m.off.1.log
  env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=1 HASH_ROWTIME=$f \
    HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive HH_BM2=0 \
    ./spgemm_test $src >> $W/rt/$m.off.1.log 2>&1 \
    || echo "RT_FAIL $m $(date -Is)" >> $W/progress.log
done
echo HBATRT_DONE $(date -Is) $(ls $W/rt/*.rt 2>/dev/null | wc -l) >> $W/progress.log
