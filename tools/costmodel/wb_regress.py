#!/usr/bin/env python3
"""wb_regress.py —— K3 对齐表上的 NNLS 回归 + 留一验证(零 GPU)。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_prep, numpy as np

def feats(r):
    return dict(tbl=r['rows']*r['HT']/32, F=r['F']/32, U=r['U']/32, cw=r['cw']/32, m2=r['m2']/32, alen=r['a_len']/32,
                maxbl=r['maxbl']/32, rows=r['rows']/32, maxm=r['max_m']/32)

def nnls(A, b, iters=50000):
    n=A.shape[1]; x=np.zeros(n); L=np.linalg.norm(A,2)**2 or 1.0
    for _ in range(iters):
        xn=np.maximum(x-A.T@(A@x-b)/L,0)
        if np.max(np.abs(xn-x))<1e-13: return xn
        x=xn
    return x

def fit(rows, yname, names, label='', verbose=True):
    A=np.array([[feats(r)[c] for c in names] for r in rows],float); b=np.array([r[yname] for r in rows],float)
    sc=np.sqrt((A**2).sum(0)); As=A/sc
    x=nnls(As,b)/sc; pred=A@x
    r2=1-((b-pred)**2).sum()/((b-b.mean())**2).sum()
    loo=[]
    for i in range(len(b)):
        m=np.ones(len(b),bool); m[i]=False; xi=nnls(As[m],b[m])/sc
        loo.append(abs(A[i]@xi-b[i])/b[i])
    if verbose:
        print(f"  {label:<30} R²={r2:.3f}  LOO中位={np.median(loo)*100:5.1f}%  LOO最大={np.max(loo)*100:6.1f}%   "+", ".join(f"{n}={v:.3g}" for n,v in zip(names,x) if v>1e-12))
        for r,p,l in zip(rows,pred,loo):
            print(f"      {r['mat'][:14]:<14} b{r['bin']} {r['arm']:<4} y={b[rows.index(r)]:>11.4g} pred={p:>11.4g} 残差={100*(p-b[rows.index(r)])/b[rows.index(r)]:>7.1f}%  LOO={l*100:>6.1f}%")
    return x,names,r2,np.median(loo)

if __name__=='__main__':
    rows=[r for r in wb_prep.table() if r['rows']>=50]
    for arm,fam,im,lm in (('off','hh',['tbl','m2'],['F','U']),('cm2','bm2',['F','U','alen'],['F','U'])):
        R=[r for r in rows if r['arm']==arm]
        print(f"\n===== {fam} inst({len(R)} 点)=====");  x,n,_,_=fit(R,'inst',im,'inst ~ '+'+'.join(im))
        print(f"===== {fam} D_L2_ms =====");            y,n2,_,_=fit(R,'D_L2_ms',lm,'D_L2 ~ '+'+'.join(lm))
