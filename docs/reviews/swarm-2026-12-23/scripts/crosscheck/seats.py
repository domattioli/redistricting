import json,sys,glob,os
import numpy as np
D=sys.argv[1]+"/site/data/"; J=lambda p: json.load(open(D+p))
def seats(d,lab,el):
    e=d["elections"][el]; k=d["seats"]; a=np.bincount(lab,weights=e["d"],minlength=k); b=np.bincount(lab,weights=e["r"],minlength=k); return int((a>b).sum())
d=J("PA.json")
for f in ("PA.county20.json","PA.county20.census.json","PA.json"):
    q=J("ensembles/"+f)
    for el in ("pres2016","pres2020","pres2024"):
        s=seats(d,d["current"],el); h={int(k):v for k,v in q["elections"][el]["seats_d_histogram"].items()}; t=sum(h.values())
        print("PA",f,el,"official",s,"n",t,"fewer/same/more %.1f/%.1f/%.1f"%tuple(100*sum(v for k,v in h.items() if c(k)) /t for c in (lambda k:k<s,lambda k:k==s,lambda k:k>s)))
med=lambda h:(lambda H:H[int(np.searchsorted(np.cumsum([h[str(k)] for k in H]),sum(h.values())/2))])(sorted(map(int,h)))
for st in ("NC","TX","IL"):
    d=J(st+".json"); print(st,"official 2020",seats(d,d["current"],"pres2020"),{f:med(J(f"ensembles/{st}{f}.json")["elections"]["pres2020"]["seats_d_histogram"]) for f in ("",".county20",".census",".county20.census")})
tot={}
for v in ("",".county20",".nature20",".huc20",".town20",".school20",".zip20"):
    for g in ("",".census"):
        s=n=0
        for p in glob.glob(D+f"ensembles/[A-Z][A-Z]{v}{g}.json"):
            q=json.load(open(p)); 
            if q.get("districts",1)<2 or not q.get("chain_agreement"): continue
            s+=med(q["elections"]["pres2020"]["seats_d_histogram"]); n+=1
        tot[v+g]=(s,n)
print(tot); print("official sum",sum(seats(d,d["current"],"pres2020") for d in (J(os.path.basename(p)) for p in glob.glob(D+"[A-Z][A-Z].json")) if d["seats"]>1 and "current" in d))
# spread of the national sum over neutral maps, states independent
rng=np.random.default_rng(0); T=0
for p in glob.glob(D+"ensembles/[A-Z][A-Z].county20.json"):
    q=json.load(open(p)); h=q["elections"].get("pres2020",{}).get("seats_d_histogram") if q.get("chain_agreement") else None
    if h: k=np.array(list(map(int,h))); w=np.array(list(h.values()),float); T=T+rng.choice(k,20000,p=w/w.sum())
print("national sum over random neutral maps: 5/50/95 %",np.percentile(T,[5,50,95]),"share at or below 221 %.4f"%(T<=221).mean())
