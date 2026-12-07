#!/usr/bin/env python3
"""n1_launches.py —— qa-025 N1:nsys rep → 逐发射时长 csv。

输入:/tmp/n1/sqlite/*.sqlite(ns1 相位 B,7 轮弃首)
输出:compare/batch437/n1_launches.csv(mat,arm,cyc,kidx,name,grid,block,dur_ns,start_ns,stream)
  kidx = 进程内按 start 排序的核序号(轮结构由分析侧按重复模式分段)。
用法:python3 -I tools/costmodel/n1_launches.py
"""
import glob, os, sqlite3, csv

OUT = 'compare/batch437/n1_launches.csv'

def one(f):
    b = os.path.basename(f)[:-7]           # mat.arm.cyc
    mat, arm, cyc = b.rsplit('.', 2)
    db = sqlite3.connect(f)
    strs = dict(db.execute('SELECT id, value FROM StringIds'))
    rows = []
    for st, en, sid, sn, gx, gy, bx, by, strm, sex, sst, sdy in db.execute(
            'SELECT start,end,shortName,shortName,gridX,gridY,blockX,blockY,streamId,'
            'sharedMemoryExecuted,staticSharedMemory,dynamicSharedMemory '
            'FROM CUPTI_ACTIVITY_KIND_KERNEL ORDER BY start'):
        rows.append((mat, arm, int(cyc), len(rows), strs.get(sn, str(sn)),
                     gx, bx, int(en) - int(st), int(st), strm,
                     -1 if sex is None else int(sex), -1 if sst is None else int(sst),
                     -1 if sdy is None else int(sdy)))
    db.close()
    return rows

def main():
    all_rows = []
    for f in sorted(glob.glob('/tmp/n1/sqlite/*.sqlite')):
        if '.rt_' in f:
            continue
        all_rows += one(f)
    with open(OUT, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['mat', 'arm', 'cyc', 'kidx', 'name', 'grid', 'block', 'dur_ns', 'start_ns', 'stream', 'smem_exec', 'smem_static', 'smem_dynamic'])
        w.writerows(all_rows)
    print(f'{len(all_rows)} 条发射记录 → {OUT}')

if __name__ == '__main__':
    main()
