#!/usr/bin/env bash
# [入库件]N2 单流计时(答十三§二协议+答十四补五条;B 计划=吵日合法,卡1)
# 量=[hash-prof] accumulate 热轮中位(弃第1轮);每臂2进程;同阵各臂连跑,第2遍臂序倒过来;a≤0.03有效;
# 无效臂当场重采一次(两个新进程,只用新对);不开 HH_BM2_STAT;Time 照记不判;首行 BIN/SHA/SM/ENV/NS/WN/T/load+外来进程CPU
cd /tmp/mainwt
W=/tmp/n2s1; mkdir -p $W/logs
SHAS=$(sha256sum spgemm_c23 | cut -c1-16)
SM1=$(CUDA_VISIBLE_DEVICES=1 /tmp/smq/smq2 2>/dev/null | grep -o 'SM=[0-9]*' | cut -d= -f2); [ -n "$SM1" ] || { echo SM_READ_FAIL >> $W/progress.log; exit 1; }
MATS=$(cd /tmp/mainwt && cat reference/r1/r1_mats.txt | head -200 | while read m; do grep -qx "$m" reference/r1/dense13.txt || echo "$m"; done)
# 循环序=答十五修正:for pass → for mat → for arm(同阵各臂连着跑;第二遍臂序倒)
for pass in 1 2; do
  for m in $MATS; do
    if [ $pass = 1 ]; then ARMS="off def nogate m1"; else ARMS="m1 nogate def off"; fi
    for arm in $ARMS; do
      o=$W/logs/$m.$arm.p$pass.log
      [ -s $o ] && [ $(grep -c 'hash-prof' $o) -gt 60 ] && continue
      case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; m1) E="HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
      { echo "BIN=spgemm_c23 SHA=$SHAS SM=$SM1 ENV=$E NS=0 WN=6 PASS=$pass T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT N2S1=答十三协议"; } > $o
      env CUDA_VISIBLE_DEVICES=1 HASH_NSTREAMS=0 WARMUP_N=6 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_c23 ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1 || echo "RUN_FAIL $m $arm p$pass" >> $W/progress.log
    done
  done
  echo "PASS${pass}_DONE $(date -Is) $(ls $W/logs/*.p$pass.log 2>/dev/null | wc -l)" >> $W/progress.log
done
echo N2S1_ALL_DONE $(date -Is) >> $W/progress.log
