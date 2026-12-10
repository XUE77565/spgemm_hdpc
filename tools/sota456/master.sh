#!/usr/bin/env bash
# [无人值守 SOTA 队列] 456 阵 × HSMU→Tile→Flex,卡1,断点续跑,fail 如实记
# 完成标记:SOTA456_ALL_DONE 进 /tmp/sota456/progress.log
W=/tmp/sota456; cd $W
log(){ echo "$1 $(date -Is)" >> $W/progress.log; }
log "MASTER_START"
python3 $W/hsmu456.py >> $W/hsmu_run.log 2>&1; log "HSMU_PHASE_DONE rc=$? ok=$(grep -c ',ok,' $W/hsmu.csv 2>/dev/null || echo 0)"
python3 $W/tile456.py  >> $W/tile_run.log  2>&1; log "TILE_PHASE_DONE rc=$? ok=$(grep -c ',ok,' $W/tile.csv 2>/dev/null || echo 0)"
python3 $W/flex456.py  >> $W/flex_run.log  2>&1; log "FLEX_PHASE_DONE rc=$? ok=$(grep -c ',ok,' $W/flex.csv 2>/dev/null || echo 0)"
python3 $W/cusparse456.py >> $W/cusparse_run.log 2>&1; log "CUSPARSE_PHASE_DONE rc=$? ok=$(grep -c ',ok,' $W/cusparse.csv 2>/dev/null || echo 0)"
python3 $W/cublas456.py   >> $W/cublas_run.log   2>&1; log "CUBLAS_PHASE_DONE rc=$? ok=$(grep -c ',ok,' $W/cublas_dense.csv 2>/dev/null || echo 0)"
log "SOTA456_ALL_DONE"
