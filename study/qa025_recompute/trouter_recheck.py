#!/usr/bin/env python3
"""trouter_recheck.py — independent recomputation of the offline T-hat router table (t_router_v4.csv)
from committed inputs only: compare/batch437/n7_fit4.csv + reference/r1/*.off.1.rt.gz (+ m2 arm for actual bm2 cycles).
Also: launch-level error of N7 v4 on the real pool (sum/max of predicted vs measured row cycles -> T-hat).
No project program is run; .rt columns: 0 row,1 a_len,2 flop,3 est,4 span,6 cycles(bit63=two-pass),8 bkid."""
import csv, gzip, math, os, sys, statistics as st
repo = sys.argv[1]   # repo root
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}; BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BUD = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}
MASK = (1 << 63) - 1
def that(n, sc, mx, B):
    if n <= NSM * B: return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3
def fits(span, b):
    cw = (span + 31) // 32
    return cw > 0 and ((2 * cw + (cw + 31) // 32 + 2) & ~1) <= BUD[b]
def load(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6])
            out.append((int(q[0]), int(q[8]), int(q[2]), int(q[3]), int(q[4]), c >> 63, c & MASK))
    return out
coef = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/n7_fit4.csv')):
    coef[(int(r['bin']), r['kern'])] = (r['form'], [float(r[k]) for k in ('c0', 'c1', 'c2', 'c3')], float(r['smearing']))
def pred(cell, fl, sp, es):
    form, c, sm = coef[cell]; cw = (sp + 31) // 32
    if form == 'lin': return c[0] + c[1] * fl + c[2] * cw + c[3] * es
    return math.exp(c[0] + c[1] * math.log1p(fl) + c[2] * math.log(cw) + c[3] * math.log1p(es)) * sm
rt = f'{repo}/reference/r1'
dense = set(open(f'{rt}/dense13.txt').read().split())
mats = [l.strip() for l in open(f'{rt}/r1_mats.txt') if l.strip() and l.strip() not in dense]
ref = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/batch437/t_router_v4.csv'))}
res = []; nchg = {'M': 0, 'H': 0}; nagree = 0; tie_small = 0
launch_err = []   # (mat, bin, kern, n, ln(That_pred/That_act), ln(Sum_pred/Sum_act))
for m in mats:
    p = f'{rt}/{m}.off.1.rt.gz'
    if not os.path.exists(p): continue
    O = load(p)
    M2 = {}
    p2 = f'{rt}/{m}.m2.1.rt.gz'
    if os.path.exists(p2):
        for row in load(p2): M2[row[0]] = row
    agg = {}
    for _, bk, fl, es, sp, tp, cyc in O:
        if bk in HT:
            g, t = agg.get(bk, (0, 0)); agg[bk] = (g + (fl if sp > BMW[bk] * 32 else 0), t + fl)
    leg = {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}
    tg = tb = 0.0; chg = []
    for b in BH:
        rb = [r for r in O if r[1] == b]
        if not rb: continue
        ph = [pred((b, 'hash'), r[2], r[4], r[3]) for r in rb]
        pm = [pred((b, 'bm2'), r[2], r[4], r[3]) if r[4] > 0 else 0.0 for r in rb]
        el = [i for i, r in enumerate(rb) if fits(r[4], b) and b not in leg]
        els = set(el); ne = [i for i in range(len(rb)) if i not in els]
        gm_ = [i for i in el if rb[i][2] * 100 <= FX[b] * HT[b]]; gms = set(gm_)
        gh_ = [i for i in range(len(rb)) if i not in gms]
        TH = that(len(rb), sum(ph), max(ph), BH[b])
        TM = (that(len(el), sum(pm[i] for i in el), max(pm[i] for i in el), BM[b]) if el else 0) + \
             (that(len(ne), sum(ph[i] for i in ne), max(ph[i] for i in ne), BH[b]) if ne else 0)
        if gm_ and gh_:
            TG = that(len(gh_), sum(ph[i] for i in gh_), max(ph[i] for i in gh_), BH[b]) + \
                 that(len(gm_), sum(pm[i] for i in gm_), max(pm[i] for i in gm_), BM[b])
        elif gm_: TG = that(len(gm_), sum(pm[i] for i in gm_), max(pm[i] for i in gm_), BM[b])
        else: TG = TH
        best, lab = min((TH, 'H'), (TM, 'M'), key=lambda x: x[0])
        if best < TG * 0.999:
            nchg[lab] += 1; chg.append((b, lab, TG, best))
            if best > TG * 0.97: tie_small += 1
        else:
            nagree += 1; best = TG
        tg += TG; tb += best
        # launch-level model error on the real pool (in-sample w.r.t. coefficients): hash launch of the off arm
        act = [r[6] for r in rb]
        if all(a > 0 for a in act):
            Ta = that(len(rb), sum(act), max(act), BH[b])
            launch_err.append((m, b, 'hash', len(rb), math.log(TH / Ta), math.log(sum(ph) / sum(act))))
        # two-pass launch of the m2 arm: rows that carry bit63 there
        rows2 = [(M2[r[0]], pm[i]) for i, r in enumerate(rb) if r[0] in M2 and M2[r[0]][5] == 1 and M2[r[0]][6] > 0]
        if rows2:
            a2 = [x[0][6] for x in rows2]; p2_ = [x[1] for x in rows2]
            Ta = that(len(a2), sum(a2), max(a2), BM[b]); Tp = that(len(p2_), sum(p2_), max(p2_), BM[b])
            launch_err.append((m, b, 'bm2', len(a2), math.log(Tp / Ta), math.log(sum(p2_) / sum(a2))))
    ratio = tb / tg if tg > 0 else 1.0
    res.append((m, tg, tb, ratio, chg))
print('mats %d  agree bins %d  changed bins %d (G->M %d, G->H %d); changed with gain <3%%: %d' % (
    len(res), nagree, nchg['M'] + nchg['H'], nchg['M'], nchg['H'], tie_small))
gm = math.exp(st.mean(math.log(r[3]) for r in res))
print('GM(T_best/T_gate over mats) %.4f  median %.4f' % (gm, st.median(r[3] for r in res)))
# compare with B's csv
mis = 0
for m, tg, tb, ratio, chg in res:
    r = ref.get(m)
    if r is None: mis += 1; continue
    if abs(float(r['ratio']) - round(ratio, 4)) > 2e-4: mis += 1; print('  diff', m, r['ratio'], round(ratio, 4))
print('rows differing from t_router_v4.csv ratio (>2e-4): %d of %d (csv rows %d)' % (mis, len(res), len(ref)))
# where the predicted gain comes from
tot_gain = sum(r[1] - r[2] for r in res)
byM = sum(c[2] - c[3] for r in res for c in r[4] if c[1] == 'M'); byH = sum(c[2] - c[3] for r in res for c in r[4] if c[1] == 'H')
print('predicted launch-time gain: total %.0f us of gate total %.0f us; from G->M %.0f, from G->H %.0f' % (tot_gain, sum(r[1] for r in res), byM, byH))
print('top 8 mats by ratio:')
for m, tg, tb, ratio, chg in sorted(res, key=lambda x: x[3])[:8]:
    print('  %-12s %.3f  gate %.0f->%.0f us  %s' % (m, ratio, tg, tb, ';'.join('b%d:G->%s(%.0f->%.0f)' % c for c in chg)))
# launch-level error table
print('launch-level N7v4 error on the real pool (T-hat from predicted cycles vs T-hat from measured cycles):')
print('  cell        nL   |ln That| p50  p90   max    signed med   |ln Sum| p50')
cells = sorted(set((e[1], e[2]) for e in launch_err))
for b, k in cells:
    s = [e for e in launch_err if e[1] == b and e[2] == k]
    a = sorted(abs(e[4]) for e in s); sg = st.median(e[4] for e in s); a2 = sorted(abs(e[5]) for e in s)
    q = lambda v, p: v[min(len(v) - 1, int(round((len(v) - 1) * p)))]
    print('  bin%d %-4s %4d   %.3f  %.3f  %.3f   %+.3f       %.3f' % (b, k, len(s), q(a, .5), q(a, .9), a[-1], sg, q(a2, .5)))
with open('out_trouter_launch_err.csv', 'w') as f:
    f.write('mat,bin,kern,n,ln_That_pred_over_act,ln_Sum_pred_over_act\n')
    for e in launch_err: f.write('%s,%d,%s,%d,%.4f,%.4f\n' % e)
