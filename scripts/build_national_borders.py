#!/usr/bin/env python3
"""Real shared borders of all 239,209 block groups of the 50 states, also across state lines.

    python scripts/build_national_borders.py            # writes site/data/national_borders.json
    python scripts/build_national_borders.py --check    # compares with the stored file, writes nothing

Input: the Census Bureau's 2020 boundary file (redistricting/borders.py downloads it once, 104 MB, pinned sha256) and
the files in site/data. The borders inside each state are derived again from the Census file and must equal
site/data/graphs/<ST>.json (made by GitHub user Meme-Bo22, pull request #3); the build stops if they do not.

Output, in the unit order of site/data/national.json (which is not the order of the state files):
  fwd, adj      real borders as forward lists, packed like the ones in national.json
  km            length of each border, LEB128, in steps of 10 m, in the order of fwd/adj (0 = shorter than 5 m)
  unit          position of the unit in its own state file (its state is `state` in national.json)
  water_links   pairs without a common border that count as neighbours: those of the state files, plus the shortest
                links that tie the remaining parts (Alaska, Hawaii) to the rest of the country
"""
import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redistricting.borders import R_EARTH_KM, boundary_file, load_graph, read_boundary_file, shared_borders  # noqa: E402
from redistricting.data import load_units  # noqa: E402

DATA = ROOT / "site" / "data"
OUT = DATA / "national_borders.json"


def leb128(values):
    """Unsigned LEB128 bytes of non-negative integers."""
    values = np.asarray(values, np.int64)
    width = np.maximum(1, np.ceil(np.log2(values + 1) / 7).astype(int))
    part = np.arange(width.sum()) - np.repeat(np.cumsum(width) - width, width)
    data = (np.repeat(values, width) >> (7 * part)) & 127
    data[part < np.repeat(width, width) - 1] |= 128
    return data.astype(np.uint8)


def conic(lon, lat, lon0, center, parallels):
    """d3.geoConicEqualArea with rotate([-lon0, 0]), as unscaled plane coordinates (y up)."""
    p1, p2 = np.radians(parallels)
    n = (np.sin(p1) + np.sin(p2)) / 2
    c = 1 + np.sin(p1) * (2 * n - np.sin(p1))
    r0 = np.sqrt(c) / n

    def raw(lam, phi):
        r = np.sqrt(c - 2 * n * np.sin(phi)) / n
        return r * np.sin(n * lam), r0 - r * np.cos(n * lam)

    lam = np.radians((np.asarray(lon) - lon0 + 540) % 360 - 180)
    x, y = raw(lam, np.radians(lat))
    cx, cy = raw(np.radians(center[0]), np.radians(center[1]))
    return x - cx, y - cy


def page_position(abbr, lon, lat, km):
    """Where national.json draws a point: d3.geoAlbersUsa (scale 1300), with Alaska and Hawaii as insets."""
    k = 1300 * km
    if abbr == "AK":
        x, y = conic(lon, lat, -154, (-2, 58.5), (55, 65))
        return np.column_stack([k * (0.35 * x - 0.307), k * (0.35 * y - 0.201)])
    if abbr == "HI":
        x, y = conic(lon, lat, -157, (-3, 19.9), (8, 18))
        return np.column_stack([k * (x - 0.205), k * (y - 0.212)])
    x, y = conic(lon, lat, -96, (-0.6, 38.7), (29.5, 45.5))
    return np.column_stack([k * x, k * y])


def country():
    """GEOID, lon and lat of every unit of national.json, and its position in its own state file."""
    d = json.loads((DATA / "national.json").read_text())
    raw, kinds = base64.b64decode(d["bin"]), {"float32": "<f4", "uint16": "<u2", "uint8": "u1"}
    a = {e["name"]: np.frombuffer(raw, kinds[e["type"]], e["length"], e["offset"]) for e in d["layout"]}
    n = d["n"]
    geoid, lon, lat, unit = np.empty(n, "U12"), np.empty(n), np.empty(n), np.empty(n, np.int64)
    for i, abbr in enumerate(d["states"]):
        s, u = json.loads((DATA / f"{abbr}.json").read_text()), load_units(abbr)
        if u.pop.tolist() != s["pop"]:
            raise SystemExit(f"{abbr}: the state file does not have the units of the Census file")
        here = np.flatnonzero(a["state"] == i)
        far, at = cKDTree(page_position(abbr, u.lon, u.lat, d["frame"]["km_per_px"])).query(np.column_stack([a["x"][here], a["y"][here]]))
        votes = [(f"{e}_{p}", s["elections"][e][p]) for e in d["elections"] for p in "dr"]
        if len(set(at.tolist())) != len(u) or any((a[c][here] != np.asarray(v)[at]).any() for c, v in [("pop", s["pop"]), *votes]):
            raise SystemExit(f"{abbr}: the units of national.json could not be matched (largest distance {far.max():.3f} km)")
        geoid[here], lon[here], lat[here], unit[here] = u.geoid[at], u.lon[at], u.lat[at], at
        print(f"{abbr}: {len(u)} units matched, largest distance {1000 * far.max():.1f} m", file=sys.stderr)
    return d, a["state"].astype(int), geoid, lon, lat, unit


def join_parts(n, links, lon, lat):
    """The shortest links that make the graph one piece, always from the smallest part to its nearest unit."""
    p, t = np.radians(lat), np.radians(lon)
    ball = R_EARTH_KM * np.column_stack([np.cos(p) * np.cos(t), np.cos(p) * np.sin(t), np.sin(p)])
    added, km = [], []
    while True:
        e = np.vstack([links, np.array(added, np.int64).reshape(-1, 2)])
        count, part = connected_components(sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
        if count == 1:
            return added, km
        small = part == np.argmin(np.bincount(part))
        inside, outside = np.flatnonzero(small), np.flatnonzero(~small)
        chord, at = cKDTree(ball[outside]).query(ball[inside])
        i = int(np.argmin(chord))
        added.append(sorted((int(inside[i]), int(outside[at[i]]))))
        km.append(2 * R_EARTH_KM * np.arcsin(chord[i] / (2 * R_EARTH_KM)))


def build():
    d, state, geoid, lon, lat, unit = country()
    n = d["n"]
    names, outlines = read_boundary_file(boundary_file())
    position = {g: i for i, g in enumerate(geoid)}  # DC, Puerto Rico and the island areas are not on the site
    here = np.array([position.get(g, -1) for g in names])
    pairs, km = shared_borders(outlines)
    pairs = here[pairs]
    keep = (pairs >= 0).all(axis=1)
    pairs, km = np.sort(pairs[keep], axis=1), km[keep]
    order = np.lexsort((pairs[:, 1], pairs[:, 0]))
    pairs, km = pairs[order], km[order]

    water, water_km = [], []
    for i, abbr in enumerate(d["states"]):
        g = load_graph(abbr)
        there = np.empty(g.n, np.int64)
        there[unit[state == i]] = np.flatnonzero(state == i)
        mine = (state[pairs] == i).all(axis=1)
        listed = np.sort(there[g.edges], axis=1)
        o = np.lexsort((listed[:, 1], listed[:, 0]))
        if not np.array_equal(listed[o], pairs[mine]) or np.abs(g.border_km[o] - km[mine]).max() > 0.003:
            raise SystemExit(f"{abbr}: site/data/graphs/{abbr}.json does not equal the borders in the Census file")
        water += np.sort(there[g.water_links], axis=1).tolist()
        water_km += g.water_link_km.tolist()
    added, added_km = join_parts(n, np.vstack([pairs, np.array(water)]), lon, lat)
    for (i, j), length in zip(added, added_km):
        print(f"extra link: {d['states'][state[i]]} {geoid[i]} - {d['states'][state[j]]} {geoid[j]}, {length:.0f} km", file=sys.stderr)

    fwd = np.bincount(pairs[:, 0], minlength=n)
    first = np.r_[True, pairs[1:, 0] != pairs[:-1, 0]]
    gaps = np.where(first, pairs[:, 1] - pairs[:, 0], pairs[:, 1] - np.r_[0, pairs[:-1, 1]])
    arrays = [("fwd", "uint8", fwd.astype("u1")), ("adj", "uint8", leb128(gaps)),
              ("km", "uint8", leb128(np.round(100 * km).astype(np.int64))), ("unit", "uint16", unit.astype("<u2"))]
    if fwd.max() > 255 or unit.max() > 65535:
        raise SystemExit("a number does not fit its type")
    layout, blob = [], b""
    for name, kind, values in arrays:
        layout.append({"name": name, "type": kind, "offset": len(blob), "length": len(values), "bytes": values.nbytes})
        blob += values.tobytes()
    return {
        "v": 1, "n": n, "edges": len(pairs), "cross_edges": int((state[pairs[:, 0]] != state[pairs[:, 1]]).sum()),
        "source": "Census 2020 cartographic boundary file cb_2020_us_bg_500k (public domain): two block groups are neighbours "
                  "when they share a stretch of border; one corner is not enough. Unit order of national.json; DC is not included",
        "water_links": [int(v) for pair in water + added for v in pair],
        "water_link_km": [round(float(v), 2) for v in water_km + added_km],
        "encoding": "base64 little-endian typed arrays per 'layout'; edges = forward CSR as in national.json: fwd[a] = count of "
                    "neighbours b>a, adj = LEB128 gaps (first b-a, then b minus previous b); km = LEB128 border length per edge in "
                    "steps of 10 m; unit = index of the unit in its own state file",
        "layout": layout, "bin": base64.b64encode(blob).decode(),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the stored file and write nothing")
    check = ap.parse_args().check
    text = json.dumps(build(), separators=(",", ":"))
    if check:
        same = text == OUT.read_text()
        print("the stored file equals a fresh build" if same else "the stored file differs from a fresh build")
        return 0 if same else 1
    OUT.write_text(text)
    print(f"wrote {OUT} ({len(text) / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
