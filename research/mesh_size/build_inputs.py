#!/usr/bin/env python3
"""Inputs of the mesh size study, one file per state, research/mesh_size/inputs/<ST>.npz.

    python research/mesh_size/build_inputs.py [--data DIR] [ST ...]

Unit order is that of site/data/<ST>.json. Edge order is that of the pairs in site/data/graphs/<ST>.json.
The Census files are downloaded once into DIR. SOURCES.md records their sha256.
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import shapefile  # pyshp
import shapely
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from redistricting.data import STATES, load_units  # noqa: E402

DATA = ROOT / "site" / "data"
OUT = Path(__file__).resolve().parent / "inputs"
GENZ = "https://www2.census.gov/geo/tiger/GENZ2020/shp/"
SOURCES = {
    "place": (GENZ + "cb_2020_us_place_500k.zip", "2020 cartographic boundaries, 1:500,000"),
    "cousub": (GENZ + "cb_2020_us_cousub_500k.zip", "2020 cartographic boundaries, 1:500,000"),
    "roads": ("https://www2.census.gov/geo/tiger/TIGER2020/PRIMARYROADS/tl_2020_us_primaryroads.zip",
              "TIGER/Line 2020"),
    "flows": ("https://www2.census.gov/programs-surveys/demo/tables/metro-micro/2020/commuting-flows-2020/table1.xlsx",
              "2016-2020 American Community Survey 5-year commuting flows"),
}


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for key, (url, _) in SOURCES.items():
        paths[key] = folder / url.rsplit("/", 1)[1]
        if not paths[key].exists():
            part = str(paths[key]) + ".part"
            subprocess.run(["curl", "-fsS", "-o", part, url], check=True)
            os.replace(part, paths[key])
    return paths


def reader(path):
    z = zipfile.ZipFile(path)
    stem = path.stem
    return shapefile.Reader(**{ext: io.BytesIO(z.read(f"{stem}.{ext}")) for ext in ("shp", "shx", "dbf")})


def polygons(path):
    """state FIPS -> (GEOIDs, polygons), sorted by GEOID."""
    found = {}
    for item in reader(path).iterShapeRecords():
        rec = item.record.as_dict()
        found.setdefault(rec["STATEFP"], []).append((rec["GEOID"], shape(item.shape.__geo_interface__)))
    out = {}
    for fips, rows in found.items():
        rows.sort(key=lambda r: r[0])
        out[fips] = (np.array([r[0] for r in rows]), np.array([r[1] for r in rows], dtype=object))
    return out


def containing(points, geoms):
    """Index of the polygon that contains each point, -1 if none."""
    at = np.full(len(points), -1, np.int32)
    p, g = shapely.STRtree(geoms).query(points, predicate="intersects")
    # A point on a shared border gets the first polygon by GEOID.
    order = np.lexsort((g, p))[::-1]
    at[p[order]] = g[order]
    return at


def segments(lines):
    """Every straight piece of the given point lists, as one LineString each."""
    pairs = [np.stack([a[:-1], a[1:]], axis=1) for a in lines if len(a) > 1]
    return shapely.linestrings(np.concatenate(pairs)) if pairs else np.array([], dtype=object)


def hits(links, obstacles):
    out = np.zeros(len(links), bool)
    if len(obstacles):
        out[shapely.STRtree(obstacles).query(links, predicate="intersects")[0]] = True
    return out


def lake(rings):
    """Polygon of a lake from flat ring lists. A ring inside another one is an island."""
    area = shapely.Polygon()
    for flat in rings:
        r = np.asarray(flat, float).reshape(-1, 2)
        if len(r) >= 3:
            area = area.symmetric_difference(shapely.make_valid(shapely.Polygon(r)))
    return area


def build(st, places, cousubs, roads):
    site = json.loads((DATA / f"{st.abbr}.json").read_text())
    graph = json.loads((DATA / "graphs" / f"{st.abbr}.json").read_text())
    layers = json.loads((DATA / "layers" / f"{st.abbr}.json").read_text())
    units = load_units(st)
    n = site["n"]
    cty = np.asarray(site["cty"])
    if len(units) != n or graph["n"] != n or (np.array([c["fips"] for c in site["counties"]])[cty] != units.county).any() \
            or (np.asarray(site["pop"]) != units.pop).any():
        raise SystemExit(f"{st.abbr}: site files and population units are not in the same order")
    edges = np.asarray(graph["edges"]).reshape(-1, 2)
    i, j = edges[:, 0], edges[:, 1]
    lonlat = np.column_stack([units.lon, units.lat])
    km = np.column_stack([site["x"], site["y"]]).astype(float)
    points = shapely.points(lonlat)
    out = {}
    for name, table in (("place", places), ("cousub", cousubs)):
        geoid, geoms = table[st.fips]
        out[name] = containing(points, geoms)
        out[f"{name}_geoid"] = geoid
    out["edge_county"] = cty[i] != cty[j]
    for name in ("place", "cousub"):
        out[f"edge_{name}"] = out[name][i] != out[name][j]
    out["edge_road"] = hits(shapely.linestrings(np.stack([lonlat[i], lonlat[j]], axis=1)), roads)
    links = shapely.linestrings(np.stack([km[i], km[j]], axis=1))
    rivers = segments([np.asarray(r, float).reshape(-1, 2) for s in layers["rivers"] for r in s["rings"]])
    out["edge_river"] = hits(links, rivers)
    out["edge_lake"] = hits(links, [lake(s["rings"]) for s in layers["lakes"]])
    outline = shapely.multilinestrings(list(segments([np.asarray(r, float) for poly in site["outline"] for r in poly])))
    shapely.prepare(outline)
    out["state_line_km"] = shapely.distance(shapely.points(km), outline).astype(np.float32)
    out["cz"] = np.asarray(layers["cz"], np.int32)[cty]
    np.savez_compressed(OUT / f"{st.abbr}.npz", **out)
    print(f"{st.abbr}: n {n}, m {len(edges)}, no place {(out['place'] < 0).sum()}, no cousub {(out['cousub'] < 0).sum()}, "
          f"road {out['edge_road'].sum()}, river {out['edge_river'].sum()}, lake {out['edge_lake'].sum()}", flush=True)


def commuting(path):
    """County to county flows among the 50 states and DC."""
    states = {s.fips for s in STATES} | {"11"}
    rows = []
    for r in openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True):
        if len(r) < 9 or not isinstance(r[8], (int, float)):
            continue
        home, work = str(r[0]).zfill(2)[-2:], str(r[4]).zfill(3)
        # The workplace state has three digits. Codes of foreign countries do not start with 0.
        if home in states and work[0] == "0" and work[1:] in states and r[8] > 0:
            rows.append((int(home + r[1]), int(work[1:] + r[5]), int(r[8])))
    home, work, workers = np.array(rows, np.int32).T
    np.savez_compressed(OUT / "commute_county.npz", home=home, work=work, workers=workers)
    print(f"commuting: {len(rows)} county pairs")


def write_sources(paths):
    lines = ["# Sources of the mesh size inputs", "",
             "Census files. Publisher: Census Bureau, public domain.", "",
             "| file | vintage | sha256 | licence |", "|---|---|---|---|"]
    for key, (url, vintage) in SOURCES.items():
        digest = hashlib.sha256(paths[key].read_bytes()).hexdigest()
        lines.append(f"| {url} | {vintage} | {digest} | Census Bureau, public domain |")
    lines += ["", "Files of this repository that are also read: site/data/<ST>.json (unit order, points, counties,",
              "state outline), site/data/graphs/<ST>.json (edge order) and site/data/layers/<ST>.json (Natural Earth",
              "rivers and lakes, and 2020 commuting zones; their sources are recorded in those files).", "",
              "Connecticut: the commuting table uses the nine planning regions (09110 to 09190), while the block",
              "groups use the eight old counties."]
    (OUT / "SOURCES.md").write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("states", nargs="*", help="abbreviations, default all 50")
    ap.add_argument("--data", type=Path, default=Path.home() / ".cache" / "redistricting" / "mesh_size")
    args = ap.parse_args()
    paths = fetch(args.data)
    OUT.mkdir(exist_ok=True)
    write_sources(paths)
    commuting(paths["flows"])
    places, cousubs = polygons(paths["place"]), polygons(paths["cousub"])
    roads = segments([np.asarray(s.points[a:b], float) for s in reader(paths["roads"]).iterShapes()
                      for a, b in zip(s.parts, list(s.parts[1:]) + [len(s.points)])])
    for st in STATES:
        if not args.states or st.abbr in args.states:
            build(st, places, cousubs, roads)


if __name__ == "__main__":
    main()
