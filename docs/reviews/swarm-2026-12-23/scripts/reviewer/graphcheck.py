"""Rebuild rook adjacency for a few states straight from the Census file with shapely and compare with the PR graphs."""
import sys,json,zipfile,struct,csv,io; import numpy as np, shapely
from shapely import STRtree
repo,zp,cen=sys.argv[1:4]; sts=sys.argv[4:]
z=zipfile.ZipFile(zp); stem="cb_2020_us_bg_500k"; dbf=z.read(stem+".dbf"); shp=z.read(stem+".shp"); shx=z.read(stem+".shx")
nrec,hlen,rlen=struct.unpack("<IHH",dbf[4:12]); cols={};off=1;pos=32
while dbf[pos]!=0x0D:
    nm=dbf[pos:pos+11].split(b"\0")[0].decode(); sz=dbf[pos+16]; cols[nm]=(off,sz); off+=sz; pos+=32
o,s=cols["GEOID"]; geo=[dbf[hlen+i*rlen+o:hlen+i*rlen+o+s].decode().strip() for i in range(nrec)]; rec={g:i for i,g in enumerate(geo)}
idx=np.frombuffer(shx,dtype=">i4",offset=100).reshape(-1,2); R=list(csv.reader(io.StringIO(open(cen,encoding="utf-8-sig").read())))[1:]
def lines(r):
    o=int(idx[r,0])*2+8; np_,n=struct.unpack("<ii",shp[o+36:o+44]); parts=list(np.frombuffer(shp,"<i4",np_,o+44))+[n]
    pts=np.frombuffer(shp,"<f8",2*n,o+44+4*np_).reshape(n,2); return shapely.multilinestrings([shapely.linestrings(pts[parts[i]:parts[i+1]]) for i in range(np_)])
for st in sts:
    site=json.load(open(f"{repo}/site/data/{st}.json")); g=json.load(open(f"{repo}/site/data/graphs/{st}.json"))
    rows=[r for r in R if r and r[0]==site["fips"]]; assert [int(r[4]) for r in rows]==site["pop"]
    L=[lines(rec[k]) if (k:="".join(r[:4])) in rec else shapely.from_wkt("MULTILINESTRING EMPTY") for r in rows]; L=np.array(L,object)
    t=STRtree(L); a,b=t.query(L,predicate="intersects"); m=a<b; a,b=a[m],b[m]
    ln=shapely.length(shapely.intersection(L[a],L[b])); mine={(int(i),int(j)) for i,j,l in zip(a,b,ln) if l>1e-9}
    pr=np.array(g["edges"]).reshape(-1,2); prs={tuple(sorted(x)) for x in pr.tolist()}
    print(st,"mine",len(mine),"PR",len(prs),"both",len(mine&prs),"only mine",len(mine-prs),"only PR",len(prs-mine))
