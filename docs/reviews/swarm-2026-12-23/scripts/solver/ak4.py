from state import *
for st in('AK','WY','VT','HI'):
    d,xy,w,cty,adj=load(st); out=[]
    for k in range(2,42,3 if st!='AK' else 1):
        r=partition(xy,w,k,adj,county=cty,seed=int(d['fips'])); p=np.bincount(r.labels,weights=w,minlength=k)
        out.append((k,int((p==0).sum()),max(comps(r.labels,adj,k)),round(100*np.abs(p/p.mean()-1).max(),2)))
    print(st,out)
