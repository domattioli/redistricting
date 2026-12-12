"""Idaho worked example: numbers and map pictures for the lay explainer doc (2026-12-07).

Run from the redistricting repo with PYTHONPATH=. ; writes into this script's folder (out/).
- 2026 Governor (unofficial, enhancedvoting state portal, county totals) spread to block groups in proportion to
  each block group's 2024 president vote for the same party (the same method the repo uses for 2024).
- Enacted legislative map: TIGERweb 2026 SLDU (Idaho's 2022 plan) by block-group population centre (CenPop2020).
"""
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Point, shape, Polygon, MultiPolygon

from redistricting_addons import batch, cenpop
from redistricting_addons.consensus import SCHEMES, align
from redistricting_addons.ensemble import ROOT, load_state

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
NAMES = {"recom": "Plain", "counties": "Counties", "towns": "Towns", "schools": "School districts", "zip": "Zip codes",
         "watersheds": "Watersheds", "nature": "Natural features"}
ORDER = ["recom", "counties", "towns", "schools", "zip", "watersheds", "nature"]

g = load_state(ROOT / "site" / "data" / "ID.json", graph="census", sci=False)
raw = json.loads((ROOT / "site" / "data" / "ID.json").read_text(encoding="utf-8"))
n, pop = g.n, g.pop.astype(float)
cty = np.asarray(raw["cty"])
cnames = [c["name"] for c in raw["counties"]]

# ---- 2026 governor, county totals -> block groups
gov = json.loads((HERE / "dl" / "gov.json").read_text(encoding="utf-8"))["ballotItemWithBreakdown"]
ctot = {}
for b in gov["breakdownResults"]:
    nm = b["locality"]["name"][0]["text"].replace(" County", "")
    d = sum(o["voteCount"] for o in b["ballotOptions"] if (o.get("party") or {}).get("abbreviation") == "DEM")
    r = sum(o["voteCount"] for o in b["ballotOptions"] if (o.get("party") or {}).get("abbreviation") == "REP")
    ctot[nm] = (d, r, b["voteTotal"])
assert set(ctot) == set(cnames), set(cnames) ^ set(ctot)
p24 = g.elections["pres2024"]
d24, r24 = np.asarray(p24["d"], float), np.asarray(p24["r"], float)
d26, r26 = np.zeros(n), np.zeros(n)
for ci, nm in enumerate(cnames):
    m = cty == ci
    cd, cr, _ = ctot[nm]
    d26[m] = cd * d24[m] / max(d24[m].sum(), 1e-9)
    r26[m] = cr * r24[m] / max(r24[m].sum(), 1e-9)
EL = {"pres2024": (d24, r24), "gov2026": (d26, r26)}
gov_state = {o["name"][0]["text"]: o["voteCount"] for o in gov["summaryResults"]["ballotOptions"]}


def lean(lab, k):
    lab = np.asarray(lab)
    out = {}
    for e, (d, r) in EL.items():
        D = np.bincount(lab, weights=d, minlength=k)
        R = np.bincount(lab, weights=r, minlength=k)
        sh = D / (D + R)
        out[e] = {"seats_d": int((sh > 0.5).sum()), "shares": [round(float(s), 4) for s in sh]}
    return out


def devs(lab, k):
    p = np.bincount(np.asarray(lab), weights=pop, minlength=k)
    return round(float(np.abs(p / (pop.sum() / k) - 1).max() * 100), 2)


# ---- enacted legislative map from TIGERweb polygons
rows = cenpop.rows("16")
lat = np.array([float(r[5]) for r in rows])
lon = np.array([float(r[6]) for r in rows])
gj = json.loads((HERE / "dl" / "sldu2026.geojson").read_text(encoding="utf-8"))
polys = [(int(f["properties"]["SLDU"]) - 1, shape(f["geometry"])) for f in gj["features"]]
pts = shapely.points(lon, lat)
sen_off = np.full(n, -1)
for i, poly in polys:
    sen_off[shapely.contains(poly, pts)] = i
miss = np.where(sen_off < 0)[0]
for u in miss:  # nearest district
    sen_off[u] = min(polys, key=lambda t: t[1].distance(pts[u]))[0]

res = {"gov2026_state": gov_state, "gov2026_official": gov.get("reportingStatus"),
       "gov2026_two_party_d": round(sum(v[0] for v in ctot.values()) / sum(v[0] + v[1] for v in ctot.values()), 4),
       "pres2024_two_party_d": round(d24.sum() / (d24.sum() + r24.sum()), 4), "sen_off_missing": len(miss),
       "chambers": {}}

for chamber, k, emaps, efile, cons_p, off in [
        ("congress", 2, batch.MAPS, lambda s: ROOT / "site/data/ensembles" / f"ID{s}.json",
         ROOT / "site/data/consensus/ID.staple.census.json", np.asarray(g.plans["official"])),
        ("senate", 35, ROOT / "site/data/legislative/senate/ensembles/maps",
         lambda s: ROOT / "site/data/legislative/senate/ensembles" / f"ID{s}.json",
         ROOT / "site/data/legislative/senate/consensus/ID.staple.census.json", sen_off)]:
    ch = {"schemes": {}}
    cons = json.loads(cons_p.read_text(encoding="utf-8")) if cons_p.exists() else None
    ref = np.asarray(cons["labels"]) if cons else None
    for s in ORDER:
        suf = SCHEMES[s]
        ens = json.loads(efile(suf).read_text(encoding="utf-8"))
        mp = json.loads((emaps / f"ID{suf}.json").read_text(encoding="utf-8"))
        ok, tv, sh = batch.check(ens, 0.10, 0.01)
        maps = [mp["typical"], *mp["final"]]
        if ref is not None:
            maps = [align(np.asarray(m), ref, pop, k) for m in maps]
        hist = {e: ens["elections"][e]["seats_d_histogram"] for e in ("pres2016", "pres2020", "pres2024")}
        ch["schemes"][s] = {"name": NAMES[s], "settled": ok, "seats_tv": tv, "share_diff": sh,
                            "samples": ens["samples"], "moves_per_chain": ens["params"]["moves_per_chain"],
                            "county_splits_median": ens["county_splits"]["quantiles"][2],
                            "cut_edges_median": ens["cut_edges"]["quantiles"][2],
                            "seats_hist": hist, "maps": [lean(m, k) for m in maps],
                            "same_as_consensus": [round(float(pop[np.asarray(m) == ref].sum() / pop.sum()), 3)
                                                  for m in maps] if ref is not None else None}
        np.save(OUT / f"{chamber}.{s}.npy", np.asarray(maps))
    if cons:
        ch["consensus"] = {k2: cons[k2] for k2 in ("agree_mean_pop", "agree_raw_mean_pop", "max_dev_pct",
                                                   "repair_changed_pop_pct", "inputs") if k2 in cons}
        ch["consensus"]["lean"] = lean(ref, k)
        np.save(OUT / f"{chamber}.consensus.npy", ref)
        np.save(OUT / f"{chamber}.agree.npy", np.asarray(cons["agree"]))
        offa = align(off, ref, pop, k)
    else:
        offa = off
    ch["official"] = {"lean": lean(offa, k), "max_dev_pct": devs(offa, k),
                      "same_as_consensus": round(float(pop[offa == ref].sum() / pop.sum()), 3) if cons else None}
    np.save(OUT / f"{chamber}.official.npy", offa)
    res["chambers"][chamber] = ch

np.save(OUT / "d24.npy", d24); np.save(OUT / "r24.npy", r24); np.save(OUT / "d26.npy", d26); np.save(OUT / "r26.npy", r26)
(OUT / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
with open(OUT / "gov2026_by_county.csv", "w", encoding="utf-8") as f:
    f.write("county,pickens_d,little_r,all_votes\n")
    for nm in cnames:
        f.write(f"{nm},{ctot[nm][0]},{ctot[nm][1]},{ctot[nm][2]}\n")
print(json.dumps({k: v for k, v in res.items() if k != "chambers"}, indent=1))
for c, ch in res["chambers"].items():
    print("==", c, "consensus" in ch)
    for s, v in ch["schemes"].items():
        print(f" {v['name']:18} settled={v['settled']} tv={v['seats_tv']} sh={v['share_diff']} "
              f"seats24={[m['pres2024']['seats_d'] for m in v['maps']]} seats26={[m['gov2026']['seats_d'] for m in v['maps']]} "
              f"hist24={v['seats_hist']['pres2024']} same={v['same_as_consensus']}")
    if "consensus" in ch:
        print(" consensus", ch["consensus"]["agree_mean_pop"], {e: x["seats_d"] for e, x in ch["consensus"]["lean"].items()})
    print(" official", ch["official"]["max_dev_pct"], ch["official"]["same_as_consensus"],
          {e: x["seats_d"] for e, x in ch["official"]["lean"].items()})
