#!/usr/bin/env bash
# [入库件]卡间对照(答七§五.1):MX1/MX2 三臂 nsys 在卡1 重跑,逐发射对库里卡0 的时长。
# 判据:卡间 ln 中位 ±0.01 以内照常;超出先报,常数不重拟。
cd /tmp/mainwt
W=/tmp/mx1card; mkdir -p $W/nsys $W/sqlite
SHAS=$(sha256sum /tmp/mainwt/spgemm_c23 | cut -c1-16)
[ "$SHAS" = "fc0923aa13459cb2" ] || { echo SHA_MISMATCH >> $W/progress.log; exit 1; }
SM1=$(CUDA_VISIBLE_DEVICES=1 /tmp/smq/smq2 2>/dev/null | grep -o 'SM=[0-9]*' | cut -d= -f2); [ -n "$SM1" ] || SM1=114
for m in synv3_MX1_b4b8 synv3_MX2_b7b9; do
  for cyc in 1 2; do
    for arm in off def nogate; do
      case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      o=$W/nsys/$m.$arm.$cyc
      [ -s $o.nsys-rep ] && continue
      { echo "BIN=spgemm_c23 SHA=$SHAS SM=$SM1 ENV=$E NS=0 WN=6 T=$(date -Is) load=$(cut -d' ' -f1 /proc/loadavg)"; } > $o.log
      env CUDA_VISIBLE_DEVICES=1 HASH_NSTREAMS=0 WARMUP_N=6 HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        nsys profile -o $o --trace=cuda --sample=none --cpuctxsw=none --force-overwrite true \
        ./spgemm_c23 data/synth_v3/$m.mtx >> $o.log 2>&1 || { echo NSYS_FAIL $m $arm $cyc >> $W/progress.log; exit 1; }
    done
  done
done
for f in $W/nsys/*.nsys-rep; do
  b=$(basename "$f" .nsys-rep)
  nsys export --type sqlite --force-overwrite true -o $W/sqlite/$b.sqlite "$f" >> $W/progress.log 2>&1
done
echo MXCROSS_DONE $(date -Is) >> $W/progress.log
