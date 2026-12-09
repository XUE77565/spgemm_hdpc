#!/usr/bin/env bash
# [入库件]值级差分门 v3:H 批+R1(spgemm_new_wm)vs 认证基线源(spgemm_base_wm)
# 双件均带 WRITE_MTX;输出 results/matrices/<m>/self_product_adaptive.mtx 逐位 cmp
O=/tmp/overnight; B=$O/valgate; mkdir -p $B/base $B/new; cd /tmp/mainwt
: > $O/valgate_pass.txt; : > $O/valgate_fails.txt
NPASS=0; NFAIL=0
while read -r mtx; do
  m=$(basename "$mtx" .mtx)
  [ -s $B/base/$m.mtx ] && [ -s $B/new/$m.mtx ] && continue
  ok=1
  for side in base new; do
    bin=/tmp/spgemm_base_wm; [ $side = new ] && bin=/tmp/spgemm_new_wm
    rm -f results/matrices/$m/self_product_adaptive.mtx
    timeout 600 env CUDA_VISIBLE_DEVICES=0 WARMUP_N=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive \
      $bin "$mtx" > $B/$m.$side.log 2>&1
    rc=$?
    if [ $rc -ne 0 ] || [ ! -s results/matrices/$m/self_product_adaptive.mtx ]; then
      echo "$m $side rc=$rc NO_OUTPUT" >> $O/valgate_fails.txt; ok=0; break
    fi
    cp results/matrices/$m/self_product_adaptive.mtx $B/$side/$m.mtx
  done
  [ $ok = 1 ] || { NFAIL=$((NFAIL+1)); continue; }
  if cmp -s $B/base/$m.mtx $B/new/$m.mtx; then NPASS=$((NPASS+1)); echo "$m" >> $O/valgate_pass.txt; else
    echo "$m DIFF" >> $O/valgate_fails.txt; NFAIL=$((NFAIL+1)); fi
done < $O/battery.txt
echo "PHASE_B3_VALGATE_DONE pass=$NPASS fail=$NFAIL $(date -Is)" >> $O/progress.log
