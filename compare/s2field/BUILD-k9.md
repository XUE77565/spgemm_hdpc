# BUILD-k9
- 源:k8(c920924f)上叠三个整理补丁(qa-047,各一 commit):
  t2:patch-id 25812a9ff1f967af4b655ce7520410d26cf745ef(净-101 行)→blob 2c9dbc54
  ESC:patch-id 3ef67a5a79d34f919cbdb554cf66ee0c4b64393b(净-121)→blob 359f2951
  RETRY2:patch-id 039d7ec02f79877e126107e627383ee8082e0556(净-259)→blob 5da65b56(commit 1043bbb0)
- make: `make clean && make -j8`(release 认证);WM 件/DBGWM 件同 FLAGS+WRITE_MTX/DBG
  nvcc 12.0(V12.0.140);WM 件 78e31bee/DBGWM 76f3642b 前 8 位(r2g 四件)
- sha256: efe2b3ced0d82d6b3051c45b9eca95b359a27108e1f0962365b9eec48b2bcb29  spgemm_k9
- 权限: 775
- 门1:指纹四行同 k8;RETRY2/ESC64/ESC128/K4_CFT_MAX 不再读;K4_TAIL 语义 2≡0/3≡1
- 门2:三阵7态 DUMP 全同(t2/ESC 各自)+RETRY2 门2(七阵段 SAME/四真值 PASS/电池0差)
  ——证据:compare/s2field/k9_gate2.txt,k9_gate2_retry/,s2valgate/k9_pair/
- 门3:三态 183×3 全绿(干净重跑,compare/s2valgate/k9_close_*/k9_supp_*)
  注:午后一轮 43/123 FAIL 为双链并发写花 dump 所致(两行拼一行字节证据),
  清创重跑全绿,该轮作废;实例 graham1.mtx 行 843698'4603 6116 1.22e 6226 ...'
- p/p0:dev9 NODIFF(+0.0042 2se 0.0051);三对终判待 dev10
# BUILD 权限位原样输出(补 102f26fe)
```
775 /home/xueyizhou/spgemm-certified/spgemm_k8
775 /home/xueyizhou/spgemm-certified/spgemm_k9
775 /tmp/mainwt/spgemm_test
```

## chmod 后终态(12-26)
- `stat -c '%a'` = 555(chmod a-w,审法七节)
- `sha256sum` = efe2b3ced0d82d6b3051c45b9eca95b359a27108e1f0962365b9eec48b2bcb29(与冻结清单同)
