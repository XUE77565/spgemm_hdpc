#!/usr/bin/env python3
"""mx_launches.py —— qa-025 MX:nsys rep → 逐发射时长 csv(照 n1_launches.py)。

输入:/tmp/mxnsys/sqlite/*.sqlite(三臂 × 两循环,WN=6 七轮弃首)
输出:compare/batch437/mx_launches.csv(mat,arm,cyc,kidx,name,grid,block,dur_ns,start_ns,stream)
用法:python3 -I tools/costmodel/mx_launches.py
"""
import glob, os, sqlite3, csv

OUT = 'compare/batch437/mx_launches.csv'


def one(f):
    b = os.path.basename(f)[:-7]           # mat.arm.cyc
    mat, arm, cyc = b.rsplit('.', 2)
    db = sqlite3.connect(f)
    strs = dict(db.execute('SELECT id, value FROM StringIds'))
    rows = []
    for st, en, sn, gx, bx, strm, sex, sst, sdy in db.execute(
            'SELECT start,end,shortName,gridX,blockX,streamId,'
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
    for f in sorted(glob.glob('/tmp/mxnsys/sqlite/*.sqlite')):
        all_rows += one(f)
    with open(OUT, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['mat', 'arm', 'cyc', 'kidx', 'name', 'grid', 'block', 'dur_ns', 'start_ns', 'stream', 'smem_exec', 'smem_static', 'smem_dynamic'])
        w.writerows(all_rows)
    print(f'{len(all_rows)} 条发射记录 → {OUT}')


if __name__ == '__main__':
    main()
