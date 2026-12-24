import sys,json,time,importlib.util
import numpy as np
from scipy import sparse
X=sys.argv[1]
def load(p,n):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); sys.modules[n]=m; s.loader.exec_module(m); return m
D=load(X+"/solver_dev.py","sd"); F=load(X+"/solver_fixed.py","sf")
for st in sys.argv[2:]:
    d=json.load(open(X+f"/all/site/data/{st}.json")); e=np.array(d["edges"]).reshape(-1,2); n=d["n"]; A=sparse.csr_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(n,n)); A.data[:]=1
    xy=np.column_stack([d["x"],d["y"]]).astype(float); w=np.array(d["pop"],float); t=time.time(); r=[M.partition(xy,w,d["seats"],A,county=np.array(d["cty"]),seed=int(d["fips"])) for M in(D,F)]
    p=np.bincount(r[1].labels,weights=w,minlength=d["seats"]); print(st,"n",n,"k",d["seats"],"identical" if np.array_equal(r[0].labels,r[1].labels) else "DIFFERENT %d units"%(r[0].labels!=r[1].labels).sum(),"moves",r[0].moves,r[1].moves,"maxdev %.3f%%"%(100*abs(p/p.mean()-1).max()),"%.0fs"%(time.time()-t),flush=True)
