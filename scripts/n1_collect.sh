#!/usr/bin/env bash
# n1_collect.sh —— qa-025 N1 逐发射时长采数(答(三)细化协议;2026-12-04 夜起跑)
# 相位:A=探针/预测 .rt(单流热轮,无 nsys,自检2的无 nsys 一半);B=nsys 主采;C=ncu 时钟读数。
# 计时轮(自检3)等安静窗,不在本驱动。
# 纪律:卡独占(每批前后 nvidia-smi 对账);log 首行 BIN=/COMMIT=/ENV=(PLAYBOOK A.3);臂间交错。
set -u
cd /tmp/mainwt
W=/tmp/n1; mkdir -p $W/nsys $W/rt $W/rt_ns
BIN=/tmp/mainwt/spgemm_c23
COMMIT=$(git -C /tmp/mainwt describe --always --dirty 2>/dev/null || echo unknown)
# 名单:11 真阵(r0b)+ 3 个 N 族格(N2/N3/N5,答三"不在待裁范围";≥8000 行发射)
MATS_REAL="af23560 bcsstk38 circuit_3 crystm02 ex19 g7jac100 g7jac120sc graham1 hcircuit memplus vibrobox"
MATS_SYN="synv2_N2 synv2_N3 synv2_N5"
matpath() { case $1 in synv2_*) echo /tmp/mainwt/data/synth_v2/$1.mtx;; *) echo ~/spgemm-challenge/data/train_disp/$1.mtx;; esac; }
armenv() { case $1 in off) echo "HH_BM2=0";; def) echo "";; nogate) echo "HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac; }
gpu_check() { nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader | tee -a $W/gpu_excl.log; }
hdr() { echo "BIN=$BIN COMMIT=$COMMIT ENV=$2 HOST=$(hostname) T=$(date -Is) load=$(cut -d' ' -f1 /proc/loadavg)"; }

# ── 相位 A:探针/预测 .rt(单流,WARMUP_N=1 两轮,HASH_ROWTIME;3 臂 × 2 遍交错)──
for pass in 1 2; do
  for arm in off def nogate; do
    for m in $MATS_REAL $MATS_SYN; do
      f=$W/rt/$m.$arm.$pass.rt
      [ -s $f ] && continue
      gpu_check >/dev/null
      { hdr x; echo "ARM=$arm ENV=$(armenv $arm) PASS=$pass NS=0 WN=1"; } > $W/rt/$m.$arm.$pass.log
      env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=1 HASH_ROWTIME=$f HH_BM2_STAT=1 \
        USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $(armenv $arm) \
        $BIN $(matpath $m) >> $W/rt/$m.$arm.$pass.log 2>&1
    done
  done
done
echo PHASE_A_DONE >> $W/progress.log

# ── 相位 B:nsys 主采(单流,WARMUP_N=6 七轮弃首轮,无 HASH_ROWTIME;3 臂 × 2 进程交错)──
for cyc in 1 2; do
  for arm in off def nogate; do
    for m in $MATS_REAL $MATS_SYN; do
      o=$W/nsys/$m.$arm.$cyc
      [ -s $o.nsys-rep ] && continue
      gpu_check >/dev/null
      { hdr x; echo "ARM=$arm ENV=$(armenv $arm) CYC=$cyc NS=0 WN=6 NSYS=1"; } > $W/nsys/$m.$arm.$cyc.log
      env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=6 HH_BM2_STAT=1 \
        USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $(armenv $arm) \
        nsys profile -o $o --trace=cuda --sample=none --cpuctxsw=none --force-overwrite true \
        $BIN $(matpath $m) >> $W/nsys/$m.$arm.$cyc.log 2>&1
    done
  done
done
echo PHASE_B_DONE >> $W/progress.log

# ── 相位 B2:nsys 下的探针对照(自检2 的 nsys 一半;WARMUP_N=1,带 HASH_ROWTIME)──
for arm in off def nogate; do
  for m in $MATS_REAL; do
    f=$W/rt_ns/$m.$arm.1.rt
    [ -s $f ] && continue
    gpu_check >/dev/null
    { hdr x; echo "ARM=$arm ENV=$(armenv $arm) NS=0 WN=1 NSYS=1 ROWTIME=1"; } > $W/rt_ns/$m.$arm.1.log
    env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=1 HASH_ROWTIME=$f HH_BM2_STAT=1 \
      USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $(armenv $arm) \
      nsys profile -o $W/nsys/rt_$m.$arm --trace=cuda --sample=none --cpuctxsw=none --force-overwrite true \
      $BIN $(matpath $m) >> $W/rt_ns/$m.$arm.1.log 2>&1
  done
done
echo PHASE_B2_DONE >> $W/progress.log

# ── 相位 C:ncu 时钟读数(--clock-control none;2 阵 × 1 臂;默认档并排)──
for m in af23560 circuit_3; do
  for cc in none base; do
    o=$W/ncu_$m.$cc.csv
    [ -s $o ] && continue
    env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=3 HH_BM2_STAT=1 \
      USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive \
      ncu --clock-control $cc --metrics sm__cycles_elapsed.avg.per_second --csv \
      --target-processes all $BIN $(matpath $m) > $o 2>$W/ncu_$m.$cc.log || true
  done
done
echo PHASE_C_DONE >> $W/progress.log
echo N1_ALL_DONE >> $W/progress.log
