#include "spgemm.h"
#include <cuda_runtime.h>
#include <thrust/scan.h>
#include <thrust/sort.h>
#include <thrust/reduce.h>
#include <thrust/device_ptr.h>
#include <thrust/tuple.h>
#include <thrust/iterator/zip_iterator.h>
#include <cstdio>
#include <cstdlib>
#include <vector>

// CSR→CSC 构建(build_csc)。哈希与 merge3 管线里的 A·Aᵀ 分支在用(spgemm_kernel_hash.cu、spgemm_merge.cu 各一处调用)。

#define CHECK_CUDA(call) do { \
    cudaError_t err = call; \
    if (err != cudaSuccess) { \
        fprintf(stderr, "CUDA error at %s:%d: %s\n", \
                __FILE__, __LINE__, cudaGetErrorString(err)); \
        exit(EXIT_FAILURE); \
    } \
} while(0)

// profiling:当前方法标签(各 host 入口设置),parser 按相邻 [tag] phase 桩相减得各阶段耗时。
static const char *g_tag = "?";

// CSR -> CSC(自包含,不依赖 cusparse 版本)

__global__ void csc_count_kernel(const int *col_idx, int nnz, int *col_count)
{
    int t = blockIdx.x * blockDim.x + threadIdx.x;
    if (t >= nnz) return;
    atomicAdd(&col_count[col_idx[t]], 1);
}

// 逐行把 (i, col_idx[p], val[p]) 散到 CSC:用 tmp_off[col] 作每列写指针(并行散 → 列内无序)
__global__ void csc_fill_kernel(
    const int *row_ptr, const int *col_idx, const double *val,
    int A_rows, int *tmp_off,
    int *csc_row_idx, double *csc_val)
{
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= A_rows) return;
    for (int p = row_ptr[i]; p < row_ptr[i + 1]; p++) {
        int c = col_idx[p];
        int pos = atomicAdd(&tmp_off[c], 1);
        csc_row_idx[pos] = i;
        csc_val[pos] = val[p];
    }
}

// 给每个元素打 composite key = (col<<32)|row,供列内排序(lower_bound-based kernel 如 ATT merge3 需要列内有序)
__global__ void csc_make_sortkey_kernel(const int *col_ptr, int n, const int *csc_row,
                                        unsigned long long *sortkey)
{
    int c = blockIdx.x * blockDim.x + threadIdx.x;
    if (c >= n) return;
    for (int p = col_ptr[c]; p < col_ptr[c + 1]; p++)
        sortkey[p] = ((unsigned long long)c << 32) | (unsigned int)csc_row[p];
}

void build_csc(const int *d_row_ptr, const int *d_col_idx, const double *d_val,
               int A_rows, int A_nnz,
               int **col_ptr_out, int **row_idx_out, double **val_out)
{
    int *d_col_count;
    CHECK_CUDA(cudaMalloc(&d_col_count, A_rows * sizeof(int)));
    CHECK_CUDA(cudaMemset(d_col_count, 0, A_rows * sizeof(int)));
    {
        int grid = (A_nnz + 255) / 256;
        csc_count_kernel<<<grid, 256>>>(d_col_idx, A_nnz, d_col_count);
    }
    int *d_col_ptr;
    CHECK_CUDA(cudaMalloc(&d_col_ptr, (A_rows + 1) * sizeof(int)));
    CHECK_CUDA(cudaMemset(d_col_ptr, 0, sizeof(int)));
    thrust::inclusive_scan(thrust::device_ptr<int>(d_col_count),
                           thrust::device_ptr<int>(d_col_count + A_rows),
                           thrust::device_ptr<int>(d_col_ptr + 1));

    // tmp_off = 复制一份 col_ptr(去掉最后一个元素语义),作为每列写指针
    int *d_tmp;
    CHECK_CUDA(cudaMalloc(&d_tmp, A_rows * sizeof(int)));
    CHECK_CUDA(cudaMemcpy(d_tmp, d_col_ptr, A_rows * sizeof(int), cudaMemcpyDeviceToDevice));

    int *d_csc_row; double *d_csc_val;
    CHECK_CUDA(cudaMalloc(&d_csc_row, A_nnz * sizeof(int)));
    CHECK_CUDA(cudaMalloc(&d_csc_val, A_nnz * sizeof(double)));
    {
        int grid = (A_rows + 255) / 256;
        csc_fill_kernel<<<grid, 256>>>(d_row_ptr, d_col_idx, d_val, A_rows,
                                       d_tmp, d_csc_row, d_csc_val);
    }
    CHECK_CUDA(cudaDeviceSynchronize());
    // 列内排序(row_idx 升序):lower_bound-based kernel(ATT merge3)需列内有序;ESC/hash 不依赖列内序,排序无害。
    {
        unsigned long long *d_sortkey;
        CHECK_CUDA(cudaMalloc(&d_sortkey, (size_t)A_nnz * sizeof(unsigned long long)));
        csc_make_sortkey_kernel<<<(A_rows + 255) / 256, 256>>>(d_col_ptr, A_rows, d_csc_row, d_sortkey);
        thrust::sort_by_key(thrust::device_ptr<unsigned long long>(d_sortkey),
                            thrust::device_ptr<unsigned long long>(d_sortkey + A_nnz),
                            thrust::make_zip_iterator(thrust::make_tuple(
                                thrust::device_ptr<int>(d_csc_row),
                                thrust::device_ptr<double>(d_csc_val))));
        cudaFree(d_sortkey);
    }
    dbg("[%s] csc\n", g_tag);
    cudaFree(d_col_count);
    cudaFree(d_tmp);
    *col_ptr_out = d_col_ptr;
    *row_idx_out = d_csc_row;
    *val_out = d_csc_val;
}
