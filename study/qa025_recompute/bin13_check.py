#!/usr/bin/env python3
"""bin13_check.py -- diter / bin13:B 的解释(adaptive 预门把 DITER_MIN_FLOP 设成 999999999,v4 拟合门的 flop 地板永假;
bin13 只剩 K:3484 一臂 est > 16384 ∧ span <= 8·est)对 reference/r1、r1v2 的 off.1 件逐行核对。只读,流式,标准库。
用法:python3 -I bin13_check.py <repo>
"""
import sys, gzip, glob, os, collections
HASH_CAP = 16384
def ladder(e):
    t = (e * 150) // 100 if e <= 4096 else e
    ht, bi = 32, 0
    while ht < t and ht < HASH_CAP: ht <<= 1; bi += 1
    return bi
def v4(fl, e, sp, floor_tier, floor_out):
    tier = sp <= 14543
    ff, ef = (floor_tier, 1024) if tier else (floor_out, 2048)
    dup_ok = (fl < 4 * e) or ((fl >= HASH_CAP or e > HASH_CAP) and fl < 64 * e)
    return dup_ok and fl >= ff and e >= ef and 16 * fl >= sp and 16 * e >= sp
repo = sys.argv[1]
for sub in ('r1', 'r1v2'):
    c = collections.Counter(); bk13 = collections.Counter(); mx = 0; nm = 0
    for p in sorted(glob.glob(f'{repo}/reference/{sub}/*.off.1.rt.gz')):
        nm += 1
        try:
            with gzip.open(p, 'rt') as f:
                for ln in f:
                    a = ln.split()
                    if len(a) != 9: continue
                    fl, e, sp, bk = int(a[2]), int(a[3]), int(a[4]), int(a[8])
                    mx = max(mx, fl)
                    if bk == 13: bk13['est>CAP' if e > HASH_CAP else 'est<=CAP'] += 1
                    if e > HASH_CAP:
                        arm = sp <= 8 * e
                        c[('over', arm, bk)] += 1
                    elif e >= 172:
                        c['ladder_same' if ladder(e) == bk else 'ladder_diff'] += 1
                        c['v4_default'] += v4(fl, e, sp, 2048, 4096)
                        c['v4_pregate'] += v4(fl, e, sp, 999999999, 999999999)
        except EOFError:
            pass
    print(f'{sub}: {nm} 阵;最大 flop {mx}')
    print(f"   172 <= est <= 16384:梯 == bkid {c['ladder_same']},不同 {c['ladder_diff']};v4 门按默认地板(2048/4096)应进 13 的 {c['v4_default']} 行,按预门后的地板(999999999)应进 13 的 {c['v4_pregate']} 行")
    print('   est > 16384 的行,按 (span <= 8·est, bkid) 计数:', {f'{k[1]},{k[2]}': v for k, v in sorted(c.items(), key=str) if isinstance(k, tuple)})
    print('   bkid == 13 的行:', dict(bk13))
