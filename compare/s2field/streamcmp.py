import sys
a_path, b_path = sys.argv[1], sys.argv[2]
fa, fb = open(a_path), open(b_path)
hdr_a = fa.readline(); hdr_b = fb.readline()
dim_a, dim_b = fa.readline(), fb.readline()
assert dim_a == dim_b, f"维度不同! {dim_a} vs {dim_b}"
nl = nc = 0; val_diff = 0; max_abs = 0.0; max_rel = 0.0
idx_diff = 0
for la, lb in zip(fa, fb):
    pa, pb = la.split(), lb.split()
    if pa[0] != pb[0] or pa[1] != pb[1]:
        idx_diff += 1
        if idx_diff <= 3: print(f"IDX_DIFF: {la.strip()} | {lb.strip()}")
        continue
    nl += 1
    va, vb = float(pa[2]), float(pb[2])
    if va != vb:
        val_diff += 1
        d = abs(va - vb); r = d / max(abs(va), 1e-300)
        if d > max_abs: max_abs = d
        if r > max_rel: max_rel = r
extra_a = sum(1 for _ in fa); extra_b = sum(1 for _ in fb)
print(f"L1索引差={idx_diff} (即集合/乱序错行) 行数={nl} 值差={val_diff} max_abs={max_abs:.3e} max_rel={max_rel:.3e} 尾差 a={extra_a} b={extra_b}")
print("VERDICT:", "PASS" if idx_diff == 0 and extra_a == extra_b == 0 and max_rel < 1e-9 else "FAIL")
