# FREEZE-k9.md 的审法

这份文件写明怎样审 `compare/s2field/FREEZE-k9.md`。照它做，不需要再问我方。
它在 `qa-041-protocol.md` 的修订记录里有了哈希行才生效。生效之后要改，得有新的哈希行。
只管 k9。若照 2026-12-24 修订第三节退到 k8，这份不能套用，见第六节。

## 一、怎么审

1. 先把第二节要补的补齐，提交。
2. 在 main 的最新提交上，树干净，不在任何计时窗口里，跑第四节的脚本：

```text
A=compare/s2field/freeze_audit_k9; mkdir -p $A
sed -n '/^```bash$/,/^```$/p' dialog/qa-051-freeze-audit.md | grep -v '^```' > /tmp/freeze_audit.sh
bash /tmp/freeze_audit.sh > /tmp/freeze_audit.txt 2>&1; cp /tmp/freeze_audit.txt $A/audit.txt; tail -1 $A/audit.txt
```

3. 末行是 `FREEZE_AUDIT fail=0`，并且第五节的三条人工核对都写了结果，才算过。
4. 有一行 `FAIL`：不请批。补证据或改 `FREEZE-k9.md`，再从头跑一遍。不改这份文件，不改判据。
5. 过了：提交 `audit.txt`、`manual.md` 与 `hood.default.log`。再单独推一个提交，说明的首行是 `FREEZE-REQUEST k9`。请批之后 `FREEZE-k9.md`、`src/`、`include/`、`Makefile` 不再动；动了就重审、重新请批。

每一行输出的样子是 `编号 PASS|FAIL 名字 | 实际`，FAIL 的另带应有的值。

## 二、要先补的

| 要补的 | 放哪 | 要求 |
|---|---|---|
| 三个研究补丁从 main 上撤回 | main | 对 4e13f226、c16c1e2b、fc989ae8 依次做普通的 `git revert`；不改历史，分支 `sc-amortize` 不动 |
| dev12 全套 | `compare/s2field/` | 卡、`PREFLIGHT-dev12.md`、`dev12.csv`、`.log`、`.watch.log`、`dev12.judge.p-q0.txt`、`dev12.judge.p0-q0.txt`、`dev12.judge.p-p0.txt`、`dev12_rawlogs.tar.gz`、`POSTFLIGHT-dev12.md`。每份 judge 文件只放那一对 |
| 448 阵的真值表 | `compare/s2valgate/k9_full448.csv` | 448 行，表头见第三节 |
| 448 阵判的原样输出 | 打成一个包 | 每阵一份 `SUPP` 行或 verify_fast 的全文，nan、inf 的计数，转储的起止时刻 |
| 第 12 项 | `compare/s2field/k9_item12.csv` | 表头 `mat,k9_ms,k7_ms,ratio`，四行：gupta3、hangGlider_4、human_gene1、pattern1；各 3 进程中位 |
| 原始 log 归档包 | 路径你方定 | 写进 `FREEZE-k9.md` 的 `ARCHIVE` 行 |
| 你方四个值 | 审的当天由脚本重算 | 应与 `MANIFEST-B.md` 相同 |
| 默认态的 log | `compare/s2field/freeze_audit_k9/hood.default.log` | 见下 |
| 件的权限 | `~/spgemm-certified/spgemm_k9` | `chmod a-w` |
| 旧的小补 | `compare/s2field/` | `dev10.VOID`；`k9_gate2_classify.txt` 首行写两侧件的 sha256；`BUILD-k8.md` 引的两处文件入库，或者改成库里有的 |

默认态的 log 用要冻结的 release 件跑一次。环境就是计时驱动的基本环境，别的开关都不设：

```text
R=$PWD; K=$HOME/spgemm-certified/spgemm_k9; D=$(mktemp -d); cd $D
env -i PATH="$PATH" HOME="$HOME" LD_LIBRARY_PATH="$LD_LIBRARY_PATH" CUDA_VISIBLE_DEVICES=0 USE_MEMPOOL=1 MP_HOST_MB=8192 \
  D6EXP=0 SCOPE2=1 METHOD=adaptive $K <hood.mtx 的绝对路径> > out.txt 2> err.txt
{ sha256sum $K; cat err.txt out.txt; } > $R/compare/s2field/freeze_audit_k9/hood.default.log; cd $R
```

## 三、`FREEZE-k9.md` 里要有的固定行

七栏照旧。下面这些行单独成行、照这个写法，脚本才读得到：

```text
BUILD release <sha256> <源码 blob 40 位> <编译完成 YYYY-MM-DD HH:MM>
BUILD WM <sha256> <源码 blob 40 位> <编译完成>
BUILD DBGWM <sha256> <源码 blob 40 位> <编译完成>
FILE WM <盘上的绝对路径>
FILE DBGWM <盘上的绝对路径>
TRUTH448 pair=<阵数> verify_fast=<阵数> nan=0 inf=0
RAW448 <包的路径> <字节数> <sha256>
ARCHIVE <包的路径> <字节数> <sha256>
FINAL_B ["new","ocn","old"]
FINAL_C ["old","ocn","new"]
```

时刻都是你方时间。冻结证据里另外用过的件（例如单独的 DBG 件），各加一行 `BUILD`。

其余以 `- ` 开头的条目，每一条里都要有出处：入库文件的路径，或者 7 位以上的提交号。路径写全，从 `compare/`、`dialog/`、`scripts/`、`src/` 起，不用省略写法，不把两个路径连着写。

真值表的表头（一行，逐字相同；external_72 的真值表用同一个）：

```text
mat,tool,verdict,bin_sha256,n_dump,hdr_nnz,n_truth,n_S,n_extra,n_outside_S,n_missing,nonfinite_dump,nonfinite_truth,nonfinite_S,order_ok,nerr_present_max,nerr_missing_max,nerr_max,L1,L2,L3,NERR_MAX,dup_rows,printed_nnz,n_nan,n_inf,note
```

- `tool` 是 `pair` 或 `verify_fast`。`bin_sha256` 是转储所用 WM 件的 64 位值。
- `pair` 的阵：`n_dump` 到 `nerr_max` 照抄 `SUPP` 行，其余留空。
- `verify_fast` 的阵：填 `n_dump`、`n_truth`、`L1` 到 `n_inf`，其余留空。它判 `PASS(nerr)` 的，`verdict` 写 `PASS`，`L3` 与 `NERR_MAX` 照抄。
- `note` 里不写英文逗号。

## 四、脚本

它只读文件、算哈希，另外调用两个库里的脚本：`s2judge.py`（重判 dev12）与 `make_manifest.py`（C16）。

```bash
export TZ=Asia/Shanghai LC_ALL=C.UTF-8
nfail=0
ck() { if [ "$3" = "$4" ]; then echo "$1 PASS $2 | $3"; else echo "$1 FAIL $2 | 实际=$3 | 应为=$4"; nfail=$((nfail+1)); fi; }
has() { grep -qF -- "$2" "$1" 2>/dev/null && echo yes || echo no; }
sha() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }
S2=compare/s2field; VG=compare/s2valgate; F=$S2/FREEZE-k9.md; A=$S2/freeze_audit_k9
KC=1043bbb072015f505596fcd3237b8e8b3c534a1e
KB=5da65b56ec529302669fc9f79c71c24065ba3435
KS=efe2b3ced0d82d6b3051c45b9eca95b359a27108e1f0962365b9eec48b2bcb29
WMP=78e31beed4030bd584ab941752442e1ed46bfd9fbc250dcc9ebc8535570dfe6c
F=$S2/FREEZE-k9.md
WM=$(awk '$1=="BUILD"&&$2=="WM"{print $3}' $F); DW=$(awk '$1=="BUILD"&&$2=="DBGWM"{print $3}' $F)
WF=$(awk '$1=="FILE"&&$2=="WM"{print $3}' $F); DF=$(awk '$1=="FILE"&&$2=="DBGWM"{print $3}' $F)
nstr() { strings -a "$1" 2>/dev/null | grep -c -- "$2"; }
K9=$HOME/spgemm-certified/spgemm_k9; K=src/spgemm_kernel_hash.cu
git fetch -q origin
echo "# date=$(date '+%F %T %z') head=$(git rev-parse HEAD) audit=$(git hash-object dialog/qa-051-freeze-audit.md) freeze=$(git hash-object $F)"
ck A00 本文件的哈希在协议里 "$(has dialog/qa-041-protocol.md "$(git hash-object dialog/qa-051-freeze-audit.md)")" yes
ck A01 HEAD是main的最新提交 "$(git rev-parse HEAD)" "$(git rev-parse origin/main)"
ck A02 已跟踪的文件没有改动 "$(git status --porcelain --untracked-files=no | wc -l)" 0
# 件
ck B01 冻结提交的源码blob "$(git rev-parse $KC:$K)" $KB
ck B02 main的源码blob "$(git rev-parse HEAD:$K)" $KB
ck B03 其余源码与冻结提交相同 "$(git diff --name-only $KC HEAD -- src include Makefile | wc -l)" 0
ck B04 三个研究提交还在历史里 "$(for c in fc989ae8 c16c1e2b 4e13f226; do git merge-base --is-ancestor $c HEAD && echo y; done | wc -l)" 3
ck B05 分支还留着三刀 "$(git merge-base --is-ancestor b7968f72 origin/sc-amortize && echo yes)" yes
ck B06 整理三块的patch-id "$(for c in de26e19c d27f5a4d 1043bbb0; do git show $c | git patch-id --stable | cut -c1-8; done | tr '\n' ' ')" "25812a9f 3ef67a5a 039d7ec0 "
ck B07 release件的sha256 "$(sha $K9)" $KS
ck B08 release件没有写权限 "$(stat -c %A $K9 | grep -cx -- '-r.x[^w]*')" 1
ck B09 清单写着提交 "$(has $F $KC)" yes
ck B10 清单写着blob "$(has $F $KB)" yes
ck B11 清单的release行 "$(awk '$1=="BUILD"&&$2=="release"{print $3}' $F)" $KS
ck B12 清单的WM行是转储用的件 "$(printf '%s' "$WM" | grep -cE '^3ceffbfb9c293ad3c[0-9a-f]{47}$') $(sha "$WF")" "1 $WM"
ck B13 清单的DBGWM行 "$(printf '%s' "$DW" | grep -cE '^0363a763287324e3[0-9a-f]{48}$') $(sha "$DF")" "1 $DW"
ck B14 每个件都出自冻结的blob "$(awk -v b=$KB '$1=="BUILD"&&$4!=b' $F | wc -l)" 0
REV=$(git log -1 --format=%cd --date=format-local:'%Y-%m-%d %H:%M' -- $K)
ck B15 每个件编译时树是对的 "$(awk -v r="$REV" '$1=="BUILD"{t=$5" "$6; if (t !~ /^202[67]-[01][0-9]-[0-3][0-9] [0-9][0-9]:[0-9][0-9]$/ || t < "2026-12-23 00:00" || (t >= "2026-12-24 14:31" && t <= r)) n++} END{print n+0}' $F)" 0
ck B16 构建记录里有sha256 "$(has $S2/BUILD-k9.md $KS)" yes
ck B17 三个件里都没有k8与分支的开关 "$(for f in $K9 "$WF" "$DF"; do echo "$(nstr "$f" ESC128)$(nstr "$f" K5_EXACT)"; done | tr '\n' ' ')" "00 00 00 "
ck B18 三个件里都有k9的开关 "$(for f in $K9 "$WF" "$DF"; do [ "$(nstr "$f" K3_DVETO)" -gt 0 ] && echo y; done | wc -l)" 3
# 默认态
L=$A/hood.default.log
W=$(printf '%s\n' '[k2] CALL_ARENA=1' '[k2] DEVSCAN=1' '[k2] K3_DFRAC=50' '[k2] K3_DVETO=16' '[k2] K3_MID=1' '[k2] K4_TAIL=1' '[k2] TMPVAL_ZERO=0' '[mempool] MALLOC_ASYNC=ON(cudaMallocAsync + releaseThreshold=MAX)' '[mempool] device arena OFF (USE_DEV_POOL unset; compute-only 友好)' '[mempool] host pinned arena ready: 8192 MB (USE_MEMPOOL=ON)' | sort)
ck C01 默认态恰好十行指示行 "$(grep -hE '^\[(k2|mempool)\]' $L | sort | md5sum)" "$(echo "$W" | md5sum)"
ck C02 跑的是要冻结的件 "$(head -1 $L | cut -d' ' -f1)" $KS
ck C03 是release件 "$(grep -c '^\[SCOPE2\] cfg warmup=10 bench=10 build=release' $L)" 1
ck C04 清单写全十行 "$(echo "$W" | while IFS= read -r l; do has $F "$l"; done | grep -c yes)" 10
ck C05 清单写全九个逃生门 "$(for e in MALLOC_ASYNC=0 CALL_ARENA=0 DEVSCAN=0 TMPVAL_ZERO=1 K3_MID=0 K4_TAIL=0 K3_DVETO=0 K3_DFRAC=0 K3_RETRYCS=0; do has $F $e; done | grep -c yes)" 9
ck C06 四个旧开关源码不再读 "$(git grep -hE 'getenv\("(RETRY2|ESC64|ESC128|K4_CFT_MAX)"\)' $KC -- src include | wc -l)" 0
# 门
ck D01 三态关门表的终行 "$(tail -qn1 $VG/k9_close_def.log $VG/k9_close_on.log $VG/k9_close_poison.log | grep -cx 'VALGATE_CLOSE_DONE total=183 fail=0')" 3
ck D02 三态补充判的终行 "$(tail -qn1 $VG/k9_supp_def.log $VG/k9_supp_on.log $VG/k9_supp_poison.log | grep -cx 'VALGATE_SUPP_DONE expect=183 judged=183 pass=183')" 3
ck D03 六张表都是183行PASS "$(for t in def on poison; do awk -F, 'NR>1&&$5=="PASS"' $VG/k9_close_table_$t.csv | wc -l; awk -F, 'NR>1&&$3=="PASS"' $VG/k9_close_supp_$t.csv | wc -l; done | tr '\n' ' ')" "183 183 183 183 183 183 "
ck D04 电池比对的终行 "$(tail -1 $S2/k9_gate2_classify.txt | grep -c '^GATE2_CLASSIFY files=60 .* MM=0 .* OTHER=0 LINECOUNT_DIFF=0 MISSING=0$')" 1
ck D05 电池比对首行写了两侧的件 "$(head -1 $S2/k9_gate2_classify.txt | grep -oE '[0-9a-f]{64}' | sort -u | wc -l)" 2
ck D06 七阵重试段新旧相同 "$(for f in $S2/k9_gate2_retry/*.new.seg; do cmp -s $f ${f%.new.seg}.old.seg && echo y; done | wc -l)" 7
ck D07 四阵真值判 "$(for m in Si41Ge41H72 std1_Jac3 Zd_Jac2 crankseg_2; do grep -qF $WMP $VG/k9_pair/$m.txt && grep -x 'SUPP_VERDICT PASS' $VG/k9_pair/$m.txt; done | wc -l)" 4
# 448 阵对真值
T=$VG/k9_full448.csv
HD=mat,tool,verdict,bin_sha256,n_dump,hdr_nnz,n_truth,n_S,n_extra,n_outside_S,n_missing,nonfinite_dump,nonfinite_truth,nonfinite_S,order_ok,nerr_present_max,nerr_missing_max,nerr_max,L1,L2,L3,NERR_MAX,dup_rows,printed_nnz,n_nan,n_inf,note
ck E01 表头 "$(head -1 $T | tr -d '\r')" $HD
ck E02 成员就是终场名单 "$(tail -n +2 $T | cut -d, -f1 | sort | md5sum)" "$(tail -n +2 dialog/qa-041-final-list.csv | cut -d, -f1 | sort | md5sum)"
ck E03 判据都成立的行数 "$(awk -F, -v w=$WM 'NR>1&&NF==27&&$3=="PASS"&&$4==w{ if ($2=="pair" && $12=="0"&&$13=="0"&&$14=="0"&&$15=="1"&&$18 ~ /^[0-9]/&&$18+0<=1e-10) n++; if ($2=="verify_fast" && $19=="0"&&$20=="0"&&$23=="0"&&$25=="0"&&$26=="0"&&$5!=""&&$5==$24&&($21=="0"||($21 ~ /^[0-9]+$/&&$22 ~ /^[0-9]/&&$22+0<=1e-10))) n++ } END{print n+0}' $T)" 448
ck E04 条目数与cal448逐阵相同 "$(awk -F, 'NR==FNR{if(FNR==1){for(i=1;i<=NF;i++){if($i=="mat")m=i;if($i=="k7_C_nnz")c=i}}else a[$m]=$c;next} FNR>1&&a[$1]!=""&&a[$1]==$5{n++} END{print n+0}' $S2/cal448.csv $T)" 448
ck E05 清单写的分工与表相同 "$(grep '^TRUTH448 ' $F)" "TRUTH448 pair=$(awk -F, '$2=="pair"' $T | wc -l) verify_fast=$(awk -F, '$2=="verify_fast"' $T | wc -l) nan=0 inf=0"
pack() { set -- $(grep "^$1 " $F); p=${2/#\~/$HOME}; [ -s "$p" ] && [ "$(stat -c %s "$p")" = "$3" ] && [ "$(sha "$p")" = "$4" ] && tar tf "$p" > /dev/null 2>&1 && echo ok || echo bad; }
ck E06 原样输出的包 "$(pack RAW448)" ok
# 计时链
ck G01 dev12的文件齐 "$(for f in cards/dev12.json PREFLIGHT-dev12.md dev12.csv dev12.log dev12.watch.log dev12.judge.p-q0.txt dev12.judge.p0-q0.txt dev12.judge.p-p0.txt dev12_rawlogs.tar.gz POSTFLIGHT-dev12.md; do git cat-file -e HEAD:$S2/$f 2>/dev/null && echo y; done | wc -l)" 10
ck G02 dev12的卡只换了run_id "$(python3 -I -c "import json; a=json.load(open('$S2/cards/dev10.json')); b=json.load(open('$S2/cards/dev12.json')); print(a.pop('run_id'), b.pop('run_id'), a==b)")" "dev10 dev12 True"
ck G03 一次起跑跑到头 "$(grep -c '^# S2RUN meta' $S2/dev12.log) $(tail -1 $S2/dev12.log | grep -c '^S2RUN_DONE run_id=dev12 .*rows=130 .*leftover=(empty)')" "1 1"
P=$(git log --diff-filter=A --format=%ct -- $S2/PREFLIGHT-dev12.md | tail -1); ST=$(date -d "$(head -1 $S2/dev12.log | sed -n 's/.* start=\([0-9-]* [0-9:]* [+0-9]*\) .*/\1/p')" +%s)
ck G04 PREFLIGHT先于起跑入库 "$([ -n "$P" ] && [ "$P" -lt "$ST" ] && echo yes || echo no)" yes
ck G05 窗口里没有别的活 "$(wc -l < $S2/dev12.watch.log | awk '{print ($1>0)}') $(grep -vc 'other=0$' $S2/dev12.watch.log)" "1 0"
python3 -I scripts/s2judge.py check $S2/dev12.csv dialog/qa-041-dev-list.csv > /tmp/fa_check.txt; ck G06 记录检查 "$? $(grep -c ': FAIL' /tmp/fa_check.txt)" "0 0"
for p in "p q0" "p0 q0" "p p0"; do set -- $p; python3 -I scripts/s2judge.py dev $S2/dev12.csv dialog/qa-041-dev-list.csv $1 $2 > /tmp/fa_$1-$2.txt
  ck G07.$1-$2 判NODIFF或ADOPT "$(grep -cE "^DECISION $1/$2: (NODIFF|ADOPT) " /tmp/fa_$1-$2.txt)" 1
  ck G08.$1-$2 重判与入库的相同 "$(grep '^DECISION' /tmp/fa_$1-$2.txt)" "$(grep "^DECISION $1/$2:" $S2/dev12.judge.$1-$2.txt)"; done
ck G09 整理三块在0.3-1带没有变慢 "$(grep '^DECISION p/p0:' /tmp/fa_p-p0.txt | grep -c "'0.3-1'")" 0
ck G10 五次采纳的判词都在 "$(grep -hE '^DECISION (on/k|k4/p|m1/p|t1/p|cb/p): ADOPT' $S2/dev1.judge.txt $S2/dev4.judge.k4p.txt $S2/dev5.judge.m1p.txt $S2/dev6.judge.t1p.txt $S2/dev8.judge.cb-p.txt | wc -l)" 5
ck G11 终场b的登记值 "$(grep -c 'GM=0.9089  (0.8584,0.9624)' $S2/dev8.judge.cb-p.txt)" 1
ck G12 第12项四阵都不超过1.10 "$(awk -F, 'NR==1{ok=($0=="mat,k9_ms,k7_ms,ratio")} NR>1&&ok&&$1 ~ /^(gupta3|hangGlider_4|human_gene1|pattern1)$/&&$2>0&&$3>0&&$2/$3<=1.10&&!s[$1]++{n++} END{print n+0}' $S2/k9_item12.csv)" 4
# 清单的写法
ck H01 没有待填待跑 "$(grep -cE '待填|待跑|待定' $F)" 0
ck H02 不拿main当冻结件的名字 "$(grep -ciE 'main 分支|main分支' $F)" 0
ck H03 每条都有出处 "$(awk 'function e(){if(b!=""&&b !~ /(compare|dialog|scripts|src)\/[A-Za-z0-9_]/&&b !~ /[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]/)n++; b=""} /^- /{e();b=$0;next} /^#|^$/{e();next} b!=""{b=b" "$0} END{e();print n+0}' $F)" 0
ck H04 清单与BUILD-k8引的文件都在 "$(grep -ohE '(compare|dialog|scripts|src)/[A-Za-z0-9_./*-]*[A-Za-z0-9*/]' $F $S2/BUILD-k8.md | sort -u | while IFS= read -r p; do ls -d $p > /dev/null 2>&1 || echo "$p"; done | tr '\n' ' ')" ""
ck H05 终场两张卡的臂序 "$(grep -cxE 'FINAL_B \["new","ocn","old"\]|FINAL_C \["old","ocn","new"\]' $F)" 2
ck H06 dev10已标作废 "$([ -s $S2/dev10.VOID ] && echo yes || echo no)" yes
# 归档与终场要用的件
ck J01 原始log包 "$(pack ARCHIVE)" ok
B="$HOME/spgemm-certified/spgemm_s2cand $HOME/spgemm-certified/spgemm_ocean_upstream $HOME/spgemm-certified/ocean_bench_upstream.json /home/xueyizhou/spgemm-challenge/ocean/convert"
sha256sum $B; stat -c '%a %y %n' $B
ck J02 你方四个值 "$(sha256sum $B | cut -d' ' -f1 | tr '\n' ' ')" "$(grep -oE '^[0-9a-f]{64}' $S2/MANIFEST-B.md | head -4 | tr '\n' ' ')"
ck J03 驱动判法名单的blob "$(git hash-object scripts/s2run.py scripts/s2judge.py dialog/qa-041-final-list.csv | tr '\n' ' ')" "752e296ecbebf41344c8f5c7a2818e5c2b3e4323 f48996ab322093168204e05b38d391139648bb59 016498eb5b3efa2864fa64ea5ad9fd1410790835 "
ck J04 清单核对 "$(python3 -I study/qa025_recompute/make_manifest.py check dialog/qa-041-protocol.md | tail -1 | grep -c '^MANIFEST_CHECK ok=.* bad=0$')" 1
echo "FREEZE_AUDIT fail=$nfail"
```

**哪一栏由哪几条管。** 命令与应有的值都在上面的脚本里；实际与应有相同是过，不同就是不过，没有中间档。

| `FREEZE-k9.md` 的栏 | 编号 | 要什么出处 |
|---|---|---|
| 1 件 | B01–B18 | git 里的提交与 blob；盘上的件；`BUILD-k9.md` |
| 2 默认态 | C01–C06 | `hood.default.log`；冻结提交的源码 |
| 3 门 | D01–D07 | `k9_close_*`、`k9_supp_*` 的 log 与表；`k9_gate2_classify.txt`；`k9_gate2_retry/`；`k9_pair/` |
| 4 正确性验证范围 | D01–D03、D07、E01–E06 | 三态 183 的表；`k9_full448.csv` 与原样输出的包 |
| 5 计时链 | G01–G12 | dev1、4、5、6、8 的 judge；dev12 全套；`k9_item12.csv` |
| 6 已知事项 | H03、第五节第 2 条 | 每条自带出处 |
| 7 归档与终场 | H05、J01–J04 | 归档包；`MANIFEST-B.md`；协议的清单 |
| 写法 | A00–A02、H01、H02、H04、H06 | 清单自己 |

G10 里 `on/k` 那一条在 `dev1.judge.txt`，是 MALLOC_ASYNC 翻默认的依据，现在的清单没有写出处。

## 五、三条人工核对

写进 `compare/s2field/freeze_audit_k9/manual.md`，每条写"过"或"不过"，加依据。

1. **件是从对的源码编的。** 你方写一句确认：release、WM、DBG、DBGWM 各件都由 blob 5da65b56 的源码编出；12-24 14:31（你方时间）之后，没有一个冻结用的件是从改过的树编的。同时写明 WM 件为什么有两个：四阵真值（`k9_pair/`）用的是 78e31bee，448 阵用的是 3ceffbfb；DBGWM 也有两个（76f3642b、0363a763）。各写编译时刻与命令。过的条件：确认写了，四个都由 5da65b56 编出。
2. **已知事项写全。** 清单第 6 栏至少有这六条，各带出处：同件两跑的值不逐位相同，结构相同，已知的阵列名；3–10 带；dev9 与 dev12 的 0.3–1 带；qa-046 的两块不在冻结件里；12-23 午后那一轮门作废；大阵一节的两组选阵。少一条就是不过。
3. **448 阵转储的起止。** 写出起止时刻，与 `JOBLOG.md` 的各行对一遍。有交叠照实写，不算不过：这一遍判的是输出的值，不读时间。没写起止才是不过。

## 六、什么情形不能用这份

- dev12 的 G07 或 G09 不过：k9 不请批。`p0 q0` 判 ADOPT 不算不过：它只说明 k8 没有变慢。照 2026-12-24 修订第三节办，并立刻告诉我方。k8 的 blob、sha256、dev12 的比法、第 12 项都不同，要另一份审法。
- 448 阵里有一阵真值 FAIL：停，报我方。不改阈值，不删行。
- 判据本身看着写错了：不改，把那一行的输出原样发来。

## 七、最早那份草稿要改的（blob 5e9b17ca，a5505373；留作记录，后来改过的以脚本为准）

| 栏 | 现在写的 | 问题 | 改成 |
|---|---|---|---|
| 1 | blob "main 分支" | main 现在是 f7eb0d38 | 写提交 1043bbb0 的全长与 blob；main 撤回三刀之后两处才相同 |
| 1 | 权限 775 | 协议三节要去写权限 | `chmod a-w` 后重写 |
| 1 | 只有 release 件 | 没有 WM、DBGWM 件的 sha256 与编译时刻 | 加三行 `BUILD` |
| 2 | 九行指示行 | 少 `[k2] TMPVAL_ZERO=0`；`device arena OFF` 一行没有抄全 | 十行原样。`compare/sc-amortize/mid3/hood.off.r1.log` 里就是这十行 |
| 2 | 断言用 DBG 件，路径在 `/tmp` | 不是要冻结的件，也没有入库 | `hood.default.log` |
| 2 | 逃生门"等（全部 =0 …）" | 没列全；TMPVAL_ZERO 的逃生值是 1，不是 0 | 九个逐个列 |
| 3 | k8 数组门"已入 k9_mishap_archive" | 那个目录里只有一份 README，没有这个 log | 入库；不在了就写明没有，不当证据引 |
| 3 | `GATE2_SORTED … DIFF=0` 引 `k9_gate2_classify.txt` | 两个工具的终行写混了 | `GATE2_CLASSIFY` 的终行引它；`GATE2_SORTED` 的终行在 `k9_gate2.txt` |
| 3 | `k9_close_*/k9_supp_*` 连写 | 不是能打开的路径 | 逐个写全 |
| 4 | 两条路互证的阵"无" | 448 阵还没判完，先写了结论 | 表出来之后再写 |
| 5 | MALLOC_ASYNC 翻默认 | 没有出处 | `compare/s2field/dev1.judge.txt` 的 `DECISION on/k` |
| 5 | dev11 待跑 | — | 跑完填三行 `DECISION` |
| 5 | 没有第 12 项 | 冻结前要有 | 加一条，引 `k9_item12.csv` |
| 6 | "在 sc-amortize 分支重生" | main 上现在也有，与这句不符 | 撤回之后这句才成立 |
| 6 | "SiO2 敏感" | 没有出处 | 删掉，或给出处 |
| 7 | (c) "反序" | 没写出三臂的次序 | `FINAL_C ["old","ocn","new"]` |
| 7 | MANIFEST-B "冻结当天重出" | 没有写结果 | 引 `audit.txt` 的 J02 |
