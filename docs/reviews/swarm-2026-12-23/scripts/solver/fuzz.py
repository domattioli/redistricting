from state import *
import warnings, sys
warnings.simplefilter('error')
from scipy.spatial import Delaunay
rng=np.random.default_rng(5)
def rmesh(n,rng):
    xy=rng.uniform(0,100,(n,2)); t=Delaunay(xy).simplices
    e=np.unique(np.sort(np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[0,2]]]),axis=1),axis=0); return xy,adj_from(e,n)
def weights(kind,n,rng):
    return {'ones':np.ones(n),'uni':rng.integers(500,2500,n).astype(float),'logn':np.ceil(np.exp(rng.normal(7,.6,n))),'zeros':np.where(rng.random(n)<.3,0,rng.integers(1,3000,n)).astype(float),'huge':np.r_[rng.integers(500,1500,n-1),1000*n*0.5].astype(float)}[kind]
t=time.time(); worst=[]
while time.time()-t<float(sys.argv[1]):
    n=int(rng.integers(30,600)); kind=str(rng.choice(['ones','uni','logn','zeros','huge'])); k=int(rng.integers(2,max(3,n//10))); init=str(rng.choice(['rcb','random'])); geo=bool(rng.random()<.8)
    if rng.random()<.5: xy,adj=rmesh(n,rng)
    else: xy,adj=grid(int(rng.integers(3,20)),int(rng.integers(3,30))); n=len(xy)
    if k>n: k=n
    w=weights(kind,n,rng); seed=int(rng.integers(100))
    try: r=partition(xy,w,k,adj,seed=seed,init=init,geodesic=geo)
    except Exception as ex: print('EXC',n,k,kind,init,geo,type(ex).__name__,ex); continue
    p=np.bincount(r.labels,weights=w,minlength=k); ideal=w.sum()/k
    worst.append((np.abs(p-ideal).max()/w.max(),100*np.abs(p/ideal-1).max(),n,k,kind,init,geo,seed,(p==0).sum(),max(comps(r.labels,adj,k))))
print(len(worst)); worst.sort(key=lambda a:-a[0])
for x in worst[:15]: print(*[f'{v:.3f}' if isinstance(v,float) else v for v in x])
print('noncontig',[x for x in worst if x[-1]>1][:5]); print('empty',[x[2:] for x in worst if x[-2]>0][:10], sum(x[-2]>0 for x in worst))
q=[x[0] for x in worst if x[4]!='huge']; print(np.quantile(q,[.5,.9,.95,.99]))
