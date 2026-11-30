#!/usr/bin/env python3
"""reverify_fx371.py —— 路线②(FX=371 + FX2=131)+ HASH_LHT23=1(qa-019 第三批 §0,值级 8/8 PASS 后)的定向计时复验(判法照 qa-011;两臂各自对 def 不回归)。

臂(同一二进制,同一张卡,交错):
  off    = HH_BM2=0(哈希形态,值级对照臂)
  def    = 不设(现役默认:HH_CENSUS=1 HH_BM2=2 LAZY=2 FX=131)
  fx371  = HH_BM2_FX=371 HH_BM2_FX2=131(候选默认)
  lht23  = HASH_LHT23=1(qa-019 第三批 §0;名单加 F2/bcsstk17/c-64/TSOPF_RS_b678_c2/web-Google)
  aa     = 不设(与 def 同 env,A/A 认证臂)
名单 30 阵 = 原 17(11 个 FX=131 救回的输家 + pkustk12/net50/hangGlider_4/filter3D/cfd2/bcsstk30)
           + 外部模型点名 3(Zd_Jac3_db/bcsstk23/pkustk11)+ 预账新放 top10。
口径:compute-only(WARMUP_N=3 / USE_MEMPOOL=1 / MP_HOST_MB=8192 / D6EXP=0 / METHOD=adaptive),TOTAL(GPU) − h2d − d2h,同 confirm21。
轮:每阵 ROUNDS 轮,轮内四臂顺序逐轮旋转;每发记 load1 与 nnz。
判法(qa-011 写定):
  稳定阵(自己 aa/def 中位比在 ±5% 内):fx371/def 中位比 ≤ 1.02 → 不回归;≤ 1.00 → 赢;
  不稳阵(A/A 超 ±5%):fx371 的 min/Q1/Q3 对 def 同分位,比值依次 ≤ 1.02/1.02/1.05 → 不回归;
  全局:A/A 全体 GM 在 ±0.5% 内且非微级阵超 ±5% 的 ≤ 2% → 批次干净。
安静门(启动前 + 每轮):load1 ≤ 5、无非本用户 >50%CPU 进程、poller 无作业、所选卡无外来进程;破了记"吵段",判读时标注。
用法:python3 -I scripts/reverify_fx371.py [--dry]   (BIN 默认 ~/exp-runs/fx2_v2/code/spgemm_y1 = main@1d7f79e 构建)
"""
import csv, os, re, sys, subprocess, time, statistics, datetime, argparse

REPO = os.path.expanduser('~/spgemm-challenge')
BIN = '/tmp/mainwt/spgemm_fx'   # 修复件(main HEAD,含 f37b5d7 修复);原 spgemm_y1 带病,qa-021 后不再用于计时
OUT = os.path.join(REPO, 'compare/batch437/reverify_fx371.csv')
ROUNDS = 21
TOT = re.compile(r'TOTAL\(GPU\)\s+([\d.]+)')
H2D = re.compile(r'\[hash-prof\] h2d\s+([\d.]+)')
D2H = re.compile(r'\[hash-prof\] d2h\s+([\d.]+)')
M3_H = re.compile(r'\[mrg3-prof\] h2d\s+([\d.]+)')
M3_D = re.compile(r'\[mrg3-prof\] d2h\s+([\d.]+)')
NNZ = re.compile(r'nnz[^0-9]{0,20}(\d{6,})')
MATS = ['nd12k', 'nd24k', 'nemeth18', 'nemeth19', 'nemeth21', 'nemeth22', 'nemeth23', 'nemeth24', 'nemeth25', 'nemeth26', 'ramage02',
        'pkustk12', 'net50', 'hangGlider_4', 'filter3D', 'cfd2', 'bcsstk30',
        'Zd_Jac3_db', 'bcsstk23', 'pkustk11',
        'boneS01', 'af_0_k101', 'af_1_k101', 'windscreen', 'ML_Laplace', 't3dh_a', 't3dh', 'gearbox', 'shipsec8', 'consph',
        # qa-019 第三批 §0:HASH_LHT23=1 臂的点名牌单(值级 8/8 PASS 后的定向计时)
        'F2', 'bcsstk17', 'c-64', 'TSOPF_RS_b678_c2', 'web-Google']
ARMS = {'off': {'HH_BM2': '0'}, 'def': {}, 'fx371': {'HH_BM2_FX': '371', 'HH_BM2_FX2': '131'}, 'lht23': {'HASH_LHT23': '1'}, 'aa': {}}


def find_mtx(m):
    for sub in ('ocean/square', 'first100', 'flex142', 'train_disp', 'synth_disp'):
        p = f'{REPO}/data/{sub}/{m}.mtx'
        if os.path.exists(p):
            return p
    return None


def load1():
    return float(open('/proc/loadavg').read().split()[0])


def foreign_hot():
    out = subprocess.run("ps -eo user:20=,pcpu= | awk '$1!=\"xueyizhou\" && $2>50' | wc -l", shell=True, capture_output=True, text=True)
    return int(out.stdout.strip() or 0)


def poller_busy():
    base = os.path.expanduser('~/.exp-poller/state/jobs')
    for d in os.listdir(base) if os.path.isdir(base) else []:
        try:
            if open(f'{base}/{d}/state').read().strip() == 'running':
                return True
        except OSError:
            pass
    return False


def gpu_apps(gpu):
    uuid = subprocess.run(['nvidia-smi', '-i', str(gpu), '--query-gpu=uuid', '--format=csv,noheader'], capture_output=True, text=True).stdout.strip()
    out = subprocess.run(['nvidia-smi', '--query-compute-apps=gpu_uuid', '--format=csv,noheader'], capture_output=True, text=True).stdout
    return sum(1 for l in out.splitlines() if l.strip() == uuid)


def pick_gpu():
    for g in (0, 1):
        if gpu_apps(g) == 0:
            return g
    return None


def quiet(gpu):
    return load1() <= 5 and foreign_hot() == 0 and not poller_busy() and gpu_apps(gpu) == 0


def run_one(m, p, arm, gpu):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), WARMUP_N='3', USE_MEMPOOL='1', MP_HOST_MB='8192', D6EXP='0', METHOD='adaptive', **ARMS[arm])
    try:
        r = subprocess.run([BIN, p], capture_output=True, text=True, env=env, timeout=1500)
    except subprocess.TimeoutExpired:
        return None, None
    t = TOT.findall(r.stderr)
    if not t:
        return None, None
    h = H2D.findall(r.stderr); d = D2H.findall(r.stderr)
    h3 = M3_H.findall(r.stderr); d3 = M3_D.findall(r.stderr)
    hh = float(h[-1]) if h else (float(h3[-1]) if h3 else 0.0)
    dd = float(d[-1]) if d else (float(d3[-1]) if d3 else 0.0)
    nz = NNZ.search(r.stderr)
    return float(t[-1]) - hh - dd, (nz.group(1) if nz else '')


def judge(rows):
    """rows: {mat: {arm: [(ms, load1, nnz), ...]}} → 逐阵判决 + 全局。"""
    res = []; aa_all = []; aa_nonmicro_bad = 0; nonmicro = 0
    for m, arms in rows.items():
        def med(a): return statistics.median(x[0] for x in arms[a]) if arms[a] else float('nan')
        off, df, fx, aa = med('off'), med('def'), med('fx371'), med('aa')
        lh = med('lht23'); r_ld = lh / df if df else float('nan'); r_lo = lh / off if off else float('nan')
        aar = aa / df if df else float('nan')
        micro = min(off, df) < 1.0
        stable = abs(aar - 1) <= 0.05
        r_fd = fx / df if df else float('nan')
        r_fo = fx / off if off else float('nan')
        def qrule(arm):
            q = lambda a, f_: f_(x[0] for x in arms[a]) if arms[a] else float('nan')
            qs = [q(arm, f_) / q('def', f_) for f_ in (min, (lambda v: statistics.quantiles(v, n=4)[0]), (lambda v: statistics.quantiles(v, n=4)[2]))]
            return qs[0] <= 1.02 and qs[1] <= 1.02 and qs[2] <= 1.05, qs
        if stable:
            ok_f = r_fd <= 1.02; ok_l = r_ld <= 1.02
            rule = f'稳定(A/A {aar:.3f}) 中位 fx371/def={r_fd:.3f} lht23/def={r_ld:.3f} ≤1.02'
        else:
            ok_f, qs = qrule('fx371'); ok_l, qsl = qrule('lht23')
            rule = f'不稳(A/A {aar:.3f}) fx371 分位 {qs[0]:.3f}/{qs[1]:.3f}/{qs[2]:.3f};lht23 分位 {qsl[0]:.3f}/{qsl[1]:.3f}/{qsl[2]:.3f} ≤1.02/1.02/1.05'
        ok = ok_f and ok_l
        if not micro:
            nonmicro += 1; aa_nonmicro_bad += (abs(aar - 1) > 0.05)
        aa_all.append(aar)
        res.append(dict(mat=m, micro=micro, off=off, default=df, fx371=fx, lht23=lh, aa=aa, aa_ratio=aar, fx_def=r_fd, fx_off=r_fo, lht_def=r_ld, lht_off=r_lo, stable=stable, ok=ok, rule=rule))
    g = lambda v: statistics.geometric_mean(v) if v else float('nan')
    glob = dict(aa_gm=g(aa_all), nonmicro=nonmicro, nonmicro_bad=aa_nonmicro_bad,
                fx_def_gm=g([r['fx_def'] for r in res]), fx_off_gm=g([r['fx_off'] for r in res]),
                lht_def_gm=g([r['lht_def'] for r in res]), lht_off_gm=g([r['lht_off'] for r in res]), worst_ld=max(r['lht_def'] for r in res),
                n_ok=sum(r['ok'] for r in res), n=len(res),
                worst_fd=max(res, key=lambda r: r['fx_def'])['mat'] if res else '',
                worst_fd_v=max(r['fx_def'] for r in res) if res else float('nan'))
    clean = abs(glob['aa_gm'] - 1) <= 0.005 and (nonmicro == 0 or aa_nonmicro_bad / nonmicro <= 0.02)
    return res, glob, clean


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry', action='store_true'); ap.add_argument('--rounds', type=int, default=ROUNDS)
    a = ap.parse_args()
    gpu = pick_gpu()
    print(f'# reverify_fx371 {datetime.datetime.now():%m-%d %H:%M} BIN={BIN} 名单 {len(MATS)} 阵 × {a.rounds} 轮 × 4 臂')
    print(f'# 安静门: load1={load1():.2f} 外来>50%={foreign_hot()} poller忙={poller_busy()} 空卡={gpu}')
    if a.dry:
        return
    if gpu is None or not quiet(gpu):
        print('# 不安静或无空卡:不启动'); sys.exit(2)
    rows = {m: {arm: [] for arm in ARMS} for m in MATS}
    noisy_rounds = 0
    with open(OUT, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mat', 'round', 'arm', 'ms', 'load1', 'nnz'])
        for rd in range(a.rounds):
            if not quiet(gpu):
                noisy_rounds += 1; print(f'# 轮 {rd}: 不安静(load1={load1():.2f} 外来={foreign_hot()} poller={poller_busy()} 卡进程={gpu_apps(gpu)}),照跑但标吵段', flush=True)
            order = list(ARMS); k = rd % len(order); order = order[k:] + order[:k]
            for m in MATS:
                p = find_mtx(m)
                if not p:
                    continue
                for arm in order:
                    ms, nz = run_one(m, p, arm, gpu)
                    if ms is None:
                        print(f'# 失败 {m} {arm}', flush=True); continue
                    rows[m][arm].append((ms, load1(), nz)); w.writerow([m, rd, arm, f'{ms:.4f}', f'{load1():.2f}', nz])
            f.flush()
            print(f'# 轮 {rd+1}/{a.rounds} 完成 {datetime.datetime.now():%H:%M:%S} load1={load1():.2f}', flush=True)
    res, glob, clean = judge(rows)
    print(f"\n=== 判决(吵段轮数 {noisy_rounds}) ===")
    print(f"A/A 全体 GM={glob['aa_gm']:.4f}  非微级阵超±5%: {glob['nonmicro_bad']}/{glob['nonmicro']}  → 批次{'干净' if clean else '不干净'}")
    print(f"fx371/def GM={glob['fx_def_gm']:.4f}  fx371/off GM={glob['fx_off_gm']:.4f}  lht23/def GM={glob['lht_def_gm']:.4f}(最差 {glob['worst_ld']:.3f})  lht23/off GM={glob['lht_off_gm']:.4f}  两臂不回归阵 {glob['n_ok']}/{glob['n']}  fx 最差 {glob['worst_fd']} {glob['worst_fd_v']:.3f}")
    print(f"{'mat':<16}{'微':>3}{'off':>9}{'def':>9}{'fx371':>9}{'lht23':>9}{'A/A':>7}{'fx/def':>8}{'lh/def':>8}{'fx/off':>8}  判")
    for r in sorted(res, key=lambda r: -max(r['fx_def'], r['lht_def'])):
        print(f"{r['mat']:<16}{'微' if r['micro'] else ' ':>3}{r['off']:>9.3f}{r['default']:>9.3f}{r['fx371']:>9.3f}{r['lht23']:>9.3f}{r['aa_ratio']:>7.3f}{r['fx_def']:>8.3f}{r['lht_def']:>8.3f}{r['fx_off']:>8.3f}  {'绿' if r['ok'] else '红'} {r['rule']}")
    print('REVERIFY_DONE')


if __name__ == '__main__':
    main()
