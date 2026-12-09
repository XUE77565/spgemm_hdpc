#!/usr/bin/env python3
"""t_router.py —— qa-025 T̂ 路由器:用 N7 系数从特征算周期,代入 T̂ 选路由。
这是"if-else 换 roofline"的第一个完整实例:不靠仪器采周期,纯特征→公式→决策。
对象:bin4-9 内 hash_heavy vs hash_bm2 的子决策(同 FX 帽管的范围)。
用法:python3 tools/costmodel/t_router.py [repo_root=.]
"""
import csv, glob, gzip, math, os, sys, statistics as st

NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}
BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HTS = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}
BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
P_HT = HTS
P_BM = BMW
BUDGET = {b: ((P_HT[b]+1)&~1) + 2*P_HT[b] + P_BM[b] for b in P_HT}
MASK = (1<<63)-1

def that(grid, sc, mx, B):
    if grid <= NSM*B: return T0 + mx/F0/1e3
    return T0 + max(sc/(NSM*B) + KAP*mx, mx)/F0/1e3

def fits_src(span, b):
    cw = (span+31)//32
    return cw > 0 and ((2*cw + (cw+31)//32 + 2)&~1) <= BUDGET[b]

def load_rt(p):
    rows = []
    opener = gzip.open if p.endswith('.gz') else open
    with opener(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            rows.append((int(q[8]), int(q[1]), int(q[2]), int(q[3]), int(q[4]), int(q[6]) & MASK))
    return rows

def legacy_bins(rows):
    agg = {}
    for bk, al, fl, es, sp, cyc in rows:
        if bk in HTS:
            g, t = agg.get(bk, (0,0))
            agg[bk] = (g + (fl if sp > BMW[bk]*32 else 0), t+fl)
    return {b for b, (g,t) in agg.items() if g > 64<<20 or g*100 > 5*t}

def main():
    root = sys.argv[1] if len(sys.argv)>1 else '.'
    # 读 N7 系数(v4:逐格形态 lin/log;log 格用 ln 空间幂律 + smearing 均值校正)
    coefs = {}
    for r in csv.DictReader(open(f'{root}/compare/batch437/n7_fit4.csv')):
        coefs[(int(r['bin']), r['kern'])] = dict(
            form=r['form'],
            c=[float(r['c0']), float(r['c1']), float(r['c2']), float(r['c3'])],
            smear=float(r['smearing']))

    def predict(cell, rb):
        cc = coefs.get(cell)
        if not cc: return None
        if cc['form'] == 'lin':
            c = cc['c']
            return [c[0] + c[1]*r[2] + c[2]*((r[4]+31)//32) + c[3]*r[3] for r in rb]
        b = cc['c']
        return [math.exp(b[0] + b[1]*math.log1p(r[2]) + b[2]*math.log((r[4]+31)//32)
                         + b[3]*math.log1p(r[3])) * cc['smear'] for r in rb]

    rt = f'{root}/reference/r1'
    dense = set(open(f'{rt}/dense13.txt').read().split())
    mats = [l.strip() for l in open(f'{rt}/r1_mats.txt') if l.strip() not in dense]
    results = []
    agree = disagree = 0
    for m in mats:
        try:
            O = load_rt(f'{rt}/{m}.off.1.rt.gz')
        except FileNotFoundError:
            continue
        leg = legacy_bins(O)
        mat_result = {'mat': m}
        total_gate = total_tthat = 0
        changed_bins = []
        for b in BH:
            rb = [r for r in O if r[0] == b]
            if not rb: continue
            # N7 v4 预测周期(逐格形态)
            pred_h = predict((b, 'hash'), rb)
            pred_m = predict((b, 'bm2'), rb)
            if not pred_h or not pred_m: continue
            # 现役门的分法
            gate_bm2 = [i for i, r in enumerate(rb) if fits_src(r[4], b) and b not in leg and r[2]*100 <= FX[b]*HTS[b]]
            gate_hash = [i for i in range(len(rb)) if i not in gate_bm2]
            # 三种方案的 T̂(用 N7 预测周期)
            n = len(rb)
            T_all_hash = that(n, sum(pred_h), max(pred_h), BH[b])
            elig = [i for i, r in enumerate(rb) if fits_src(r[4], b) and b not in leg]
            inelig = [i for i in range(len(rb)) if i not in elig]
            T_m_leg = that(len(elig), sum(pred_m[i] for i in elig), max(pred_m[i] for i in elig), BM[b]) if elig else 0
            T_m_inel = that(len(inelig), sum(pred_h[i] for i in inelig), max(pred_h[i] for i in inelig), BH[b]) if inelig else 0
            T_all_bm2_leg = T_m_leg + T_m_inel
            if gate_bm2 and gate_hash:
                T_gate = that(len(gate_hash), sum(pred_h[i] for i in gate_hash), max(pred_h[i] for i in gate_hash), BH[b]) + \
                         that(len(gate_bm2), sum(pred_m[i] for i in gate_bm2), max(pred_m[i] for i in gate_bm2), BM[b])
            elif gate_bm2:
                T_gate = that(len(gate_bm2), sum(pred_m[i] for i in gate_bm2), max(pred_m[i] for i in gate_bm2), BM[b])
            else:
                T_gate = T_all_hash
            # T̂ 选最优
            T_best, best = min([(T_all_hash, 'H'), (T_all_bm2_leg, 'M'), (T_gate, 'G')], key=lambda x: x[0])
            gate_choice = 'G' if T_gate <= min(T_all_hash, T_all_bm2_leg) else ('M' if T_all_bm2_leg < T_all_hash else 'H')
            t_choice = best
            # 报表修正:现役系统每 bin 恒执行门劈开(G);真变化 = T̂ 最优 ≠ 门劈开
            if T_best < T_gate * 0.999:
                changed_bins.append(f'b{b}:G→{t_choice}({T_gate:.0f}→{T_best:.0f})')
                disagree += 1
            else:
                agree += 1
            total_gate += T_gate
            total_tthat += T_best
        mat_result['gate_T'] = round(total_gate, 1)
        mat_result['t_T'] = round(total_tthat, 1)
        mat_result['ratio'] = round(total_tthat / total_gate, 4) if total_gate > 0 else 1.0
        mat_result['changed'] = ';'.join(changed_bins) if changed_bins else ''
        results.append(mat_result)

    with open(f'{root}/compare/batch437/t_router_v4.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader(); w.writerows(results)
    print(f'T̂ 路由器:{len(results)} 阵,{agree} bin 一致,{disagree} bin 分歧')
    ratios = [r['ratio'] for r in results if r['ratio'] > 0]
    if ratios:
        print(f'  T̂÷门(Σ发射时长):GM {math.exp(st.mean(math.log(r) for r in ratios)):.4f},'
              f' 中位 {st.median(ratios):.4f}')
    for r in sorted(results, key=lambda x: x['ratio'])[:10]:
        if r['changed']:
            print(f"  {r['mat']:<16} 门→T̂ 比={r['ratio']:.3f}  {r['changed']}")

if __name__ == '__main__':
    main()
