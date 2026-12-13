#include "spgemm.h"
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <chrono>
#include <string>
#include <sys/stat.h>
#include <libgen.h>
#include <cuda_runtime.h>
#include <algorithm>
#include "scope2.h"   // SCOPE2:整条管线口径的计时场(默认关)


static void ensure_directory(const char *path) {
    struct stat st = {0};
    if (stat(path, &st) == -1) {
        mkdir(path, 0755);
    }
}

static std::string get_basename(const char *path) {
    char *tmp = strdup(path);
    char *base = basename(tmp);
    std::string result(base);
    
    size_t pos = result.rfind(".mtx");
    if (pos != std::string::npos) {
        result = result.substr(0, pos);
    }
    
    free(tmp);
    return result;
}

int main(int argc, char **argv) {

    {   // 默认由 spgemm.h 的 USE_MEMPOOL 宏决定;环境变量 USE_MEMPOOL=0/1 可覆盖(便于 A/B)
        const char* e = std::getenv("USE_MEMPOOL");
        g_use_mempool = e ? (std::atoi(e) > 0) : USE_MEMPOOL;
        // device arena 独立开关:默认关(对 compute-only 负优化);USE_DEV_POOL=1 开(wall-clock 实验)
        const char* ed = std::getenv("USE_DEV_POOL");
        g_use_dev_pool = ed ? (std::atoi(ed) > 0) : false;
    }
    dbg("main entry, initializing CUDA context...\n");
    cudaFree(0);
    cudaSetDevice(0);
    cudaDeviceSynchronize();
    dbg("CUDA context ready\n");

    if (argc < 2) {
        std::cerr << "Usage: " << argv[0] << " <matrix.mtx>\n";
        return EXIT_FAILURE;
    }

    const char *input_path = argv[1];
    std::string basename = get_basename(input_path);
    
    ensure_directory("results");
    ensure_directory("results/matrices");          // ← 新增中间层
    std::string result_dir = "results/matrices/" + basename;
    ensure_directory(result_dir.c_str());

    
    std::string log_path = result_dir + "/performance.log";
    FILE *log_file = fopen(log_path.c_str(), "w");
    if (!log_file) {
        std::cerr << "Failed to create log file: " << log_path << "\n";
        return EXIT_FAILURE;
    }
    
    #define LOG_BOTH(fmt, ...) do { \
        printf(fmt, ##__VA_ARGS__); \
        fprintf(log_file, fmt, ##__VA_ARGS__); \
        fflush(log_file); \
    } while(0)

    // 读入矩阵 A（单块连续内存）
    void *A_buffer = nullptr;
    int *A_row_ptr = nullptr, *A_col_idx = nullptr;
    double *A_val = nullptr;
    int A_rows = 0, A_cols = 0, A_nnz = 0;

    LOG_BOTH("Reading matrix from %s...\n", input_path);
    dbg("start read_matrix_market: %s\n", input_path);
    if (!read_matrix_market(input_path, &A_buffer, &A_row_ptr, &A_col_idx, &A_val,
                            &A_rows, &A_cols, &A_nnz)) {
        LOG_BOTH("Failed to read matrix\n");
        fclose(log_file);
        return EXIT_FAILURE;
    }
    dbg("read done: %d x %d, nnz=%d\n", A_rows, A_cols, A_nnz);

    double sparsity = 100.0 * (1.0 - (double)A_nnz / ((double)A_rows * A_cols));
    LOG_BOTH("Input A: %d x %d, nnz = %d, sparsity = %.2f%%\n",
             A_rows, A_cols, A_nnz, sparsity);

    if(TEST_READ){
        return 0;//先测试读入函数是否正确
    }

    // 初始化 pinned host 内存池(USE_MEMPOOL=1 时生效)
    // 审计#5 修复(10-14):失败不再翻 g_use_mempool——A_buffer 已按 pinned 分配(读矩阵
    // 在 init 之前),翻 false 会让退出路径 host_free 走 free() 释放 cudaMallocHost 指针=UB;
    // 现改为保持 flag,pinned_d2h_alloc 对无 arena 态逐次直接分配(见 mempool.cu 回退表)。
    if (!mempool_init()) {
        fprintf(stderr, "[main] mempool_init failed → 逐次直接分配模式(语义不变,仅失池收益)\n");
    }


    // A·Aᵀ 上三角 profiling 模式 (argv[2]=="att")
    if (argc >= 3 && std::string(argv[2]) == "att") {
        printf("===============WARMING UP (att)===============");
        {
            void *wc = nullptr; int wr = 0, wcol = 0, wn = 0;
            spgemm_transpose_product(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn);
            if (wc) pinned_free(wc);
            wc = nullptr;
            spgemm_att_hash(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn);
            if (wc) pinned_free(wc);
            wc = nullptr;
            spgemm_att_merge3(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn);
            if (wc) pinned_free(wc);
            wc = nullptr;
            spgemm_att_adaptive(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn);
            if (wc) pinned_free(wc);
        }
        auto att_run = [&](const char *label, const char *kind, auto fn) {
            LOG_BOTH("\n=== Computing %s ===\n", label);
            void *C_buffer = nullptr; int Cr = 0, Cc = 0, Cn = 0;
            auto s = std::chrono::high_resolution_clock::now();
            fn(A_buffer, A_rows, A_cols, A_nnz, &C_buffer, &Cr, &Cc, &Cn);
            auto e = std::chrono::high_resolution_clock::now();
            std::chrono::duration<double, std::milli> el = e - s;
            LOG_BOTH("Result C (%s): %d x %d, nnz = %d\n", kind, Cr, Cc, Cn);
            LOG_BOTH("Time: %.3f ms\n", el.count());
            if (C_buffer) pinned_free(C_buffer);
        };
        att_run("C = A x A^T (cuSPARSE)", "A·Aᵀ 全量", spgemm_transpose_product);
        att_run("C = A x A^T upper (hash)", "A·Aᵀ 上三角", spgemm_att_hash);
        att_run("C = A x A^T upper (merge3)", "A·Aᵀ 上三角", spgemm_att_merge3);
        att_run("C = A x A^T upper (adaptive)", "A·Aᵀ 上三角", spgemm_att_adaptive);
        LOG_BOTH("\n=== All att tests completed ===\n");
        fclose(log_file);
        host_free(A_buffer);
        mempool_destroy();
        return 0;
    }


    // ── SCOPE2:整条管线口径的计时场(dialog/qa-032 答二十五;src/scope2.h)────────────────
    // 开着时只跑这一段,然后正常收尾退出;下面的全局预热与各计时块都不执行。关着时这一段不进入。
    // 每个方法 10 轮预热 + 10 轮计时,每轮 = 一次完整调用 + 释放输出。全局 WARMUP_N 在这条路径上不起作用。
    if (scope2_on()) {
#if DBG
        const char *s2_build = "DBG";
#else
        const char *s2_build = "release";
#endif
        const int s2_warm = 10, s2_bench = 10;
        printf("[SCOPE2] cfg warmup=%d bench=%d build=%s rows=%d cols=%d nnz=%d\n",
               s2_warm, s2_bench, s2_build, A_rows, A_cols, A_nnz);
        if (A_rows != A_cols) {   // A·A 对非方阵没有定义:记"不适用",不跑
            printf("[SCOPE2] NA non-square %d x %d\n", A_rows, A_cols);
        } else {
            auto run_scope2 = [&](const char *name, auto fn) {
                double v[64], s_sum = 0.0, s_call = 0.0, s_in = 0.0, s_out = 0.0, s_scan = 0.0;
                int last_nnz = 0;
                for (int it = 0; it < s2_warm + s2_bench; it++) {
                    void *C_buffer = nullptr; int C_rows = 0, C_cols = 0, C_nnz = 0;
                    scope2_reset();
                    cudaDeviceSynchronize();
                    const long long t0 = scope2_now_ns();
                    fn(A_buffer, A_rows, A_cols, A_nnz, &C_buffer, &C_rows, &C_cols, &C_nnz);
                    { const long long tf = scope2_begin(); if (C_buffer) pinned_free(C_buffer); scope2_end(tf, &scope2_acc().t_out); }   // 宿主输出缓冲的释放:圈外
                    cudaDeviceSynchronize();
                    const double call = (double)(scope2_now_ns() - t0) * 1e-6;
                    const Scope2Acc a = scope2_acc();
                    const double s2 = call - a.t_in - a.t_out;
                    last_nnz = C_nnz;
                    if (it < s2_warm) continue;
                    const int k = it - s2_warm;
                    v[k] = s2; s_sum += s2; s_call += call; s_in += a.t_in; s_out += a.t_out; s_scan += a.t_scan;
                    printf("[SCOPE2] %s round=%d call=%.4f in=%.4f out=%.4f scan=%.4f uploads=%d scope2=%.4f\n",
                           name, k, call, a.t_in, a.t_out, a.t_scan, a.n_in, s2);
                }
                std::sort(v, v + s2_bench);
                const double med = 0.5 * (v[(s2_bench - 1) / 2] + v[s2_bench / 2]);
                printf("[SCOPE2] %s SUMMARY N=%d mean=%.4f median=%.4f min=%.4f in_mean=%.4f out_mean=%.4f scan_mean=%.4f call_mean=%.4f C_nnz=%d\n",
                       name, s2_bench, s_sum / s2_bench, med, v[0], s_in / s2_bench, s_out / s2_bench,
                       s_scan / s2_bench, s_call / s2_bench, last_nnz);
                fflush(stdout);
            };
            const char *s2_m = std::getenv("METHOD");
            if (!s2_m || !*s2_m || std::string(s2_m) == "all") {
                run_scope2("adaptive", spgemm_self_product_adaptive);   // 没指定方法时只跑 adaptive(merge3 在大阵上会走 SAFETY 退出)
            } else {
                if (should_run_method("merge3"))   run_scope2("merge3", spgemm_self_product_merge3);
                if (should_run_method("hash"))     run_scope2("hash", spgemm_self_product_hash);
                if (should_run_method("adaptive")) run_scope2("adaptive", spgemm_self_product_adaptive);
            }
        }
        fflush(stdout);
        fclose(log_file);
        host_free(A_buffer);
        mempool_destroy();
        return 0;
    }

    // 预热:各方法空跑数轮,摊掉 thrust/cuSPARSE handle/CUDA allocator 的冷启动开销,测稳态性能
    // WARMUP_N env 仅作 memcheck 等慢速仪器的预算阀(默认 5=生产语义 bit-for-bit;study/26 §5)
    int warmup_n = 5;
    if (const char *we = std::getenv("WARMUP_N")) warmup_n = atoi(we);
    if (warmup_n < 0) warmup_n = 0;
    printf("===============WARMINGUP (%d rounds)===============", warmup_n);
    for (int warmup = 0; warmup < warmup_n; warmup++) {
        void *wc = nullptr; int wr = 0, wcol = 0, wn = 0;
        if (should_run_method("cu"))      { spgemm_self_product(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
        if (should_run_method("manual"))  { spgemm_self_product_manual(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
        if (should_run_method("serial"))  { spgemm_self_product_merge(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
        if (should_run_method("merge2"))  { spgemm_self_product_merge2(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
        if (should_run_method("merge3"))  { spgemm_self_product_merge3(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
        if (should_run_method("hash"))    { spgemm_self_product_hash(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
        if (should_run_method("adaptive")){ spgemm_self_product_adaptive(A_buffer, A_rows, A_cols, A_nnz, &wc, &wr, &wcol, &wn); if (wc) pinned_free(wc); wc = nullptr; }
    }
    dbg("warmup done\n");

    // 测试 1: C = A x A cuSparse
    #if CU_REF
    if (should_run_method("cu")) {
        LOG_BOTH("\n=== Computing C = A x A (cuSPARSE) ===\n");

        if (A_rows != A_cols) {
            LOG_BOTH("Skip A x A: A is not square (%d x %d)\n", A_rows, A_cols);
        } else {
            void *C_buffer = nullptr;
            int C_rows = 0, C_cols = 0, C_nnz = 0;

            auto start = std::chrono::high_resolution_clock::now();
            dbg("T1 cuSPARSE self_product: start\n");
            spgemm_self_product(A_buffer, A_rows, A_cols, A_nnz,
                               &C_buffer, &C_rows, &C_cols, &C_nnz);
            dbg("T1 cuSPARSE self_product: done (C_nnz=%d)\n", C_nnz);
            auto end = std::chrono::high_resolution_clock::now();

            std::chrono::duration<double, std::milli> elapsed = end - start;
            double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
            LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                     C_rows, C_cols, C_nnz, C_sparsity);
            LOG_BOTH("Time: %.3f ms\n", elapsed.count());

            char *C_base = (char*)C_buffer;
            size_t C_row_ptr_size = (C_rows + 1) * sizeof(int);
            size_t C_col_idx_size = C_nnz * sizeof(int);
            size_t C_row_ptr_size_aligned = ALIGN8(C_row_ptr_size);
            size_t C_col_idx_size_aligned = ALIGN8(C_col_idx_size);
            
            int *C_row_ptr = (int*)C_base;
            int *C_col_idx = (int*)(C_base + C_row_ptr_size_aligned);
            double *C_val = (double*)(C_base + C_row_ptr_size_aligned + C_col_idx_size_aligned);

            #if WRITE_MTX
                std::string output_path = result_dir + "/self_product.mtx";
                dbg("T1 writing %s (C_nnz=%d)...\n", output_path.c_str(), C_nnz);
                write_matrix_market(output_path.c_str(), C_row_ptr, C_col_idx,
                                     C_val, C_rows, C_cols, C_nnz);
                LOG_BOTH("Saved to  %s\n", output_path.c_str());
                dbg("T1 write done\n");
            #endif


            pinned_free(C_buffer);
        }
    }
    #endif

    // 测试 4: C = A x A (Gust)
    if (should_run_method("manual")) {
        LOG_BOTH("\n=== Computing C = A x A (Manual) ===\n");

        void *C_buffer = nullptr;
        int C_rows = 0, C_cols = 0, C_nnz = 0;

        auto start = std::chrono::high_resolution_clock::now();
        dbg("T4 manual self_product: start\n");
        spgemm_self_product_manual(A_buffer, A_rows, A_cols, A_nnz,
                                   &C_buffer, &C_rows, &C_cols, &C_nnz);
        dbg("T4 manual self_product: done (C_nnz=%d)\n", C_nnz);
        auto end = std::chrono::high_resolution_clock::now();

        std::chrono::duration<double, std::milli> elapsed = end - start;
        double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
        LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                 C_rows, C_cols, C_nnz, C_sparsity);
        LOG_BOTH("Time: %.3f ms\n", elapsed.count());

        char *C_base = (char*)C_buffer;
        size_t C_row_ptr_size = (C_rows + 1) * sizeof(int);
        size_t C_col_idx_size = C_nnz * sizeof(int);
        size_t C_row_ptr_size_aligned = ALIGN8(C_row_ptr_size);
        size_t C_col_idx_size_aligned = ALIGN8(C_col_idx_size);
        
        int *C_row_ptr = (int*)C_base;
        int *C_col_idx = (int*)(C_base + C_row_ptr_size_aligned);
        double *C_val = (double*)(C_base + C_row_ptr_size_aligned + C_col_idx_size_aligned);

        #if WRITE_MTX
                    std::string output_path = result_dir + "/self_product_manual.mtx";
            dbg("T4 writing %s (C_nnz=%d)...\n", output_path.c_str(), C_nnz);
            write_matrix_market(output_path.c_str(), C_row_ptr, C_col_idx,
                                C_val, C_rows, C_cols, C_nnz);
            LOG_BOTH("Saved to %s\n", output_path.c_str());
            dbg("T4 write done\n");
        #endif


        pinned_free(C_buffer);
    }

    // 测试 4b: C = A x A (串行 k-way merge,与 ESC 对照)
    if (should_run_method("serial")) {
        LOG_BOTH("\n=== Computing C = A x A (Merge) ===\n");

        void *C_buffer = nullptr;
        int C_rows = 0, C_cols = 0, C_nnz = 0;

        auto start = std::chrono::high_resolution_clock::now();
        dbg("T4b merge self_product: start\n");
        spgemm_self_product_merge(A_buffer, A_rows, A_cols, A_nnz,
                                  &C_buffer, &C_rows, &C_cols, &C_nnz);
        dbg("T4b merge self_product: done (C_nnz=%d)\n", C_nnz);
        auto end = std::chrono::high_resolution_clock::now();

        std::chrono::duration<double, std::milli> elapsed = end - start;
        double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
        LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                 C_rows, C_cols, C_nnz, C_sparsity);
        LOG_BOTH("Time: %.3f ms\n", elapsed.count());

        char *C_base = (char*)C_buffer;
        size_t C_row_ptr_size = (C_rows + 1) * sizeof(int);
        size_t C_col_idx_size = C_nnz * sizeof(int);
        size_t C_row_ptr_size_aligned = ALIGN8(C_row_ptr_size);
        size_t C_col_idx_size_aligned = ALIGN8(C_col_idx_size);

        int *C_row_ptr = (int*)C_base;
        int *C_col_idx = (int*)(C_base + C_row_ptr_size_aligned);
        double *C_val = (double*)(C_base + C_row_ptr_size_aligned + C_col_idx_size_aligned);

        #if WRITE_MTX
            std::string output_path = result_dir + "/self_product_merge.mtx";
            dbg("T4b writing %s (C_nnz=%d)...\n", output_path.c_str(), C_nnz);
            write_matrix_market(output_path.c_str(), C_row_ptr, C_col_idx,
                                C_val, C_rows, C_cols, C_nnz);
            LOG_BOTH("Saved to %s\n", output_path.c_str());
            dbg("T4b write done\n");
        #endif

        pinned_free(C_buffer);
    }

    // 测试 4c: C = A x A (并行 k-way merge v2,与 ESC / serial merge 对照)
    if (should_run_method("merge2")) {
        LOG_BOTH("\n=== Computing C = A x A (Merge2) ===\n");

        void *C_buffer = nullptr;
        int C_rows = 0, C_cols = 0, C_nnz = 0;

        auto start = std::chrono::high_resolution_clock::now();
        dbg("T4c merge2 self_product: start\n");
        spgemm_self_product_merge2(A_buffer, A_rows, A_cols, A_nnz,
                                   &C_buffer, &C_rows, &C_cols, &C_nnz);
        dbg("T4c merge2 self_product: done (C_nnz=%d)\n", C_nnz);
        auto end = std::chrono::high_resolution_clock::now();

        std::chrono::duration<double, std::milli> elapsed = end - start;
        double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
        LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                 C_rows, C_cols, C_nnz, C_sparsity);
        LOG_BOTH("Time: %.3f ms\n", elapsed.count());

        char *C_base = (char*)C_buffer;
        size_t C_row_ptr_size = (C_rows + 1) * sizeof(int);
        size_t C_col_idx_size = C_nnz * sizeof(int);
        size_t C_row_ptr_size_aligned = ALIGN8(C_row_ptr_size);
        size_t C_col_idx_size_aligned = ALIGN8(C_col_idx_size);

        int *C_row_ptr = (int*)C_base;
        int *C_col_idx = (int*)(C_base + C_row_ptr_size_aligned);
        double *C_val = (double*)(C_base + C_row_ptr_size_aligned + C_col_idx_size_aligned);

        #if WRITE_MTX
            std::string output_path = result_dir + "/self_product_merge2.mtx";
            dbg("T4c writing %s (C_nnz=%d)...\n", output_path.c_str(), C_nnz);
            write_matrix_market(output_path.c_str(), C_row_ptr, C_col_idx,
                                C_val, C_rows, C_cols, C_nnz);
            LOG_BOTH("Saved to %s\n", output_path.c_str());
            dbg("T4c write done\n");
        #endif

        pinned_free(C_buffer);
    }

    // 测试 4d: C = A x A (分块 merge v3,与 merge2 对照)
    if (should_run_method("merge3")) {
        LOG_BOTH("\n=== Computing C = A x A (Merge3) ===\n");

        void *C_buffer = nullptr;
        int C_rows = 0, C_cols = 0, C_nnz = 0;

        auto start = std::chrono::high_resolution_clock::now();
        dbg("T4d merge3 self_product: start\n");
        spgemm_self_product_merge3(A_buffer, A_rows, A_cols, A_nnz,
                                   &C_buffer, &C_rows, &C_cols, &C_nnz);
        dbg("T4d merge3 self_product: done (C_nnz=%d)\n", C_nnz);
        auto end = std::chrono::high_resolution_clock::now();

        std::chrono::duration<double, std::milli> elapsed = end - start;
        double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
        LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                 C_rows, C_cols, C_nnz, C_sparsity);
        LOG_BOTH("Time: %.3f ms\n", elapsed.count());
        #if WRITE_MTX
        {   // dump merge3 C for value gate(study/45:dense 分支修复守门;镜像 T4e 模式)
            char *Cb = (char*)C_buffer;
            size_t rp_sz = (C_rows + 1) * sizeof(int);
            size_t ci_sz = (size_t)C_nnz * sizeof(int);
            int *rp = (int*)Cb;
            int *ci = (int*)(Cb + ALIGN8(rp_sz));
            double *val = (double*)(Cb + ALIGN8(rp_sz) + ALIGN8(ci_sz));
            std::string op = result_dir + "/self_product_merge3.mtx";
            write_matrix_market(op.c_str(), rp, ci, val, C_rows, C_cols, C_nnz);
            LOG_BOTH("Saved to  %s\n", op.c_str());
        }
        #endif

        pinned_free(C_buffer);
    }

    // 测试 4e: C = A x A (hash SPA,大/稠密阵主场,与 merge 对照)
    if (should_run_method("hash")) {
        LOG_BOTH("\n=== Computing C = A x A (Hash SPA) ===\n");

        void *C_buffer = nullptr;
        int C_rows = 0, C_cols = 0, C_nnz = 0;

        auto start = std::chrono::high_resolution_clock::now();
        dbg("T4e hash self_product: start\n");
        spgemm_self_product_hash(A_buffer, A_rows, A_cols, A_nnz,
                                 &C_buffer, &C_rows, &C_cols, &C_nnz);
        dbg("T4e hash self_product: done (C_nnz=%d)\n", C_nnz);
        auto end = std::chrono::high_resolution_clock::now();

        std::chrono::duration<double, std::milli> elapsed = end - start;
        if (C_nnz < 0) {
            LOG_BOTH("Result C: OVERFLOW (某行 distinct>HASH_CAP),跳过\n");
        } else {
            double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
            LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                     C_rows, C_cols, C_nnz, C_sparsity);
            LOG_BOTH("Time: %.3f ms\n", elapsed.count());
            #if WRITE_MTX
            {   // dump hash C for value-correctness diff vs cuSPARSE self_product.mtx
                char *Cb = (char*)C_buffer;
                size_t rp_sz = (C_rows + 1) * sizeof(int);
                size_t ci_sz = (size_t)C_nnz * sizeof(int);
                int *rp = (int*)Cb;
                int *ci = (int*)(Cb + ALIGN8(rp_sz));
                double *val = (double*)(Cb + ALIGN8(rp_sz) + ALIGN8(ci_sz));
                std::string op = result_dir + "/self_product_hash.mtx";
                write_matrix_market(op.c_str(), rp, ci, val, C_rows, C_cols, C_nnz);
                LOG_BOTH("Saved to  %s\n", op.c_str());
            }
            #endif
        }

        if (C_buffer) pinned_free(C_buffer);
    }

    // 测试 4f: C = A x A (自适应 dispatcher:flop>thr→hash 否则 merge3,完整数据流)
    if (should_run_method("adaptive")) {
        LOG_BOTH("\n=== Computing C = A x A (Adaptive) ===\n");

        void *C_buffer = nullptr;
        int C_rows = 0, C_cols = 0, C_nnz = 0;

        auto start = std::chrono::high_resolution_clock::now();
        dbg("T4f adaptive self_product: start\n");
        spgemm_self_product_adaptive(A_buffer, A_rows, A_cols, A_nnz,
                                     &C_buffer, &C_rows, &C_cols, &C_nnz);
        dbg("T4f adaptive self_product: done (C_nnz=%d)\n", C_nnz);
        auto end = std::chrono::high_resolution_clock::now();

        std::chrono::duration<double, std::milli> elapsed = end - start;
        if (C_nnz < 0) {
            LOG_BOTH("Result C: OVERFLOW/错误\n");
        } else {
            double C_sparsity = 100.0 * (1.0 - (double)C_nnz / ((double)C_rows * C_cols));
            LOG_BOTH("Result C: %d x %d, nnz = %d, sparsity = %.2f%%\n",
                     C_rows, C_cols, C_nnz, C_sparsity);

            #if WRITE_MTX
            {   // T4f adaptive 值级对拍输出(此前缺写 → 历史"bit-exact"实为 cu-vs-cu 空对照,study/16 勘误)
                char *Cb = (char*)C_buffer;
                size_t rp_sz = (C_rows + 1) * sizeof(int);
                size_t ci_sz = (size_t)C_nnz * sizeof(int);
                int *rp = (int*)Cb;
                int *ci = (int*)(Cb + ALIGN8(rp_sz));
                double *val = (double*)(Cb + ALIGN8(rp_sz) + ALIGN8(ci_sz));
                std::string op = result_dir + "/self_product_adaptive.mtx";
                write_matrix_market(op.c_str(), rp, ci, val, C_rows, C_cols, C_nnz);
                LOG_BOTH("Saved to  %s\n", op.c_str());
            }
            #endif
            LOG_BOTH("Time: %.3f ms\n", elapsed.count());   // P1 修复(10-14,study/43):原与 #endif 同行被预处理器静默吞掉,adaptive 的 Time 行从未打印
        }

        if (C_buffer) pinned_free(C_buffer);
    }

    host_free(A_buffer);

    LOG_BOTH("\n=== All tests completed ===\n");

    //在LOG之后fclose,避免use-after-free
    fclose(log_file);
    mempool_destroy();
    return 0;
}