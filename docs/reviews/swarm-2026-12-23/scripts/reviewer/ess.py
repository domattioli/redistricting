import sys; sys.path.insert(0, sys.argv[1]); st=sys.argv[2]; N=int(sys.argv[3])
import numpy as np
from redistricting_addons.ensemble import load_state, recom_chain, plan_stats, ROOT
g=load_state(ROOT/"site/data"/f"{st}.json", sci=False); el="pres2020"
def iat(x):
    x=np.asarray(x,float)-np.mean(x); n=len(x); v=(x*x).mean()
    if v==0: return 1.0
    t=1.0
    for l in range(1,n//5):
        r=(x[:-l]*x[l:]).mean()/v
        t+=2*r
        if l>5*t: break
    return t
s=[]
for i,l in enumerate(recom_chain(g,g.plans["solver"],g.k,2000+N,0.01,20.0,seed=1000),1):
    if i>2000 and i%10==0: s.append(plan_stats(g,l,g.k))
for nm,x in (("cut",[a["cut_edges"] for a in s]),("seats2020",[a[el]["seats_d"] for a in s]),("share_rank_mid",[a[el]["sorted_d_share"][g.k//2] for a in s]),("share_max",[a[el]["sorted_d_share"][-1] for a in s])):
    t=iat(x); print(st,nm,"autocorrelation time in kept plans %.1f"%t,"-> effective of 10,000: %d"%(10000/t))
