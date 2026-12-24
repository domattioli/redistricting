import subprocess,sys,pathlib,os
R=pathlib.Path(sys.argv[1]); os.chdir(R)
M=[("mesh.py","np.argsort(length, kind=\"stable\")","np.argsort(-length, kind=\"stable\")"),
("mesh.py","snap_km: float = 1.5","snap_km: float = 3.0"),
("mesh.py","keep = shapely.within(segs, zone)","keep = shapely.intersects(segs, zone)"),
("mesh.py","if lon.max() - lon.min() > 180:","if False:"),
("mesh.py","k = np.sqrt(2 / np.maximum(den, 1e-12))","k = 2 / np.maximum(den, 1e-12)"),
("mesh.py","return shapely.intersection(cells, domain)","return shapely.intersection(cells[::-1], domain)"),
("mesh.py","tri_ok = keep[inv.reshape(3, -1)].all(axis=0)","tri_ok = keep[inv.reshape(3, -1)].any(axis=0)"),
("data.py","if got != digest:","if False:"),
("data.py","tmp.write_bytes(blob)\n    tmp.replace(dest)\n    return dest\n\n\n# ---","dest.write_bytes(blob)\n    return dest\n\n\n# ---"),
("data.py","pts.append(a if not pts else a[1:])","pts.append(a)"),
("data.py","a = arcs[i] if i >= 0 else arcs[~i][::-1]","a = arcs[i] if i >= 0 else arcs[~i]"),
("data.py","a.zfill(2) + b.zfill(3) + c.zfill(6) + d for","a.zfill(2) + b.zfill(3) + c + d for"),
("data.py","30 MT Montana 1 2","30 MT Montana 1 3"),
("plan.py","order = np.lexsort((centers[:, 0], band))","order = np.lexsort((-centers[:, 0], band))"),
("plan.py","return remap[labels], centers[order]","return remap[labels], centers"),
("plan.py","{a + 1} {b + 1} {c + 1}","{a + 1} {c + 1} {b + 1}"),
("plan.py","self.labels + 1, self.units.pop","self.labels, self.units.pop"),
("plan.py","seed = int(state.fips) if seed is None else seed","seed = 0 if seed is None else seed"),
("render.py","used = {col[j] for j in nbr[d]}","used = set()"),
("render.py","[PALETTE[cols[d]]]","[PALETTE[(cols[d]+1) % 8]]"),
("render.py","#fdd49e","#e41a1c"),
("cli.py","seats_year=a.seats_year","seats_year=2020"),
("cli.py","tol=a.tolerance, county_weight=a.county_weight","tol=0.2, county_weight=a.county_weight"),
("cli.py","init=a.init","init='rcb'"),
]
T=["tests/"+t for t in ("test_mesh_graph.py","test_mesh_projection.py","test_data_readers.py","test_plan_outputs.py","test_render_maps.py","test_cli_end_to_end.py")]
sel={"mesh.py":T[:2]+T[3:4],"data.py":T[2:3],"plan.py":T[3:4],"render.py":T[4:5],"cli.py":T[5:]}
for f,a,b in [m for m in M if m[1].startswith(('pts.append','tol=a'))]:
    p=R/"redistricting"/f; s=p.read_text(); assert s.count(a)>=1,(f,a)
    p.write_text(s.replace(a,b,1))
    r=subprocess.run([sys.executable,"-m","pytest","-q","-x","-p","no:cacheprovider",*sel[f]],capture_output=True,text=True)
    p.write_text(s); print("KILLED" if r.returncode==1 else f"SURVIVED({r.returncode})",f,a[:60].replace("\n"," "),flush=True)
