import sys; sys.argv=[sys.argv[0]]+sys.argv[1:]
X=sys.argv[1]; src=open(X+"/fuzz.py").read().split("def alarm")[0]; exec(src)
import json,collections
V={n:load(X+f"/solver_{n}.py","r_"+n) for n in("empty","fixed")}
# A. direct calls: contiguous start with few used labels, connected and disconnected graphs; count halvings
for n,S in V.items():
    calls=[0]; R=S.rcb
    def rc(*a): calls[0]+=1; return R(*a)
    S.rcb=rc; bad=collections.Counter(); N=0
    for s in range(400):
        r=np.random.default_rng(s); m=int(r.integers(6,80)); xy,e=mesh(m,r)
        if s%4==3: xy=np.vstack([xy,r.uniform(200,300,(4,2))])
        L=len(xy); A=adj(e,L); w=r.integers(0,3000,L)*(r.random(L)<r.choice([.2,.7,1.])); w=w.astype(float)
        if s%10==0: w[:]=0
        if s%7==0: xy[:]=5.0
        k=int(r.integers(2,L+1)); u=int(r.integers(1,k+1)); lab=r.integers(0,u,L)
        if s%4!=3: lab=V["fixed"].enforce_contiguity(lab,A,w,k)
        e0=int((np.bincount(lab,minlength=k)==0).sum()); calls[0]=0; keep=lab.copy(); out=S._fill_empty(lab,xy,w,k,A); N+=1
        bad["input changed"]+=not np.array_equal(keep,lab); bad["still empty"]+=(np.bincount(out,minlength=k)==0).any(); bad["halvings != empty districts at start"]+=calls[0]!=e0
        if s%4!=3: bad["connected graph, district in pieces"]+=max(pieces(out,A,k))>1
        else: bad["isolated units: more pieces of one label than parts of the graph"]+=e0>0 and max(pieces(out,A,k))>5
    print("A",n,"runs",N,dict(bad)); S.rcb=R
# B. zero-people districts on real states at many sizes
S=V["fixed"]; D=load(X+"/solver_dev.py","r_dev")
def st(a):
    d=json.load(open(X+f"/all/site/data/{a}.json")); return d,adj(np.array(d["edges"]).reshape(-1,2).tolist(),d["n"]),np.column_stack([d["x"],d["y"]]).astype(float),np.array(d["pop"],float)
for a,ks in (("AK",range(2,42)),("WY",(30,31,60,62)),("VT",(30,150)),("NH",(24,400)),("HI",(25,51)),("ND",(47,94)),("RI",(38,75)),("DE",(21,41)),("SD",(35,70)),("MT",(50,100)),("ME",(35,151))):
    d,A,xy,w=st(a); c=collections.Counter(); worst=(0,0); t=time.time()
    for k in ks:
        for M,nm in((D,"dev"),(S,"fixed")):
            lab=M.partition(xy,w,k,A,county=np.array(d["cty"]),seed=int(d["fips"])).labels; sz=np.bincount(lab,minlength=k); pp=np.bincount(lab,weights=w,minlength=k)
            c[nm+" empty sizes"]+=(sz==0).any(); c[nm+" zero-people"]+=((sz>0)&(pp==0)).any(); c[nm+" in pieces"]+=max(pieces(lab,A,k))>1
            if nm=="dev" and a=="AK" and k==20: print("  AK k=20 development: districts without units",int((sz==0).sum()))
            if nm=="fixed": worst=max(worst,(100*abs(pp/(w.sum()/k)-1).max(),k))
    print("B",a,"zero-people units",int((w==0).sum()),"of",len(w),{q:int(v) for q,v in c.items()},"fixed worst dev %.1f%% at k=%d"%worst,"%.0fs"%(time.time()-t),flush=True)
