"""k2_predict.py -- 刀②三项的逐带预估(只用入库数据:(a) 场 csv 与原始 log、10-15 批 log 的 est、nsys 标定的带宽与单次 API 时长)。
②a 分配合一:每少一对"分配+释放"省 c 微秒;merge3 少 10 对,哈希少 19 对。c 取两档:5.5(裸 cudaMalloc/cudaFree,小块,train_nsys19 b_dyn 时间线)与 2.0(驱动池,假设)。
②b 按需清零:est × 8 B ÷ 2.01 TB/s,再乘 0.9(nsys20 里 19 阵有 2 阵的暂存区小于 est)。
②c 扫描并进设备:省 our_scan(逐阵实测),n ≥ 5000 且走哈希的阵;另省 thrust::reduce 的宿主往返约 15 µs(走哈希的阵都有)。
用法:python3 -I k2_predict.py <knife2 dir>"""
import json, math, sys
kd = sys.argv[1]
rows = json.load(open(f'{kd}/a_rows2.json'))
NAMES = ['<0.3', '0.3-1', '1-3', '3-10', '10-30', '30-100', '>=100']; POP = [34, 55, 87, 144, 61, 37, 9]
FACT = [1.7132, 1.5901, 1.165, 1.074, 1.018, 1.008, 1.008]     # 开分段 ÷ 上游(答三十四四节;≥1 ms 按带细分的那一组)
def sav(x, c_pair, zf=0.9, thr=0.015):
    a = (10 if x['path'] == 'merge3' else 19) * c_pair / 1e3
    z = zf * x['ms0']
    s = (x['scan'] if (x['path'] == 'hash' and x['n'] >= 5000) else 0.0) + (thr if x['path'] == 'hash' else 0.0)
    return a, z, s
def band_tab(c_pair, label):
    print(label)
    print('带 | n | (a) 我方÷Ocean | ②a | ②b | ②c | 三项合计 | 合计后对开分段的 Ocean | 对上游 Ocean(×因子)')
    tot = [0, 0, 0, 0]
    for b in range(7):
        R = [x for x in rows if x['band'] == b]
        d = [0, 0, 0, 0]; g0 = 0
        for x in R:
            a, z, s = sav(x, c_pair)
            for k, v in enumerate((a, z, s, a + z + s)):
                d[k] += math.log(max(0.05, 1 - v / x['our']))
            g0 += math.log(x['our'] / x['ocn'])
        d = [v / len(R) for v in d]; g0 /= len(R)
        for k in range(4): tot[k] += POP[b] * d[k]
        print('%s | %d | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f | %.2f' % (NAMES[b], len(R), math.exp(g0), math.exp(d[0]), math.exp(d[1]), math.exp(d[2]), math.exp(d[3]), math.exp(g0 + d[3]), math.exp(g0 + d[3]) * FACT[b]))
    print('全集(按人口加权) |  |  | %.3f | %.3f | %.3f | %.3f' % tuple(math.exp(t / sum(POP)) for t in tot))
    print()
band_tab(5.5, '档一:每对分配+释放 5.5 µs(不开驱动池)')
band_tab(2.0, '档二:每对 2.0 µs(开驱动池,假设值)')
band_tab(0.8, '档三:每对 0.8 µs(开驱动池,乐观的池)')
# 走 merge3 的阵:②a 的绝对量
M = [x for x in rows if x['path'] == 'merge3']
import statistics as st
print('走 merge3 的 %d 阵:我方中位 %.3f ms;少 10 对 × 5.5 µs = 55 µs → 中位占 %.0f%%' % (len(M), st.median(x['our'] for x in M), 100 * st.median(0.055 / x['our'] for x in M)))
H = [x for x in rows if x['path'] == 'hash' and x['our'] < 1.5]
print('走哈希且我方 < 1.5 ms 的 %d 阵:少 19 对 × 5.5 µs = 105 µs → 占 %s' % (len(H), ' '.join('%s %.0f%%' % (x['mat'], 100 * 0.1045 / x['our']) for x in H)))
