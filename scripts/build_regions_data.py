#!/usr/bin/env python3
"""Build the data of the page site/regions/ ("Re-draw the states").

    python scripts/build_regions_data.py --sources FOLDER          # write site/data/borderless.json and its votes file
    python scripts/build_regions_data.py --sources FOLDER --check  # build again, compare with the stored files

The building blocks are the 435 districts of site/data/borderless_plan.json (scripts/build_borderless_plan.py).
For the page they are reduced to what it needs:

* people per district, and how many of them live in each of today's states and counties
* which districts touch, along how many km of true border, and which are joined by a listed water link
* the water links inside districts: how many, and where the ones a visitor can see lie
* the shape of every district and today's state lines, simplified, on the same map frame as the other pages
* the largest cities, to name the new states

FOLDER holds the public Census Bureau files below; a missing one is downloaded. Each is checked against its sha256.
Votes go to a second file, site/data/borderless_votes.json. The page loads it only when a visitor asks how a
finished map voted; the drawing never sees it. Needs numpy, scipy, shapely and openpyxl.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import build_borderless_plan as plan_file  # noqa: E402
from redistricting import borders, data  # noqa: E402

DATA = ROOT / "site" / "data"
OUT, VOTES = DATA / "borderless.json", DATA / "borderless_votes.json"
CENSUS = "https://www2.census.gov/"
SOURCES = {
    # Block group shapes, 2020, 1:500,000
    "cb_2020_us_bg_500k.zip": ("geo/tiger/GENZ2020/shp/cb_2020_us_bg_500k.zip", borders.BOUNDARY_SHA256),
    # Census regions (4) and divisions (9)
    "state-geocodes-v2020.xlsx": ("programs-surveys/popest/geographies/2020/state-geocodes-v2020.xlsx",
                                  "7b9eadeac5dcd5dc4f56abfcbb4841190722ae887d892dee387351136b655f0f"),
    # A point inside every city, 2020
    "2020_Gaz_place_national.zip": ("geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_place_national.zip",
                                    "6e5745b3e1adf7a1e024a988301d484697e2a0f25b3cf10114eef676f09d5c18"),
    # People per city; column ESTIMATESBASE2020 is the count of April 1, 2020
    "sub-est2022.csv": ("programs-surveys/popest/datasets/2020-2022/cities/totals/sub-est2022.csv",
                        "68f32c2b125db5bd3c32e01cf604dfb72be8f48e3bffb3fb7496cbc99be8adcf"),
}
GRID = 20  # shapes are stored in steps of 1/20 px of the 975 x 610 px map frame
BOROUGHS = {"36061": None, "36047": "Brooklyn", "36081": "Queens", "36005": "The Bronx", "36085": "Staten Island"}


def source(folder, name):
    """The bytes of a source file, downloaded into the folder if missing, and always checked."""
    path, (where, digest) = folder / name, SOURCES[name]
    if not path.exists():
        with urllib.request.urlopen(CENSUS + where, timeout=300) as answer:
            path.write_bytes(answer.read())
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != digest:
        raise SystemExit(f"{path}: not the file this script was written for (sha256 differs)")
    return blob


# ---------------------------------------------------------------- the map frame


def _conic(lon, lat, turn, center, parallels, scale, at):
    """d3.geoConicEqualArea on a unit sphere."""
    s0, s1 = np.sin(np.radians(parallels))
    n = (s0 + s1) / 2
    c = 1 + s0 * (2 * n - s0)
    r0 = np.sqrt(c) / n

    def raw(lo, la):
        r = np.sqrt(c - 2 * n * np.sin(np.radians(la))) / n
        a = n * np.radians((lo + 180) % 360 - 180)
        return r * np.sin(a), r0 - r * np.cos(a)

    x, y = raw(lon + turn, lat)
    cx, cy = raw(np.array(center[0]), np.array(center[1]))
    return at[0] + scale * (x - cx), at[1] - scale * (y - cy)


def to_frame(lon, lat, abbr):
    """Pixel in the frame of national.json: d3.geoAlbersUsa, scale 1300, 975 x 610, with Alaska and Hawaii as insets."""
    k, tx, ty = 1300.0, 487.5, 305.0
    if abbr == "AK":
        return _conic(lon, lat, 154, (-2, 58.5), (55, 65), 0.35 * k, (tx - 0.307 * k, ty + 0.201 * k))
    if abbr == "HI":
        return _conic(lon, lat, 157, (-3, 19.9), (8, 18), k, (tx - 0.205 * k, ty + 0.212 * k))
    return _conic(lon, lat, 96, (-0.6, 38.7), (29.5, 45.5), k, (tx, ty))


# ---------------------------------------------------------------- shapes


def segments(outlines, unit):
    """Every straight stretch of a block group outline: its two end points and the units on both sides (-1: none)."""
    parts, row = shapely.get_parts(outlines, return_index=True)
    xy, ring = shapely.get_coordinates(parts, return_index=True)
    same = ring[1:] == ring[:-1]
    who = unit[row[ring[1:][same]]]
    code = np.round(xy * 1e6).astype(np.int64)
    key = (code[:, 0] + 200_000_000) * 400_000_000 + code[:, 1] + 100_000_000
    a, b = key[:-1][same], key[1:][same]
    keep = who >= 0
    lo, hi, who = np.minimum(a, b)[keep], np.maximum(a, b)[keep], who[keep]
    order = np.lexsort((hi, lo))
    lo, hi, who = lo[order], hi[order], who[order]
    first = np.flatnonzero(np.r_[True, (lo[1:] != lo[:-1]) | (hi[1:] != hi[:-1])])
    count = np.diff(np.r_[first, len(lo)])
    if count.max() > 2:
        raise SystemExit("three block groups on one line: the boundary file is not what this script expects")
    second = np.where(count == 2, who[np.minimum(first + 1, len(who) - 1)], -1)
    return lo[first], hi[first], who[first], second


def chains(lo, hi, left, right):
    """Join segments with the same two sides into lines. Yields (side, side, keys along the line)."""
    order = np.lexsort((right, left))
    lo, hi, left, right = lo[order], hi[order], left[order], right[order]
    cut = np.flatnonzero((left[1:] != left[:-1]) | (right[1:] != right[:-1])) + 1
    ends = {}
    for at in np.split(np.arange(len(lo)), cut):
        for p, q in zip(lo[at].tolist(), hi[at].tolist()):
            ends[p] = ends.get(p, 0) + 1
            ends[q] = ends.get(q, 0) + 1
    # A point where lines of different pairs meet ends each of them, so that simplified lines still meet there.
    for at in np.split(np.arange(len(lo)), cut):
        next_to = {}
        for p, q in zip(lo[at].tolist(), hi[at].tolist()):
            next_to.setdefault(p, []).append(q)
            next_to.setdefault(q, []).append(p)
        used = set()

        def walk(start, onward):
            line = [start, onward]
            used.add((min(start, onward), max(start, onward)))
            while ends[line[-1]] == 2 and len(next_to[line[-1]]) == 2 and line[-1] != start:
                a, b = next_to[line[-1]]
                step = b if a == line[-2] else a
                used.add((min(line[-1], step), max(line[-1], step)))
                line.append(step)
            return line

        for start in [p for p in next_to if ends[p] != 2] + list(next_to):
            for onward in next_to[start]:
                if (min(start, onward), max(start, onward)) not in used:
                    yield int(left[at[0]]), int(right[at[0]]), walk(start, onward)


def lonlat(keys):
    keys = np.asarray(keys, np.int64)
    return (keys // 400_000_000 - 200_000_000) / 1e6, (keys % 400_000_000 - 100_000_000) / 1e6


def simplify(px, tolerance):
    """Douglas-Peucker, then whole grid steps without repeats. The end points stay."""
    if len(px) > 2:
        closed = np.array_equal(px[0], px[-1])
        if closed:  # keep the point farthest from the start, or a ring would shrink to a line
            far = int(np.argmax(((px - px[0]) ** 2).sum(1)))
            px = np.vstack([shapely.get_coordinates(shapely.simplify(shapely.linestrings(part), tolerance, preserve_topology=False))[skip:]
                            for part, skip in ((px[:far + 1], 0), (px[far:], 1))])
        else:
            px = shapely.get_coordinates(shapely.simplify(shapely.linestrings(px), tolerance, preserve_topology=False))
    grid = np.round(px * GRID).astype(int)
    keep = np.r_[True, (np.diff(grid, axis=0) != 0).any(axis=1)]
    return grid[keep]


def pack_lines(lines):
    """Lines as LEB128 numbers: count of points, then zigzag steps from the point before (first: from the last line's start)."""
    out = bytearray()

    def put(value):
        while value > 127:
            out.append(value & 127 | 128)
            value >>= 7
        out.append(value)

    before = np.array([0, 0])
    for line in lines:
        put(len(line))
        steps = np.diff(np.vstack([before, line]), axis=0)
        for value in steps.ravel().tolist():
            put(value * 2 if value >= 0 else -value * 2 - 1)
        before = line[0]
    return base64.b64encode(bytes(out)).decode()


def outlines_of(units, plan, folder):
    """District lines and today's state lines on the map frame."""
    geoid, shapes = borders.read_boundary_file(folder / "cb_2020_us_bg_500k.zip")
    own = {i: data.load_units(abbr).geoid for i, abbr in enumerate(units["states"])}
    place = {own[s][u]: i for i, (s, u) in enumerate(zip(units["state"].tolist(), units["unit"].tolist()))}
    unit = np.array([place.get(g, -1) for g in geoid])
    lo, hi, one, two = segments(shapes, unit)
    states = units["states"]

    def lines(group, tolerance_of):
        a, b = group[one], np.where(two < 0, -1, group[two])
        keep = a != b
        a, b = a[keep], b[keep]
        flip = (b >= 0) & (b < a)
        a, b = np.where(flip, b, a), np.where(flip, a, b)
        side = np.where(keep)[0]
        abbr = units["state"][one[side]]
        home = {}
        for g, s in zip(a.tolist(), abbr.tolist()):
            home.setdefault(g, s)
        found = []
        for left, right, keys in chains(lo[keep], hi[keep], a, b):
            lon, lat = lonlat(keys)
            inset = states[home[left]]
            x, y = to_frame(lon, lat, inset if inset in ("AK", "HI") else "")
            px = np.column_stack([x, y])
            found.append((left, right, simplify(px, tolerance_of(left, right)), px))
        return found

    unit_area = np.bincount(unit[unit >= 0], _area_px(shapes[unit >= 0], units, unit[unit >= 0]), len(plan))
    area = np.bincount(plan, unit_area)
    district = lines(plan, lambda a, b: min(0.22, 0.02 * np.sqrt(area[a] if b < 0 else min(area[a], area[b]))))
    state = lines(units["state"], lambda a, b: 0.22)
    points = {i: s for i, s in zip(unit[unit >= 0], shapes[unit >= 0])}
    return district, state, area, points, unit_area


def _area_px(shapes, units, unit):
    """Area of block groups in square pixels of the frame, by the shoelace formula on their rings."""
    parts, row = shapely.get_parts(shapes, return_index=True)
    xy, ring = shapely.get_coordinates(parts, return_index=True)
    abbr = np.array(units["states"])[units["state"][unit[row[ring]]]]
    px = np.zeros_like(xy)
    for inset in ("AK", "HI", ""):
        at = abbr == inset if inset else ~np.isin(abbr, ["AK", "HI"])
        px[at] = np.column_stack(to_frame(xy[at, 0], xy[at, 1], inset))
    same = ring[1:] == ring[:-1]
    cross = (px[:-1, 0] * px[1:, 1] - px[1:, 0] * px[:-1, 1]) / 2
    rings = np.bincount(ring[1:][same], weights=cross[same], minlength=len(parts))
    return np.abs(np.bincount(row, weights=rings, minlength=len(shapes)))


def drop_specks(lines, smallest=0.12):
    """Leave out islands that would be smaller than a fraction of a pixel, unless a district has nothing else."""
    size, keep = {}, []
    for i, (a, b, grid, px) in enumerate(lines):
        ring = b < 0 and len(px) > 3 and np.array_equal(px[0], px[-1])
        area = abs(np.sum(px[:-1, 0] * px[1:, 1] - px[1:, 0] * px[:-1, 1])) / 2 if ring else np.inf
        size.setdefault(a, []).append((area, i))
        if b >= 0:
            size.setdefault(b, []).append((np.inf, i))
    biggest = {g: max(v)[1] for g, v in size.items()}
    for i, (a, b, grid, px) in enumerate(lines):
        area = next(s for s, j in size[a] if j == i)
        if (area >= smallest and len(grid) > (3 if np.isfinite(area) else 1)) or biggest[a] == i:
            keep.append((a, b, grid))
    return keep


def rings_of(lines, k):
    """For each district its closed rings, as line numbers; ~i means line i walked backwards."""
    by = [[] for _ in range(k)]
    for i, (a, b, grid) in enumerate(lines):
        by[a].append(i)
        if b >= 0:
            by[b].append(i)
    out = []
    for own in by:
        start = {}
        for i in own:
            g = lines[i][2]
            p, q = tuple(g[0]), tuple(g[-1])
            start.setdefault(p, []).append(i)
            if p != q:
                start.setdefault(q, []).append(~i)
        used, rings = set(), []
        for i in own:
            if i in used:
                continue
            used.add(i)
            ring = [i]
            home, at = tuple(lines[i][2][0]), tuple(lines[i][2][-1])
            while at != home:
                step = next((j for j in start.get(at, []) if (j if j >= 0 else ~j) not in used), None)
                if step is None:
                    raise SystemExit(f"open outline at {at}")
                used.add(step if step >= 0 else ~step)
                ring.append(step)
                at = tuple(lines[step][2][-1]) if step >= 0 else tuple(lines[~step][2][0])
            rings.append(ring)
        out.append(rings)
    return out


def label_spots(lines, rings):
    """For each district the middle of the largest circle that fits into it, and the radius, in pixels of the frame."""
    out = []
    for own in rings:
        loops = []
        for ring in own:
            walk = [lines[i][2] if i >= 0 else lines[~i][2][::-1] for i in ring]
            loop = np.vstack([walk[0]] + [w[1:] for w in walk[1:]])
            if len(loop) > 3:
                loops.append(loop)
        solid = shapely.get_parts(shapely.make_valid(shapely.polygons(loops[0]) if len(loops) == 1 else
                                                     shapely.multipolygons([shapely.polygons(loop) for loop in loops])))
        solid = shapely.get_parts(solid)
        big = solid[np.argmax(shapely.area(solid))]
        radius = shapely.maximum_inscribed_circle(big, tolerance=2)
        (x, y), _ = shapely.get_coordinates(radius)
        out.append([round(float(x) / GRID, 1), round(float(y) / GRID, 1), round(float(shapely.length(radius)) / GRID, 1)])
    return out


# ---------------------------------------------------------------- tables


def census_regions(folder, abbr_of):
    """[region, division] of every state, by name, from the Census Bureau's own list."""
    sheet = openpyxl.load_workbook(io.BytesIO(source(folder, "state-geocodes-v2020.xlsx"))).active
    names, found = {}, {}
    rows = [[str(c).strip() if c is not None else "" for c in row[:4]] for row in sheet.iter_rows(values_only=True)]
    for region, division, fips, name in rows:
        if fips == "00":
            names[(region, division)] = re.sub(r" (Region|Division)$", "", name)
    for region, division, fips, name in rows:
        if re.fullmatch(r"\d\d", fips) and fips in abbr_of:
            found[abbr_of[fips]] = [names[(region, "0")], names[(region, division)]]
    return found


def clean_city(name):
    name = re.sub(r"^Urban ", "", name)
    name = re.sub(r"/.*| \(balance\)$", "", name)
    name = re.sub(r"-(Davidson|Fayette|Bibb County|Richmond County|Clarke County).*", "", name)
    return re.sub(r" (city|town|village|borough|municipality|CDP|metropolitan government|metro government|"
                  r"unified government|consolidated government|city and borough|urban county)\b.*$", "", name)


def cities(folder, units, plan, points, fips_of):
    """The largest city whose centre lies in each district, and every other city of 100,000 people or more."""
    with zipfile.ZipFile(io.BytesIO(source(folder, "2020_Gaz_place_national.zip"))) as z:
        text = z.read(z.namelist()[0]).decode("latin1").splitlines()
    head = [h.strip() for h in text[0].split("\t")]
    spot = {}
    for row in text[1:]:
        r = dict(zip(head, (c.strip() for c in row.split("\t"))))
        spot[r["GEOID"]] = (r["USPS"], float(r["INTPTLONG"]), float(r["INTPTLAT"]))
    people = csv.DictReader(io.StringIO(source(folder, "sub-est2022.csv").decode("utf-8-sig")))
    town = [(r["STATE"] + r["PLACE"], clean_city(r["NAME"]), int(r["ESTIMATESBASE2020"]))
            for r in people if r["SUMLEV"] == "162" and r["STATE"] in fips_of]
    town = [t for t in town if t[0] in spot]
    order = np.array(sorted(points))
    solid = shapely.build_area(np.array([points[i] for i in order], object))
    tree = shapely.STRtree(solid)
    at = shapely.points([spot[t[0]][1] for t in town], [spot[t[0]][2] for t in town])
    hit = np.full(len(town), -1)
    q, u = tree.query(at, predicate="intersects")
    hit[q] = order[u]
    miss = np.flatnonzero(hit < 0)
    if len(miss):
        hit[miss] = order[tree.nearest(at[miss])]
    rows = [(name, spot[g][0], n, int(plan[hit[i]]), spot[g][1], spot[g][2]) for i, (g, name, n) in enumerate(town)]
    # New York City is larger than any equal new state, so four boroughs count as places of their own and the name
    # New York stands in Manhattan.
    for county, name in BOROUGHS.items():
        own = np.flatnonzero(units["county"] == county)
        center = np.average(units["xy"][own], axis=0, weights=units["pop"][own])
        near = own[np.argmin(((units["xy"][own] - center) ** 2).sum(1))]
        there = int(plan[near]), *shapely.get_coordinates(shapely.centroid(points[near]))[0]
        if name is None:
            rows = [(*r[:3], *there) if r[:2] == ("New York", "NY") else r for r in rows]
        else:
            rows.append((name, "NY", int(units["pop"][own].sum()), *there))
    rows.sort(key=lambda r: (-r[2], r[0]))
    seen, kept = set(), []
    for r in rows:
        if r[2] >= 100_000 or r[3] not in seen:
            kept.append(r)
        seen.add(r[3])
    out = []
    for name, abbr, n, d, lon, lat in kept:
        x, y = to_frame(np.array(lon), np.array(lat), abbr if abbr in ("AK", "HI") else "")
        out.append([name, abbr, n, d, round(float(x), 1), round(float(y), 1)])
    return out


def links_inside(g, units, plan, area):
    """The listed water links inside districts: how many there are, and a line for each one that joins a part a
    visitor can see: 1 square pixel (about 21 square km) of land or 50,000 people."""
    n, link = len(plan), g.water_links
    own = np.flatnonzero(plan[link[:, 0]] == plan[link[:, 1]])
    a, b = g.edges[plan[g.edges[:, 0]] == plan[g.edges[:, 1]]].T
    parts, part = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)
    land, people = np.bincount(part, area, parts), np.bincount(part, units["pop"], parts)
    # The shortest links that hold the parts together form a tree: without one of them its district falls in two.
    tree, root = [], np.arange(parts)
    for i in own[np.argsort(g.water_link_km[own], kind="stable")]:
        one, two = root[part[link[i]]]
        if one != two:
            root[root == two] = one
            tree.append(i)
    lines = []
    for i in tree:
        rest = part[link[[j for j in tree if j != i and plan[link[j, 0]] == plan[link[i, 0]]]]].reshape(-1, 2)
        side, more = {int(part[link[i, 0]])}, True
        while more:
            more = [p for p in rest.tolist() if (p[0] in side) != (p[1] in side)]
            side.update(v for p in more for v in p)
        whole, side = np.unique(part[plan == plan[link[i, 0]]]), np.array(sorted(side))
        other = np.setdiff1d(whole, side)
        small = min((side, other), key=lambda x: land[x].sum())
        if land[small].sum() >= 1 or min(people[side].sum(), people[other].sum()) >= 50_000:
            lines.append([int(plan[link[i, 0]]), *np.round(_to_px(units["xy"][link[i]]), 1).ravel().tolist()])
    km = g.water_link_km[own]
    return {"n": len(own), "districts": int((np.bincount(plan[np.unique(part, return_index=True)[1]]) > 1).sum()),
            "median_km": round(float(np.median(km)), 1), "longest_km": round(float(km.max()), 1), "lines": sorted(lines)}


def shares(plan, group, pop, k):
    """For each district a flat list [group, people, ...], largest first; groups without people are left out."""
    table = {}
    for d, g, p in zip(plan.tolist(), group.tolist(), pop.tolist()):
        if p:
            table[(d, g)] = table.get((d, g), 0) + p
    out = [[] for _ in range(k)]
    for (d, g), p in sorted(table.items(), key=lambda t: (t[0][0], -t[1], t[0][1])):
        out[d] += [g, p]
    return out


def build(folder):
    for name in SOURCES:
        source(folder, name)
    units = plan_file.read_units()
    stored = json.loads(plan_file.OUT.read_text())
    plan, k = plan_file.unpack(stored), stored["k"]
    g = borders.load_national()
    states, pop = units["states"], units["pop"]
    national = json.loads((DATA / "national.json").read_text())
    fips_of = {s.fips: s.abbr for s in data.STATES}
    region = census_regions(folder, fips_of)

    # Neighbours: km of true border between two districts, and water links between districts without one.
    a, b = plan[g.edges[:, 0]], plan[g.edges[:, 1]]
    far = a != b
    pair, at = np.unique(np.sort(np.column_stack([a, b])[far], axis=1), axis=0, return_inverse=True)
    km = np.bincount(at.ravel(), g.border_km[far])
    land = {tuple(p) for p in pair.tolist()}
    water = {}
    for (i, j), length in zip(g.water_links.tolist(), g.water_link_km.tolist()):
        p = tuple(sorted((int(plan[i]), int(plan[j]))))
        if p[0] != p[1] and p not in land:
            water[p] = min(length, water.get(p, np.inf))
    cross = units["state"][g.edges[:, 0]] != units["state"][g.edges[:, 1]]

    district, state, area, points, unit_area = outlines_of(units, plan, folder)
    district, state = drop_specks(district), drop_specks(state)
    rings, state_rings = rings_of(district, k), rings_of(state, len(states))

    counties = sorted(set(units["county"].tolist()))
    number = {c: i for i, c in enumerate(counties)}
    names = {}
    for abbr in states:
        names.update({c["fips"]: c["name"] for c in json.loads((DATA / f"{abbr}.json").read_text())["counties"]})
    # Six independent cities share a name with a county of their state; their codes start at 510.
    twice = Counter((c[:2], n) for c, n in names.items())
    names = {c: n + " city" if twice[c[:2], n] > 1 and int(c[2:]) >= 510 else n for c, n in names.items()}
    held = shares(np.array([number[c] for c in units["county"]]), plan, pop, len(counties))

    record = {
        "v": 1, "k": k, "build": hashlib.sha256(stored["runs"].encode()).hexdigest()[:8],
        "about": "The 435 districts of borderless_plan.json as building blocks for site/regions/",
        "sources": {"files": [CENSUS + where for where, _ in SOURCES.values()],
                    "note": "U.S. Census Bureau, 2020 Census, public domain. No election, party or race data."},
        "frame": national["frame"], "grid": GRID,
        "states": [[s, data.state_by_abbr(s).name, data.state_by_abbr(s).seats_2020, int(p), *region[s]]
                   for s, p in zip(states, np.bincount(units["state"], pop).tolist())],
        "pop": np.bincount(plan, pop, k).astype(int).tolist(),
        "from": shares(plan, units["state"], pop, k),
        "center": np.round(_centers(units, plan, k), 1).tolist(),
        "pair": pair.ravel().tolist(), "km": np.round(km, 1).tolist(),
        "water": [[*p, round(length, 1)] for p, length in sorted(water.items())],
        "links": links_inside(g, units, plan, unit_area),
        "state_line_km": round(float(g.border_km[cross].sum()), 1),
        "counties": [[int(np.flatnonzero(np.array(states) == fips_of[c[:2]])[0]), names[c], held[i]]
                     for i, c in enumerate(counties) if held[i]],
        "cities": cities(folder, units, plan, points, fips_of),
        "lines": {"n": len(district), "pts": pack_lines([l[2] for l in district])},
        "rings": rings, "spot": label_spots(district, rings),
        "state_lines": {"n": len(state), "pts": pack_lines([l[2] for l in state]),
                        "pair": [v for l in state for v in l[:2]], "rings": state_rings,
                        "spot": label_spots(state, state_rings)},
    }
    blob = base64.b64decode(national["bin"])
    layer = {l["name"]: np.frombuffer(blob, l["type"], l["length"], l["offset"]) for l in national["layout"]}
    votes = {
        "v": 1, "build": record["build"],
        "about": "Votes for President, Democratic and Republican, in the 435 districts of borderless_plan.json and in today's "
                 "50 states. "
                 "Never used to draw anything; site/regions/ loads it only to describe a finished map.",
        "method": json.loads((DATA / "us.json").read_text())["method"],
        "licence": "CC BY-SA 4.0, see docs/METHOD.md and STATUS.md",
        "districts": {e: {side: np.bincount(plan, layer[f"{e}_{side}"], k).astype(int).tolist() for side in "dr"}
                  for e in national["elections"]},
        "today": {e: {side: np.bincount(units["state"], layer[f"{e}_{side}"], len(states)).astype(int).tolist() for side in "dr"}
                  for e in national["elections"]},
    }
    return record, votes


def _to_px(xy):
    """Kilometres of national.json to pixels of the frame."""
    f = json.loads((DATA / "national.json").read_text())["frame"]
    return np.column_stack([xy[:, 0] / f["km_per_px"] + f["tx"], f["ty"] - xy[:, 1] / f["km_per_px"]])


def _centers(units, plan, k):
    """Where the people of each district live, in pixels of the frame."""
    total = np.bincount(plan, units["pop"], k)
    return _to_px(np.column_stack([np.bincount(plan, units["pop"] * units["xy"][:, i], k) / total for i in (0, 1)]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sources", type=Path, required=True, help="folder with the Census files; missing ones are downloaded")
    ap.add_argument("--check", action="store_true", help="build again and compare with the stored files, write nothing")
    args = ap.parse_args()
    built = {path: json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n"
             for path, record in zip((OUT, VOTES), build(args.sources))}
    if args.check:
        same = all(path.read_text() == text for path, text in built.items())
        print("same as stored:", same)
        return 0 if same else 1
    for path, text in built.items():
        path.write_text(text)
        print(f"{path.name}: {path.stat().st_size / 1e3:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
