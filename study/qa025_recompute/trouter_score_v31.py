#!/usr/bin/env python3
"""trouter_score_v31.py — v4 在 v3.1 上的 E(留一族,对三基线;外部模型 AUDIT 答请回)。
与 trouter_score_measured.py 同逻辑,数据源换 /tmp/v31col/rt(合成 v3.1 三臂 .rt)。
"Model picks the composition, measurement scores it" (our 答十 §三.3). Inputs, all committed:
  compare/batch437/n7_fit4.csv           N7 v4 coefficients (router's predictor)
  reference/n2hot/<mat>.{off,nogate,def}.1.rt.gz   hot-round row cycles of the three compositions
     off = all-hash (H), nogate = FX cap removed (M), def = current gate (G); sha fc0923aa.
T-hat (launch formula certified in N2, single stream) is evaluated on measured cycles for each arm;
the router's decision is recomputed from features exactly as in trouter_recheck.py."""
import csv, gzip, math, os, sys, statistics as st
repo = sys.argv[1]   # repo root
NSM, F0, T0, KAP = 114, 1.77, 1.8, 0.5
BH = {4: 14, 5: 6, 7: 3, 8: 2, 9: 1}; BM = {4: 16, 5: 8, 7: 4, 8: 2, 9: 2}
HT = {4: 512, 5: 2048, 7: 4096, 8: 8192, 9: 16253}; BMW = {4: 2048, 5: 2048, 7: 2048, 8: 4096, 9: 8192}
FX = {4: 371, 5: 371, 7: 131, 8: 131, 9: 131}
BUD = {b: ((HT[b] + 1) & ~1) + 2 * HT[b] + BMW[b] for b in HT}
MASK = (1 << 63) - 1
def that(n, sc, mx, B):
    if n <= 0: return 0.0
    if n <= NSM * B: return T0 + mx / F0 / 1e3
    return T0 + max(sc / (NSM * B) + KAP * mx, mx) / F0 / 1e3
def fits(span, b):
    cw = (span + 31) // 32
    return cw > 0 and ((2 * cw + (cw + 31) // 32 + 2) & ~1) <= BUD[b]
def load(p):
    out = {}
    op = gzip.open if p.endswith('.gz') else open
    with op(p, 'rt') as f:
        for line in f:
            q = line.split()
            if len(q) < 9: continue
            c = int(q[6]); bk = int(q[8])
            if bk in HT: out[int(q[0])] = (bk, int(q[2]), int(q[3]), int(q[4]), c >> 63, c & MASK)
    return out
coef = {}
for r in csv.DictReader(open(f'{repo}/compare/batch437/n7_fit4.csv')):
    coef[(int(r['bin']), r['kern'])] = (r['form'], [float(r[k]) for k in ('c0', 'c1', 'c2', 'c3')], float(r['smearing']))
def pred(cell, fl, sp, es):
    form, c, sm = coef[cell]; cw = (sp + 31) // 32
    if form == 'lin': return c[0] + c[1] * fl + c[2] * cw + c[3] * es
    return math.exp(c[0] + c[1] * math.log1p(fl) + c[2] * math.log(cw) + c[3] * math.log1p(es)) * sm
def arm_T(rows, b):
    """measured T-hat of one arm in bin b: two-pass launch (bit63 rows) + hash launch (rest)."""
    h = [r[5] for r in rows if r[0] == b and r[4] == 0]; m = [r[5] for r in rows if r[0] == b and r[4] == 1]
    return (that(len(h), sum(h), max(h), BH[b]) if h else 0.0) + (that(len(m), sum(m), max(m), BM[b]) if m else 0.0), len(h), len(m)
nh = '/tmp/v31col/rt'
mats = sorted(set(f.split('.')[0] for f in os.listdir(nh) if '.off.1.rt' in f))
tot = dict(G=0.0, R=0.0, O=0.0, H=0.0, M=0.0, P_G=0.0, P_R=0.0)
per = []; dec_tab = {}; rows_out = []
for m in mats:
    try:
        O = load(f'{nh}/{m}.off.1.rt'); N = load(f'{nh}/{m}.nogate.1.rt'); D = load(f'{nh}/{m}.def.1.rt')
    except FileNotFoundError:
        continue
    agg = {}
    for bk, fl, es, sp, tp, cyc in O.values():
        g, t = agg.get(bk, (0, 0)); agg[bk] = (g + (fl if sp > BMW[bk] * 32 else 0), t + fl)
    leg = {b for b, (g, t) in agg.items() if g > (64 << 20) or g * 100 > 5 * t}
    mt = dict(G=0.0, R=0.0, O=0.0, H=0.0, M=0.0, P_G=0.0, P_R=0.0)
    for b in BH:
        rb = [r for r in O.values() if r[0] == b]
        if not rb: continue
        if any(r[5] == 0 for r in rb): continue          # no cycles (dense etc.)
        ph = [pred((b, 'hash'), r[1], r[3], r[2]) for r in rb]
        pm = [pred((b, 'bm2'), r[1], r[3], r[2]) if r[3] > 0 else 0.0 for r in rb]
        el = [i for i, r in enumerate(rb) if fits(r[3], b) and b not in leg]; els = set(el)
        ne = [i for i in range(len(rb)) if i not in els]
        gm_ = [i for i in el if rb[i][1] * 100 <= FX[b] * HT[b]]; gms = set(gm_)
        gh_ = [i for i in range(len(rb)) if i not in gms]
        pTH = that(len(rb), sum(ph), max(ph), BH[b])
        pTM = (that(len(el), sum(pm[i] for i in el), max(pm[i] for i in el), BM[b]) if el else 0) + \
              (that(len(ne), sum(ph[i] for i in ne), max(ph[i] for i in ne), BH[b]) if ne else 0)
        if gm_ and gh_:
            pTG = that(len(gh_), sum(ph[i] for i in gh_), max(ph[i] for i in gh_), BH[b]) + that(len(gm_), sum(pm[i] for i in gm_), max(pm[i] for i in gm_), BM[b])
        elif gm_: pTG = that(len(gm_), sum(pm[i] for i in gm_), max(pm[i] for i in gm_), BM[b])
        else: pTG = pTH
        best, lab = min((pTH, 'H'), (pTM, 'M'), key=lambda x: x[0])
        d = lab if best < pTG * 0.999 else 'G'
        aH, _, _ = arm_T(O.values(), b); aM, mh, mm = arm_T(N.values(), b); aG, gh, gmn = arm_T(D.values(), b)
        act = dict(H=aH, M=aM, G=aG)
        orc = min(act, key=lambda k: (act[k], k != 'G'))
        mt['G'] += aG; mt['R'] += act[d]; mt['O'] += act[orc]; mt['H'] += aH; mt['M'] += aM
        mt['P_G'] += pTG; mt['P_R'] += best if d != 'G' else pTG
        dec_tab[(d, orc)] = dec_tab.get((d, orc), 0) + 1
        rows_out.append((m, b, len(rb), d, orc, pTH, pTM, pTG, aH, aM, aG))
    if mt['G'] > 0:
        per.append((m, mt)); [tot.__setitem__(k, tot[k] + v) for k, v in mt.items()]
gmf = lambda f: math.exp(st.mean(math.log(f(x[1])) for x in per))
print('mats scored %d, (mat,bin) cells %d' % (len(per), len(rows_out)))
print('predicted  router/gate  (model cycles):   GM %.4f   sum %.0f -> %.0f us' % (gmf(lambda t: t['P_R'] / t['P_G']), tot['P_G'], tot['P_R']))
print('measured   router/gate  (hot cycles):     GM %.4f   sum %.0f -> %.0f us' % (gmf(lambda t: t['R'] / t['G']), tot['G'], tot['R']))
print('measured   oracle/gate:                   GM %.4f   sum -> %.0f us' % (gmf(lambda t: t['O'] / t['G']), tot['O']))
print('measured   all-M(nogate)/gate:            GM %.4f   sum -> %.0f us' % (gmf(lambda t: t['M'] / t['G']), tot['M']))
print('measured   all-H(off)/gate:               GM %.4f   sum -> %.0f us' % (gmf(lambda t: t['H'] / t['G']), tot['H']))
print('decision x oracle (cells):', sorted(dec_tab.items()))
chg = [r for r in rows_out if r[3] != 'G']
print('changed cells %d: G->M %d, G->H %d' % (len(chg), sum(1 for r in chg if r[3] == 'M'), sum(1 for r in chg if r[3] == 'H')))
for lab in 'MH':
    s = [r for r in chg if r[3] == lab]
    act_i = {'H': 8, 'M': 9}[lab]
    better = sum(1 for r in s if r[act_i] < r[10] * 0.999); worse = sum(1 for r in s if r[act_i] > r[10] * 1.001)
    g_pred = sum(r[7] - (r[5] if lab == 'H' else r[6]) for r in s); g_act = sum(r[10] - r[act_i] for r in s)
    print('  G->%s: %d cells; measured better %d / worse %d / same %d; predicted gain %.0f us, measured gain %.0f us' % (lab, len(s), better, worse, len(s) - better - worse, g_pred, g_act))
print('worst changed cells by measured loss:')
for r in sorted(chg, key=lambda r: (r[8] if r[3] == 'H' else r[9]) - r[10], reverse=True)[:10]:
    a = r[8] if r[3] == 'H' else r[9]
    print('  %-10s b%d n=%5d dec %s oracle %s  pred H/M/G %.0f/%.0f/%.0f  meas H/M/G %.0f/%.0f/%.0f  loss %+.0f us' % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], a - r[10]))
print('best changed cells by measured gain:')
for r in sorted(chg, key=lambda r: (r[8] if r[3] == 'H' else r[9]) - r[10])[:8]:
    a = r[8] if r[3] == 'H' else r[9]
    print('  %-10s b%d n=%5d dec %s oracle %s  pred H/M/G %.0f/%.0f/%.0f  meas H/M/G %.0f/%.0f/%.0f  gain %+.0f us' % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], a - r[10]))
with open('/tmp/out_trouter_v31_cells.csv', 'w') as f:
    f.write('mat,bin,n,dec,oracle,pTH,pTM,pTG,aTH,aTM,aTG\n')
    for r in rows_out: f.write('%s,%d,%d,%s,%s,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n' % r)
