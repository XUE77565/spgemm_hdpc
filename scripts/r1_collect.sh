#!/usr/bin/env bash
# R1:训练账逐行真值(off/m2/m1 三臂,FX=0 FX2=0,各 2 重复,HASH_ROWTIME;非计时,GPU 空即可)
cd /tmp/mainwt
W=/tmp/r1; mkdir -p $W
while read m; do
  p=~/spgemm-challenge/data/train_disp/$m.mtx
  [ -f "$p" ] || continue
  for arm in off m2 m1; do
    case $arm in
      off) E="HH_BM2=0";;
      m2)  E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";;
      m1)  E="HH_BM2=1 HH_BM2_FX=0 HH_BM2_FX2=0";;
    esac
    for rep in 1 2; do
      [ -s $W/$m.$arm.$rep.rt ] && continue   # 断点续跑
      env CUDA_VISIBLE_DEVICES=0 HASH_ROWTIME=$W/$m.$arm.$rep.rt \
        USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive WARMUP_N=0 $E \
        ./spgemm_c23 "$p" > $W/$m.$arm.$rep.log 2>&1
    done
  done
done < /tmp/r1_mats.txt
echo R1_DONE
# ── N0 附注(2026-12-04 外部模型答(二))──
# 1. 本驱动的读数是冷启动轮(WARMUP_N=0 单轮即测):G/D/s 与 Σ周期口径停用,等 N1/N2/N3 发射级口径。
# 2. 今后所有采数驱动的 log 第一行必须写 BIN= COMMIT= ENV=(PLAYBOOK A.3),单开臂是否生效当场可见。
# 3. dense 排除判据用 log 行 `dense 累积器路径`/`dense 窗口路径`,不用 rt 全零表征。
