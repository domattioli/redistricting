"""Independent check of block-level plans: own shapefile reading via matplotlib-free struct + shapely, own adjacency by shapely.
usage: blocks_check.py ST FIPS repo zipdir"""
import sys, json, gzip, zipfile, struct, collections, hashlib, csv, io, time
import numpy as np
st, fips, repo, zd = sys.argv[1:5]
z = zipfile.ZipFile(f"{zd}/tl_2020_{fips}_tabblock20.zip"); stem=f"tl_2020_{fips}_tabblock20"
dbf = z.read(stem+".dbf"); shp = z.read(stem+".shp"); shx = z.read(stem+".shx")
nrec, hlen, rlen = struct.unpack("<IHH", dbf[4:12]); cols={}; off=1; pos=32
while dbf[pos]!=0x0D:
    nm=dbf[pos:pos+11].split(b"\0")[0].decode(); sz=dbf[pos+16]; cols[nm]=(off,sz); off+=sz; pos+=32
def field(nm):
    o,s=cols[nm]; return [dbf[hlen+i*rlen+o:hlen+i*rlen+o+s].decode().strip() for i in range(nrec)]
geo=field("GEOID20"); pop=np.array([int(x) for x in field("POP20")])
bef={r["GEOID20"]:int(r["district"]) for r in csv.DictReader(io.TextIOWrapper(gzip.open(f"{repo}/site/data/blocks/{st}.solver.bef.csv.gz")))}
print(st,"blocks",nrec,"bef rows",len(bef),"same set",set(bef)==set(geo))
d=np.array([bef[g] for g in geo]); k=d.max()
P=np.bincount(d,weights=pop,minlength=k+1)[1:].astype(int); print("pops",P.tolist(),"range",P.max()-P.min(),"total",P.sum())
# adjacency: exact shared directed-reversed segments, dictionary based (float coords untouched)
t=time.time(); idx=np.frombuffer(shx,dtype=">i4",offset=100).reshape(-1,2)
own=[];A=[]
for r in range(nrec):
    o=int(idx[r,0])*2+8; np_,n=struct.unpack("<ii",shp[o+36:o+44])
    parts=list(np.frombuffer(shp,"<i4",np_,o+44))+[n]; pts=np.frombuffer(shp,"<f8",2*n,o+44+4*np_).reshape(n,2)
    for i in range(np_):
        q=pts[parts[i]:parts[i+1]]; a,b=q[:-1],q[1:]
        sw=(a[:,0]>b[:,0])|((a[:,0]==b[:,0])&(a[:,1]>b[:,1])); lo=np.where(sw[:,None],b,a); hi=np.where(sw[:,None],a,b)
        A.append(np.hstack([lo,hi])); own.append(np.full(len(a),r))
A=np.vstack(A); own=np.concatenate(own); o=np.lexsort(A.T[::-1]); A=A[o]; own=own[o]
s=np.all(A[1:]==A[:-1],axis=1)&(own[1:]!=own[:-1]); pr=np.unique(np.sort(np.c_[own[:-1][s],own[1:][s]],axis=1),axis=0)
from scipy import sparse; from scipy.sparse.csgraph import connected_components
def comps(mask_e, nodes=None):
    a=sparse.coo_matrix((np.ones(mask_e.sum()),(pr[mask_e,0],pr[mask_e,1])),shape=(nrec,nrec)); return connected_components(a,directed=False)[1]
print("edges",len(pr),"components whole graph",len(set(comps(np.ones(len(pr),bool)))),f"{time.time()-t:.0f}s")
c=comps(d[pr[:,0]]==d[pr[:,1]]); per=collections.defaultdict(lambda:collections.Counter())
for i in range(nrec): per[d[i]][c[i]]+=pop[i]
print("pieces per district",{int(x):(len(v),sorted(v.values())[:-1][-5:]) for x,v in per.items()})
land=np.array([int(x) for x in field("ALAND20")])>0; m=(d[pr[:,0]]==d[pr[:,1]])&land[pr[:,0]]&land[pr[:,1]]
c=comps(m); per=collections.defaultdict(lambda:collections.Counter())
for i in np.flatnonzero(land): per[d[i]][c[i]]+=pop[i]
print("land-only: pieces",{int(x):(len(v),int(sum(v.values())-max(v.values()))) for x,v in per.items()})
