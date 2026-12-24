#!/usr/bin/env python3
"""Real shared borders for the maps of several states, site/data/regions/<ST>.json.

    python scripts/build_region_borders.py            # rewrites the borders in the region files
    python scripts/build_region_borders.py --check    # compares with the stored files, writes nothing

These files listed the neighbours of a triangulation of the block-group centres. This script replaces them:
  edges         pairs of block groups with a common border, also across state lines (site/data/national_borders.json)
  border_km     length of each of these borders
  water_links   pairs without a common border that count as neighbours, from the same file
  area_km2, outer_km
                area of each block group, and the length of its border that it shares with no other block group of the
                region (site/data/shapes/<ST>.json, less the borders across state lines inside the region)
  layers.river, layers.lake
                the pairs above whose centre-to-centre line crosses a river or touches a lake of the same file. The
                drawing page works them out by itself in the same way (shapeCrossings in site/draw/index.html).
Everything else in the files stays as it is.
"""
import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redistricting.borders import load_national, load_shapes  # noqa: E402

DATA = ROOT / "site" / "data"


def column(name, key):
    """One array of a packed national file."""
    d = json.loads((DATA / name).read_text())
    e = next(e for e in d["layout"] if e["name"] == key)
    kind = {"uint8": "u1", "uint16": "<u2"}[e["type"]]
    return np.frombuffer(base64.b64decode(d["bin"]), kind, e["length"], e["offset"]).astype(np.int64)


def side(a, b, p):
    """On which side of the line a-b the point p lies (sign), for arrays of points."""
    return (b[..., 0] - a[..., 0]) * (p[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (p[..., 0] - a[..., 0])


def crossed(xy, links, shapes, closed):
    """Which links cross a line of the shapes; for lakes (closed) also the links with an end inside the water."""
    a, b, hit = xy[links[:, 0]], xy[links[:, 1]], np.zeros(len(links), bool)
    low, high = np.minimum(a, b), np.maximum(a, b)
    wet = np.zeros(len(xy), bool)
    for shape in shapes:
        odd = np.zeros(len(xy), bool)
        for ring in shape["rings"]:
            r = np.asarray(ring, float).reshape(-1, 2)
            if closed and (r[0] != r[-1]).any():
                r = np.vstack([r, r[:1]])
            for p, q in zip(r[:-1], r[1:]):
                near = np.flatnonzero((low <= np.maximum(p, q)).all(axis=1) & (high >= np.minimum(p, q)).all(axis=1))
                u, v = a[near], b[near]
                hit[near[(side(u, v, p) * side(u, v, q) <= 0) & (side(p, q, u) * side(p, q, v) <= 0)]] = True
                if closed and p[1] != q[1]:
                    between = (p[1] > xy[:, 1]) != (q[1] > xy[:, 1])
                    odd ^= between & (xy[:, 0] < (q[0] - p[0]) * (xy[:, 1] - p[1]) / (q[1] - p[1]) + p[0])
        wet |= odd
    return hit | wet[links].any(axis=1)


def flat(pairs):
    return [int(v) for v in np.asarray(pairs).ravel()]


def rounded(values, digits):
    return [round(float(v), digits) for v in values]


def rebuild(region, country, owner, unit, states):
    """The region document with real borders. Its units are those of its state files, one state after the other."""
    index, first = np.full(len(owner), -1, np.int64), 0
    for st in region["states"]:
        here = np.flatnonzero(owner == states.index(st))
        index[here] = first + unit[here]
        first += len(here)
    if first != region["n"]:
        raise SystemExit(f"{region['abbr']}: {first} units in the states, {region['n']} in the file")

    def inside(pairs):
        """The pairs with both ends in the region, as sorted region units, and their places in the list."""
        at = np.flatnonzero((index[pairs] >= 0).all(axis=1))
        p = np.sort(index[pairs[at]], axis=1)
        order = np.lexsort((p[:, 1], p[:, 0]))
        return p[order], at[order]

    (edges, at), (water, _) = inside(country.edges), inside(country.water_links)
    km, state = country.border_km[at], np.asarray(region["ustate"])
    area, outer = (np.concatenate(v) for v in zip(*(load_shapes(st) for st in region["states"])))
    across = state[edges[:, 0]] != state[edges[:, 1]]
    for end in (0, 1):
        outer = outer - np.bincount(edges[across, end], weights=km[across], minlength=len(outer))
    if outer.min() < -0.05:
        raise SystemExit(f"{region['abbr']}: a block group has more border to its neighbours than border")
    links, xy = np.vstack([edges, water]), np.column_stack([region["x"], region["y"]]).astype(float)
    made = {"edges": flat(edges), "border_km": rounded(km, 2), "water_links": flat(water),
            "area_km2": rounded(area, 4), "outer_km": rounded(np.maximum(outer, 0), 2)}
    out = {}
    for key, value in region.items():
        if key == "edges":
            out.update(made)
        elif key not in made:
            out[key] = value
    layers = dict(region["layers"])
    layers["river"] = flat(links[crossed(xy, links, layers["rivers"], False)])
    layers["lake"] = flat(links[crossed(xy, links, layers["lakes"], True)])
    out["layers"] = layers
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the stored files, write nothing")
    check = ap.parse_args().check
    states = json.loads((DATA / "national.json").read_text())["states"]
    owner, unit, country = column("national.json", "state"), column("national_borders.json", "unit"), load_national()
    for path in sorted((DATA / "regions").glob("*.json")):
        old = path.read_text(encoding="utf-8")
        new = rebuild(json.loads(old), country, owner, unit, states)
        text = json.dumps(new, separators=(",", ":"), ensure_ascii=False) + old[len(old.rstrip()):]
        if check:
            if text != old:
                raise SystemExit(f"{path}: differs from a fresh build")
            print(f"{path.name}: equals a fresh build")
            continue
        path.write_text(text, encoding="utf-8")
        print(f"{path.name}: {len(new['edges']) // 2} borders, {len(new['water_links']) // 2} water links, "
              f"{len(new['layers']['river']) // 2} cross a river, {len(new['layers']['lake']) // 2} touch a lake, {len(text) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
