import sys, re, json, time, warnings, numpy as np, shapely
sys.path.insert(0,'.')
from scipy.spatial import Delaunay
from redistricting import STATES, load_units
from redistricting.plan import generate_plan
from redistricting.render import district_colors
from redistricting.mesh import _dedupe, LAEA, is_connected, unit_cells
F="/tmp/claude-0/s/074746510438/scratchpad/cenpop/CenPop2020_Mean_BG.txt"
tab={}
for l in open("docs/METHOD.md"):
    m=re.match(r"\| ([A-Z]{2}) \| (\d+) \| ([\d,]+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \| (\d+) \|",l)
    if m: tab[m[1]]=(int(m[2]),int(m[3].replace(",","")),float(m[4]),float(m[5]),float(m[6]),int(m[7]))
todo=sys.argv[1:] or [s.abbr for s in STATES]
for a in todo:
    t=time.time(); p=generate_plan(a,cenpop_path=F); s=p.stats
    pr=p.proj; x,y=pr.forward(p.units.lon,p.units.lat); raw=np.column_stack([x,y]); dd=_dedupe(raw)
    got=(p.k,len(p.units),round(s.max_abs_deviation_pct,3),round(s.mean_polsby_popper,3),round(s.mean_reock,3),s.counties_split)
    geo=[pr.unproject_geom(g) for g in p.districts]
    b=shapely.total_bounds(np.array(geo))
    cells=unit_cells(p.mesh.xy,p.mesh.domain)
    ty={g.geom_type for g in p.districts}; cty={}
    for c in cells: cty[c.geom_type]=cty.get(c.geom_type,0)+1
    cols=district_colors(p.districts); tr=shapely.STRtree(p.districts); i,j=tr.query(p.districts,predicate="intersects"); bad=int(((i<j)&(cols[i]==cols[j])).sum())
    cent_out=int((~shapely.contains(shapely.buffer(p.mesh.domain,1.5),shapely.points(p.mesh.xy))).sum())
    ref=json.load(open(f"site/data/{a}.json")); e=np.array(ref["edges"]).reshape(-1,2); es={tuple(sorted(q)) for q in e.tolist()}; m={tuple(q) for q in p.mesh.edges.tolist()}
    lab_eq=None
    print(a,"OK" if got==tab.get(a) else ("DIFF",got,tab.get(a)),"contig",s.all_contiguous,"types",ty,"cells",cty,"empty",int(shapely.is_empty(cells).sum()),"geovalid",all(shapely.is_valid(np.array(geo))),"lon",round(b[0],2),round(b[2],2),"moved",int((dd!=raw).any(1).sum()),"coplanar",len(Delaunay(p.mesh.xy).coplanar),"conn",is_connected(p.mesh.adjacency()),"clash",bad,"out",cent_out,"br",len(p.mesh.bridges),"edgediff",len(es^m),"plan_eq",float(np.mean(np.array(ref["plan"])==p.labels)) if p.k>1 else 1.0,round(time.time()-t,1),flush=True)
