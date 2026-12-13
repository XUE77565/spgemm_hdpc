// scope2.h —— 整条管线口径的计时(dialog/qa-032 答二十五 §二/§三;qa-033 施工)。
// 圈:输入 CSR 已在设备上起算 → 输出 CSR 在设备上、行内有序、工作内存已归还、设备同步完为止。
// 做法是补集:SCOPE2 = T_call − T_in − T_out
//   T_call  main 里一次调用的墙钟:调用之前起,pinned_free(C_buffer) 之后止(止前同步一次)
//   T_in    输入设备缓冲的分配 + 上传。只记本次调用的第一次上传;哈希溢出回退 merge3 的第二次上传留在圈内
//   T_out   同步之后的"宿主缓冲分配 + 回传",输入、输出两个设备缓冲的释放,宿主输出缓冲的释放
// 除这两个括号之外的一切(分发扫描、工作内存的分配与释放、所有核、所有宿主往返)自动在圈内。
// t_scan 只是把分发扫描单列出来看:它本来就在 T_call 里,不参与减法。
// 默认关(env SCOPE2 为正整数才开)。关态下每个计时点只多一次对静态 int 的判断:不取时钟、不加同步。
#pragma once
#include <chrono>
#include <cstdlib>
#include <cuda_runtime.h>

struct Scope2Acc {
    double t_in = 0.0, t_out = 0.0, t_scan = 0.0;   // ms
    int n_in = 0;                                   // 本次调用已完成的上传次数
};

inline int scope2_on() {
    static int g = -1;
    if (g < 0) { const char *e = std::getenv("SCOPE2"); g = (e && *e && std::atoi(e) > 0) ? 1 : 0; }
    return g;
}
inline Scope2Acc &scope2_acc() { static Scope2Acc a; return a; }
inline void scope2_reset() { scope2_acc() = Scope2Acc(); }
inline long long scope2_now_ns() {
    return (long long)std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}
// 一段的起点。关态返回 0。sync_first=true:取时之前先把设备上还在跑的活等完(这些活属于圈内)。
inline long long scope2_begin(bool sync_first = false) {
    if (!scope2_on()) return 0;
    if (sync_first) cudaDeviceSynchronize();
    return scope2_now_ns();
}
// 一段的终点:把时长(ms)累加进 slot。t0 == 0(关态)或 slot 为空时什么都不做。
inline void scope2_end(long long t0, double *slot) {
    if (t0 > 0 && slot) *slot += (double)(scope2_now_ns() - t0) * 1e-6;
}
// 输入段的落点:只有本次调用的第一次上传进 T_in;之后的上传(回退)返回空指针,即留在圈内。
inline double *scope2_in_slot() {
    return (scope2_on() && scope2_acc().n_in == 0) ? &scope2_acc().t_in : nullptr;
}
