#!/usr/bin/env bash
# [入库件]qa-025 规模格+过渡区格采集(答六 §五.2;S2_ 40 件 + T_ 44 件)
# 铁序:.rt(三臂×2 重复)→ 预测入库(s2_predict.py,另笔 commit)→ 单流 nsys(WN=6)→ sqlite 导出。
# 设备:卡 1(CUDA_VISIBLE_DEVICES=1,与 n2_resume 的卡 0 隔离);非计时,开跑前预检卡 1 空。
# log 首行纪律:BIN/SHA/SM=114/ENV/NS/WN/T/load(gpu_check 每发一行,答五回执欠件)。
# 用法:bash tools/costmodel/s2_collect.sh rt|nsys|sqlite   (分段推进;预测入库前不动 nsys)
cd /tmp/mainwt
W=/tmp/s2col; mkdir -p $W/rt $W/nsys $W/sqlite
SHAS=$(sha256sum /tmp/mainwt/spgemm_c23 | cut -c1-16)
[ "$SHAS" = "fc0923aa13459cb2" ] || { echo "SHA_MISMATCH $SHAS" >> $W/progress.log; exit 1; }
MATS=$(ls data/synth_v3/ | grep -E '^synv3_(S2_|T_b)' | sed 's/\.s1\.mtx$//; s/\.mtx$//' | sort -u)
PHASE=${1:-rt}
SM1=$(CUDA_VISIBLE_DEVICES=1 /tmp/smq/smq2 2>/dev/null | grep -o 'SM=[0-9]*' | cut -d= -f2); [ -n "$SM1" ] || SM1=114
gpu1_free() { [ "$(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader -i 1 | cut -d, -f1 | tr -d ' %')" = "0" ]; }
# 答七§四.5:逐发前查——卡1 有外来进程→等;卡0 有计算进程(n2_resume 计时/重采中)→等(答七§五.4)
wait_slot() { while [ -n "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader -i 1 2>/dev/null)" ]                  || [ -n "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader -i 0 2>/dev/null)" ]; do sleep 60; done; }

if [ "$PHASE" = rt ]; then
  gpu1_free || { echo "GPU1_BUSY $(date -Is)" >> $W/progress.log; exit 2; }
  for m in $MATS; do
    for arm in off def nogate; do
      case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      f=$W/rt/$m.$arm.1.rt
      [ -s $f ] && [ -s $W/rt/$m.$arm.2.rt ] && continue
      for rep in 1 2; do
        f=$W/rt/$m.$arm.$rep.rt
        [ -s $f ] && continue
        src=$m.mtx; [ $rep = 2 ] && src=$m.s1.mtx   # 注意:nsys 的 cyc2=seed1 成立;.rt 的 rep2 首链已采成 seed0 第 2 遍(答九§三),此行此后只对补采生效
        wait_slot
        { echo "BIN=spgemm_c23 SHA=$SHAS SM=$SM1 ENV=$E NS=0 WN=1 T=$(date -Is) load=$(cut -d' ' -f1 /proc/loadavg)"; } > $W/rt/$m.$arm.$rep.log
        env CUDA_VISIBLE_DEVICES=1 HASH_NSTREAMS=0 WARMUP_N=1 HASH_ROWTIME=$f \
          HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
          ./spgemm_c23 data/synth_v3/$src >> $W/rt/$m.$arm.$rep.log 2>&1 \
          || { echo "RT_FAIL $m $arm $rep" >> $W/progress.log; exit 1; }
      done
    done
  done
  gzip -k $W/rt/*.rt
  echo RT_DONE $(ls $W/rt/*.rt | wc -l) "件 $(date -Is)" >> $W/progress.log
elif [ "$PHASE" = nsys ]; then
  gpu1_free || { echo "GPU1_BUSY $(date -Is)" >> $W/progress.log; exit 2; }
  for m in $MATS; do
    for cyc in 1 2; do
      for arm in off def nogate; do
        case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
        o=$W/nsys/$m.$arm.$cyc
        [ -s $o.nsys-rep ] && continue
        src=$m.mtx; [ $cyc = 2 ] && src=$m.s1.mtx   # cyc2=seed1
        wait_slot
        { echo "BIN=spgemm_c23 SHA=$SHAS SM=$SM1 ENV=$E NS=0 WN=6 T=$(date -Is) load=$(cut -d' ' -f1 /proc/loadavg)"; } > $o.log
        env CUDA_VISIBLE_DEVICES=1 HASH_NSTREAMS=0 WARMUP_N=6 HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
          nsys profile -o $o --trace=cuda --sample=none --cpuctxsw=none --force-overwrite true \
          ./spgemm_c23 data/synth_v3/$src >> $o.log 2>&1 \
          || { echo "NSYS_FAIL $m $arm $cyc" >> $W/progress.log; exit 1; }
      done
    done
  done
  echo NSYS_DONE $(date -Is) >> $W/progress.log
elif [ "$PHASE" = sqlite ]; then
  for f in $W/nsys/*.nsys-rep; do
    b=$(basename "$f" .nsys-rep)
    [ -s $W/sqlite/$b.sqlite ] && continue
    nsys export --type sqlite --force-overwrite true -o $W/sqlite/$b.sqlite "$f" >> $W/progress.log 2>&1
  done
  echo SQLITE_DONE $(ls $W/sqlite/*.sqlite | wc -l) "件 $(date -Is)" >> $W/progress.log
fi
