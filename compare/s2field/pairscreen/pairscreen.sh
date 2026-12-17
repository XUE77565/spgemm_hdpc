#!/usr/bin/env bash
# pairscreen.sh —— dev3 合件回退归因快筛(非法庭):k2 件(sha 64a7ecf8)用 env 拼 dev2 缺的组合臂
# 问题:dev2 只测过单臂(MA+X,全 ADOPT);dev3 三开(MA+CA+TZ0+DS)hash 阵 in 段翻倍。
# 本筛定对:哪一对(或必须三开)触发 in 翻倍。快筛只归因,判 ADOPT/WORSE 仍走 130 阵确认轮。
set -u
BIN=/home/xueyizhou/spgemm-certified/spgemm_k2
OUT=/tmp/pairscreen
mkdir -p "$OUT"
cd /tmp/mainwt || exit 1
declare -A MATS=(
  [333SP]=/home/xueyizhou/spgemm-challenge/data/ocean/square/333SP.mtx
  [FEM]=/home/xueyizhou/spgemm-challenge/data/ocean/square/FEM_3D_thermal2.mtx
  [bcsstm22]=/home/xueyizhou/spgemm-challenge/data/first100/bcsstm22.mtx )
run_arm() {
  local name=$1; shift
  local m log
  for m in 333SP FEM bcsstm22; do
    log=$OUT/${name}_${m}.log
    if [ -s "$log" ] && grep -q "adaptive SUMMARY" "$log"; then continue; fi
    timeout 900 env CUDA_VISIBLE_DEVICES=0 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 SCOPE2=1 \
      METHOD=adaptive "$@" "$BIN" "${MATS[$m]}" > "$log" 2>&1
  done
}
run_arm base MALLOC_ASYNC=1                    # =dev2 的 p 臂(参照)
run_arm ca   MALLOC_ASYNC=1 CALL_ARENA=1       # =dev2 的 ca 臂(已证干净)
run_arm tz   MALLOC_ASYNC=1 TMPVAL_ZERO=0      # =dev2 的 tz/p0 臂(已证干净)
run_arm ds   MALLOC_ASYNC=1 DEVSCAN=1          # =dev2 的 ds 臂(已证干净)
run_arm caz  MALLOC_ASYNC=1 CALL_ARENA=1 TMPVAL_ZERO=0   # 未测对
run_arm cad  MALLOC_ASYNC=1 CALL_ARENA=1 DEVSCAN=1       # 未测对
run_arm tzd  MALLOC_ASYNC=1 TMPVAL_ZERO=0 DEVSCAN=1      # 未测对
run_arm full MALLOC_ASYNC=1 CALL_ARENA=1 TMPVAL_ZERO=0 DEVSCAN=1  # =k3 组成(env 形态)
python3 - <<'PY' | tee $OUT/table.txt
import re, glob, os
P = re.compile(r"adaptive SUMMARY N=(\d+) mean=([\d.]+) median=([\d.]+) min=\S+ "
               r"in_mean=([\d.]+) out_mean=([\d.]+) scan_mean=([\d.]+) call_mean=([\d.]+)")
print(f"{'arm':5} {'mat':9} {'mean':>9} {'in':>8} {'out':>8} {'scan':>7} {'call':>9}  {'in+scan':>8}")
for f in sorted(glob.glob('/tmp/pairscreen/*.log')):
    arm, mat = os.path.basename(f)[:-4].split('_', 1)
    m = P.search(open(f, errors='ignore').read())
    if not m:
        print(f"{arm:5} {mat:9}  NOPARSE/FAILED"); continue
    N, mean, med, inn, out, scan, call = m.groups()
    print(f"{arm:5} {mat:9} {float(mean):9.4f} {float(inn):8.4f} {float(out):8.4f} "
          f"{float(scan):7.4f} {float(call):9.4f}  {float(inn)+float(scan):8.4f}")
PY
echo PAIRSCREEN_DONE
