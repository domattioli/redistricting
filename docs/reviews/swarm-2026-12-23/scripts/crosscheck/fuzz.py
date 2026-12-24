import sys,time,importlib.util,warnings,collections,signal
import numpy as np
from scipy import sparse
from scipy.spatial import Delaunay
warnings.simplefilter("ignore")
def load(p,n):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); sys.modules[n]=m; s.loader.exec_module(m); return m
def adj(e,n):
    e=np.array(sorted({(min(a,b),max(a,b)) for a,b in e}),int).reshape(-1,2); return sparse.csr_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n))
def pieces(lab,A,k):
    out=[0]*k; seen=set()
    for s in range(len(lab)):
        if s in seen: continue
        out[lab[s]]+=1; st=[s]; seen.add(s)
        while st:
            a=st.pop()
            for b in A.indices[A.indptr[a]:A.indptr[a+1]].tolist():
                if b not in seen and lab[b]==lab[s]: seen.add(b); st.append(b)
    return out
def comps(A,n): return sum(pieces(np.zeros(n,int),A,1))
def mesh(n,r):
    xy=r.uniform(0,100,(n,2)); e=[(int(t[i]),int(t[j])) for t in Delaunay(xy).simplices for i,j in((0,1),(1,2),(0,2))]; return xy,e
def cases():
    for s in range(12):
        r=np.random.default_rng(s); n=int(r.integers(8,60)); xy,e=mesh(n,r); w=r.integers(1,3000,n).astype(float); z=np.where(r.random(n)<.4,0,w); one=np.zeros(n); one[r.integers(n)]=5000
        for nm,ww in(("plain",w),("40% zero",z),("all in one unit",one)):
            for k in sorted({2,3,n//3,n//2,n-2,n-1,n}): 
                if k>1: yield f"{nm}",xy,e,ww,k,s
        # islands and isolated units
        iso=int(r.integers(2,6)); xi=np.vstack([xy,r.uniform(110,200,(iso,2))]); wi=np.r_[w,r.choice([1.,500.,20000.],iso)]
        for k in(2,4,n//3,n+iso-1,n+iso): yield "isolated units",xi,e,wi,max(k,2),s
        x2,e2=mesh(max(6,n//2),r); m=len(x2); xs=np.vstack([xy,x2+[300,0]]); es=e+[(a+n,b+n) for a,b in e2]; ws=np.r_[w,r.integers(1,3000,m)]
        for k in(2,3,n//4+2): yield "two islands",xs,es,ws,k,s
        same=np.tile([[1.,1.]],(n,1)); yield "all units at one point",same,e,w,min(6,n),s
def alarm(*a): raise TimeoutError
signal.signal(signal.SIGALRM,alarm)
for p in sys.argv[1:]:
    S=load(p,"s"+str(abs(hash(p)))); T=collections.defaultdict(collections.Counter); slow=0; ex=[]
    for nm,xy,e,w,k,s in cases():
        A=adj(e,len(xy)); C=comps(A,len(xy))
        for init in("rcb","random"):
            t=time.perf_counter(); signal.alarm(20)
            try: lab=S.partition(xy,w,k,A,seed=s,init=init).labels
            except TimeoutError: T[nm]["TIMEOUT"]+=1; continue
            except Exception as x: T[nm][f"{type(x).__name__}: {x}"[:60]]+=1; continue
            finally: signal.alarm(0)
            slow=max(slow,time.perf_counter()-t); c=T[nm]; c["runs"]+=1; sz=np.bincount(lab,minlength=k); pp=np.bincount(lab,weights=w,minlength=k)
            c["empty district"]+=bool((sz==0).any()); pc=pieces(lab,A,k)
            bad=max(pc)>1; c["in pieces"]+=bad; c["in pieces though k>=parts of the graph"]+=bad and k>=C
            zp=bool(((sz>0)&(pp==0)).any()); av=(w>0).sum()>=k; c["zero-people district"]+=zp; c["zero-people district, avoidable by count"]+=zp and av
            if zp and av and len(ex)<4: ex.append((nm,s,k,init,len(w),int((w>0).sum())))
    print("==",p.split("/")[-1],"slowest %.2f s"%slow)
    for nm,c in T.items(): print("  ",nm,{a:b for a,b in c.items() if b})
    print("   examples",ex)
