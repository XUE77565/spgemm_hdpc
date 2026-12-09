#!/usr/bin/env bash
# [入库件]R1 T̂ 路由器精确实测:配对计时(训练账,吵日;候选臂=router,对照=def)
# 阵集 = t_router_v4.csv 真变化 top16;env 逐阵精确复刻路由器裁决(H=BINS 摘位,M=FXM 置位)
# 协议:N8 同款——每臂 2 pass 换序,一进程一臂一 pass,WARMUP_N=6,头记 load+外来进程,断点续跑
# 二进制:spgemm_test(fc0923aa + H 批 + R1 旋钮);两臂同二进制(控制 H 批)
cd /tmp/mainwt
W=/tmp/r1rt; mkdir -p $W/logs
SHAS=$(sha256sum spgemm_test | cut -c1-16)
while read -r m envstr; do
  [ -z "$m" ] && continue
  for pass in 1 2; do
    ARMS="def router"; [ $pass = 2 ] && ARMS="router def"
    for arm in $ARMS; do
      o=$W/logs/$m.$arm.p$pass.log
      [ -s $o ] && [ $(grep -c 'hash-prof' $o 2>/dev/null) -gt 60 ] && continue
      case $arm in def) E="";; router) E="HH_BM2=2 $envstr";; esac
      EXT=$(ps -eo pcpu,comm --no-headers | awk '$1>50' | head -2 | tr '\n' ';')
      { echo "BIN=spgemm_test SHA=$SHAS SM=114 ENV=$E NS=def(4) WN=6 PASS=$pass T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) ext=$EXT R1RT=路由器配对计时"; } > $o
      env CUDA_VISIBLE_DEVICES=0 WARMUP_N=6 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive $E \
        ./spgemm_test ~/spgemm-challenge/data/train_disp/$m.mtx >> $o 2>&1
    done
  done
done < /tmp/r1_cases.txt
echo R1RT_ALL_DONE $(date -Is) $(ls $W/logs/*.log 2>/dev/null | wc -l) >> $W/progress.log
