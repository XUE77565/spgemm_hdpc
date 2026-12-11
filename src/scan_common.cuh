// scan_common.cuh —— 单块 inclusive prefix-sum 小核(公共头,答二十一 §三)
// 原在 spgemm_kernel_hash.cu(并核第二刀版:y[-1]=0 核内首元归零);merge3 scan 刀需要同款,
// 挪到此头共用。各 TU include 各得一份 static 实例(语义同原)。调用方传 y=buf+1。
// 小阵专用(A_rows ≤ MAX_BLOCK_THREADS=1024):单 block Hillis-Steele,1 launch 零 API 胶水;
// 大阵走 cub 预分配路径(调用侧),本核不适用。
#pragma once

template <typename TI, typename TO>
__global__ void scan_inclusive_kernel(const TI *x, TO *y, int n) {
    extern __shared__ unsigned char scan_smem_raw[];
    TO *ss = (TO*)scan_smem_raw;
    int tid = threadIdx.x;
    int N = blockDim.x;
    if (tid == 0) y[-1] = (TO)0;   // 首元归零并入核(省每相位一次 cudaMemset API 往返)
    ss[tid] = (tid < n) ? (TO)x[tid] : (TO)0;
    __syncthreads();
    for (int off = 1; off < N; off <<= 1) {
        TO v = (tid >= off) ? ss[tid - off] : (TO)0;
        __syncthreads();
        ss[tid] += v;
        __syncthreads();
    }
    if (tid < n) y[tid] = ss[tid];
}
