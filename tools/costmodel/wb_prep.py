#!/usr/bin/env python3
"""wb_prep.py —— 白盒成本模型的数据对齐层(零 GPU):K3 ncu 逐 launch ↔ DUMP_ROUTING 逐 bin 签名 ↔ CPU 精确 U。

输出:每个 (阵, arm, bin) 一行:rows, ΣF, ΣU, Σcw, Σa_len, Σmaxbl, Σm², Σmax_m, HT, NT,
      inst(warp), T(ms), SM%, L2%, DRAM MB, 以及派生 D_SM=inst/P_I, D_L2=L2%·T。
架构常数 P_I = 4.97e11 warp-inst / peak-SM·s(全部 30 个 launch 实测 4.85-5.07,K3 验证)。
只取 grid_size == 该 bin 行数 的 launch(K3 每个 NT 实例只抓了大 launch)。
"""
import os, csv, struct, collections
import numpy as np

R = os.path.expanduser('~')
K3 = f'{R}/exp-runs/prof_p1/out/k3_ncu_long.csv'
DUMP = '/tmp/sigdump'
UDIR = '/tmp/sigdump_u'
P_I = 4.97e11
NT = {0: 128, 1: 128, 2: 128, 3: 128, 4: 128, 5: 256, 6: 512, 7: 512, 8: 1024, 9: 1024}
HT = {0: 512, 1: 512, 2: 512, 3: 512, 4: 512, 5: 2048, 6: 2719, 7: 4096, 8: 8192, 9: 16253}
LNT = {v: k for k, v in NT.items()}; LNT = {128: '7', 256: '8', 512: '9', 1024: '10'}


def load_dump(mat):
    with open(f'{DUMP}/{mat}.bin', 'rb') as f:
        n, _ = struct.unpack('<ii', f.read(8))
        a = [np.frombuffer(f.read(4 * n), dtype='<i4').copy() for _ in range(5)]
    d = dict(est=a[0], span=a[1], flop=a[2], bkid=a[3], a_len=a[4])
    z = np.load(f'{UDIR}/{mat}.npz')
    d.update(U=z['U'].astype(np.int64), maxbl=z['maxbl'].astype(np.int64), sum_m2=z['sum_m2'], max_m=z['max_m'].astype(np.int64))
    return d


def bin_sums(d, b):
    idx = np.nonzero(d['bkid'] == b)[0]
    cw = (d['span'][idx].astype(np.int64) + 31) >> 5
    return dict(rows=len(idx), F=int(d['flop'][idx].sum()), U=int(d['U'][idx].sum()), cw=int(cw.sum()),
                a_len=int(d['a_len'][idx].sum()), maxbl=int(d['maxbl'][idx].sum()),
                m2=int(d['sum_m2'][idx].sum()), max_m=int(d['max_m'][idx].sum()))


def load_k3():
    tab = collections.defaultdict(dict)
    for r in csv.DictReader(open(K3)):
        ker = r['kernel']; lnt = ker.split('<')[1].split(',')[0]; fam = 'bm2' if 'bm2' in ker else 'hh'
        tab[(r['mat'], r['arm'], fam, lnt)][r['metric']] = float(r['value'].replace(',', ''))
    return tab


def unit_fix(mat, T):
    """msc10848 的 gpu__time_duration 在 CSV 里标 ms,实为 µs(按 inst/peak-SM·s 一致性判定)。"""
    return T / 1e3 if mat == 'msc10848' else T


def table(mats=None, arms=('off', 'cm2')):
    k3 = load_k3(); out = []
    for mat in (mats or ['TSOPF_RS_b678_c2', 'bcsstk30', 'cfd2', 'msc10848', 's3dkq4m2']):
        if not os.path.exists(f'{UDIR}/{mat}.npz'):
            continue
        d = load_dump(mat)
        for b in sorted(set(d['bkid'].tolist())):
            if b not in NT:
                continue
            s = bin_sums(d, b)
            for arm in arms:
                fam = 'hh' if arm == 'off' else 'bm2'
                m = k3.get((mat, arm, fam, LNT[NT[b]]))
                if not m or m.get('launch__grid_size', 0) != s['rows']:
                    continue
                T = unit_fix(mat, m['gpu__time_duration.sum'])
                inst = m['smsp__inst_executed.sum']
                row = dict(mat=mat, arm=arm, bin=b, NT=NT[b], HT=HT[b], **s, T_ms=T, inst=inst,
                           SM=m['sm__throughput.avg.pct_of_peak_sustained_elapsed'],
                           L2=m['lts__throughput.avg.pct_of_peak_sustained_elapsed'],
                           wact=m.get('sm__warps_active.avg.pct_of_peak_sustained_active', float('nan')),
                           dram_mb=(m.get('dram__bytes_read.sum', 0) + m.get('dram__bytes_write.sum', 0)),
                           D_SM_ms=inst / P_I * 1e3, D_L2_ms=m['lts__throughput.avg.pct_of_peak_sustained_elapsed'] / 100 * T)
                out.append(row)
    return out


if __name__ == '__main__':
    rows = table()
    print(f"{'mat':<17}{'arm':<4}{'bin':>3}{'rows':>7}{'ΣF(M)':>8}{'ΣU(M)':>7}{'dup':>6}{'Σcw(k)':>8}{'HT':>6}{'inst/F':>7}{'inst/U':>8}{'T(ms)':>8}{'D_SM':>7}{'D_L2':>7}{'η=T/Dmax':>9}{'wact':>6}{'L2%/SM%':>8}")
    for r in sorted(rows, key=lambda r: (r['mat'], r['bin'], r['arm'])):
        dmax = max(r['D_SM_ms'], r['D_L2_ms'])
        print(f"{r['mat']:<17}{r['arm']:<4}{r['bin']:>3}{r['rows']:>7}{r['F']/1e6:>8.2f}{r['U']/1e6:>7.2f}{r['F']/max(r['U'],1):>6.1f}{r['cw']/1e3:>8.1f}{r['HT']:>6}"
              f"{r['inst']/max(r['F'],1):>7.2f}{r['inst']/max(r['U'],1):>8.1f}{r['T_ms']:>8.3f}{r['D_SM_ms']:>7.3f}{r['D_L2_ms']:>7.3f}{r['T_ms']/dmax:>9.2f}{r['wact']:>6.1f}{r['L2']/r['SM']:>8.2f}")
