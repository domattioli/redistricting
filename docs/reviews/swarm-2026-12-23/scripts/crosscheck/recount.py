import json,glob,os,re,sys
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
D=sys.argv[1]+"/site/data/"; J=lambda p: json.load(open(D+p)); 
def graph(st,kind):
    d=J(st+".json"); 
    if kind=="census": g=J(f"graphs/{st}.json"); e=g["edges"]+g["water_links"]
    else: e=d["edges"]+d.get("bridges",[])
    e=np.array(e).reshape(-1,2); e=np.unique(np.sort(e,1),axis=0); return d,e[e[:,0]!=e[:,1]]
def chk(d,e,lab):
    lab=np.array(lab); pop=np.array(d["pop"],float); k=d["seats"]; same=lab[e[:,0]]==lab[e[:,1]]; m=e[same]
    nc,_=connected_components(csr_matrix((np.ones(len(m)),(m[:,0],m[:,1])),shape=(len(lab),)*2),False)
    p=np.bincount(lab,weights=pop,minlength=k); return dict(k=len(set(lab.tolist())),want=k,n=len(lab)==d["n"],pieces=nc,dev=100*abs(p/(pop.sum()/k)-1).max(),cut=int((~same).sum()))
# (2) caps
over={}; tot={}; same3=0; nocap=0
for f in sorted(glob.glob(D+"sci/districts/*.json")):
    b=os.path.basename(f); st=b[:2]; kind=b[3:-5]; q=json.load(open(f)); cap=q["params"].get("max_cut_edges",q.get("cut_cap"))
    if cap is None: nocap+=1; continue
    d,e=graph(st,"census" if kind.endswith("census") else "site"); c=chk(d,e,q["labels"]); tot[kind]=tot.get(kind,0)+1
    if c["cut"]!=q["cut_edges"]: print("cut count differs from file",b,c["cut"],q["cut_edges"])
    med=J(f"ensembles/{st}.county20{'.census' if kind.endswith('census') else ''}.json")["cut_edges"]["quantiles"][2]
    if med!=cap: print("cap is not the median now in the ensemble file",b,cap,med)
    if c["cut"]>cap: over.setdefault(kind,[]).append((st,c["cut"],cap,q.get("start_ties_kept",q.get("start_score"))))
print("files with a cap",tot,"without",nocap); 
for k,v in over.items(): print("OVER",k,len(v),v)
S=[x[0] for x in over.get("adjusted.compact.census",[])]
print("identical label lists:",[st for st in S if len({tuple(J(f"sci/districts/{st}.{k}.json")["labels"]) for k in("adjusted.compact.census","raw.compact.census","zcta.census")})==1])
# (3) gate from the files
idx=J("ensembles/index.json"); n=0; bad=[]; hon=[]; oth=[]; meta=[]; nochk=0
for st,row in idx.items():
    for v,i in row.items():
        q=J("ensembles/"+i["file"]); ca=q.get("chain_agreement")
        el=[x for x in (ca or {}).values() if isinstance(x,dict)]
        if not el: nochk+=1; continue
        tv=max(x["seats_total_variation"] for x in el); sh=max(max(np.ravel(x[k])) for x in el for k in x if "share" in k) if any("share" in k for x in el for k in x) else None
        n+=1; ok=tv<=.10 and (sh is None or sh<=.01); mv=q["params"]["moves_per_chain"]
        if i["passed"] and not ok: bad.append((st,v,round(tv,3),sh,mv,"index:",i["seats_tv"],i["share_diff"],i["moves_per_chain"]))
        if not i["passed"]: hon.append((st,v,round(tv,3),sh))
        if abs(tv-i["seats_tv"])>6e-4: oth.append((st,v))
        if mv!=i["moves_per_chain"]: meta.append((st,v))
print("(3) index entries checked",n,"no agreement data",nochk,"keys",list(el[0]) if el else None); print("passed but over gate",len(bad)); [print("  ",b) for b in bad]; print("marked failed",hon); print("index tv != file tv",oth); print("moves differ",meta)
# (8) maps for four states
for st in sys.argv[2:]:
    g={k:graph(st,k) for k in("census","site")}; r={}
    P=[(p,"census" if ".census" in p else "site") for pat in(f"ensembles/maps/{st}.*",f"plans/{st}.*",f"sci/districts/{st}.*") for p in sorted(glob.glob(D+pat))]
    N=0;badm=[];w=0
    def lists(q,pre=""):
        if isinstance(q,dict):
            for k,v in q.items(): yield from lists(v,pre+"/"+k)
        elif isinstance(q,list):
            if len(q)==g["site"][0]["n"] and all(isinstance(z,int) for z in q[:50]): yield pre,q
            else:
                for i,v in enumerate(q):
                    if isinstance(v,(dict,list)): yield from lists(v,pre+f"/{i}")
    for p,k in P:
        for nm,lab in lists(json.load(open(p))):
            c=chk(*g[k],lab); N+=1; w=max(w,c["dev"]); r[k,os.path.dirname(p)[len(D):]]=r.get((k,os.path.dirname(p)[len(D):]),0)+1
            if c["k"]!=c["want"] or c["pieces"]!=c["want"] or c["dev"]>1.0000001: badm.append((os.path.basename(p)+nm,k,c))
    print("(8)",st,"maps",N,"worst dev %.4f"%w,"bad",len(badm),badm[:4],dict((str(k),v) for k,v in r.items()))
