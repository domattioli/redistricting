"""Block-level balancing for any stored block-group map, starting with the congressional consensus maps (added 2026-12-18).

In short (for people): federal law wants congressional districts equal to within about one person. Our maps are built
from block groups (about 1,400 people each), so they stop around a few thousand people apart. ``blocks.py`` already
fixes that for the Fair Lines solver plans; this does the same for the consensus maps (and the official maps), by
handing every census block to its block group's district and moving a few hundred border blocks until each district
is within one person of the others, keeping each district in one piece. The audit (``audit_rules.py``) then counts the
map as meeting the federal standard. ``python -m redistricting_addons.blocks_consensus --state RI`` (or ``--all``).

For AI agents (detailed):
- Same method and helpers as ``blocks.refine_state`` (TIGER/Line 2020 tabblock20, rook adjacency, water links, contiguity
  repair, then balancing with ``blocks.Plan``); only the source labels differ: ``--plan consensus`` (default) reads
  ``site/data/consensus/<ST>.staple.census.json`` ``labels`` (site unit order = ``cenpop.geoids``), ``--plan official``
  reads ``site/data/<ST>.json`` ``current``. Outputs ``site/data/blocks/<ST>.<plan>.json`` and ``.bef.csv.gz`` in the
  ``blocks.py`` format, plus ``changed_vs_source_pct`` (share of people whose district differs from the block-group map).
- ``--all`` skips at-large states and states already done unless ``--redo``. Downloads are cached by ``blocks.block_files``.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import time

import numpy as np

from . import cenpop, census_year
from .blocks import OUT, Plan, block_adjacency, block_files, join_components
from .ensemble import ROOT
from .graphs import read_dbf, read_polygons


def source_labels(st: str, plan: str):
    site = json.loads((ROOT / "site" / "data" / f"{st}.json").read_text(encoding="utf-8"))
    if plan == "consensus":
        lab = json.loads((ROOT / "site" / "data" / "consensus" / f"{st}.staple.census.json").read_text(encoding="utf-8"))["labels"]
    else:
        lab = site["current"]
    return site, np.asarray(lab, np.int64)


def bg_water_edges(st: str, bg: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Block edges for the census graph's block-group water links (``site/data/graphs/<ST>.json``): for each linked
    pair of block groups, join their two closest blocks. Without this, ``join_components`` links an island to its
    nearest block, which may sit in another district than the one the block-group map (drawn with these links) chose."""
    from scipy.spatial import cKDTree
    g = json.loads((ROOT / "site" / "data" / "graphs" / f"{st}.json").read_text(encoding="utf-8"))
    wl = np.asarray(g.get("water_links", []), np.int64).reshape(-1, 2)
    if not len(wl):
        return np.zeros((0, 2), np.int64)
    order = np.argsort(bg, kind="stable")
    starts = np.searchsorted(bg[order], np.arange(bg.max() + 2))
    members = lambda u: order[starts[u]:starts[u + 1]]
    out = []
    for u, v in wl.tolist():
        a, b = members(u), members(v)
        if not len(a) or not len(b):
            continue
        d, j = cKDTree(xy[b]).query(xy[a])
        i = int(np.argmin(d))
        out.append((int(a[i]), int(b[j[i]])))
    return np.asarray(out, np.int64).reshape(-1, 2)


def refine(st: str, plan: str = "consensus") -> dict:
    t0 = time.perf_counter()
    site, bg_labels = source_labels(st, plan)
    fips, k = site["fips"], int(site["seats"])
    geoids = cenpop.geoids(fips)
    if len(geoids) != len(bg_labels):
        raise ValueError(f"{st}: {len(bg_labels)} labels for {len(geoids)} block groups")
    geo_index = {g: i for i, g in enumerate(geoids)}
    shp, shx, dbf_path, sha = block_files(fips)
    t_dl = time.perf_counter()
    f = census_year.src("blocks")
    dbf = read_dbf(dbf_path, [f["geoid_field"], f["pop_field"], f["lat_field"], f["lon_field"]])
    dbf = {"GEOID20": dbf[f["geoid_field"]], "POP20": dbf[f["pop_field"]], "INTPTLAT20": dbf[f["lat_field"]],
           "INTPTLON20": dbf[f["lon_field"]]}  # keys keep the 2020 names below; the year's own fields are read
    n = len(dbf["GEOID20"])
    pop = dbf["POP20"].astype(np.int64)
    bg = np.array([geo_index[g[:12]] for g in dbf["GEOID20"]])
    polys = read_polygons(shp, shx, range(n))
    edges = block_adjacency(polys, n)
    del polys
    lat = dbf["INTPTLAT20"].astype(float); lon = dbf["INTPTLON20"].astype(float)
    xy = np.column_stack([111.195 * lon * np.cos(np.radians(lat.mean())), 111.195 * lat])
    edges = np.r_[edges, bg_water_edges(st, bg, xy)]  # the map's own water links, so islands stay where it put them
    edges, links = join_components(n, edges, xy)
    t_graph = time.perf_counter()
    p = Plan(bg_labels[bg], pop, edges, k)
    ideal = pop.sum() / k
    dev = lambda: {"max_abs_persons": int(np.max(np.abs(p.pops - ideal)) + 0.5), "range_persons": int(p.pops.max() - p.pops.min()),
                   "max_abs_pct": round(float(100 * np.max(np.abs(p.pops / ideal - 1))), 4)}
    before = {**dev(), "pieces": int(p.pieces()[0]), "cut_block_edges": p.cut()}
    rb, rp = p.repair()
    after_repair = {**dev(), "pieces": int(p.pieces()[0])}
    bb, bp = p.balance()
    after = {**dev(), "pieces": int(p.pieces()[0]), "cut_block_edges": p.cut()}
    changed = p.lab != bg_labels[bg]
    OUT.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["GEOID20", "district"])
    for g, d in zip(dbf["GEOID20"], p.lab + 1):
        w.writerow([g, int(d)])
    bef = OUT / f"{st}.{plan}.bef.csv.gz"
    with gzip.GzipFile(bef, "wb", mtime=0) as fh:
        fh.write(buf.getvalue().encode("ascii"))
    report = {
        "v": 1, "abbr": st, "plan": plan, "districts": k, "blocks": int(n), "people": int(pop.sum()),
        "ideal": round(float(ideal), 2),
        "source": f"TIGER/Line {census_year.fmt('blocks', fips=fips)[1]} (sha256 {sha}); {f['pop_field']}; rook adjacency; "
                  f"{len(links)} water links join islands to their nearest block; labels from {plan}",
        "block_edges": int(len(edges)), "water_links": int(len(links)),
        "before": before, "after_repair": after_repair, "after": after,
        "repair": {"blocks_moved": int(rb), "people_moved": int(rp)},
        "balance": {"blocks_moved": int(bb), "people_moved": int(bp)},
        "blocks_changed_from_block_group_plan": int(changed.sum()),
        "people_changed_from_block_group_plan": int(pop[changed].sum()),
        "changed_vs_source_pct": round(float(100 * pop[changed].sum() / pop.sum()), 3),
        "district_populations": p.pops.tolist(),
        "seconds": {"download_and_read": round(t_dl - t0, 1), "graph": round(t_graph - t_dl, 1),
                    "refine": round(time.perf_counter() - t_graph, 1)},
        "bef": bef.name,
    }
    (OUT / f"{st}.{plan}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m redistricting_addons.blocks_consensus", description=__doc__.split("\n\n")[0])
    ap.add_argument("--state", nargs="*", default=[], help="two-letter codes")
    ap.add_argument("--all", action="store_true", help="every state with a consensus map")
    ap.add_argument("--plan", choices=["consensus", "official"], default="consensus")
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args(argv)
    states = [s.upper() for s in a.state]
    if a.all:
        states = sorted(p.name[:2] for p in (ROOT / "site" / "data" / "consensus").glob("[A-Z][A-Z].staple.census.json"))
    for st in states:
        if not a.redo and (OUT / f"{st}.{a.plan}.json").exists():
            continue
        try:
            r = refine(st, a.plan)
        except Exception as e:  # keep going across states; the audit shows which are missing
            print(f"{st} {a.plan}: error {e!r}", flush=True)
            continue
        print(f"{st} {a.plan}: {r['blocks']} blocks; range {r['before']['range_persons']} -> {r['after']['range_persons']} people, "
              f"{r['after']['pieces']} pieces for {r['districts']}; {r['changed_vs_source_pct']}% of people changed; {r['seconds']}",
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
