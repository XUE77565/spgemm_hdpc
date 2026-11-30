#!/usr/bin/env bash
# fx2_v2 —— 翻转后默认形态(b450bb8:HH_BM2=2 + HH_BM2_LAZY=2 + HH_BM2_FX=131)的自检,和分 bin 组行门 HH_BM2_FX2 的行为核对
#
# 出处:dialog/qa-017(b450bb8 的审计)与 qa-018(路线②)。fx2_v1 的脚本拼装时漏了 `set -u` 与 `ROOT=$(pwd)` 两行(数据链接没建成,冒烟红),这一版补上,其余相同。不做任何墙钟计时判读,只看划分统计([bm2-stat])、nnz 与值级差分门。
# 阶段:
#   S1/S2  沿用微复现器;构建 spgemm_y1 + WRITE_MTX 件
#   S3     冒烟(z=HH_BM2=0 / def=不设 / a=FX=371 / b=FX=371+FX2=131)
#   A1     划分统计:21 阵 × 6 臂各 1 发(METHOD=adaptive,WARMUP_N=0),逐臂取 [bm2-stat] 行与 nnz
#            def ≡ x(显式 HH_CENSUS=1 HH_BM2=2 HH_BM2_LAZY=2 HH_BM2_FX=131)        → 默认形态就是报备的那个形态
#            a(FX=371)≡ c(FX=371 FX2=371)                                        → 不给 FX2 = 跟 FX
#            b(FX=371 FX2=131):bin4–6 的行 ≡ a,bin7–9 的行 ≡ def                  → FX2 只管 bin7–9
#            六臂 nnz 全同;并列出各阵在 def / a / b 下走两遍式的乘积占比(分 bin4–6 / bin7–9)
#   A2     值级(生产入口转储,对 HH_BM2=0 的差分门):def 臂 8 阵(被 FX 门拆成两种人口的阵),a 臂 7 阵(放宽后新收进来的行)
# 卡:挑没有计算进程的卡(先 GPU 1 后 GPU 0);两张都被占就等 10 分钟,再不行与共租者共卡(占显存少的那张)——本作业不计时,共卡不影响判读。
# 每个 GPU 进程都在 `timeout -k 30` 里;$JOB_DIR/HEARTBEAT 每一发覆写。
# 估计 35–45 分钟(A1:126 发单轮;A2:约 6.1e8 条转储比对 × cen_rm1 实测的 1.38e-6 秒/条 ≈ 14 分钟)。
set -u
ROOT=$(pwd)
OUT=${OUT_DIR:?}
JD=${JOB_DIR:?}
ID=${JOB_ID:-fx2_v2}
DATA=/home/xueyizhou/spgemm-challenge/data
SUM=$OUT/SUMMARY.md
BASE_SHA=141fbc46a690225559b235d79a7da33a7eb7b7029795078e3e9f927e9875011c   # 基线 src/spgemm_kernel_hash.cu(70d1dea)
HDR_SHA=2fc25346de6deabc2eda6d49739ba0627a976969896b861e3798517bab59339b    # bm2_r4 / bm2_r5 的 S1 验过的 src/hh_bm2.cuh
LOAD_MAX=${LOAD_MAX:-6}
QUIET_WAIT_S=${QUIET_WAIT_S:-900}
BIN=./spgemm_y1
RUNENV="USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0"
MYUID=$(id -u)
mkdir -p "$OUT" "$JD/vl" "$JD/k2" "$JD/k3" "$JD/keep" "$JD/rm"
: > "$SUM"
say() { echo "$*" | tee -a "$SUM"; }
TS0=$(date +%s); TSL=$TS0
stage() { local now; now=$(date +%s); echo; echo "################ $* ################ (+$((now - TSL))s 上一段,累计 $((now - TS0))s)"; TSL=$now; date -u +%FT%TZ; }
SAMPLER_PID=""
sampler_start() { ( while :; do echo "$(date +%s) $(cut -d' ' -f1 /proc/loadavg) $(foreign_hot)"; sleep 60; done ) > "$1" 2>/dev/null & SAMPLER_PID=$!; }
sampler_stop() { if [ -n "$SAMPLER_PID" ]; then kill "$SAMPLER_PID" 2>/dev/null; wait "$SAMPLER_PID" 2>/dev/null; SAMPLER_PID=""; fi; }
clean_dumps() { rm -rf "$ROOT"/results/matrices/*/self_product*.mtx "$JD/vl" 2>/dev/null; }
cleanup() { sampler_stop; clean_dumps; rm -f "$JD/TIMING_ACTIVE" "$JD/WAITING_QUIET"; }
trap 'cleanup; echo "收到终止信号,已清转储"; exit 143' TERM INT
finish() {   # $1=退出码 $2=结论一句话
  cleanup
  say ""; say "## 结束"; say "- 结论: $2"; say "- 主机(结束时): $(host_line)"; say "- 磁盘: $(df -h "$JD" | tail -1)"
  say "- 结束时间: $(date -u +%FT%TZ),总用时 $(( ($(date +%s) - TS0) / 60 )) 分钟"
  exit "$1"
}

# ───────────────────────── 主机负载与负载门 ─────────────────────────
foreign_hot() {   # CPU 占用最高的 5 个进程里,不属于本作业用户且 >50% 的个数
  ps -eo pcpu,uid --sort=-pcpu 2>/dev/null | awk -v me="$MYUID" 'NR>1 && NR<=6 && $2!=me && $1+0>50 {n++} END{print n+0}'
}
apps_on() {       # $1=卡号 → 该卡上的计算进程数
  local uuid
  uuid=$(nvidia-smi -i "$1" --query-gpu=uuid --format=csv,noheader 2>/dev/null)
  [ -n "$uuid" ] || { echo 0; return 0; }
  nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader 2>/dev/null | grep -c "$uuid"
}
gpu_busy() {      # 我钉的卡上有别的计算进程,或另一张卡利用率 ≥10% → 返回 0(忙)
  local g u
  [ "$(apps_on "$GPU")" = 0 ] || return 0
  for g in 0 1; do
    [ "$g" = "$GPU" ] && continue
    u=$(nvidia-smi -i $g --query-gpu=utilization.gpu --format=csv,noheader,nounits 2>/dev/null | tr -dc 0-9)
    [ "${u:-0}" -ge 10 ] && return 0
  done
  return 1
}
host_line() { echo "load=$(cut -d' ' -f1-3 /proc/loadavg) 外来>50%CPU进程数=$(foreign_hot) 卡=$(nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader 2>/dev/null | tr '\n' ';')"; }
quiet_once() {
  awk -v l="$(cut -d' ' -f1 /proc/loadavg)" -v t="$LOAD_MAX" 'BEGIN{exit !(l+0 < t+0)}' || return 1
  [ "$(foreign_hot)" = 0 ] || return 1
  gpu_busy && return 1
  return 0
}
quiet_twice() { quiet_once || return 1; sleep 60; quiet_once; }
wait_quiet() {    # $1=最长等待秒数;成功(连续两次安静)返回 0
  local t0 n=0
  t0=$(date +%s)
  while :; do
    quiet_twice && return 0
    [ $(( $(date +%s) - t0 )) -ge "$1" ] && return 1
    [ $((n % 6)) = 0 ] && echo "等安静窗口:$(host_line)(已等 $(( ($(date +%s) - t0) / 60 )) 分钟)"
    n=$((n + 1))
    sleep 300
  done
}
load_med() {      # $1=采样文件 → load1 中位(无采样回显空)
  local n
  n=$(wc -l < "$1" 2>/dev/null || echo 0)
  [ "${n:-0}" -gt 0 ] || return 0
  awk '{print $2}' "$1" | sort -n | sed -n "$(( (n + 1) / 2 ))p"
}
load_stats() {    # $1=采样文件 → 一行文字
  local n
  n=$(wc -l < "$1" 2>/dev/null || echo 0)
  [ "${n:-0}" -gt 0 ] || { echo "无采样"; return 0; }
  echo "load1 中位 $(load_med "$1") / 最大 $(awk '{print $2}' "$1" | sort -n | tail -1)($n 个采样,每分钟一次;其中 $(awk '$3>0{c++}END{print c+0}' "$1") 次见到外来 >50% CPU 进程)"
}


# ───────────────────────── S0 环境 ─────────────────────────

# ───────────────────────── S0 ─────────────────────────
stage "S0 环境"
say "# fx2_v2 汇总(翻转后默认形态的自检 + 分 bin 组行门 HH_BM2_FX2 的行为核对;不含计时判读)"
say ""
say "## S0 环境"
say "- 主机: $(hostname)  开始: $(date -u +%FT%TZ)  快照: $ROOT  nproc=$(nproc 2>/dev/null)"
say "- nvcc(PATH): $(command -v nvcc) / $(nvcc --version | tail -1)"
say "- python3: $(python3 --version 2>&1)"
say "- 磁盘: $(df -h "$JD" | tail -1)"
pick_gpu() {   # 没有计算进程的卡(先看 GPU 1,再看 GPU 0)
  local g
  for g in 1 0; do
    [ "$(apps_on $g)" = 0 ] && { echo $g; return 0; }
  done
  return 1
}
GPU=""; SHARED=0
for try in $(seq 1 10); do
  GPU=$(pick_gpu) && break
  echo "两张卡都有计算进程,等 60s($try/10)"; sleep 60
done
if [ -z "$GPU" ]; then
  GPU=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits | sort -t, -k2 -n | head -1 | cut -d, -f1 | tr -d ' ')
  SHARED=1
fi
export CUDA_VISIBLE_DEVICES=$GPU
say "- **用卡: GPU $GPU**$([ $SHARED = 1 ] && echo '(等了 10 分钟两张卡都有别的计算进程;本作业不计时,与人共卡)')"
hb() { echo "$* start=$(date -u +%FT%TZ)" > "$JD/HEARTBEAT" 2>/dev/null; }   # 心跳:当前在做哪一发 / 哪一步,何时开始
say "- 心跳文件: $JD/HEARTBEAT(每一发覆写;单发上限 900 秒、转储 1800 秒)"
say "- 主机(开跑时): $(host_line)"

ln -sfn "$DATA" "$ROOT/data"
find_mtx() {   # $1=阵名(无 .mtx)→ 相对路径
  local d f
  for d in data/ocean/square data/first100 data/train_disp; do
    [ -f "$d/$1.mtx" ] && { echo "$d/$1.mtx"; return 0; }
  done
  f=$(find -L data -maxdepth 4 -name "$1.mtx" 2>/dev/null | head -1)
  [ -n "$f" ] && { echo "$f"; return 0; }
  return 1
}
arm_env() {   # $1=臂名 → env 赋值串(def = 什么都不给;没列出的臂名一律 HH_BM2=0)
  case $1 in
    def)   echo "";;
    x)     echo "HH_CENSUS=1 HH_BM2=2 HH_BM2_LAZY=2 HH_BM2_FX=131";;
    a)     echo "HH_BM2_FX=371";;
    b)     echo "HH_BM2_FX=371 HH_BM2_FX2=131";;
    c)     echo "HH_BM2_FX=371 HH_BM2_FX2=371";;
    *)     echo "HH_BM2=0";;
  esac
}

# ───────────────────────── S1 微复现器 ─────────────────────────
stage "S1 微复现器"
say ""; say "## S1 微复现器"
S1=red
GOT_HDR=$(sha256sum src/hh_bm2.cuh | cut -d' ' -f1)
if [ "$GOT_HDR" = "$HDR_SHA" ]; then
  S1=green
  say "- src/hh_bm2.cuh 的 sha256 与 bm2_r4 / bm2_r5 的 S1 验过的相同(两种子 ALL-PASS,168480 行 bad=0)→ 沿用"
else
  say "- src/hh_bm2.cuh 已变($GOT_HDR),重跑 hh_repro5"
  if nvcc -O3 -arch=sm_90 -std=c++14 -Isrc -Iinclude -I/usr/local/cuda/include tools/hh_repro5.cu -o "$JD/hh_repro5" > "$OUT/s1_repro_build.log" 2>&1; then
    ( timeout -k 30 900 "$JD/hh_repro5" 40 42; echo "rc=$?"; timeout -k 30 900 "$JD/hh_repro5" 25 2026; echo "rc=$?" ) > "$OUT/s1_repro.log" 2>&1
    if [ "$(grep -c '^ALL-PASS' "$OUT/s1_repro.log")" = 2 ] && [ "$(grep -c '^rc=0' "$OUT/s1_repro.log")" = 2 ]; then S1=green; fi
    say "- $(grep -E '^(ALL-PASS|FAIL)' "$OUT/s1_repro.log" | tr '\n' ';')"
  else
    say "- **复现器构建失败**:"; tail -30 "$OUT/s1_repro_build.log" | tee -a "$SUM"
  fi
fi
say "- S1: $S1"

# ───────────────────────── S2 构建 ─────────────────────────
stage "S2 构建"
say ""; say "## S2 构建"
S2=red
T0=$(date +%s)
make -k -j4 -f Makefile -f "jobs/$ID/keep.mk" TARGET=spgemm_y1 > "$JD/build_y1.log" 2>&1; RC=$?   # -k:一个翻译单元报错后继续编另一个,报错一次出全
T1=$(date +%s)
tail -c 100000 "$JD/build_y1.log" > "$OUT/s2_build_tail.log"
say "- make TARGET=spgemm_y1: rc=$RC,用时 $((T1 - T0))s;审计: $(grep -E '✓|✗|模板实例' "$JD/build_y1.log" | tr '\n' ';')"
if [ $RC = 0 ] && [ -x spgemm_y1 ] && [ "$(grep -c '✓' "$JD/build_y1.log")" -ge 2 ] && ! grep -q '✗' "$JD/build_y1.log"; then
  if [ -f src/spgemm_kernel_hash.o ]; then rm -f src/main.o; MK="-f Makefile -f jobs/$ID/keep.mk"; else MK=""; fi
  make -j4 $MK WRITE_MTX=1 TARGET=spgemm_y1w > "$JD/build_y1w.log" 2>&1; RCW=$?
  say "- WRITE_MTX 件 spgemm_y1w: rc=$RCW($([ -n "$MK" ] && echo '只重编 main.cu' || echo '全量重编'))"
  [ $RCW = 0 ] && [ -x spgemm_y1w ] && S2=green
else
  say "- **构建或审计失败**。报错行(前 80 条,全文尾部在 s2_build_tail.log):"
  grep -nE "error|Error|✗|MISSING|undefined reference" "$JD/build_y1.log" | head -80 | tee -a "$SUM"
  say "- 日志尾:"; tail -25 "$JD/build_y1.log" | tee -a "$SUM"
fi
say "- S2: $S2"
[ $S1 = green ] || finish 11 "红:S1 微复现器未全绿(S2=$S2);后续阶段未跑"
[ $S2 = green ] || finish 12 "红:S2 构建/审计失败;后续阶段未跑"


# ───────────────────────── S3 冒烟 ─────────────────────────
stage "S3 冒烟"
say ""; say "## S3 冒烟(各臂 1 发:nnz 与失败检查)"
smoke() {   # $1=组名 $2=--only 列表 $3..=臂参数 → 回显 green / red
  local g=$1 only=$2 rc v=green; shift 2
  python3 scripts/ab_arms.py --bin "$BIN" --out "$OUT/s3_$g" --rounds 1 --gpu "$GPU" "$@" --only "$only" --stat > "$OUT/s3_${g}_run.log" 2>&1
  rc=$?
  [ $rc = 0 ] || v=red
  grep -qE "NNZ-MISMATCH|FAIL|不可测" "$OUT/s3_$g.txt" 2>/dev/null && v=red
  [ -s "$OUT/s3_$g.txt" ] || v=red
  echo $v
}
smoke_taken() { awk -F, 'NR>1{s+=$7}END{print s+0}' "$OUT/s3_$1_stat.csv" 2>/dev/null; }
S3=$(smoke g1 bcsstk17,F2,case9,TSOPF --arm z:HH_BM2=0 --arm def: --arm a:HH_BM2_FX=371 --arm b:HH_BM2_FX=371,HH_BM2_FX2=131)
say "- z/def/a/b,4 阵 → $S3"
if [ $S3 != green ]; then tail -25 "$OUT/s3_g1_run.log" | tee -a "$SUM"; tail -20 "$OUT/s3_g1_fail.log" 2>/dev/null | tee -a "$SUM"; finish 13 "红:S3 冒烟未过;后续阶段未跑"; fi

# ───────────────────────── A1 划分统计 ─────────────────────────
stage "A1 划分统计"
say ""; say "## A1 划分统计([bm2-stat] 行与 nnz;METHOD=adaptive,各臂 1 发)"
say ""
say "臂:z=HH_BM2=0;def=不设;x=显式 HH_CENSUS=1 HH_BM2=2 HH_BM2_LAZY=2 HH_BM2_FX=131;a=HH_BM2_FX=371;b=HH_BM2_FX=371 HH_BM2_FX2=131;c=HH_BM2_FX=371 HH_BM2_FX2=371。"
say "占比 = 走两遍式的乘积数 ÷ 该阵 HH 行的乘积总数,写成 \"bin4–6 的 + bin7–9 的\"。"
say ""
say "| 阵 | nnz 六臂全同 | def≡x | a≡c | b 的 bin4–6≡a | b 的 bin7–9≡def | def 占比 | a 占比 | b 占比 |"
say "|---|---|---|---|---|---|---|---|---|"
mkdir -p "$JD/sg"
stat_run() {   # $1=name $2=path $3=臂 → 回显 nnz;[bm2-stat] 行落 $JD/sg/<name>__<臂>.stat
  local name=$1 path=$2 arm=$3 log rc nnz
  log="$JD/sg/${name}__${arm}.log"
  hb "划分统计 $name $arm timeout=900s" >&2
  env $RUNENV METHOD=adaptive WARMUP_N=0 $(arm_env "$arm") HH_BM2_STAT=1 timeout -k 30 900 "$BIN" "$path" > "$log" 2>&1 < /dev/null
  rc=$?
  grep '^\[bm2-stat\]' "$log" > "$JD/sg/${name}__${arm}.stat"
  nnz=$(grep -oE "Result C:.*nnz = [0-9]+" "$log" | tail -1 | grep -oE "[0-9]+$")
  if [ $rc != 0 ] || [ -z "$nnz" ]; then echo "RUNFAIL(rc=$rc)"; tail -5 "$log" >&2; return 1; fi
  rm -f "$log"
  echo "$nnz"
}
stat_sum() {   # $1=.stat 文件 → "bin4–6 走两遍式的 Σflop  bin7–9 的  HH 全部 Σflop"
  awk '{ b=-1; tf=0; sf=0
         for (i=1;i<=NF;i++) { n=split($i,kv,"="); if (n<2) continue
           if (kv[1]=="bin") b=kv[2]+0; else if (kv[1]=="taken_flop") tf=kv[2]+0; else if (kv[1]=="skip_flop") sf=kv[2]+0 }
         if (b>=7) hi+=tf; else if (b>=4) lo+=tf; tot+=tf+sf }
       END { printf "%.0f %.0f %.0f", lo+0, hi+0, tot+0 }' "$1" 2>/dev/null
}
share() {      # $1=.stat 文件 → "12%+3%"
  local v; v=$(stat_sum "$1"); set -- $v
  awk -v lo="${1:-0}" -v hi="${2:-0}" -v t="${3:-0}" 'BEGIN{ if (t>0) printf "%.0f%%+%.0f%%", 100*lo/t, 100*hi/t; else printf "无 HH 行" }'
}
same() { cmp -s "$1" "$2" && echo 是 || echo "**否**"; }
same_bins() {  # $1=bin 字符类 $2 $3=.stat 文件 → 这些 bin 的行是否逐字相同
  if grep -E "bin=[$1] " "$2" | cmp -s - <(grep -E "bin=[$1] " "$3"); then echo 是; else echo "**否**"; fi
}
A1=green; A1N=0; A1MIX=0
for name in fem_filter torso1 nd12k nd24k pattern1 nemeth22 nemeth25 Si41Ge41H72 Ga41As41H72 pkustk12 net50 hangGlider_4 filter3D cfd2 bcsstk30 \
            Stanford_Berkeley Zd_Jac3_db nemeth19 pkustk04 pkustk11 case9; do
  path=$(find_mtx "$name") || { say "| $name | 缺文件,跳过 | - | - | - | - | - | - | - |"; continue; }
  declare -A NZ=()
  ok=1
  for arm in z def x a b c; do
    NZ[$arm]=$(stat_run "$name" "$path" $arm) || { ok=0; }
  done
  if [ $ok != 1 ]; then
    say "| $name | **有臂运行失败**(z=${NZ[z]} def=${NZ[def]} x=${NZ[x]} a=${NZ[a]} b=${NZ[b]} c=${NZ[c]}) | - | - | - | - | - | - | - |"
    A1=red; continue
  fi
  A1N=$((A1N + 1))
  nzs=是
  for arm in def x a b c; do [ "${NZ[$arm]}" = "${NZ[z]}" ] || nzs="**否**(z=${NZ[z]} $arm=${NZ[$arm]})"; done
  e1=$(same "$JD/sg/${name}__def.stat" "$JD/sg/${name}__x.stat")
  e2=$(same "$JD/sg/${name}__a.stat" "$JD/sg/${name}__c.stat")
  e3=$(same_bins 456 "$JD/sg/${name}__b.stat" "$JD/sg/${name}__a.stat")
  e4=$(same_bins 789 "$JD/sg/${name}__b.stat" "$JD/sg/${name}__def.stat")
  [ "$nzs" = 是 ] && [ "$e1" = 是 ] && [ "$e2" = 是 ] && [ "$e3" = 是 ] && [ "$e4" = 是 ] || A1=red
  cmp -s "$JD/sg/${name}__def.stat" "$JD/sg/${name}__a.stat" || A1MIX=$((A1MIX + 1))
  say "| $name | $nzs | $e1 | $e2 | $e3 | $e4 | $(share "$JD/sg/${name}__def.stat") | $(share "$JD/sg/${name}__a.stat") | $(share "$JD/sg/${name}__b.stat") |"
  { echo "== $name"; for arm in def a b; do sed "s/^/[$arm] /" "$JD/sg/${name}__${arm}.stat"; done; } >> "$OUT/a1_stat_lines.txt"
done
[ "$A1N" -ge 15 ] || A1=red
say ""
say "- A1: $A1;比对 $A1N 阵;其中 FX=371 与默认(131)收行不同的 $A1MIX 阵;逐 bin 的 [bm2-stat] 原文在 a1_stat_lines.txt"
rm -rf "$JD/sg"

# ───────────────────────── 值级函数(沿用 syn_c1)─────────────────────────
gate() {      # $1=name $2=tag(m1/m2)→ 回显 "PASS|FAIL 细节"(对 <name>_off.mtx)
  ln -sfn "$JD/vl/${1}_${2}.mtx" "$JD/vl/${1}_on.mtx"
  local g; g=$(bash scripts/mtx_gate_fast.sh "$JD/vl/$1" 2>&1)
  rm -f "$JD/vl/${1}_on.mtx"
  echo "$(echo "$g" | grep -oE "PASS|FAIL" | tail -1) $(echo "$g" | grep -oE "col_mismatch=.*" | head -1)"
}
VL_TAKEN=0; S4=green
vl_dump_ad() {   # $1=name $2=path $3=臂名 → $JD/vl/<name>_<臂名>.mtx;回显 "nnz taken skip"
  local name=$1 path=$2 tag=$3 log
  log="$JD/vl/${name}_${tag}.log"
  rm -f "results/matrices/$name/self_product_adaptive.mtx"
  hb "值级转储 $name $tag timeout=1800s" >&2
  env $RUNENV METHOD=adaptive WARMUP_N=0 $(arm_env "$tag") HH_BM2_STAT=1 timeout -k 30 1800 ./spgemm_y1w "$path" > "$log" 2>&1
  local rc=$?
  if [ $rc != 0 ] || [ ! -s "results/matrices/$name/self_product_adaptive.mtx" ]; then
    echo "RUNFAIL rc=$rc"; tail -15 "$log" >&2; return 1
  fi
  mv "results/matrices/$name/self_product_adaptive.mtx" "$JD/vl/${name}_${tag}.mtx"
  local nnz taken skip
  nnz=$(grep -oE "Result C:.*nnz = [0-9]+" "$log" | tail -1 | grep -oE "[0-9]+$")
  taken=$(grep -oE "taken_rows=[0-9]+" "$log" | cut -d= -f2 | awk '{s+=$1}END{print s+0}')
  skip=$(grep -oE "skip_rows=[0-9]+" "$log" | cut -d= -f2 | awk '{s+=$1}END{print s+0}')
  grep "bm2-stat" "$log" | sed "s/^/[$name $tag] /" >> "$OUT/s4_value_stat.log"
  echo "$nnz $taken $skip"
}
gate_only_ad() {   # $1=name $2..=臂名:只做差分门(特大阵)
  local name=$1; shift
  local path r0 r tag gv
  path=$(find_mtx "$name") || { say "| $name | - | - | - | 缺文件,跳过 |"; return 0; }
  local free_gb; free_gb=$(df -BG --output=avail "$JD" | tail -1 | tr -dc 0-9)
  [ "${free_gb:-0}" -ge 60 ] || { say "| $name | - | - | - | 磁盘余量 <60G,跳过 |"; return 0; }
  echo "---- 差分门 $name ($path)"
  r0=$(vl_dump_ad "$name" "$path" off) || { say "| $name | off | $r0 | - | **基线臂运行失败** |"; S4=red; return 0; }
  for tag in "$@"; do
    r=$(vl_dump_ad "$name" "$path" "$tag") || { say "| $name | $tag | $r | - | **运行失败** |"; S4=red; continue; }
    set -- $r
    VL_TAKEN=$((VL_TAKEN + $2))
    gv=$(gate "$name" $tag)
    [ "${gv%% *}" = PASS ] || S4=red
    [ "${r0%% *}" = "$1" ] || { S4=red; gv="$gv NNZ≠off(${r0%% *})"; }
    say "| $name | $tag | $1 | $2 / $3 | $gv |"
    rm -f "$JD/vl/${name}_${tag}.mtx"
  done
  rm -f "$JD/vl/${name}_off.mtx"
}

# ───────────────────────── A2 值级 ─────────────────────────
stage "A2 值级"
say ""; say "## A2 值级(METHOD=adaptive 转储;各臂对 HH_BM2=0 的差分门)"
say ""
say "def = 默认形态(FX=131);a = HH_BM2_FX=371。"
say ""
say "| 阵 | 臂 | nnz | 走两遍式行 / 未走 | 差分门(对 HH_BM2=0) |"
say "|---|---|---|---|---|"
VL_TAKEN=0; S4=green
for name in filter3D cfd2 bcsstk30; do gate_only_ad $name def a; done
for name in fem_filter nemeth22 torso1 nd12k net50; do gate_only_ad $name def; done
for name in Zd_Jac3_db nemeth19 pkustk11 case9; do gate_only_ad $name a; done
rm -rf "$ROOT"/results/matrices/*/self_product*.mtx
say ""
say "- A2: $S4;走两遍式的行数合计 $VL_TAKEN"
[ $A1 = green ] || finish 21 "红:A1 划分统计有不一致(见上表);A2 值级 $S4"
[ $S4 = green ] || finish 14 "红:A2 值级未过(见上表);A1 $A1"
finish 0 "绿:默认形态 ≡ 显式 HH_CENSUS=1 HH_BM2=2 HH_BM2_LAZY=2 HH_BM2_FX=131;HH_BM2_FX2 只管 bin7–9、不给就跟 FX;nnz 各臂全同;值级差分门全 PASS"
