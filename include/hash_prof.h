#pragma once
// cudaEvent phase profiler(抗 CPU 争用:elapsed 在 GPU stream 上量)。RAII 自动打印 TOTAL + 释放 event。
// DBG-gated;非 DBG 退化为直接执行。tag=输出前缀。依赖 spgemm.h 的 dbg()(须在其后 include)。
// 12-13 注意:hash 管线 ADAPT_EXPAND 状态机(spgemm_kernel_hash.cu ~7599)依赖 prof.total 做
// 两轮时序比较 → release 退化版必须保留 total(chrono 段时近似 GPU event 时;相对比较判据等价)。
#include <cuda_runtime.h>
#include <chrono>

#if DBG
struct HashProf {
    const char *tag;
    cudaEvent_t s, e;
    double total = 0.0;
    HashProf(const char *tag_) : tag(tag_) { cudaEventCreate(&s); cudaEventCreate(&e); }
    ~HashProf() {
        dbg("[%s] TOTAL(GPU)      %7.3f ms\n", tag, total);
        cudaEventDestroy(s); cudaEventDestroy(e);
    }
    template <class F> void operator()(const char *name, F &&fn) {
        cudaEventRecord(s);
        fn();
        cudaEventRecord(e);
        cudaEventSynchronize(e);
        float ms = 0.f;
        cudaEventElapsedTime(&ms, s, e);
        dbg("[%s] %-16s %7.3f ms\n", tag, name, (double)ms);
        total += ms;
    }
};
#else
struct HashProf {
    // release 退化版:无 event/无打印,但保留 total(ADAPT_EXPAND 状态机的判据,见文件头注)
    double total = 0.0;
    HashProf(const char *) {}
    template <class F> void operator()(const char *, F &&fn) {
        auto _a = std::chrono::steady_clock::now();
        fn();
        auto _b = std::chrono::steady_clock::now();
        total += std::chrono::duration<double, std::milli>(_b - _a).count();
    }
};
#endif
