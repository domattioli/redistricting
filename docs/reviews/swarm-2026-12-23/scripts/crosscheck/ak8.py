import sys; X=sys.argv[1]; exec(open(X+"/fuzz.py").read().split("def alarm")[0])
import json
d=json.load(open(X+"/all/site/data/AK.json")); A=adj(np.array(d["edges"]).reshape(-1,2).tolist(),d["n"]); xy=np.column_stack([d["x"],d["y"]]).astype(float); w=np.array(d["pop"],float)
for k in (4,6,8,10,20,40):
    o=[]
    for n in("dev","fixed"):
        l=load(X+f"/solver_{n}.py","q"+n).partition(xy,w,k,A,county=np.array(d["cty"]),seed=2).labels; p=np.bincount(l,weights=w,minlength=k); o.append("%s empty %d maxdev %.1f%% |"%(n,(np.bincount(l,minlength=k)==0).sum(),100*abs(p/p.mean()-1).max()))
    print("AK k",k,*o)
