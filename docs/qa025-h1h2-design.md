# 正确性批 H1/H2 设计说明(PLAYBOOK;用户 12-08 批"正确性批")

## H1(已实施,待编译验证):legacy HH 提取写 tmp 不查槽宽
- **hypothesis**:tmp 按行分槽 [d_off[i], d_off[i+1]),容量=est capf。融合(≤384)与位图分支都查 `pos<cap` 走 retry 熔断;legacy 两处(capf>384 无序写 K:4651-4657、纯 legacy else K:4688-4694)只 atomicAdd 就写——est 低估时越界写进下一行槽区,**默认形态可达**。
- **prediction**:不触发的阵(实际 distinct ≤ capf)逐位相同(只多一次比较);触发的行从"静默越界"变"retry 熔断",值级从错变对。
- **kill**:修复件在任何阵上值级门红,或 N1 14 阵 .rt 行周期不变检查(清单相同+Σ周期|ln|≤0.03)不过 → 回滚单查。
- **状态**:源码已改(两处,语义照抄融合分支),**编译排在 4 流链完成后**(链在用 fc0923aa,不能中途换二进制)。

## H2(设计稿,下一步):重试前清溢出旗,吞掉三处只立旗的溢出
- **病灶**:K:7253 retry 前 `cudaMemset(d_overflow,0)` 清全局旗;三处只立旗不登记行——
  ①K:2849-2852(est>GLOBAL_HT_MAX_SLOTS:立旗+return,不进 ovf_rows);
  ②K:2920(compact 提取 pos≥cap:立旗 continue,不登记行);
  ③K:7092-7095(heavy arena 超 cap:宿主 memset 整旗 1,无任何行登记)。
  旗被清后这些溢出静默消失。
- **修法(待细化)**:①②补 row_ovf+ovf_rows 登记(照 H1 同款三行);③是宿主侧"整表未建"——登记全部 heavy 行或改硬失败,**需读透 arena 溢出后的执行流再定**,不抢跑。
- **验证**:带病件红/修复件绿(审码四.2);触发件构造:①可用超大 est 合成阵;②est 低估行;③GHT_MAX_BYTES 调小。
