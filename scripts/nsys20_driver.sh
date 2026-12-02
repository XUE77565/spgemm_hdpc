#!/usr/bin/env bash
# 读数②:nsys 20 阵(3-10ms 随机)——紧缩/accumulate 相位内各核时间与发射数、cudaMalloc/Free/Memset API 时间
# GPU0(B4 在 GPU1);单轮 WARMUP_N=1;nsys profile --stats 输出 cuda_gpu_kern_sum + cuda_api_sum
cd /tmp/mainwt
mkdir -p /tmp/nsys20_out
while read m; do
  p=$(ls ~/spgemm-challenge/data/ocean/square/$m.mtx ~/spgemm-challenge/data/first100/$m.mtx 2>/dev/null | head -1)
  [ -z "$p" ] && continue
  env CUDA_VISIBLE_DEVICES=0 WARMUP_N=1 USE_MEMPOOL=1 MP_HOST_MB=8192 D6EXP=0 METHOD=adaptive \
    nsys profile -t cuda --sample=none --cpuctxsw=none -o /tmp/nsys20_out/$m --force-overwrite true \
    ./spgemm_c23 "$p" > /tmp/nsys20_out/$m.run.log 2>&1
  nsys stats --report cuda_gpu_kern_sum --format csv /tmp/nsys20_out/$m.nsys-rep > /tmp/nsys20_out/$m.kern.csv 2>/dev/null
  nsys stats --report cuda_api_sum --format csv /tmp/nsys20_out/$m.nsys-rep > /tmp/nsys20_out/$m.api.csv 2>/dev/null
  echo "[$m] done $(date +%H:%M)"
done < /tmp/nsys20.txt
echo NSYS20_DONE
