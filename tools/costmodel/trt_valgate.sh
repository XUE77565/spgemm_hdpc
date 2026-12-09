#!/usr/bin/env bash
# [入库件]V2:T̂ 路由器转正值级门——同二进制(spgemm_test),HH_TROUTER 0/1 双臂
# 输出逐位对比(路由只改计算路径不改数学结果);WRITE_MTX 件 /tmp/spgemm_new_wm
O=/tmp/overnight; B=/tmp/trt_vg; mkdir -p $B/off $B/on; cd /tmp/mainwt
: > $B/fails.txt; NPASS=0; NFAIL=0
while read -r mtx; do
  m=$(basename "$mtx" .mtx)
  [ -s $B/off/$m.mtx ] && [ -s $B/on/$m.mtx ] && continue
  ok=1
  for arm in off on; do
    E=""; [ $arm = on ] && E="HH_TROUTER=1"
    rm -f results/matrices/$m/self_product_adaptive.mtx
    timeout 600 env CUDA_VISIBLE_DEVICES=0 WARMUP_N=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive WRITE_MTX=1 $E \
      /tmp/spgemm_new_wm "$mtx" > $B/$m.$arm.log 2>&1
    rc=$?
    if [ $rc -ne 0 ] || [ ! -s results/matrices/$m/self_product_adaptive.mtx ]; then
      echo "$m $arm rc=$rc NO_OUTPUT" >> $B/fails.txt; ok=0; break
    fi
    cp results/matrices/$m/self_product_adaptive.mtx $B/$arm/$m.mtx
  done
  [ $ok = 1 ] || { NFAIL=$((NFAIL+1)); continue; }
  if cmp -s $B/off/$m.mtx $B/on/$m.mtx; then NPASS=$((NPASS+1)); echo "$m" >> $B/pass.txt
  else echo "$m BIT_DIFF(待容差判)" >> $B/fails.txt; NFAIL=$((NFAIL+1)); fi
done < $O/battery.txt
echo "TRT_V2_DONE pass=$NPASS fail=$NFAIL $(date -Is)" >> $O/progress.log
