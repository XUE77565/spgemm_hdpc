# nsys 20 阵读数(qa-023 读数②)
- 名单:从 confirm23.csv 的 3-10ms 档(142 阵)用 python random.seed(23) 均匀抽样 20 个,存 nsys20_list.txt
- 实际 19 阵:CurlCurl_2 的 mtx 路径查找失败(不在 ocean/square 与 first100 的常规位置,ls 未命中)被跳过——run.log 里无该行
- 驱动:nsys20_driver.sh(逐阵 nsys profile -t cuda --sample=none --cpuctxsw=none + stats 出 kern/api csv)
- 口径:WARMUP_N=1(1 warmup + 1 计时,两轮核时间都计入 kern_sum;逐阵分族时注意 ×2)
- 19 阵名单即 nsys20_list.txt 减 CurlCurl_2;api.csv 为空的原因:nsys stats cuda_api_sum 在该版本对 --sample=none 的 rep 不产出(已知限制),API 时间改由 sqlite 查询(外部模型已自算:cudaMalloc 1616 次 56ms)
