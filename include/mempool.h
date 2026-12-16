#ifndef MEMPOOL_H
#define MEMPOOL_H

#include <cstddef>
#include <cuda_runtime.h>

// Pinned host memory pool:d2h 路径用的锁页内存池。启动时锁一大块 pinned arena,
// 之后每次 d2h 从中 bump 切取(锁页只付一次)。g_use_mempool 门控 A/B(USE_MEMPOOL)。

// 运行时开关:main 启动时按 USE_MEMPOOL 环境变量置位。
extern bool g_use_mempool;
// device arena 独立开关(USE_DEV_POOL,默认关):对 compute-only 是负优化(拖慢小阵 hash 扫描)。
extern bool g_use_dev_pool;

// 进程启动调一次。cap_bytes==0 → 默认 256MB(MP_HOST_MB 覆盖)。池关闭时跳过分配。成功返回 true。
bool  mempool_init(size_t cap_bytes = 0);
void  mempool_destroy();

// d2h 专用分配(签名同 cudaMallocHost):池模式 reset→bump;原模式退回 cudaMallocHost。溢出 exit。
cudaError_t pinned_d2h_alloc(void** out, size_t bytes);

// 对应释放:池模式 noop(arena 由 reset 回收);原模式 cudaFreeHost。
void  pinned_free(void* p);

// 释放按 g_use_mempool 方式分配的 host buffer(A_buffer 用):池→cudaFreeHost,legacy→free。
void  host_free(void* p);

// Device buffer pool:复用 kernel 内 ~13 个 device buffer(bump-reset),省 ~0.66ms driver 往返,
// 只削 wall-clock(不改 compute-only)。USE_MEMPOOL=1 门控,默认 8GB(MP_DEV_MB)。
void  dev_pool_reset();                 // 新一次调用前 reset(bump=0)
void* dev_alloc(size_t bytes);          // 池:bump 指针步进;legacy:cudaMalloc
void  dev_free(void* p);                // 池:no-op(arena 由 reset 回收);legacy:cudaFree

// 刀①(qa-038):驱动侧的分配与释放收到一处,哈希管线(经 dev_alloc/dev_free 的 legacy 分支)与 merge3 共用。
//   MALLOC_ASYNC=1 → 默认内存池上的流序分配(cudaMallocAsync / cudaFreeAsync,都记在默认流上;池的释放阈值设成最大,
//                    轮间同尺寸的申请直接命中池);不设 / 0 → cudaMalloc / cudaFree(原行为)。
//   不经过自制的设备 arena(USE_DEV_POOL 与它无关)。drv_free(nullptr) 是空操作。
//   DRV_POISON=1(只用于验收):新分到的块写满 0xFF,依赖"新页恰为零"的代码会当场出错。
void* drv_alloc(size_t bytes);
void  drv_free(void* p);

// 刀②(qa-042):一次调用里尺寸在入口就确定的工作数组合成一块。CALL_ARENA=1 开;不设 / 0 = 原样逐个分配。
//   构造:CALL_ARENA 为正、USE_DEV_POOL 关、bytes > 0 时向 drv_alloc 要一整块,并登记它的区间;否则 on() 为假。
//   take(n):从块里按 256 B 对齐依次切一段。没开或装不下时退回原来的调用(hash_side ? dev_alloc : drv_alloc),关态与原样逐次相同。
//   drv_free(p) 遇到落在登记区间里的指针直接返回,各处原有的释放照写;整块由析构注销并 drv_free。
//   只在一次调用之内用:声明在函数最外层,不跨调用保存块里的指针。
class CallArena {
public:
    CallArena(size_t bytes, bool hash_side);
    ~CallArena();
    void* take(size_t bytes);
    bool  on() const { return base_ != nullptr; }
private:
    char*  base_ = nullptr;
    size_t cap_ = 0, off_ = 0;
    bool   hash_side_;
    CallArena(const CallArena&) = delete;
    CallArena& operator=(const CallArena&) = delete;
};

// 调试/观察用。
size_t mempool_cap();
size_t mempool_used();
size_t dev_pool_used();

#endif
