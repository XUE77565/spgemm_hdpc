#!/usr/bin/env python3
"""n8fx_recheck.py -- qa-025 reply 18: independent recheck of B's N8 FX-cap paired timing (2744b80).
Reads committed files only; does not import or run any project program (n8_fx_judge.py, n2f4_judge.py, ...).
Usage: python3 -I n8fx_recheck.py <repo_root>      (about 1 s)
Sections: [0] N8 log headers  [1] reproduce n8_fx_pair.csv  [2] B's readings  [3] agreed rules (validity a<=0.03,
  N8-d win, +-2% tie band, single matrix >1.02, A/A, score-level phase sum)  [4] per-process detail (cavity25, controls)
  [5] the same matrices in n2f4  [6] control composition  [7] n2f4 regrouped by exact composition
  [8] n2f4 same-composition matrices as stand-in controls
Inputs:
  reference/n8fx/*.log                  (2744b80, 96 logs; 84 usable)
  compare/batch437/n8_fx_pair.csv       (B's table, to reproduce)
  reference/n2f4/*.p[12].log           (53c92f6, 4-stream reading, same binary; 324 logs)
  reference/n2hot/*.rt.gz               (exact composition: def vs nogate two-pass mark, row by row)
  compare/batch437/n2_judge.csv         (predicted ln(def/nogate), n2hot table, single stream; reproduced row by row in reply 16)
"""
import collections, csv, glob, gzip, math, os, re, statistics as st, sys

root = sys.argv[1]
N8, N2F4, NH, B437 = f'{root}/reference/n8fx', f'{root}/reference/n2f4', f'{root}/reference/n2hot', f'{root}/compare/batch437'
SPLIT = ['cavity10', 'cavity13', 'cavity14', 'cavity17', 'cavity20', 'cavity21', 'cavity24', 'cavity25', 'memplus',
         'bcsstk38', 'bcsstm36', 'G63', 'ex20', 'ex31', 'vibrobox', 'G58', 'graham1', 'meg4', 'circuit_3']
CTRL = ['af23560', 'crystm02', 'synv2_N2', 'synv2_N5', 'synv2_N3']
ARMS = ('def', 'nogate')
AVALID = 0.03          # reply 13 sec.2 item 3: a = |ln(p1/p2)| <= 0.03 -> the (matrix, arm) is valid
TIE = math.log(1.02)   # PLAYBOOK C: +-2% tie band
med = st.median


def parse(p):
    txt = open(p, errors='replace').read()
    head = txt.split('\n', 1)[0]
    acc = [float(x) for x in re.findall(r'\[hash-prof\] accumulate\s+([\d.]+) ms', txt)]
    tot = [float(x) for x in re.findall(r'\[hash-prof\] TOTAL\(GPU\)\s+([\d.]+) ms', txt)]
    h2d = [float(x) for x in re.findall(r'\[hash-prof\] h2d\s+([\d.]+) ms', txt)]
    d2h = [float(x) for x in re.findall(r'\[hash-prof\] d2h\s+([\d.]+) ms', txt)]
    kv = dict(re.findall(r'(\w+)=(\S*)', head))
    ext = re.search(r'ext=(.*?)N8FX|ext=(.*?)N2F4', head)
    ext = (ext.group(1) or ext.group(2) or '').strip() if ext else ''
    score = [t - a - b for t, a, b in zip(tot, h2d, d2h)] if len(tot) == len(h2d) == len(d2h) else []
    return dict(head=head, acc=acc, accw=med(acc[1:]) if len(acc) > 1 else None,
                scorew=med(score[1:]) if len(score) > 1 else None, load=float(kv.get('load1', 'nan')),
                T=kv.get('T', ''), sha=kv.get('SHA', ''), ext=ext, n=len(acc))


def real_ext(ext):
    """processes >50% CPU other than the `ps` that took the reading"""
    out = []
    for item in ext.split(';'):
        z = item.split()
        if len(z) >= 2 and z[1] != 'ps':
            out.append(f'{z[1]} {z[0]}')
    return out


def logs(d, m, arm):
    return [parse(f'{d}/{m}.{arm}.p{p}.log') if os.path.exists(f'{d}/{m}.{arm}.p{p}.log') else None for p in (1, 2)]


print('[0] N8 logs: header fields')
allp = sorted(glob.glob(f'{N8}/*.log'))
P = {os.path.basename(p)[:-4]: parse(p) for p in allp}
print(f'  files {len(P)}; SHA set {sorted(set(x["sha"] for x in P.values()))}')
use = {k: v for k, v in P.items() if v['n'] >= 2}
print(f'  usable (>=2 accumulate lines) {len(use)}; unusable: {sorted(k for k, v in P.items() if v["n"] < 2)}')
print(f'  accumulate lines per usable log: {sorted(set(v["n"] for v in use.values()))}')
ld = [v['load'] for v in use.values()]
print(f'  load1 over usable logs: min {min(ld):.2f}, median {med(ld):.2f}, max {max(ld):.2f}; '
      f'<=0.5: {sum(x <= 0.5 for x in ld)}, >2: {sum(x > 2 for x in ld)}')
ts = sorted(v['T'] for v in P.values())
print(f'  time span {ts[0]} .. {ts[-1]}')
print('  logs whose header shows a non-ps process >50% CPU at start:')
for k in sorted(P):
    r = real_ext(P[k]['ext'])
    if r:
        print(f'    {k:<24} load1 {P[k]["load"]:.2f}  {"; ".join(r)}')

print('\n[1] reproduce B table (n8_fx_pair.csv): per arm = mean of the two process medians (warm rounds, first dropped)')
B = {r['mat']: r for r in csv.DictReader(open(f'{B437}/n8_fx_pair.csv'))}
rows, maxdiff = {}, 0.0
for m in SPLIT + CTRL:
    L = {a: logs(N8, m, a) for a in ARMS}
    if any(x is None or x['accw'] is None for a in ARMS for x in L[a]):
        continue
    pm = {a: [x['accw'] for x in L[a]] for a in ARMS}
    a_ = {a: abs(math.log(pm[a][0] / pm[a][1])) for a in ARMS}
    mean2 = {a: sum(pm[a]) / 2 for a in ARMS}
    ln = math.log(mean2['nogate'] / mean2['def'])
    sc = {a: [x['scorew'] for x in L[a]] for a in ARMS}
    lnsc = math.log((sc['nogate'][0] + sc['nogate'][1]) / (sc['def'][0] + sc['def'][1]))
    lnp = [math.log(pm['nogate'][p] / pm['def'][p]) for p in (0, 1)]       # within-pass pairing
    rows[m] = dict(pm=pm, a=a_, ln=ln, lnsc=lnsc, lnp=lnp, mean2=mean2, L=L)
    if m in B:
        b = B[m]
        maxdiff = max(maxdiff, abs(round(mean2['def'], 4) - float(b['def_ms'])), abs(round(mean2['nogate'], 4) - float(b['nogate_ms'])),
                      abs(round(ln, 4) - float(b['ln'])), abs(round(max(a_.values()), 4) - float(b['aa'])))
print(f'  matrices with both arms x 2 processes: {len(rows)} (split {sum(m in SPLIT for m in rows)}, control {sum(m in CTRL for m in rows)})')
print(f'  rows in B csv {len(B)}; max |ours - B| over def_ms, nogate_ms, ln, aa: {maxdiff:.5f}')

S = [m for m in SPLIT if m in rows]
C = [m for m in CTRL if m in rows]
lnS = [rows[m]['ln'] for m in S]
print('\n[2] B readings')
print(f'  split: sign wins (ln<0) {sum(x < 0 for x in lnS)}/{len(S)}; ln median {med(lnS):+.4f}; range {min(lnS):+.3f}..{max(lnS):+.3f}')
for m in ('memplus', 'cavity13', 'cavity25'):
    print(f'    {m:<10} ln {rows[m]["ln"]:+.4f}  ratio nogate/def {math.exp(rows[m]["ln"]):.3f}  ({(math.exp(rows[m]["ln"]) - 1) * 100:+.1f}%)')
print(f'  controls run: {C}; ln {[round(rows[m]["ln"], 4) for m in C]}; ratio {[round(math.exp(rows[m]["ln"]), 3) for m in C]}')
print(f'  controls not run (read error in log): {[m for m in CTRL if m not in rows]}')

print('\n[3] the same readings under the agreed rules')
print('  per (matrix, arm) a = |ln(p1/p2)|, valid if <= 0.03 (reply 13 sec.2 items 3-5, N2 design = same 2 processes x WN=6)')
print(f'  {"mat":<10} {"a_def":>6} {"a_nog":>6} {"valid":>5} {"ln":>7} {"pass1":>7} {"pass2":>7} {"score_ln":>8} {"pred_ss":>7} {"tie2%":>6}')
pred = {}
for r in csv.DictReader(open(f'{B437}/n2_judge.csv')):
    if r['pair'] == 'def/nogate' and r['src'].startswith('n2hot'):
        pred[r['mat']] = float(r['ln_pred'])
valid_split, tally = [], collections.Counter()
for m in S + C:
    R = rows[m]
    v = all(x <= AVALID for x in R['a'].values())
    if m in S and v:
        valid_split.append(m)
    tie = 'win' if R['ln'] < -TIE else ('loss' if R['ln'] > TIE else 'tie')
    if m in S:
        tally[tie] += 1
    p = pred.get(m)
    print(f'  {m:<10} {R["a"]["def"]:6.3f} {R["a"]["nogate"]:6.3f} {"yes" if v else "NO":>5} {R["ln"]:+7.4f} {R["lnp"][0]:+7.4f} {R["lnp"][1]:+7.4f} '
          f'{R["lnsc"]:+8.4f} {("%+.4f" % -p) if p is not None else "  n/a":>7} {tie:>6}')
print(f'  split valid (both arms a<=0.03): {len(valid_split)}/{len(S)} = {len(valid_split)/len(S):.0%}; all of them ln<0: '
      f'{all(rows[m]["ln"] < 0 for m in valid_split)}; their ln range {min(rows[m]["ln"] for m in valid_split):+.3f}..{max(rows[m]["ln"] for m in valid_split):+.3f}')
print(f'  split invalid: {[m for m in S if m not in valid_split]}')
print(f'  split with +-2% tie band (PLAYBOOK C): {dict(tally)}')
csvwin = collections.Counter(B[m]['win'] for m in S)
print(f'  B csv own "win" column (beyond max A/A of the two arms): {dict(csvwin)}')
both_passes = sum(1 for m in S if rows[m]['lnp'][0] < 0 and rows[m]['lnp'][1] < 0)
print(f'  split matrices where nogate faster in BOTH passes separately: {both_passes}/{len(S)}; '
      f'disagree: {[m for m in S if (rows[m]["lnp"][0] < 0) != (rows[m]["lnp"][1] < 0)]}')
# N8-d (reply 4): win = same direction as predicted, magnitude >= half predicted, beyond A/A band
hw = [m for m in S if (m not in pred or -rows[m]['ln'] >= 0.5 * pred[m]) and -rows[m]['ln'] > max(rows[m]['a'].values())]
print(f'  N8-d win (direction + >= half of predicted single-stream ln + beyond A/A of the two arms): {len(hw)}/{len(S)}; '
      f'not: {[m for m in S if m not in hw]}; no prediction row in n2_judge.csv (half-test skipped): {[m for m in S if m not in pred]}')
print(f'  ... among the valid ones: {sum(m in hw for m in valid_split)}/{len(valid_split)}')
over = [m for m in S + C if math.exp(rows[m]['ln']) > 1.02]
print(f'  single matrix nogate/def > 1.02 (reply 4 N8-d "no single matrix > 1.02"): {[(m, round(math.exp(rows[m]["ln"]), 3)) for m in over]}')

aa = [math.log(rows[m]['pm'][a][0] / rows[m]['pm'][a][1]) for m in S + C for a in ARMS]
print(f'  A/A (same arm, p1/p2) over {len(aa)} (matrix, arm): GM {math.exp(sum(aa)/len(aa)):.4f}; |ln| median {med(map(abs, aa)):.4f}; '
      f'>0.05: {sum(abs(x) > 0.05 for x in aa)}; >0.03: {sum(abs(x) > 0.03 for x in aa)}')
lns = [rows[m]['lnsc'] for m in S]
print(f'  score-level (phase sum TOTAL-h2d-d2h, warm median) split: ln median {med(lns):+.4f}, range {min(lns):+.3f}..{max(lns):+.3f}; '
      f'controls {[round(rows[m]["lnsc"], 4) for m in C]}')

print('\n[4] cavity25 and the controls, per process (warm-round median, ms; load1; other processes)')
for m in ('cavity25', 'cavity13', 'cavity14') + tuple(C):
    for a in ARMS:
        for p, x in enumerate(rows[m]['L'][a], 1):
            print(f'  {m:<9} {a:<6} p{p}: acc {x["accw"]:.4f}  warm {x["acc"][1:]}  load1 {x["load"]:.2f}  {"; ".join(real_ext(x["ext"])) or "-"}')

print('\n[5] same 19 + 2 matrices in the 4-stream reading n2f4 (53c92f6, same binary, card per its header)')
print(f'  {"mat":<10} {"n2f4 def/nog":>12} {"N8 def/nog":>10} {"n2f4 a_def":>10} {"n2f4 a_nog":>10}')
agree = 0
for m in S + C:
    L = {a: logs(N2F4, m, a) for a in ARMS}
    if any(x is None or x['accw'] is None for a in ARMS for x in L[a]):
        print(f'  {m:<10} missing'); continue
    pm = {a: [x['accw'] for x in L[a]] for a in ARMS}
    r4 = (sum(pm['def']) / 2) / (sum(pm['nogate']) / 2)
    r8 = math.exp(-rows[m]['ln'])
    agree += (r4 > 1) == (r8 > 1)
    print(f'  {m:<10} {r4:12.3f} {r8:10.3f} {abs(math.log(pm["def"][0]/pm["def"][1])):10.3f} {abs(math.log(pm["nogate"][0]/pm["nogate"][1])):10.3f}')
print(f'  same direction in both runs: {agree}/{len(S) + len(C)}')
n2f4_heads = [parse(p) for p in glob.glob(f'{N2F4}/*.p[12].log')]
ext_c = collections.Counter()
for h in n2f4_heads:
    for e in real_ext(h['ext']):
        ext_c[e.split()[0]] += 1
ld4 = [h['load'] for h in n2f4_heads]
print(f'  n2f4 headers: {len(n2f4_heads)} logs, load1 {min(ld4):.2f}..{max(ld4):.2f} (>5: {sum(x > 5 for x in ld4)}); non-ps processes >50% CPU at start (count of logs): {dict(ext_c)}')
print(f'  n2f4 logs with a spgemm_c23 >50% CPU at start: {sum(any(e.startswith("spgemm_c23") for e in real_ext(h["ext"])) for h in n2f4_heads)}')

print('\n[6] controls: composition under def vs nogate in n2hot .rt (bit63 = row taken by the two-pass kernel)')
MASK = (1 << 63) - 1
def bits(p):
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            z = line.split()
            if len(z) >= 9:
                out.append((int(z[0]) if z[0].lstrip('-').isdigit() else None, int(z[6]) >> 63))
    return out
for m in ('af23560', 'crystm02', 'memplus', 'cavity25'):
    try:
        d, n = bits(f'{NH}/{m}.def.1.rt.gz'), bits(f'{NH}/{m}.nogate.1.rt.gz')
    except FileNotFoundError as e:
        print(f'  {m}: {e}'); continue
    diff = sum(1 for x, y in zip(d, n) if x[1] != y[1])
    print(f'  {m:<10} rows {len(d)}/{len(n)}; two-pass rows def {sum(x[1] for x in d)}, nogate {sum(x[1] for x in n)}; rows differing {diff}')

print('\n[7] n2f4 (sequence report 14) regrouped by exact composition: a matrix is split if any row differs in bit63 between n2hot def and nogate .rt')
grp = {}
for p in sorted(glob.glob(f'{NH}/*.def.1.rt.gz')):
    m = os.path.basename(p)[:-len('.def.1.rt.gz')]
    q = f'{NH}/{m}.nogate.1.rt.gz'
    if not os.path.exists(q):
        continue
    d, n = bits(p), bits(q)
    grp[m] = 'split' if (len(d) != len(n) or any(x[1] != y[1] for x, y in zip(d, n))) else 'same'
res = {'split': [], 'same': []}
inval = {'split': 0, 'same': 0}
for m, g in grp.items():
    L = {a: logs(N2F4, m, a) for a in ARMS}
    if any(x is None or x['accw'] is None for a in ARMS for x in L[a]):
        continue
    pm = {a: [x['accw'] for x in L[a]] for a in ARMS}
    res[g].append((m, math.log(sum(pm['def']) / sum(pm['nogate']))))
    inval[g] += any(abs(math.log(pm[a][0] / pm[a][1])) > AVALID for a in ARMS)
sp = sorted(m for m, _ in res['split'])
print(f'  n2hot pairs {len(grp)}; with n2f4 def+nogate x2: split {len(res["split"])}, same {len(res["same"])}')
print(f'  split set == the 19 used by B: {set(sp) == set(SPLIT)}; extra {sorted(set(sp) - set(SPLIT))}; missing {sorted(set(SPLIT) - set(sp))}')
v = [x for _, x in res['split']]
w = [x for _, x in res['same']]
print(f'  split: ln(def/nogate) median {med(v):+.4f}, range {min(v):+.3f}..{max(v):+.3f}, >0: {sum(x > 0 for x in v)}/{len(v)}; (matrix, arm) with a>0.03 in {inval["split"]} matrices')
print(f'  same : |ln| median {med(map(abs, w)):.4f}, ln median {med(w):+.4f}, range {min(w):+.3f}..{max(w):+.3f}; a>0.03 in {inval["same"]} matrices')

print('\n[8] n2f4 same-composition matrices as stand-in controls: how often identical code lands outside its own A/A band')
cnt = collections.Counter()
for m, g in grp.items():
    if g != 'same':
        continue
    L = {a: logs(N2F4, m, a) for a in ARMS}
    if any(x is None or x['accw'] is None for a in ARMS for x in L[a]):
        continue
    pm = {a: [x['accw'] for x in L[a]] for a in ARMS}
    aa_ = {a: abs(math.log(pm[a][0] / pm[a][1])) for a in ARMS}
    ln = math.log(sum(pm['nogate']) / sum(pm['def']))
    v = all(x <= AVALID for x in aa_.values())
    cnt['all'] += 1
    cnt['valid'] += v
    if v:
        cnt['valid_out_band_nogate_faster'] += ln < -max(aa_.values())
        cnt['valid_out_band_nogate_slower'] += ln > max(aa_.values())
        cnt['valid_ratio_gt_1.02'] += math.exp(ln) > 1.02
        cnt['valid_ratio_lt_0.98'] += math.exp(ln) < 0.98
print(f'  {dict(cnt)}')
