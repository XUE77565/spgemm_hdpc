#!/usr/bin/env python3
"""knife_a_groupA.py —— 刀 A 第 A 组(零行为变化,每处替换带断言;qa-019 第三批 Z-2/Z-9 + qa-021 第 6 条 25 号桶 + 第二批 F-1/F-2)。
在 knife-a 分支上对 src/spgemm_kernel_hash.cu 做精确文本替换;任何一处原文不匹配即中止(行号漂移保护)。
"""
import sys
p = '/tmp/mainwt/src/spgemm_kernel_hash.cu'
s = open(p).read()
n = 0


def rep(old, new, label):
    global s, n
    assert s.count(old) == 1, f'[{label}] 原文匹配 {s.count(old)} 次,应为 1'
    s = s.replace(old, new); n += 1; print(f'  ✓ {label}')


# ── A1. 25 号桶:BIN_ESC128 被行级拷贝跳过但条目级拷贝核名单只到 24(qa-021 第 6 条);ESC128 默认关 → 默认行为不变
rep('''            } else if (bi == BIN_BATCH_S || (bi >= BIN_ESC8 && bi <= BIN_ESC128)) {
                if (flat_on) continue;   // COMPACT_FLAT 已覆盖''',
    '''            } else if (bi == BIN_BATCH_S || (bi >= BIN_ESC8 && bi <= BIN_ESC128)) {
                // COMPACT_FLAT 已覆盖——但 25 号桶(BIN_ESC128)除外:条目级拷贝核与数条目核的名单只到 24(K:4032/4059),
                // 跳过它就没人拷(与 11-30 修复的 bin2-6 漏拷同模式;ESC128 默认关,默认行为不变)。刀 A 2026-11-30
                if (flat_on && bi != BIN_ESC128) continue;''', 'A1 25 号桶跳过排除')

# ── A2. F-1:原地紧缩余量检查只在 FIX2=1 时才有用(默认 0):两次分配 + 扫描 + 核 + min_element + 阻塞 D2H 白做
rep('''    bool in_place = false;
    {
        long long *d_eoff = decltype(d_eoff)(dev_alloc((A_rows + 1) * sizeof(long long)));''',
    '''    bool in_place = false;
    static int g_fix2 = -1;   // 刀 A F-1(2026-11-30):余量检查的结果只在 FIX2=1 时用;默认 0 时整段跳过(零行为变化:此前 min_marg 算了也白算)
    if (g_fix2 < 0) { const char *e = getenv("FIX2"); g_fix2 = (e && *e) ? atoi(e) : 0; }
    long long min_marg = -1;
    if (g_fix2) {
        long long *d_eoff = decltype(d_eoff)(dev_alloc((A_rows + 1) * sizeof(long long)));''', 'A2 F-1 守卫(开头)')
rep('''        CHECK_CUDA(cudaMemcpy(&min_marg, mmin.get(), sizeof(long long), cudaMemcpyDeviceToHost));
        // ⚠ 2026-08-27 rajat16 实测 294411 行内乱序(原 0)= 某紧凑路径交叉写读(疑 csort 多趟/
        //   gapped 区间重读)。默认关闭,守卫+代码保留,FIX2=1 可开(普通阵 margin 普遍 ≥0)
        static int g_fix2 = -1;
        if (g_fix2 < 0) { const char *e = getenv("FIX2"); g_fix2 = (e && *e) ? atoi(e) : 0; }
        in_place = (min_marg >= 0) && g_fix2 && ((long long)C_nnz_result > INPLACE_MIN_CNNZ)''',
    '''        CHECK_CUDA(cudaMemcpy(&min_marg, mmin.get(), sizeof(long long), cudaMemcpyDeviceToHost));
        // ⚠ 2026-08-27 rajat16 实测 294411 行内乱序(原 0)= 某紧凑路径交叉写读(疑 csort 多趟/
        //   gapped 区间重读)。默认关闭,守卫+代码保留,FIX2=1 可开(普通阵 margin 普遍 ≥0)
        dev_free(d_eoff); dev_free(d_marg);
    }
        in_place = (min_marg >= 0) && g_fix2 && ((long long)C_nnz_result > INPLACE_MIN_CNNZ)''', 'A2 F-1 守卫(中段,释放挪入 if)')
rep('''        dev_free(d_eoff); dev_free(d_marg);
        dbg("[%s] compact in_place=%d (min_margin=%lld)\\n", tag, (int)in_place, min_marg);
    }''',
    '''        dbg("[%s] compact in_place=%d (min_margin=%lld)\\n", tag, (int)in_place, min_marg);''', 'A2 F-1 守卫(结尾)')

# ── A3. Z-2 + F-2:TU-90 给 18 个本 TU 永不发射的 <…,90> 实例设属性(TU-61 的 <…,61> 实例在 K:5145-5173 自己设,带 done 守卫)→ 删;保留 <0,1>/<0,0>(本 TU 7376/7381 发射);整块加一次性守卫
old_z2 = s[s.index('    // 2b: opt-in max SMEM(read-first 已入本体,RF/CAS 两实例化同待命 >48KB 表)'):s.index('    // 2b-priv: warp 私有 SPA 门控')]
new_z2 = '''    // 2b: opt-in max SMEM(本 TU 只发射 hash_spa_kernel<0,1>/<0,0>(retry 行,K:7376/7381);
    //     刀 A Z-2 2026-11-30:原此处另有 18 行给本 TU 永不发射的 <…,90> 实例设属性——TU-61 发射的 <…,61> 实例在 K:5145-5173 自设,已删;
    //     整块加一次性守卫(原每次调用 20 次 driver 调用)。)
    static bool s_attr_done = false;
    if (!s_attr_done) {
        s_attr_done = true;
        size_t maxsm = (size_t)HASH_CAP * (sizeof(int) + sizeof(double));   // sh_col[int]+sh_val[double]
        if (maxsm > SMEM_DEFAULT_MAX - SMEM_STATIC_HEADROOM) {
            CHECK_CUDA(cudaFuncSetAttribute(hash_spa_kernel<0,1>, cudaFuncAttributeMaxDynamicSharedMemorySize, (int)maxsm));
            CHECK_CUDA(cudaFuncSetAttribute(hash_spa_kernel<0,0>, cudaFuncAttributeMaxDynamicSharedMemorySize, (int)maxsm));
        }
    }
'''
assert s.count(old_z2) == 1; s = s.replace(old_z2, new_z2); n += 1; print('  ✓ A3 Z-2 删 18 行 + F-2 一次性守卫')

# ── A4. Z-9:TU-90 读 HH_SORTED 装载 g_hh_sorted_d——TU-90 不实例化 hash_heavy,TU-61 有自己的装载(K:5195);删
rep('''    // 刀Gv3:HH_SORTED 装载(hash_heavy 有序写)
    static int g_hhs_host = -1;
    if (g_hhs_host < 0) {
        const char *e = getenv("HH_SORTED");
        g_hhs_host = (e && *e && atoi(e) > 0) ? 1 : 0;
        CHECK_CUDA(cudaMemcpyToSymbol(g_hh_sorted_d, &g_hhs_host, sizeof(int)));
    }
    // HASH_ROWTIME=path:hash_spa 逐行执行周期(docs/66 采数,判 merge3 路由);null=生产零开销''',
    '''    // (刀 A Z-9 2026-11-30:此处原有 TU-90 读 HH_SORTED 并装载 g_hh_sorted_d 的 7 行——本 TU 不实例化 hash_heavy,
    //  装载的符号副本无人读;生效的装载在 TU-61,K:5195。已删。)
    // HASH_ROWTIME=path:hash_spa 逐行执行周期(docs/66 采数,判 merge3 路由);null=生产零开销''', 'A4 Z-9 TU-90 HH_SORTED 死装载')

open(p, 'w').write(s)
print(f'共 {n} 处替换,已写回')
