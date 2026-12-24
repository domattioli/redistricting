"""Independent audit: population balance and contiguity of stored maps; adjacency overlap. No import of PR code."""
import json, sys, glob, os, collections
import numpy as np
R = sys.argv[1]
D = R + "/site/data"
def pieces(n, E, lab):
    p = list(range(n))
    def f(x):
        while p[x] != x:
            p[x] = p[p[x]]; x = p[x]
        return x
    for a, b in E:
        if lab[a] == lab[b]:
            ra, rb = f(a), f(b)
            if ra != rb: p[ra] = rb
    roots = collections.defaultdict(set)
    for i in range(n): roots[lab[i]].add(f(i))
    return {k: len(v) for k, v in roots.items()}, [f(i) for i in range(n)]
def biggest_rest(n, E, lab, pop):
    _, root = pieces(n, E, lab)
    w = collections.defaultdict(lambda: collections.defaultdict(int))
    for i in range(n): w[lab[i]][root[i]] += pop[i]
    return sum(sum(v.values()) - max(v.values()) for v in w.values())
sts = sorted(os.path.basename(p)[:2] for p in glob.glob(D + "/[A-Z][A-Z].json"))
share=[]; solver_bad=[]; off_bad=[]; tot=0; bad=[]; needwater=collections.Counter(); worst=0; siteok=0; siteb=[]
rows=[]; mism=[]
for st in sts:
    s = json.load(open(f"{D}/{st}.json"))
    if not os.path.exists(f"{D}/graphs/{st}.json"): print("no graph", st); continue
    g = json.load(open(f"{D}/graphs/{st}.json"))
    n, pop, k = s["n"], s["pop"], s["seats"]
    e = np.array(g["edges"]).reshape(-1,2).tolist(); w = np.array(g["water_links"],int).reshape(-1,2).tolist()
    assert g["n"] == n
    E = e + w
    se = {tuple(sorted(x)) for x in np.array(s["edges"]).reshape(-1,2).tolist()}
    br = {tuple(sorted(x)) for x in np.array(s.get("bridges",[]),int).reshape(-1,2).tolist()}
    ce = {tuple(sorted(x)) for x in e}
    if k < 2: continue
    nb = se - br
    sh = len(se & ce)/len(se); sh2=len(nb & ce)/len(nb); cov = len(se & ce)/len(ce)
    share.append((sh, sh2, cov, len(se&ce), len(se), len(ce)))
    r = [st, n, k, round(sh*100,1), round(cov*100,1), len(w)]
    for nm, L in (("plan", solver_bad), ("current", off_bad)):
        pc,_ = pieces(n, E, s[nm]); x = sum(pc.values()) - len(pc)
        rest = biggest_rest(n, E, s[nm], pop)/sum(pop)*100
        if x: L.append((st, x, round(rest,3)))
        # pieces on the site's own graph incl. bridges
        pcs,_ = pieces(n, list(se|br), s[nm]); xs=sum(pcs.values())-len(pcs)
        if nm=="plan" and xs: siteb.append((st,xs))
    ideal = sum(pop)/k; P = np.array(pop, float)
    fs = glob.glob(f"{D}/ensembles/maps/{st}.*.json") + glob.glob(f"{D}/plans/{st}.*.json") + glob.glob(f"{D}/sci/districts/{st}.*.census.json")
    for f in fs:
        d = json.load(open(f))
        ms = [("labels", d["labels"])] if "labels" in d else [("typical", d["typical"])] + [(f"final{i}", x) for i,x in enumerate(d["final"])]
        for nm, lab in ms:
            tot += 1
            assert len(lab) == n
            pc,_ = pieces(n, E, lab)
            dev = np.abs(np.bincount(lab, weights=P, minlength=k)/ideal - 1).max()
            worst = max(worst, dev)
            if len(pc) != k or set(pc.values()) != {1} or dev > 0.0101: bad.append((os.path.basename(f), nm, len(pc), sum(pc.values()), round(dev*100,3)))
            pw,_ = pieces(n, e, lab)
            # districts needing a water link beyond land components
            if sum(pw.values()) != k: needwater[os.path.dirname(f).split("/")[-1]] += 1
            if nm == "typical":
                es = min
    rows.append(r)
print("state n k share% cover% waterlinks"); [print(*r) for r in rows]
a = np.array([x[:3] for x in share]); 
print("mean of states: site edges that are shared borders %.1f%% (excluding bridges %.1f%%), census edges the site has %.1f%%" % tuple(a.mean(0)*100))
print("pooled %.1f%%" % (100*sum(x[3] for x in share)/sum(x[4] for x in share)), "range", a[:,0].min(), a[:,0].max())
print("solver in pieces", len(solver_bad), "of", len(rows), solver_bad)
print("official in pieces", len(off_bad), off_bad)
print("solver in pieces on site graph", siteb)
print("maps", tot, "bad", len(bad), bad[:20], "worst dev %.4f%%" % (worst*100)); print("maps contiguous only through water links", dict(needwater))
