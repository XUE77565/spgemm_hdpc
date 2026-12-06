#!/usr/bin/env bash
# [入库件]MX 采集驱动(答五回执欠件):每臂第二次 .rt + 三臂单流 nsys 两循环 + sqlite 导出
# 用法:bash tools/costmodel/mxnsys_collect.sh(在 /tmp 运行版上首行注释见 git 历史;原样可重放)
#!/usr/bin/env bash
# MX 四阵采集(答五 §四.2):每臂第二次 .rt(照 mx_collect.sh 原样 WN=1)+ 三臂单流 nsys
# 两循环(照 n1 相位 B 协议 WN=6 七轮弃首)+ sqlite 导出。
# 预测已先行入库(31b6c3a,mx_predict.csv);二进制 SHA=fc0923aa13459cb2 与 rep1 相同。
cd /tmp/mainwt
W=/tmp/mxnsys; mkdir -p $W/nsys $W/sqlite
M=/tmp/mx
SHAS=$(sha256sum /tmp/mainwt/spgemm_c23 | cut -c1-16)
[ "$SHAS" = "fc0923aa13459cb2" ] || { echo "SHA_MISMATCH $SHAS" >> $W/progress.log; exit 1; }

# ---- ① .rt 第二重复(WN=1,照 rep1 协议) ----
for m in synv3_MX1_b4b8 synv3_MX2_b7b9 synv3_MX3_b5b8 synv3_MX4_split; do
  for arm in off def nogate; do
    case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
    f=$M/$m.$arm.2.rt
    [ -s $f ] && continue
    { echo "BIN=spgemm_c23 SHA=$SHAS ENV=$E NS=0 WN=1 T=$(date -Is)"; } > $M/$m.$arm.2.log
    env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=1 HASH_ROWTIME=$f DUMP_ROUTING=$M/$m.dmp.bin \
      HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
      ./spgemm_c23 data/synth_v3/$m.mtx >> $M/$m.$arm.2.log 2>&1 \
      || { echo "RT2_FAIL $m $arm" >> $W/progress.log; exit 1; }
  done
done
echo RT2_DONE $(date -Is) >> $W/progress.log

# ---- ② nsys 三臂 × 两循环(单任务顺序) ----
for m in synv3_MX1_b4b8 synv3_MX2_b7b9 synv3_MX3_b5b8 synv3_MX4_split; do
  for cyc in 1 2; do
    for arm in off def nogate; do
      case $arm in off) E="HH_BM2=0";; def) E="";; nogate) E="HH_BM2=2 HH_BM2_FX=0 HH_BM2_FX2=0";; esac
      o=$W/nsys/$m.$arm.$cyc
      [ -s $o.nsys-rep ] && continue
      { echo "BIN=spgemm_c23 SHA=$SHAS ENV=$E NS=0 WN=6 T=$(date -Is) load=$(cut -d' ' -f1 /proc/loadavg)"; } > $o.log
      env CUDA_VISIBLE_DEVICES=0 HASH_NSTREAMS=0 WARMUP_N=6 HH_BM2_STAT=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        nsys profile -o $o --trace=cuda --sample=none --cpuctxsw=none --force-overwrite true \
        ./spgemm_c23 data/synth_v3/$m.mtx >> $o.log 2>&1 \
        || { echo "NSYS_FAIL $m $arm $cyc" >> $W/progress.log; exit 1; }
    done
  done
done
echo NSYS_DONE $(date -Is) >> $W/progress.log

# ---- ③ sqlite 导出 ----
for f in $W/nsys/*.nsys-rep; do
  b=$(basename "$f" .nsys-rep)
  [ -s $W/sqlite/$b.sqlite ] && continue
  nsys export --type sqlite --force-overwrite true -o $W/sqlite/$b.sqlite "$f" >> $W/progress.log 2>&1
done
echo SQLITE_DONE $(date -Is) >> $W/progress.log
echo MXNSYS_ALL_DONE $(date -Is) >> $W/progress.log
