"""k2_gate2_sorted.py -- 刀②开关打开一态的 dbg 行核对(门 2′):行的"多重集"相同,次序可以不同。
归一化与 gate2_classify.py 的四条相同(去行首时间戳、紧跟 ms 的数换成 #、min_margin= 的值换成 #、压空白),去掉 WRITE_MTX 的存盘行;
另去掉以 "[k2] " 开头的行(刀②的件在开关打开时自报开关的那一行,开关不设时不打);然后每个文件把行排序,逐行比。只读文本,只用标准库。
用法: python3 -I k2_gate2_sorted.py <开关不设的输出目录> <开关打开的输出目录>
终行: GATE2_SORTED files=N same_files=… DIFF_FILES=… MISSING=… MOVED_ONLY_ADAPT=…
  DIFF_FILES、MISSING 都是 0,退出码才是 0。MOVED_ONLY_ADAPT = 原次序不同、且去掉含 "[adapt]" 的行之后原次序相同的文件数(只作记录)。"""
import os, re, sys
TS = re.compile(r'^\[dbg\s+[\d.]+ ms\]\s?')
MS = re.compile(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?=\s*ms\b)')
MM = re.compile(r'min_margin=-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')
WS = re.compile(r'\s+')
def norm(path):
    out = []
    for l in open(path, errors='replace').read().splitlines():
        s = TS.sub('', l)
        if s.startswith('Saved') or s.startswith('[k2] '): continue
        out.append(WS.sub(' ', MM.sub('min_margin=#', MS.sub('#', s))).strip())
    return out
def main(a, b):
    fa = sorted(f for f in os.listdir(a) if os.path.isfile(os.path.join(a, f)))
    same = diff = miss = moved = 0
    for f in fa:
        pb = os.path.join(b, f)
        if not os.path.isfile(pb): miss += 1; print('MISSING', f); continue
        x, y = norm(os.path.join(a, f)), norm(pb)
        if sorted(x) == sorted(y):
            same += 1
            if x != y:
                xs = [l for l in x if '[adapt]' not in l]; ys = [l for l in y if '[adapt]' not in l]
                if xs == ys: moved += 1
                else: print('ORDER(非 [adapt] 行的次序也变了)', f)
        else:
            diff += 1
            sx, sy = sorted(x), sorted(y)
            only_a = [l for l in sx if l not in sy][:3]; only_b = [l for l in sy if l not in sx][:3]
            print('DIFF', f, '只在前者:', only_a, '只在后者:', only_b)
    miss += sum(1 for f in os.listdir(b) if f not in fa and os.path.isfile(os.path.join(b, f)))
    print('GATE2_SORTED files=%d same_files=%d DIFF_FILES=%d MISSING=%d MOVED_ONLY_ADAPT=%d' % (len(fa), same, diff, miss, moved))
    return 0 if diff == 0 and miss == 0 else 1
if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
