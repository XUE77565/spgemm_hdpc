"""make_manifest.py -- qa-041 协议里"冻结件清单"的值:全部由 git 算出,不手抄。只调用 git,不运行任何项目程序。
在仓库根目录下跑:
  python3 -I study/qa025_recompute/make_manifest.py check dialog/qa-041-protocol.md     # 逐个值重算,看它在不在协议里
  python3 -I study/qa025_recompute/make_manifest.py build <模板> <输出>                   # 我方写协议时用:把 {{KEY}} 换成算出来的值
"""
import re, subprocess, sys


def git(*a, stdin=None):
    return subprocess.run(['git', *a], capture_output=True, text=True, check=True, input=stdin).stdout.strip()


def hobj(path):                       # 工作区里这个文件的 blob
    return git('hash-object', path)


def patch_id(path):
    return git('patch-id', '--stable', stdin=open(path, encoding='utf-8').read()).split()[0]


def values():
    v = {}
    v['OLD_SHA'] = re.search(r'OURS_SHA = "([0-9a-f]{64})"', open('scripts/s2a_run.py', encoding='utf-8').read()).group(1)
    first = open('compare/s2field/b_run_PARTIAL_driver.log', encoding='utf-8').readline()
    v['OCN_SHA'] = re.search(r'ocn_bin=\S+ sha=([0-9a-f]{64})', first).group(1)
    v['CFG_SHA'] = re.search(r'ocn_cfg=\S+ sha=([0-9a-f]{64})', first).group(1)
    assert re.search(r'ours_sha=([0-9a-f]{64})', first).group(1) == v['OLD_SHA']
    assert v['OCN_SHA'][:8] in git('log', '-1', '--format=%s', 'c1a5522')      # c1a5522 的说明里写的 8 位
    head = open('dialog/qa-041-tools.patch', encoding='utf-8').read().split('diff --git')[0]
    for key, name in (('S2RUN', 's2run.py'), ('S2JUDGE', 's2judge.py'), ('SUPP', 's2_valgate_supp.py')):
        v[key] = re.search(r'scripts/' + re.escape(name) + r'\s+([0-9a-f]{40})', head).group(1)
    v['S2RUN16'] = v['S2RUN'][:16]
    for key, path in (('L3DIAG', 'scripts/l3_diag.py'), ('VERIFY', 'scripts/verify_sorted_truth.py'),
                      ('CLOSE', 'scripts/s2_valgate_close.py'), ('CLOSETABLE', 'compare/s2valgate/close_table.csv'),
                      ('DEVLIST', 'dialog/qa-041-dev-list.csv'), ('FINALLIST', 'dialog/qa-041-final-list.csv'),
                      ('SMOKELIST', 'dialog/qa-041-smoke-list.csv'), ('TOOLS', 'dialog/qa-041-tools.patch'),
                      ('K1', 'dialog/qa-038-knife1-pool.patch'), ('K2', 'dialog/qa-038-knife1b-fix2.patch'),
                      ('K3', 'dialog/qa-038-knife1c-m3span.patch'), ('ALIST', 'compare/s2field/a_list.csv'),
                      ('BCLIST', 'compare/s2field/bc_list.csv'), ('ARUN1', 'compare/s2field/a_run1.csv'),
                      ('V40', 'compare/s2field/variants40.csv'), ('S2A', 'scripts/s2a_run.py'), ('S2BC', 'scripts/s2bc_run.py')):
        v[key] = hobj(path)
    v['OCNSTATS'] = git('rev-parse', 'HEAD:compare/batch437/ocn_stats')
    for key, path in (('K1PID', 'dialog/qa-038-knife1-pool.patch'), ('K2PID', 'dialog/qa-038-knife1b-fix2.patch'),
                      ('K3PID', 'dialog/qa-038-knife1c-m3span.patch'), ('PID_5PROC', 'dialog/qa-040-s2bc-5proc.patch')):
        v[key] = patch_id(path)
    assert git('patch-id', '--stable', stdin=git('show', '5e360af')).split()[0] == v['PID_5PROC']
    for key, path in (('KS1', 'include/mempool.h'), ('KS2', 'src/mempool.cu'), ('KS3', 'src/spgemm_kernel_hash.cu'),
                      ('KS4', 'src/spgemm_merge.cu')):
        v[key] = git('rev-parse', f'3250ab1:{path}')
    # 修订 2026-12-14b:初筛名单 L4、补丁 T2;s2judge.py 的现行 blob 改由 T2 的头部给出
    head2 = open('dialog/qa-041-screen.patch', encoding='utf-8').read().split('diff --git')[0]
    v['S2JUDGE2'] = re.search(r'scripts/s2judge\.py\s+([0-9a-f]{40})', head2).group(1)
    v['SCREENPATCH'] = hobj('dialog/qa-041-screen.patch')
    v['SCREENLIST'] = hobj('dialog/qa-041-screen-list.csv')
    # 修订 2026-12-24(qa-048):判法补丁 T3;s2judge.py 的现行 blob 改由 T3 的头部给出
    head3 = open('dialog/qa-048-judge-unstable.patch', encoding='utf-8').read().split('diff --git')[0]
    v['S2JUDGE3'] = re.search(r'scripts/s2judge\.py\s+([0-9a-f]{40})', head3).group(1)
    v['UNSTABLEPATCH'] = hobj('dialog/qa-048-judge-unstable.patch')
    return v


def main(argv):
    if len(argv) == 3 and argv[1] == 'check':
        text = open(argv[2], encoding='utf-8').read()
        v = values()
        bad = 0
        for k in sorted(v):
            ok = v[k] in text
            bad += not ok
            print(f'{"ok  " if ok else "BAD "} {k} {v[k]}')
        for name, key in (('scripts/s2run.py', 'S2RUN'), ('scripts/s2judge.py', 'S2JUDGE3'), ('scripts/s2_valgate_supp.py', 'SUPP')):
            try:                                  # 补丁应用之后,树里的文件也要是这个 blob
                got = hobj(name)
            except subprocess.CalledProcessError:
                print(f'--   {name} 还不在树里(补丁未应用)')
                continue
            ok = got == v[key]
            bad += not ok
            print(f'{"ok  " if ok else "BAD "} {name} 在树里的 blob {got}')
        print(f'MANIFEST_CHECK ok={len(v)} bad={bad}' if not bad else f'MANIFEST_CHECK bad={bad}')
        return 1 if bad else 0
    if len(argv) == 4 and argv[1] == 'build':
        v = values()
        v['HEAD'] = git('rev-parse', '--short', 'HEAD')
        text = open(argv[2], encoding='utf-8').read()
        for k, val in v.items():
            text = text.replace('{{' + k + '}}', val)
        left = re.findall(r'\{\{\w+\}\}', text)
        assert not left, left
        open(argv[3], 'w', encoding='utf-8').write(text)
        print(f'built {argv[3]}: {len(v)} values')
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
