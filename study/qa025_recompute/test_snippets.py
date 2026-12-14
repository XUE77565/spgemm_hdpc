"""test_snippets.py -- s2run.py 里几段不依赖 GPU 的代码,原样抄到这里单独试(不运行 s2run.py 本身)。
抄来的每一段先核对:文本在 s2run.py 里逐字出现。试的是:两个解析函数(对 (a) 场入库的原始 log)、
子进程随父进程退出、遗留进程的查法、臂序轮换。用 sleep 当子进程。
用法: python3 -I test_snippets.py <s2run.py> <repo 根> <s2a 原始 log 目录> <scratch 目录>
"""
import csv, ctypes, itertools, os, re, shutil, signal, subprocess, sys, time
drv, repo, raw, scr = sys.argv[1:5]
os.makedirs(os.path.join(scr, 'fakebin'), exist_ok=True)
TEXT = open(drv, encoding='utf-8').read()
SNIP = r'''
SUMMARY = re.compile(r"\[SCOPE2\] adaptive SUMMARY N=10 mean=([\d.]+) median=([\d.]+) "
                     r"min=([\d.]+) in_mean=([\d.]+) out_mean=([\d.]+) scan_mean=([\d.]+) "
                     r"call_mean=([\d.]+) C_nnz=(-?\d+)")
CFG = re.compile(r"\[SCOPE2\] cfg warmup=(\d+) bench=(\d+) build=(\w+)")
AVG = re.compile(r"Average SpGEMM time over (\d+) iters:\s*([\d.eE+-]+)\s*ms")
ITER = re.compile(r"^Iteration \d+ done", re.M)


def parse_ours(out):
    """返回 (读数或 None, 状态, 附加列)。"""
    if "[SCOPE2] NA non-square" in out:
        return None, "NA-non-square", {}
    c = CFG.search(out)
    if not c or c.groups() != ("10", "10", "release"):
        return None, "BADCFG", {}
    mt = SUMMARY.search(out)
    if not mt:
        return None, "NOPARSE", {}
    g = [float(x) for x in mt.groups()[:-1]] + [int(mt.groups()[-1])]
    if g[7] < 0:
        return None, "OVERFLOW", {}
    up = re.findall(r"uploads=(\d+)", out)
    return g[0], "", {"median": g[1], "call": g[6], "in": g[3], "out": g[4], "scan": g[5],
                      "uploads": max(int(u) for u in up) if up else "", "C_nnz": g[7]}


def parse_ocean(out):
    mo = AVG.search(out)
    n_iter = len(ITER.findall(out))
    if not mo:
        return None, "NOPROF", {"N": "", "iterlines": n_iter}
    if mo.group(1) != "10":
        return None, "BADN", {"N": mo.group(1), "iterlines": n_iter}
    return float(mo.group(2)), "", {"N": mo.group(1), "iterlines": n_iter}
'''
SNIP2 = r'''
def leftover(arms):
    """本用户名下的别的计时进程:exe 是某一臂的二进制,或是另一个计时驱动。"""
    bins = {os.path.realpath(spec["path"]) for spec in arms.values()}
    found = []
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == os.getpid():
            continue
        try:
            exe = os.readlink(f"/proc/{d}/exe")
            argv = open(f"/proc/{d}/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        if exe in bins:
            found.append(f"{d}:{exe}")
        elif os.path.basename(argv[0]).startswith(b"python") and any(os.path.basename(a) in DRIVER_NAMES for a in argv[1:]):
            found.append(f"{d}:" + b" ".join(argv).decode(errors="replace").strip())
    return found
'''
SNIP3 = r'''
def _pdeathsig():
    _LIBC.prctl(1, signal.SIGKILL)      # PR_SET_PDEATHSIG:驱动一死,子进程跟着死
'''
for name, sn in (('parse', SNIP), ('leftover', SNIP2), ('pdeathsig', SNIP3)):
    assert sn.strip('\n') in TEXT, f'snippet {name} is not verbatim in s2run.py'
assert 'DRIVER_NAMES = (b"s2run.py", b"s2bc_run.py", b"s2a_run.py", b"s2_variants40.py")' in TEXT
assert '_LIBC = ctypes.CDLL("libc.so.6", use_errno=True)' in TEXT
assert 'perms = [list(p) for p in itertools.permutations(base)] if card["rotate"] else [list(base)]' in TEXT
DRIVER_NAMES = (b"s2run.py", b"s2bc_run.py", b"s2a_run.py", b"s2_variants40.py")
_LIBC = ctypes.CDLL("libc.so.6", use_errno=True)
exec(SNIP); exec(SNIP2); exec(SNIP3)
res = []

# 1 我方臂的解析:(a) 的全部原始 log
A = {r['mat']: r for r in csv.DictReader(open(f'{repo}/compare/s2field/a_run1.csv'))}
bad = 0; n = 0
for m, r in A.items():
    vals = []
    for k in range(1, 6):
        p = os.path.join(raw, f'{m}.our.r{k}.log')
        if not os.path.exists(p):
            break
        v, st, info = parse_ours(open(p, errors='replace').read()); n += 1
        if v is None or st != '' or info['C_nnz'] != int(r['C_nnz']):
            bad += 1
        else:
            vals.append(v)
    med = sorted(vals)[len(vals) // 2] if vals else None
    if med is None or abs(med - float(r['our_mean'])) > 6e-5 or len(vals) not in (1, 5) or (vals[0] < 1.0) != (len(vals) == 5):
        bad += 1
res.append((f'parse_ours 对 (a) 的 {n} 份 log:读数、C_nnz、5 进程中位与 csv 相同', bad == 0))
res.append(('parse_ours:DBG 件 → BADCFG', parse_ours('[SCOPE2] cfg warmup=10 bench=10 build=DBG rows=1\n')[1] == 'BADCFG'))
res.append(('parse_ours:轮数不是 10+10 → BADCFG', parse_ours('[SCOPE2] cfg warmup=1 bench=1 build=release rows=1\n')[1] == 'BADCFG'))
res.append(('parse_ours:非方阵 → NA-non-square', parse_ours('[SCOPE2] cfg warmup=10 bench=10 build=release\n[SCOPE2] NA non-square 3 x 4\n')[1] == 'NA-non-square'))
res.append(('parse_ours:没有 SUMMARY → NOPARSE', parse_ours('[SCOPE2] cfg warmup=10 bench=10 build=release rows=1\n')[1] == 'NOPARSE'))
# 2 Ocean 臂的解析
bad = 0; n = 0
for m, r in A.items():
    v, st, info = parse_ocean(open(os.path.join(raw, f'{m}.ocn.log'), errors='replace').read()); n += 1
    if v is None or info['N'] != '10' or info['iterlines'] != 20:
        bad += 1
    elif float(r['ocn_ms']) >= 1.0 and abs(v / float(r['ocn_ms']) - 1) > 0.5e-4 / float(r['ocn_ms']) + 5e-6:
        bad += 1
res.append((f'parse_ocean 对 (a) 的 {n} 份 log:N=10、迭代行 20、单进程阵与 csv 相同', bad == 0))
res.append(('parse_ocean:over 1 iters → BADN', parse_ocean('Average SpGEMM time over 1 iters: 0.5 ms\n')[1] == 'BADN'))
res.append(('parse_ocean:没有 Average 行 → NOPROF', parse_ocean('hello\n')[1] == 'NOPROF'))
res.append(('parse_ocean:科学计数法', parse_ocean('Average SpGEMM time over 10 iters: 9.5e-05 ms\n')[0] == 9.5e-05))
# 3 遗留进程的查法
fake = os.path.join(scr, 'fakebin', 'sleep'); shutil.copy(os.path.realpath('/bin/sleep'), fake)   # 多合一的 coreutils 按 argv[0] 的名字分派,所以副本仍叫 sleep
arms = {'x': {'path': fake}}
res.append(('leftover:起跑前为空', leftover(arms) == []))
p = subprocess.Popen([fake, '30']); time.sleep(0.3)
lo = leftover(arms)
res.append(('leftover:查到 exe = 臂二进制的进程', len(lo) == 1 and lo[0].startswith(f'{p.pid}:')))
p.kill(); p.wait()
fd = os.path.join(scr, 's2a_run.py'); open(fd, 'w').write('import time\ntime.sleep(30)\n')
q = subprocess.Popen([sys.executable, '-I', fd]); time.sleep(0.5)
lo = leftover(arms)
res.append(('leftover:查到另一个驱动(python … s2a_run.py)', len(lo) == 1 and lo[0].startswith(f'{q.pid}:')))
w = subprocess.Popen(['bash', '-c', f'sleep 30; echo python3 {fd}']); time.sleep(0.3)
res.append(('leftover:命令行里只是提到驱动名的 shell 不算', len(leftover(arms)) == 1))
w.kill(); w.wait(); q.kill(); q.wait()
res.append(('leftover:杀掉后为空', leftover(arms) == []))
# 4 子进程随父进程退出
helper = os.path.join(scr, 'helper.py')
open(helper, 'w').write('import ctypes, signal, subprocess, sys, time\n_LIBC = ctypes.CDLL("libc.so.6", use_errno=True)\n'
                        + SNIP3 + '\nc = subprocess.Popen([sys.argv[1], "60"], preexec_fn=_pdeathsig)\nprint(c.pid, flush=True)\ntime.sleep(60)\n')
h = subprocess.Popen([sys.executable, '-I', helper, fake], stdout=subprocess.PIPE, text=True)
cpid = int(h.stdout.readline()); time.sleep(0.3)
alive_before = os.path.exists(f'/proc/{cpid}') and open(f'/proc/{cpid}/stat').read().split()[2] != 'Z'
h.send_signal(signal.SIGKILL); h.wait(); time.sleep(0.5)
gone = not os.path.exists(f'/proc/{cpid}') or open(f'/proc/{cpid}/stat').read().split()[2] == 'Z'
res.append(('父进程被 SIGKILL 后子进程随之退出', alive_before and gone))
h2 = subprocess.Popen([sys.executable, '-I', helper, fake], stdout=subprocess.PIPE, text=True)
cpid = int(h2.stdout.readline()); time.sleep(0.3)
h2.terminate(); h2.wait(); time.sleep(0.5)
res.append(('父进程被 SIGTERM 后子进程随之退出', not os.path.exists(f'/proc/{cpid}') or open(f'/proc/{cpid}/stat').read().split()[2] == 'Z'))
# 5 臂序轮换
base = ['old', 'new', 'ocn']; card = {'rotate': True}
perms = [list(p) for p in itertools.permutations(base)] if card["rotate"] else [list(base)]
first = [perms[i % len(perms)] for i in range(124)]
on = sum(1 for o in first if o.index('old') < o.index('new'))
pos = {a: [sum(1 for o in first if o.index(a) == k) for k in range(3)] for a in base}
res.append((f'臂序轮换:124 行里 old 在 new 之前 {on} 行;各臂各位置 {pos}', abs(on - 62) <= 2 and all(abs(x - 41) <= 2 for v in pos.values() for x in v)))
card = {'rotate': False}
perms = [list(p) for p in itertools.permutations(base)] if card["rotate"] else [list(base)]
res.append(('rotate=false:每行都按 order', perms == [base]))
for name, ok in res:
    print('TEST', 'PASS' if ok else 'FAIL', name)
sys.exit(0 if all(ok for _, ok in res) else 1)
