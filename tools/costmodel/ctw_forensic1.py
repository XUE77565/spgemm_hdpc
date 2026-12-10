#!/usr/bin/env python3
"""ctw_forensic1.py —— 先数后写取证①:估计核(minhash)时长占比,从 n1 nsys sqlite 挖(零 GPU)。
靶:设计稿账面"估计趟 ~8.6%"是全账均值——这里出逐阵分布与人口结构。
做法:遍历 /tmp/n1/sqlite/*.sqlite,按 kernel 名分组(估计核 = minhash/est 类;哈希累加 = hash_heavy/bm2;
排序/紧缩 = csort/compact/sort 类),估核÷总 GPU 核时长。"""
import glob, os, sqlite3
import numpy as np

def kernel_shares(p):
    try:
        db = sqlite3.connect(p)
        rows = db.execute(
            "SELECT s.value, SUM(g.end-g.start) FROM CUPTI_ACTIVITY_KIND_KERNEL g "
            "JOIN StringIds s ON g.demangledName = s.id GROUP BY s.value").fetchall()
        db.close()
    except Exception:
        return None
    est = acc = sort_ = other = 0.0
    for name, dur in rows:
        n = name.lower()
        if 'mh' in n or 'minhash' in n or 'estimator' in n or 'sketch' in n:
            est += dur
        elif 'hash' in n or 'bm2' in n or 'merge' in n or 'dense' in n or 'diter' in n:
            acc += dur
        elif 'sort' in n or 'compact' in n or 'csort' in n or 'scan' in n or 'extract' in n:
            sort_ += dur
        else:
            other += dur
    tot = est + acc + sort_ + other
    return (est, acc, sort_, other, tot) if tot > 0 else None

rows = []
for p in sorted(glob.glob('/tmp/n1/sqlite/*.sqlite')):
    r = kernel_shares(p)
    if r:
        rows.append(dict(mat=os.path.basename(p).split('.')[0], est_us=r[0] / 1e3, tot_us=r[4] / 1e3,
                         est_pct=100 * r[0] / r[4], acc_pct=100 * r[1] / r[4],
                         sort_pct=100 * r[2] / r[4]))
e = np.array([r['est_pct'] for r in rows])
print(f'{len(rows)} 件 nsys(逐核时长):估计核占比 p10={np.percentile(e,10):.1f}% p50={np.percentile(e,50):.1f}% '
      f'p90={np.percentile(e,90):.1f}% max={e.max():.1f}%')
print(f'加权(按总时长):{100*sum(r["est_us"] for r in rows)/sum(r["tot_us"] for r in rows):.1f}%')
top = sorted(rows, key=lambda r: -r['est_pct'])[:8]
for r in top:
    print(f'  {r["mat"]:<14} 估核 {r["est_pct"]:>5.1f}%  累加 {r["acc_pct"]:>5.1f}%  排序紧缩 {r["sort_pct"]:>5.1f}%  总 {r["tot_us"]/1e3:.1f}ms')
import csv
with open('compare/batch437/ctw_est_share.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
