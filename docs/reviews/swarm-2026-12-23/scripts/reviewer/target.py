"""What does the PR's chain sample on the 4x4 grid (70 balanced plans)? Compare with candidates, by exact counting."""
import sys, itertools, math
sys.path.insert(0, sys.argv[1])
import numpy as np
from redistricting_addons.ensemble import grid_graph, recom_chain
g = grid_graph(4,4); n=16; E=[tuple(x) for x in g.edges.tolist()]
def tau(nodes):
    nodes=sorted(nodes); ix={v:i for i,v in enumerate(nodes)}; L=np.zeros((len(nodes),)*2)
    for a,b in E:
        if a in ix and b in ix: i,j=ix[a],ix[b]; L[i,i]+=1;L[j,j]+=1;L[i,j]-=1;L[j,i]-=1
    return np.linalg.det(L[1:,1:])
plans={}
for s in itertools.combinations(range(1,16),7):
    A=frozenset((0,)+s); B=frozenset(range(16))-A; t=tau(A)*tau(B)
    if t>0.5: plans[A]=(t, sum((a in A)!=(b in A) for a,b in E))
print("plans",len(plans))
keys=list(plans); T=np.array([plans[k][0] for k in keys]); C=np.array([plans[k][1] for k in keys],float)
# exact law for a uniform spanning tree with one balanced cut: tree count that splits into (A,B) = tau(A) tau(B) * cut(A,B)
p1=T/T.sum(); p2=T*C/(T*C).sum()
cnt=dict.fromkeys(keys,0); N=40000
for lab in recom_chain(g, np.repeat([0,1],8), 2, N, 0.0, seed=11): cnt[frozenset(np.flatnonzero(lab==lab[0]).tolist())]+=1
q=np.array([cnt[k] for k in keys])/N
tv=lambda a,b: 0.5*abs(a-b).sum()
rng=np.random.default_rng(0); noise=np.mean([tv(rng.multinomial(N,p2)/N,p2) for _ in range(50)])
print("TV chain vs prod spanning trees %.3f | vs prod x cut edges (uniform-tree ReCom law here) %.3f | vs uniform on plans %.3f | pure sampling noise %.3f"%(tv(q,p1),tv(q,p2),tv(q,np.ones(len(keys))/len(keys)),noise))
i=np.argsort(-T)[:4]
for j in list(i)+list(np.argsort(T)[:3]): print("cut",int(C[j]),"trees",round(T[j]),"prod %.5f prodcut %.5f chain %.5f"%(p1[j],p2[j],q[j]))
