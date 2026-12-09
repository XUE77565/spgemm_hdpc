#!/usr/bin/env python3
"""train_hi_fetch.py —— bin7–9 训练阵候选下载(qa-020 外部模型线索表;用户 11-30 批准语料扩建)。

来源:UF 老镜像 www.cise.ufl.edu/research/sparse/MM/<group>/<name>.tar.gz(同 tools/flex142_fetch.py)。
输出:data/train_hi/<name>.mtx(平铺,不进任何测试账目录)。
剔除(下载后):与 428(data/ocean/square、data/first100、reference/mats_428.csv)/ flex142 / train_disp 同名的;
  孪生:与任一测试阵 n 相同且 |nnz−nnz'|/nnz < 1% → 移入 data/train_hi/_excluded/(视同测试阵)。
GPU 筛选(bin7–9 且 flop/HT∈[0.5,10] 的行 ≥2000)另由 dump 做,不在本脚本。
用法:python3 -I tools/train_hi_fetch.py [--dry]
"""
import os, subprocess, sys, tarfile, tempfile, time, glob

REPO = os.path.expanduser('~/spgemm-challenge')
DEST = os.path.join(REPO, 'data/train_hi')
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0'
# (group, names) —— qa-020 §2 线索,凭记忆列的起点;是否在测试账由下面的自动剔除决定
CAND = [
    ('Chen', ['pkustk03', 'pkustk07', 'pkustk08', 'pkustk09', 'pkustk10']),
    ('TSOPF', ['TSOPF_FS_b162_c1', 'TSOPF_FS_b162_c2', 'TSOPF_FS_b162_c3', 'TSOPF_FS_b39_c1', 'TSOPF_FS_b39_c2', 'TSOPF_FS_b300_c1', 'TSOPF_FS_b300_c3']),
    ('Andrianov', ['net25', 'net75', 'net100', 'net125', 'net150', 'hangGlider_3', 'hangGlider_5']),
    ('Schenk_IBMNA', ['c-52', 'c-55', 'c-56', 'c-57', 'c-59', 'c-60', 'c-61', 'c-65', 'c-68', 'c-69', 'c-70', 'c-71', 'c-72', 'c-73']),
    ('DNVS', ['ship_001', 'thread', 'shipsec1', 'shipsec5', 'shipsec8', 'ship_003', 'trdheim', 'm_t1', 'x104', 'fullb', 'halfb']),
    ('Boeing', ['ct20stif', 'pct20stif', 'crystk02', 'crystk03', 'bcsstk36', 'bcsstk37', 'bcsstk39', 'nasasrb', 'msc23052']),
    ('GHS_psdef', ['crankseg_1', 'crankseg_2', 'bmw7st_1', 'bmwcra_1', 'hood', 'oilpan', 'vanbody', 's3dkt3m2', 's3dkq4m2', 's2dkq4m2', 's1dkq4m2', 'cont_300', 'af_shell10', 'fw_1000', 'windscreen']),
    ('Rothberg', ['gearbox', 'struct3', '3dtube']),
    ('INPRO', ['msdoor']),
    ('PARSEC', ['Ga10As10H30', 'Ga19As19H42', 'Ge87H76', 'Si34H36', 'Si87H76', 'SiO2', 'Ga7As7H30', 'Ga10As10H50']),
    ('ND', ['nd3k', 'nd6k', 'nd12k', 'nd24k']),
    ('Nvidia', ['nlpkkt80', 'nlpkkt120', 'nlpkkt160', 'nlpkkt200', 'nlpkkt240']),
    ('UM', ['jnlbrng1', 'prison2']),
]


def fetch(group, name):
    os.makedirs(DEST, exist_ok=True)
    out = os.path.join(DEST, name + '.mtx')
    if os.path.exists(out) and os.path.getsize(out) > 100:
        return 'skip'
    url = f'https://www.cise.ufl.edu/research/sparse/MM/{group}/{name}.tar.gz'
    with tempfile.TemporaryDirectory(dir=DEST) as tmp:
        arc = os.path.join(tmp, 'm.tar.gz')
        try:
            subprocess.run(['curl', '-s', '-L', '--max-time', '900', '-A', UA, '-o', arc, url], capture_output=True, timeout=920)
        except subprocess.TimeoutExpired:
            return 'TIMEOUT'
        if not os.path.exists(arc) or os.path.getsize(arc) < 100:
            return 'FAIL(404/空)'
        if open(arc, 'rb').read(2) != b'\x1f\x8b':
            return f'NOTGZ {os.path.getsize(arc)}B'
        with tarfile.open(arc) as t:
            m = [e for e in t.getmembers() if e.name.endswith(f'/{name}.mtx')]
            if not m:
                return 'NOMTX'
            with t.extractfile(m[0]) as s, open(out + '.part', 'wb') as d:
                while True:
                    b = s.read(1 << 20)
                    if not b:
                        break
                    d.write(b)
        os.rename(out + '.part', out)
    return f'ok {os.path.getsize(out)/1e6:.0f}MB'


def hdr(p):
    try:
        with open(p, 'rb') as f:
            line = f.readline()
            while line.startswith(b'%'):
                line = f.readline()
            r, c, nnz = map(int, line.split()[:3]); return r, nnz
    except Exception:
        return None


def exclude():
    """测试账同名 + 孪生剔除;返回保留/剔除清单。"""
    tests = {}
    for p in glob.glob(f'{REPO}/data/ocean/square/*.mtx') + glob.glob(f'{REPO}/data/first100/*.mtx') + glob.glob(f'{REPO}/data/flex142/**/*.mtx', recursive=True) + glob.glob(f'{REPO}/data/train_disp/*.mtx'):
        n = os.path.basename(p)[:-4]; h = hdr(p)
        if h: tests[n] = h
    if os.path.exists(f'{REPO}/reference/mats_428.csv'):
        import csv
        for r in csv.DictReader(open(f'{REPO}/reference/mats_428.csv')):
            tests.setdefault(r.get('mat', r.get('name', '')).strip(), None)
    exd = os.path.join(DEST, '_excluded'); os.makedirs(exd, exist_ok=True)
    keep, drop = [], []
    for p in sorted(glob.glob(f'{DEST}/*.mtx')):
        n = os.path.basename(p)[:-4]; h = hdr(p)
        if n in tests or h is None:
            drop.append((n, '测试账同名' if n in tests else '读头失败'))
        else:
            twin = [t for t, th in tests.items() if th and th[0] == h[0] and abs(th[1] - h[1]) <= 0.01 * max(h[1], 1)]
            if twin:
                drop.append((n, f'孪生 {twin[0]}(n={h[0]} nnz {h[1]} vs {tests[twin[0]][1]})'))
            else:
                keep.append((n, h))
    for n, why in drop:
        os.rename(os.path.join(DEST, n + '.mtx'), os.path.join(exd, n + '.mtx'))
    with open(os.path.join(DEST, 'README_exclusions.txt'), 'w') as f:
        f.write('# train_hi 剔除记录(测试账同名 / 孪生:n 同且 nnz 差 <1%)\n')
        for n, why in drop: f.write(f'{n}\t{why}\n')
        f.write(f'\n# 保留 {len(keep)}:\n' + '\n'.join(f'{n}\tn={h[0]} nnz={h[1]}' for n, h in keep) + '\n')
    return keep, drop


def main():
    dry = '--dry' in sys.argv
    todo = [(g, n) for g, ns in CAND for n in ns]
    print(f'候选 {len(todo)} 个 → {DEST}', flush=True)
    if dry:
        return
    for rd in range(2):
        fails = []
        for i, (g, n) in enumerate(todo):
            if os.path.exists(os.path.join(DEST, n + '.mtx')):
                continue
            st = fetch(g, n); print(f'  [{i+1}/{len(todo)}] {g}/{n}: {st}', flush=True)
            if not st.startswith('ok'):
                fails.append((g, n, st))
        if not fails:
            break
        print(f'round {rd+1} 失败 {len(fails)}:{fails[:8]}', flush=True)
    keep, drop = exclude()
    print(f'下载完成;剔除 {len(drop)}(见 README_exclusions.txt),保留 {len(keep)}', flush=True)
    print('TRAINHI_DONE', flush=True)


if __name__ == '__main__':
    main()
