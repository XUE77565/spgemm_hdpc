// scope2.h —— 对称口径计时(答二十四§二.4.2 / qa-032):圈=h2d完成后→d2h开始前,
// 中间一切计入(与 Ocean total / spECK complete 同圈);传输排除。
// 双轨:WALL(扫描圈外)/SCAN(宿主分发扫描,单列)/ALL(含扫描)——裁哪个用哪个。
// 默认关(env SCOPE2=1 开);release 件(无 -DDBG)配合使用,剖析器开销=0。
#pragma once
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cuda_runtime.h>

inline bool scope2_on() {
    static int g = -1;
    if (g < 0) { const char *e = getenv("SCOPE2"); g = (e && *e) ? 1 : 0; }
    return g == 1;
}
// 分发扫描计时(adaptive 每次调用置位;产品侧读取合并)
inline double &scope2_scan_ms() { static double v = 0.0; return v; }
struct Scope2Span {
    // 原语=单对 cudaEvent(stream 0),与 Ocean cuTimer/spECK startTimerVar 逐字对齐(qa-032)
    cudaEvent_t ev0 = nullptr, ev1 = nullptr;
    double h2d_ms = 0.0;
    void open(double h2d_chrono_ms) {   // h2d 完成后调用(同步版 memcpy 已天然同步)
        h2d_ms = h2d_chrono_ms;
        if (!ev0) { cudaEventCreate(&ev0); cudaEventCreate(&ev1); }
        cudaDeviceSynchronize();        // 与 Ocean 起跳前 cudaDeviceSynchronize 同款
        cudaEventRecord(ev0, 0);        // cuTimer::startTimer() 同款
    }
    double close_and_report(const char *tag) {   // d2h 开始前调用
        cudaEventRecord(ev1, 0);        // cuTimer::stopTimer() 同款(先 record)
        cudaEventSynchronize(ev1);
        float ms = 0.f;
        cudaEventElapsedTime(&ms, ev0, ev1);
        double wall = (double)ms;
        double scan = scope2_scan_ms();
        fprintf(stderr, "[SCOPE2] %s WALL=%.4f ms SCAN=%.4f ms ALL=%.4f ms H2D=%.4f ms\n",
                tag, wall, scan, wall + scan, h2d_ms);
        return wall;
    }
};
