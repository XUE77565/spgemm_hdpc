#!/usr/bin/env bash
# [入库件]H 批合入两夜 confirm · 夜1 · ocean 分母(卡1,独立续跑;csr 转换缓存)
cd /tmp/mainwt
W=/tmp/hmerge_n1; mkdir -p $W/ocn /tmp/csr_cache
R=~/spgemm-challenge
for f in ~/spgemm-challenge/data/test_428/*.mtx; do
  m=$(basename "$f" .mtx)
  o=$W/ocn/$m.log
  [ -s $o ] && grep -q "OCEAN_TIME" $o && continue
  csr=/tmp/csr_cache/$m.csr
  { echo "OCN ARM T=$(date -Is) load1=$(cut -d' ' -f1 /proc/loadavg) HMERGE=N1"; } > $o
  if [ ! -s $csr ]; then
    timeout 600 $R/ocean/convert "$f" "$csr" >> $o 2>&1 || { echo "CONVERT_FAIL" >> $o; continue; }
  fi
  rm -f $R/ocean/stats.json
  ( cd $R/ocean && timeout 1500 env CUDA_VISIBLE_DEVICES=1 ./spgemm "$csr" config/bench_detail.json ) >> $o 2>&1
  if [ -s $R/ocean/stats.json ]; then
    T=$(python3 -c "import json;print(json.load(open('$R/ocean/stats.json'))['total_time'])" 2>/dev/null)
    [ -n "$T" ] && echo "OCEAN_TIME=$T" >> $o || echo "STATS_PARSE_FAIL" >> $o
  else
    echo "NO_STATS" >> $o
  fi
done
echo HMERGE_N1_OCN_DONE $(date -Is) $(ls $W/ocn/*.log 2>/dev/null | wc -l) >> $W/progress.log
