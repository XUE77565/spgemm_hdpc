#!/usr/bin/env python3
"""valgate_recount.py -- 只用库内 compare/s2valgate/ 的件复核 qa-035 一节的计数,并解码 .judge 里的"最大 ulp"。
不读任何 mtx(库里没有),不运行任何项目程序。用法: python3 valgate_recount.py <repo>
ulp 读数的解码(valgate_judge.py:27-33 的定义):u = |a-b| / ulp(m),m = max(|a|,|b|),ulp(m) = 2^(e-52),2^e <= m < 2^(e+1)
  => |a-b|/m = u * 2^(e-52) / m,落在 (u/2^53, u/2^52]。
  同号时 |a-b| <= m,所以 u < 2^53;u >= 2^53 只可能是异号。
"""
import sys, os, re, glob, math, collections
repo = sys.argv[1]; D = os.path.join(repo, 'compare/s2valgate')
P = [l.strip() for l in open(f'{D}/pass.txt') if l.strip()]
F = [l.split() for l in open(f'{D}/fails.txt') if l.strip()]
s1 = [x[0] for x in F if x[1] == 'DIFF']
s2 = [x for x in F if x[1].startswith('round')]
print(f'pass.txt: {len(P)} 行, {len(set(P))} 个不同的阵')
print(f'fails.txt 第一段(DIFF): {len(s1)} 行, {len(set(s1))} 个不同的阵; 重复: {[k for k, v in collections.Counter(s1).items() if v > 1]}')
print(f'第一段合计: {len(P) + len(s1)} 行 = {len(set(P) | set(s1))} 个不同的阵; pass 与 fail 交集: {sorted(set(P) & set(s1))}')
print(f'fails.txt 第二段(roundN FAIL): {len(s2)} 行, 阵 = {sorted(set(x[0] for x in s2))}')
sha = [l.split() for l in open(f'{D}/dump_base_sha256.txt') if l.strip()]
names = [x[1] for x in sha]
print(f'dump_base_sha256.txt: {len(sha)} 行, {len(set(names))} 个不同的文件名; 前 60 行与后 60 行文件名集合相同: {set(names[:60]) == set(names[60:])}')
a = dict((x[1], x[0]) for x in sha[:60]); b = dict((x[1], x[0]) for x in sha[60:])
same = sorted(k[:-4] for k in a if a[k] == b.get(k)); diff = sorted(k[:-4] for k in a if a[k] != b.get(k))
print(f'两段 sha 相同(逐位相同)的阵: {len(same)}; 不同: {len(diff)}')
print(f'  不同的 {len(diff)} 阵里, 在 fails 第一段的 {len(set(diff) & set(s1))} 个, 在 pass.txt 的 {sorted(set(diff) & set(P))}')
print(f'  sha 相同却在 fails 里的: {sorted(set(same) & set(s1))}; 60 阵名单里有没有 bcsstk12/bcsstk15/1138_bus: {[k for k in ("bcsstk12", "bcsstk15", "1138_bus") if k + ".mtx" in a]}')
print(f'stage2_rerun.log 字节数: {os.path.getsize(D + "/stage2_rerun.log")}')
J = sorted(glob.glob(f'{D}/*.judge'))
print(f'.judge 文件: {len(J)} 个')
rows = []
for p in J:
    t = open(p).read().strip()
    m = re.match(r'位置错 (\d+) 条,三尺不过 (\d+) 条,最大 ([\d.]+) ulp', t)
    mat, rnd = os.path.basename(p)[:-6].rsplit('.r', 1)
    rows.append((mat, int(rnd), int(m.group(1)), int(m.group(2)), float(m.group(3))))
print(f'  位置错合计 {sum(r[2] for r in rows)}, 三尺不过合计 {sum(r[3] for r in rows)}')
T52, T53 = 2.0 ** 52, 2.0 ** 53
print('\n阵\t遍数\t最大ulp的最小值\t最大值\t>=2^53(必异号)的遍数\t>=2^52(相对差>50%)的遍数\t恰为2的幂的遍数\t每遍最差条目相对差|a-b|/m 的下界(全20遍里最小)')
for mat in sorted(set(r[0] for r in rows)):
    u = [r[4] for r in rows if r[0] == mat]
    p2 = sum(1 for x in u if x == 2.0 ** round(math.log2(x)))
    print(f'{mat}\t{len(u)}\t{min(u):.4g}\t{max(u):.4g}\t{sum(x >= T53 for x in u)}\t{sum(x >= T52 for x in u)}\t{p2}\t{min(u) / T53:.3f}')
allu = [r[4] for r in rows]
lo = min(allu) / T53
print(f'\n60 遍里"最差条目"的相对差下界的最小值: {lo:.3f}(= {min(allu):.6g} / 2^53)')
print(f'这些条目 ulp 尺、相对 1e-12 尺都不过,只能靠第三尺过: |a-b| <= 1e-12*R(R = 该行两份输出里的最大绝对值)')
print(f'  => m = max(|a|,|b|) < |a-b| / {lo:.3f} <= 1e-12*R / {lo:.3f} = {1e-12 / lo:.2e} * R,即比本行最大值低 {-math.log10(1e-12 / lo):.1f} 个数量级以上')
print('\n2 的幂 / 小整数倍的读数(相消残差是"大项的 ulp 的小整数倍"的特征):')
for mat in sorted(set(r[0] for r in rows)):
    c = collections.Counter()
    for r in rows:
        if r[0] != mat: continue
        x = r[4]; e = math.floor(math.log2(x)); frac = x / 2.0 ** e
        c[f'{frac:.6g}*2^{e}'] += 1
    print(' ', mat, dict(c.most_common(6)))
