# RETRY2 门2 段比对归档(12-23)
# 比对方法: sed 去 [dbg 时间戳] + 去行内 ms → grep 'rtprof|retry|K3_RETRYCS|免排序' → cmp
# 件: old=50628186cd86e2a6cf11b004a27c11afa97c0958cf49c76002aee6676e9b2e8f(359f2951) new=76f3642b1caba4791373fcf109da36a527ff3f9cbb4ee68f11f1e6d795ddcd35(5da65b56)
# 逃生门态/RETRY2=1/para-5 原样 log(补 102f26fe 未闭项)
# 比对结论见 RESULTS.txt(双归一化后逐行同)
