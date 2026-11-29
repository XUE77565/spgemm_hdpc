import numpy as np
def read_mtx(p):
    with open(p,'rb') as f:
        line=f.readline()
        while line.startswith(b'%'): line=f.readline()
        r,c,nnz=map(int,line.split()); rest=f.read()
    a=np.fromstring(rest,dtype=np.float64,sep=' '); w=3 if len(a)>=3*nnz else 2
    a=a[:w*nnz].reshape(-1,w); return r,c,a[:,:2].astype(np.int64)-1
def sym_csr(p):
    """对称化 CSR(去重):banner 含 symmetric 则 A = file ∪ file^T;general 则原样。返回 (n, rp, ci)。"""
    r,c,ij=read_mtx(p); n=max(r,c); banner=open(p,'rb').readline()
    key=ij[:,0]*n+ij[:,1]
    if b'symmetric' in banner: key=np.concatenate([key, ij[:,1]*n+ij[:,0]])
    key=np.unique(key); ci=(key%n).astype(np.int32); rows=(key//n).astype(np.int64)
    rp=np.zeros(n+1,np.int64); np.add.at(rp,rows+1,1); rp=np.cumsum(rp)
    return n,rp,ci
