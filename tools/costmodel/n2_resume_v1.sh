# [历史件入库]v1 原样(12-05 起跑,48件);答十三§二.8:再跑须改——循环序换同阵连跑+倒序、首行记 load1、每段记外来进程、有效臂判据;新协议件=tools/costmodel/n2_single.sh
#!/usr/bin/env bash
# N2 计时:只在安静时跑(load<5 且无外来>50% 进程),窗关即歇,断点续跑
cd /tmp/mainwt
W=/tmp/n2time
quiet() { L=$(cut -d' ' -f1 /proc/loadavg); N=$(ps -eo pcpu,user --no-headers | awk '$1>50 && $2!="xueyizhou"' | wc -l); (( $(echo "$L < 5" | bc -l) )) && [ "$N" -eq 0 ]; }
for cyc in 1 2; do
  for arm in off def nogate m1; do
    for m in $(cat /tmp/mainwt/reference/r1/r1_mats.txt); do
      grep -qx "$m" /tmp/mainwt/reference/r1/dense13.txt && continue
      o=$W/$m.$arm.$cyc.log
      [ -s "$o" ] && [ $(grep -c 'hash-prof' $o) -gt 0 ] && continue
      until quiet; do sleep 180; done
      case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; m1) E="HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      { echo "BIN=spgemm_c23 ENV=$E NS=0 WN=6 CYC=$cyc T=$(date -Is) load=$(cut -d' ' -f1 /proc/loadavg)"; } > $o
      env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=6 HH_BM2_STAT=1 \
        USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_c23 ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1
    done
  done
done
echo N2TIME_DONE >> $W/progress.log
