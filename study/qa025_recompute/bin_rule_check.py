#!/usr/bin/env python3
"""bin_rule_check.py -- est 表长梯(K:3236 tbl_target_rexp 默认形态 + K:3487 一段)对 .rt 第 9 列 bkid 的逐行核对。
梯:target = est*150//100 (est <= 4096) 否则 est;ht 从 32 翻倍到 >= target(封顶 16384);bin = 翻倍次数。
范围:reference/r1 与 reference/r1v2 每阵的 off.1 件里 172 <= est <= 16384 的行(bin4 以上的 SMEM 梯)。
另数一个量:照我们对 v4 diter 门(K:3466–3478,默认参数)的读法应进 BIN_DITER(13)而 bkid 仍在梯上的行数。
只读,流式。用法:python3 -I bin_rule_check.py <repo>
"""
import sys, gzip, glob, os, collections
HASH_CAP = 16384
def ladder(e):
    t = (e * 150) // 100 if e <= 4096 else e
    ht, bi = 32, 0
    while ht < t and ht < HASH_CAP:
        ht <<= 1; bi += 1
    return bi
def diter(fl, e, sp):
    tier = sp <= 14543
    ff, ef = (2048, 1024) if tier else (4096, 2048)
    dup_ok = (fl < 4 * e) or ((fl >= HASH_CAP or e > HASH_CAP) and fl < 64 * e)
    return dup_ok and fl >= ff and e >= ef and 16 * fl >= sp and 16 * e >= sp
repo = sys.argv[1]
for sub in ('r1', 'r1v2'):
    same = diff = dit = over = over13 = 0; nm = 0; bad = collections.Counter()
    for p in sorted(glob.glob(f'{repo}/reference/{sub}/*.off.1.rt.gz')):
        m = os.path.basename(p)[:-len('.off.1.rt.gz')]; nm += 1
        try:
            with gzip.open(p, 'rt') as f:
                for ln in f:
                    a = ln.split()
                    if len(a) != 9: continue
                    fl, e, sp, bk = int(a[2]), int(a[3]), int(a[4]), int(a[8])
                    if e < 172: continue
                    if e > HASH_CAP:
                        over += 1; over13 += (bk == 13); continue
                    if ladder(e) == bk:
                        same += 1; dit += diter(fl, e, sp)
                    else:
                        diff += 1; bad[(m, ladder(e), bk)] += 1
        except EOFError:
            pass
    print(f'{sub}: {nm} 阵; 172<=est<=16384 的行: 梯==bkid {same}, 不同 {diff}; 其中照 v4 diter 门读法应进 13 的 {dit} 行;'
          f' est>16384 的行 {over}, 其中 bkid=13 的 {over13}')
    for k, v in bad.most_common(10): print('   不同', k, v)
