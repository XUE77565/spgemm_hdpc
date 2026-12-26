import csv,os,re,sys
src,lst,sha,out=sys.argv[1:5]
HD="mat,tool,verdict,bin_sha256,n_dump,hdr_nnz,n_truth,n_S,n_extra,n_outside_S,n_missing,nonfinite_dump,nonfinite_truth,nonfinite_S,order_ok,nerr_present_max,nerr_missing_max,nerr_max,L1,L2,L3,NERR_MAX,dup_rows,printed_nnz,n_nan,n_inf,note".split(",")
r2={}
for r in csv.reader(open(os.path.join(src,"rows2.csv"))):
    r2.setdefault(r[0],[]).append(r)
mats=[r["mat"] for r in csv.DictReader(open(lst))]
w=csv.writer(open(out,"w",newline=""),lineterminator="\n"); w.writerow(HD)
bad=0
for m in mats:
    t=open(os.path.join(src,"judge",m+".txt")).read(); d=dict.fromkeys(HD,"")
    rs=r2.get(m,[]); d.update(mat=m,bin_sha256=sha)
    s=re.findall(r"^SUPP (.*)$",t,re.M); v=re.findall(r"^SUPP_VERDICT (\w+)$",t,re.M)
    try:
        assert len(rs)==1 and rs[0][4]=="nan_inf=0","rows2"
        if s:
            assert len(s)==1 and len(v)==1,"SUPP lines"
            d.update(tool="pair",verdict=v[0]); kv=dict(x.split("=") for x in s[0].split())
            for k in HD[4:18]: d[k]=kv[k]
        else:
            g=lambda p:(lambda x:x[0] if len(x)==1 else sys.exit(m+" "+p))(re.findall(p,t,re.M))
            d.update(tool="verify_fast",verdict=g(r"^判定: (PASS|FAIL)"),L1=g(r"^L1 [^:]*: (\d+)"),L2=g(r"^L2 [^:]*: +(\d+)"),L3=g(r"^L3 [^:]*: (\d+)"),dup_rows=g(r"^重复键行: (\d+)"),n_dump=g(r" 读=(\d+)"),printed_nnz=g(r"程序打印=(\d+)"),n_truth=g(r" 真值=(\d+)"),n_nan="0",n_inf="0")
            x=re.findall(r"NERR_MAX: (\S+)",t); d["NERR_MAX"]=x[0] if x else ""
        assert d["tool"]==rs[0][1] and d["n_dump"]==rs[0][2],"mismatch rows2"
    except AssertionError as e: bad+=1; print("BAD",m,e)
    w.writerow([d[k] for k in HD])
print("CONV rows=%d bad=%d"%(len(mats),bad))
