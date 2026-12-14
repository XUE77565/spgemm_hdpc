"""gate2_classify.py -- 第二道验收门(DBG 件的 dbg 行逐行比)里,归一化到底盖住了什么。只读文本,只用标准库。
用法: python3 -I gate2_classify.py <旧件的输出目录> <新件的输出目录>      两个目录里同名的文件一一对应(每阵一个)
逐文件、逐行比。一对不相同的行,按下面的次序归到第一个使两行相等的规则:
  T      去掉行首的 "[dbg <数> ms]" 时间戳
  MS     再把紧跟着 ms 的数换成 #(别的数一律不动:nnz、flop、桶数、dcap 都照比)
  MM     再把 "min_margin=<数>" 换成 "min_margin=#"(刀①b 预告的差异)
  WS     再把连续空白压成一个空格
  OTHER  还不相等(原样打出来)
比之前,两边各自去掉 WRITE_MTX 的存盘行(去时间戳后以 "Saved" 开头);去掉的行数两边不等也算 LINECOUNT_DIFF。
终行: GATE2_CLASSIFY files=N same=… T=… MS=… MM=… WS=… OTHER=… LINECOUNT_DIFF=… MISSING=…
OTHER、LINECOUNT_DIFF、MISSING 都是 0,退出码才是 0。
"""
import os, re, sys

TS = re.compile(r'^\[dbg\s+[\d.]+ ms\]\s?')
MS = re.compile(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?=\s*ms\b)')
MM = re.compile(r'min_margin=-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')
WS = re.compile(r'\s+')
STEPS = [('T', lambda s: TS.sub('', s)), ('MS', lambda s: MS.sub('#', s)),
         ('MM', lambda s: MM.sub('min_margin=#', s)), ('WS', lambda s: WS.sub(' ', s).strip())]


def load(path):
    lines = open(path, errors='replace').read().splitlines()
    kept = [l for l in lines if not TS.sub('', l).startswith('Saved')]
    return kept, len(lines) - len(kept)


def classify(a, b):
    if a == b:
        return 'same'
    for name, fn in STEPS:
        a, b = fn(a), fn(b)
        if a == b:
            return name
    return 'OTHER'


def main(old_dir, new_dir):
    tot = {k: 0 for k in ('same', 'T', 'MS', 'MM', 'WS', 'OTHER')}
    lc = missing = 0
    names = sorted(set(os.listdir(old_dir)) | set(os.listdir(new_dir)))
    for n in names:
        po, pn = os.path.join(old_dir, n), os.path.join(new_dir, n)
        if not (os.path.isfile(po) and os.path.isfile(pn)):
            missing += 1
            print(f'[{n}] MISSING 一边没有这个文件')
            continue
        (lo, so), (ln, sn) = load(po), load(pn)
        cnt = {k: 0 for k in tot}
        bad = len(lo) != len(ln) or so != sn
        for i, (a, b) in enumerate(zip(lo, ln)):
            c = classify(a, b)
            cnt[c] += 1
            if c == 'OTHER':
                print(f'[{n}:{i + 1}] OTHER\n  旧: {a}\n  新: {b}')
        for k in tot:
            tot[k] += cnt[k]
        lc += bad
        print(f'[{n}] 行数 {len(lo)}/{len(ln)} 存盘行 {so}/{sn} ' + ' '.join(f'{k}={cnt[k]}' for k in cnt) + (' LINECOUNT_DIFF' if bad else ''))
    print(f'GATE2_CLASSIFY files={len(names)} ' + ' '.join(f'{k}={tot[k]}' for k in tot) + f' LINECOUNT_DIFF={lc} MISSING={missing}')
    return 0 if (tot['OTHER'] == 0 and lc == 0 and missing == 0) else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
