#!/usr/bin/env bash
# 双侧逐相位对照批:Ocean(认证件+track_stage_time 仪器config) × 我方(DBG 仪器件)
set -u
OCD=/home/xueyizhou/spgemm-challenge/ocean
OBIN=/home/xueyizhou/spgemm-certified/spgemm_ocean_upstream
NEWM="para-5 HTC_336_4438 nlpkkt80 circuit_4 Emilia_923 Fault_639 vsp_south31_slptsk CurlCurl_2 lowThrust_12 hugetric-00010 web-Google cage13 pkustk10"
while read -r m p; do
  # Ocean 侧
  if [ ! -s /tmp/prof/ocn_$m.log ]; then
    [ -s /tmp/prof/csr/$m.csr ] || "$OCD/convert" "$p" /tmp/prof/csr/$m.csr > /dev/null 2>&1
    (cd "$OCD" && timeout 900 "$OBIN" /tmp/prof/csr/$m.csr /tmp/prof/ocn_instr.json > /tmp/prof/ocn_$m.log 2>&1)
    echo "OCN $m"
  fi
  # 我方侧(已有的 8 阵跳过)
  if [ ! -s /tmp/prof/$m.log ]; then
    (cd /tmp/mainwt && timeout 900 env CUDA_VISIBLE_DEVICES=0 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 SCOPE2=1 \
      METHOD=adaptive ./spgemm_test "$p" > /tmp/prof/$m.log 2>&1)
    echo "OURS $m"
  fi
done < /tmp/prof/mats.txt
for m in $NEWM; do
  p=$(grep -m1 "^$m " /tmp/prof/mats.txt 2>/dev/null | cut -d' ' -f2)
  [ -z "$p" ] && continue
  [ -s /tmp/prof/ocn_$m.log ] || { "$OCD/convert" "$p" /tmp/prof/csr/$m.csr > /dev/null 2>&1; (cd "$OCD" && timeout 900 "$OBIN" /tmp/prof/csr/$m.csr /tmp/prof/ocn_instr.json > /tmp/prof/ocn_$m.log 2>&1); echo "OCN $m"; }
  [ -s /tmp/prof/$m.log ] || { (cd /tmp/mainwt && timeout 900 env CUDA_VISIBLE_DEVICES=0 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 SCOPE2=1 METHOD=adaptive ./spgemm_test "$p" > /tmp/prof/$m.log 2>&1); echo "OURS $m"; }
done
echo JOINT_RUNS_DONE
