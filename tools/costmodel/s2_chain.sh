#!/usr/bin/env bash
# [入库件]S2+T 全链:rt → 预测入库(commit,铁序)→ nsys → sqlite(答六 §五.2;无人值守用)
cd /tmp/mainwt
W=/tmp/s2col
bash tools/costmodel/s2_collect.sh rt || exit 1
python3 -I tools/costmodel/s2_predict.py > compare/batch437/s2_predict_readings.txt 2>&1 \
  || { echo PREDICT_FAIL >> $W/progress.log; exit 1; }
git add compare/batch437/s2_predict.csv compare/batch437/s2_predict_readings.txt tools/costmodel/s2_chain.sh 2>>$W/progress.log \
  && git commit -q -m "qa-025 S2+T 预测先行入库(铁序:先于 nsys)——s2_predict.csv 逐发射(S2 40+T 44 阵,.rt 两重复平均,常数定稿版)" \
  && echo PREDICT_COMMITTED $(date -Is) >> $W/progress.log
git pull --rebase hdpc main >> $W/progress.log 2>&1
git push hdpc main >> $W/progress.log 2>&1 \
  || { echo PUSH_FAIL_STOP_预测未到远端_不开nsys $(date -Is) >> $W/progress.log; exit 1; }
bash tools/costmodel/s2_collect.sh nsys || exit 1
bash tools/costmodel/s2_collect.sh sqlite || exit 1
echo S2COL_ALL_DONE $(date -Is) >> $W/progress.log
