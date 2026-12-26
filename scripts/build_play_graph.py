#!/usr/bin/env python3
"""Build the coarse unit graph of the whole-US playground (docs/PLAYGROUND.md, "Unit graph").

    python scripts/build_play_graph.py     # writes site/data/play/us.json, shapes.json and SOURCES.md

A unit is a connected group of 2020 block groups with one state, county, city or town and district of today's map,
of about 12,000 people at most. Larger groups are split by growing parts from spread seeds; very small ones join a
neighbour of the same state, county and district. Downloads go to the cache folder of redistricting/data.py.
"""
from __future__ import annotations

import base64
import csv
import gzip
import hashlib
import heapq
import io
import json
import math
import os
import struct
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from build_national_borders import country, page_position  # noqa: E402
from redistricting import borders  # noqa: E402
from redistricting.data import _fetch, cache_dir  # noqa: E402

DATA = ROOT / "site" / "data"
OUT = DATA / "play"

PLACE_URL = "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_place_500k.zip"
PLACE_SHA256 = "0d177eb93798cfbc88cdcbafed401dc0a3e6d9b062f80a3d431d4f903a0fc0e4"
FLOW_URL = ("https://www2.census.gov/programs-surveys/demo/tables/metro-micro/2020/"
            "commuting-flows-2020/table1.xlsx")
WBD_URL = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/WBD/HU2/Shape/WBD_{:02d}_HU2_Shape.zip"

CAP = 12000  # a larger group is split
AIM = 9000  # people aimed at in each part of a split group
SMALL = 8000  # a smaller unit joins a neighbour ...
MERGED_CAP = 14000  # ... if both together stay at or under this

RIVERS_URL = ("https://cdn.jsdelivr.net/gh/nvkelso/natural-earth-vector@ca96624a56/"
              "10m_physical/ne_10m_rivers_lake_centerlines.{}")
RIVER_RANK = 7  # Natural Earth: 0 is the largest river, 9 the smallest
RIVER_WIDE = ("Illinois", "Cumberland", "Monongahela", "Kanawha", "Tombigbee", "Saint Johns")  # smaller rank, but wide enough for barges
RIVER_LINE = 0.4  # a smaller river counts when this share of its borders is a state line
RIVER_NEAR = 2.0  # km between a river and the line that joins two unit centres
RANGES_URL = "https://cdn.jsdelivr.net/gh/nvkelso/natural-earth-vector@ca96624a56/10m_physical/ne_10m_geography_regions_polys.{}"
AREAWATER_URL = "https://www2.census.gov/geo/tiger/TIGER{0}/AREAWATER/tl_{0}_{1}_areawater.zip"
AREAWATER_2021 = ("21147", "48287")  # the server refuses their 2020 files, so the 2021 ones are used
CENPOP_URL = "https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG.txt"
RETRIEVED = "2026-12-25"  # day the downloads were made and the licence pages read
WIDE_WATER = ("H2051", "H2053", "H3010")  # TIGER feature classes: bay or estuary, sea, river
MIN_WET_KM = 0.2  # a centre-to-centre line with this much of it on water crosses water
SCI_PAGE = "https://data.humdata.org/dataset/social-connectedness-index"
SCI_URL = ("https://data.humdata.org/dataset/e9988552-74e4-4ff4-943f-c782ac8bca87/resource/"
           "97dc352f-c9c5-47d6-a6ef-88709e14006c/download/us_counties.csv")
SCI_SHA256 = "094dbc533aa5d371585db4b22478c9cd52a7464eb4319884c6e6d0110b85f504"
SCI_LOW, SCI_HIGH = 2, 98  # percentiles over neighbouring county pairs that map to 0 and 1
NW_HAWAII_LON = -161.0  # west of this lie only the uninhabited Northwestern Hawaiian Islands: not drawn
FAR_CENTRE = 50.0  # km, a unit centre further than this from its drawn outline is moved into it

QUANTUM = 0.1  # km per integer step in shapes.json
SIMPLIFY = 0.8  # km, tolerance of the coverage simplification
MIN_RING = 1.0  # km2, smaller islands and holes are not drawn


# ---------------------------------------------------------------- reading shapefiles


def read_dbf(data: bytes, names: list[str]) -> list[list[str]]:
    count, header, width = struct.unpack_from("<IHH", data, 4)
    at, fields = 1, {}
    for pos in range(32, header - 1, 32):
        name = data[pos:pos + 11].split(b"\0")[0].decode("ascii")
        fields[name.upper()] = (at, data[pos + 16])
        at += data[pos + 16]
    out = []
    for name in names:
        off, size = fields[name.upper()]
        out.append([data[p + off:p + off + size].decode("utf-8", "replace").strip("\0 ")
                    for p in range(header, header + count * width, width)])
    return out


def signed_area(r: np.ndarray) -> float:
    x, y = r[:, 0] - r[0, 0], r[:, 1] - r[0, 1]
    return float(np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1])) / 2


def read_shp(data: bytes) -> list:
    """One (Multi)Polygon per record. Outer rings run clockwise, holes counter-clockwise."""
    out, pos = [], 100
    while pos < len(data):
        words = struct.unpack_from(">i", data, pos + 4)[0]
        kind = struct.unpack_from("<i", data, pos + 8)[0]
        if kind not in (5, 15, 25):
            out.append(shapely.Polygon())
        else:
            nparts, npoints = struct.unpack_from("<2i", data, pos + 44)
            starts = np.frombuffer(data, "<i4", nparts, pos + 52)
            points = np.frombuffer(data, "<f8", 2 * npoints, pos + 52 + 4 * nparts).reshape(-1, 2)
            outer, holes = [], []
            for ring in np.split(points, starts[1:]):
                if len(ring) >= 4:
                    (outer if signed_area(ring) <= 0 else holes).append(ring)
            shells = [shapely.Polygon(r) for r in outer]
            inner = [[] for _ in outer]
            for h in holes:
                p = shapely.Point(h[0])
                hit = [i for i, s in enumerate(shells) if len(shells) == 1 or s.intersects(p)]
                if hit:
                    inner[min(hit, key=lambda i: shells[i].area)].append(h)
            polys = [shapely.Polygon(r, inner[i]) for i, r in enumerate(outer)]
            out.append(polys[0] if len(polys) == 1 else shapely.MultiPolygon(polys))
        pos += 8 + 2 * words
    return out


def zip_member(z: zipfile.ZipFile, end: str) -> bytes:
    return z.read(next(n for n in z.namelist() if n.lower().endswith(end.lower())))


class RangeFile(io.RawIOBase):
    """A remote file read by HTTP ranges, so that only the wanted members of a large zip are fetched."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=120) as r:
            self.size = int(r.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0:
            return 0
        head = {"Range": f"bytes={self.pos}-{self.pos + n - 1}"}
        for attempt in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(self.url, headers=head), timeout=300) as r:
                    data = r.read()
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def watersheds() -> tuple[list, list[str]]:
    """The eight-digit hydrologic units (HU8) of the USGS Watershed Boundary Dataset."""
    folder = cache_dir() / "wbd_hu8"
    folder.mkdir(parents=True, exist_ok=True)
    geoms, codes = [], []
    for region in range(1, 23):
        have = {e: folder / f"{region:02d}.{e}" for e in ("shp", "dbf")}
        if not all(p.exists() for p in have.values()):
            with zipfile.ZipFile(io.BufferedReader(RangeFile(WBD_URL.format(region)), 1 << 20)) as z:
                for e, p in have.items():
                    p.write_bytes(zip_member(z, f"WBDHU8.{e}"))
            print(f"watershed region {region:02d} fetched", file=sys.stderr)
        geoms += read_shp(have["shp"].read_bytes())
        codes += read_dbf(have["dbf"].read_bytes(), ["huc8"])[0]
    return geoms, codes


def in_mountains(x: np.ndarray, y: np.ndarray, state: np.ndarray, names: list[str], km_px: float) -> tuple[np.ndarray, str]:
    """Which points of the national map lie in a mountain range of Natural Earth, and the files' sha256."""
    folder, sha = cache_dir() / "ranges", hashlib.sha256()
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for ext in ("shp", "dbf"):
        if not (path := folder / f"regions.{ext}").exists():
            with urllib.request.urlopen(RANGES_URL.format(ext), timeout=300) as r:
                path.write_bytes(r.read())
        files[ext] = path.read_bytes()
        sha.update(files[ext])
    kinds = read_dbf(files["dbf"], ["FEATURECLA"])[0]
    here = shapely.box(-180, 15, -60, 72)
    ranges = [shapely.make_valid(g) for g, k in zip(read_shp(files["shp"]), kinds) if k == "Range/mtn" and g.intersects(here)]
    found = np.zeros(len(x), bool)
    for frame in ("AK", "HI", None):
        mine = state == names.index(frame) if frame else ~np.isin(state, [names.index("AK"), names.index("HI")])
        placed = shapely.transform(shapely.segmentize(shapely.intersection(np.array(ranges, object), here), 0.25),
                                   lambda c, f=frame: page_position(f or "US", c[:, 0], c[:, 1], km_px))
        area = shapely.union_all(shapely.make_valid(placed))
        shapely.prepare(area)
        found[mine] = shapely.contains_xy(area, x[mine], y[mine])
    return found, sha.hexdigest()


def read_lines(data: bytes) -> list:
    """One MultiLineString per record of a polyline shapefile."""
    out, pos = [], 100
    while pos < len(data):
        words, kind = struct.unpack_from(">i", data, pos + 4)[0], struct.unpack_from("<i", data, pos + 8)[0]
        parts = []
        if kind in (3, 13, 23):
            nparts, npoints = struct.unpack_from("<2i", data, pos + 44)
            starts = np.frombuffer(data, "<i4", nparts, pos + 52)
            points = np.frombuffer(data, "<f8", 2 * npoints, pos + 52 + 4 * nparts).reshape(-1, 2)
            parts = [shapely.LineString(p) for p in np.split(points, starts[1:]) if len(p) >= 2]
        out.append(shapely.MultiLineString(parts))
        pos += 8 + 2 * words
    return out


def on_the_edge(units: list) -> np.ndarray:
    """Which units have an outer edge, on a coast or at the national border: a side that no other unit shares."""
    sides = {}
    for u, rings in enumerate(units):
        for r in rings:
            c = np.cumsum(np.array(r).reshape(-1, 2), 0).tolist()
            for s, t in zip(c, c[1:] + c[:1]):
                sides.setdefault((min(tuple(s), tuple(t)), max(tuple(s), tuple(t))), set()).add(u)
    out = np.zeros(len(units), bool)
    out[[min(v) for v in sides.values() if len(v) == 1]] = True
    return out


def keep_major_water(us: dict, coast: np.ndarray) -> tuple[list[str], str]:
    """Drops the borders on small rivers from us["water"]. Doing it twice changes nothing.

    A river counts when Natural Earth ranks it 7 or better (the Mississippi is 1, the Fox River 8), when it carries barges
    (RIVER_WIDE), or when at least 40 % of its borders are a state line already. Water without a named river counts on the coast (coast: units with an outer edge) and on lakes.
    Returns the rivers that count and the sha256 of the files."""
    folder, sha, files = cache_dir() / "rivers", hashlib.sha256(), {}
    folder.mkdir(parents=True, exist_ok=True)
    for ext in ("shp", "dbf"):
        if not (path := folder / f"rivers.{ext}").exists():
            with urllib.request.urlopen(RIVERS_URL.format(ext), timeout=300) as r:
                path.write_bytes(r.read())
        files[ext] = path.read_bytes()
        sha.update(files[ext])
    rank, kind, name = read_dbf(files["dbf"], ["SCALERANK", "FEATURECLA", "NAME"])
    shapes, here = read_lines(files["shp"]), shapely.box(-180, 15, -60, 72)
    lines = [(shapely.intersection(g, here), n, int(float(r or 99)), "Lake" in k) for g, n, r, k in zip(shapes, name, rank, kind) if g.intersects(here)]
    names, state = [s[0] for s in us["states"]], np.array(us["state"])
    km_px = json.loads((DATA / "national.json").read_text())["frame"]["km_per_px"]
    wet = np.flatnonzero(np.array(us["water"]) & (np.array(us["km"]) > 0))
    p, q, km = np.array(us["a"])[wet], np.array(us["b"])[wet], np.array(us["km"], float)[wet]
    x, y = np.array(us["x"], float), np.array(us["y"], float)
    links = shapely.linestrings(np.stack([np.column_stack([x[p], y[p]]), np.column_stack([x[q], y[q]])], 1))
    near = [set() for _ in wet]
    for frame in ("AK", "HI", None):
        mine = np.flatnonzero(state[p] == names.index(frame) if frame else ~np.isin(state[p], [names.index("AK"), names.index("HI")]))
        placed = shapely.transform(shapely.segmentize(np.array([g for g, *_ in lines], object), 0.1),
                                   lambda c, f=frame: page_position(f or "US", c[:, 0], c[:, 1], km_px))
        at, river = shapely.STRtree(placed).query(links[mine], predicate="dwithin", distance=RIVER_NEAR)
        for e, r in zip(mine[at].tolist(), river.tolist()):
            near[e].add(r)
    total, on_line = {}, {}
    for e, found in enumerate(near):
        for n in {lines[r][1] for r in found if lines[r][1]}:
            total[n] = total.get(n, 0) + km[e]
            on_line[n] = on_line.get(n, 0) + km[e] * (state[p[e]] != state[q[e]])
    major = {n for _, n, r, _ in lines if n and (r <= RIVER_RANK or n in RIVER_WIDE)} | {n for n in total if on_line[n] >= RIVER_LINE * total[n]}
    water = np.array(us["water"])
    for e, found in enumerate(near):
        keep = any(lines[r][1] in major or lines[r][2] <= RIVER_RANK for r in found) or (coast[p[e]] and coast[q[e]])
        water[wet[e]] = int(keep)
    us["water"] = water.tolist()
    return sorted(n for n in major if n in total), sha.hexdigest()


def house_2026() -> list:
    """Democratic share of the two-party vote in each district of 2026; None where one party had no candidate."""
    with open(ROOT / "data" / "house_2026.csv", newline="", encoding="utf-8") as fh:
        rows = [(float(r["democrat_pct"]), float(r["republican_pct"])) for r in csv.DictReader(fh)]
    return [round(d / (d + r), 4) if d and r else None for d, r in rows]


def keep_mountain_ridges(us: dict) -> str:
    """Drops the watershed divides outside the mountain ranges from us["ridge"]. Doing it twice changes nothing."""
    names, state = [s[0] for s in us["states"]], np.array(us["state"])
    km_px = json.loads((DATA / "national.json").read_text())["frame"]["km_per_px"]
    p, q = np.array(us["a"]), np.array(us["b"])
    x, y = np.array(us["x"], float), np.array(us["y"], float)
    high, sha = in_mountains((x[p] + x[q]) / 2, (y[p] + y[q]) / 2, state[p], names, km_px)
    us["ridge"] = (np.array(us["ridge"]) * high).astype(int).tolist()
    return sha


def locate(points: np.ndarray, polys: list, nearest: bool) -> np.ndarray:
    """Index of the polygon that holds each point (-1, or the nearest one, when none does)."""
    tree = shapely.STRtree(polys)
    out = np.full(len(points), -1)
    p, q = tree.query(points, predicate="intersects")
    out[p[::-1]] = q[::-1]
    if nearest and (miss := np.flatnonzero(out < 0)).size:
        out[miss] = tree.nearest(points[miss])
    return out


# ---------------------------------------------------------------- units


def split(ids: list[int], adj: list[list[int]], xy: np.ndarray, pop: np.ndarray) -> list[list[int]]:
    """Cut a connected set into connected parts of about AIM people, grown from spread seeds."""
    total = int(pop[ids].sum())
    if total <= CAP or len(ids) < 2:
        return [ids]
    k = min(len(ids), max(2, math.ceil(total / AIM)))
    pts = xy[ids]
    w = pop[ids] + 1.0
    seeds = [int(np.argmax(((pts - np.average(pts, axis=0, weights=w)) ** 2).sum(1)))]
    far = ((pts - pts[seeds[0]]) ** 2).sum(1)
    while len(seeds) < k:
        s = int(np.argmax(far))
        seeds.append(s)
        far = np.minimum(far, ((pts - pts[s]) ** 2).sum(1))
    member, owner = set(ids), {}
    parts = [[] for _ in range(k)]
    front = [[(0.0, ids[s])] for s in seeds]
    heap = [(0, i) for i in range(k)]
    while heap:
        _, i = heapq.heappop(heap)
        while front[i]:
            _, u = heapq.heappop(front[i])
            if u not in owner:
                break
        else:
            continue
        owner[u] = i
        parts[i].append(u)
        for v in adj[u]:
            if v in member and v not in owner:
                d = xy[v] - xy[ids[seeds[i]]]
                heapq.heappush(front[i], (float(d @ d), v))
        heapq.heappush(heap, (int(pop[parts[i]].sum()), i))
    assert len(owner) == len(ids)
    out = []
    for p in parts:
        if len(p) and len(p) < len(ids):
            out += split(p, adj, xy, pop) if pop[p].sum() > 1.15 * CAP else [p]
        elif p:
            out.append(p)
    return out


def merge_small(groups, key, place, pop, links):
    """Join units under SMALL people with a neighbour of the same key, the same city or town first."""
    label = np.empty(len(pop), int)
    for g, ids in enumerate(groups):
        label[ids] = g
    size = [int(pop[ids].sum()) for ids in groups]
    pl = [int(place[ids[0]]) for ids in groups]
    ky = [int(key[ids[0]]) for ids in groups]
    near = [set() for _ in groups]
    for a, b in zip(label[links[:, 0]].tolist(), label[links[:, 1]].tolist()):
        if a != b and ky[a] == ky[b]:
            near[a].add(b)
            near[b].add(a)
    heap = [(s, g) for g, s in enumerate(size) if s < SMALL]
    heapq.heapify(heap)
    groups = [list(g) for g in groups]
    while heap:
        s, g = heapq.heappop(heap)
        if not groups[g] or s != size[g]:
            continue
        fit = [h for h in near[g] if size[h] + s <= MERGED_CAP]
        if not fit:
            continue
        h = min(fit, key=lambda h: (pl[h] != pl[g], size[h], h))
        if size[g] > size[h]:
            pl[h] = pl[g]
        size[h] += s
        groups[h] += groups[g]
        groups[g] = []
        near[h] |= near[g]
        near[h] -= {g, h}
        for x in near[g]:
            near[x].discard(g)
            if x != h:
                near[x].add(h)
        if size[h] < SMALL:
            heapq.heappush(heap, (size[h], h))
    return [g for g in groups if g]


def morton(x, y):
    def spread(v):
        v = v.astype(np.uint64)
        for shift, mask in ((16, 0x0000FFFF0000FFFF), (8, 0x00FF00FF00FF00FF), (4, 0x0F0F0F0F0F0F0F0F),
                            (2, 0x3333333333333333), (1, 0x5555555555555555)):
            v = (v | (v << np.uint64(shift))) & np.uint64(mask)
        return v

    qx = ((x - x.min()) * 8).astype(np.int64)
    qy = ((y - y.min()) * 8).astype(np.int64)
    return spread(qx) | (spread(qy) << np.uint64(1))


# ---------------------------------------------------------------- water


def segments(shapes: list, closed: bool) -> list:
    """Flat [x0, y0, x1, y1, ...] rings of a layers file as arrays of points."""
    out = []
    for s in shapes:
        for r in s["rings"]:
            p = np.array(r, float).reshape(-1, 2)
            if closed and len(p) >= 3 and (p[0] != p[-1]).any():
                p = np.vstack([p, p[:1]])
            if len(p) >= 2:
                out.append(p)
    return out


def water_crossings(names, state, own, xy, pairs) -> tuple[np.ndarray, list[float]]:
    """Which block-group pairs cross a river or touch a lake of site/data/layers/<ST>.json."""
    hit = np.zeros(len(pairs), bool)
    centres = shapely.points(xy)
    lines = shapely.linestrings(xy[pairs.ravel()], indices=np.repeat(np.arange(len(pairs)), 2))
    residual = []
    for i, abbr in enumerate(names):
        layer = json.loads((DATA / "layers" / f"{abbr}.json").read_text())
        if not layer["rivers"] and not layer["lakes"]:
            continue
        # The layer is drawn in the frame of its state file: fit that frame onto the frame of national.json.
        s = json.loads((DATA / f"{abbr}.json").read_text())
        here = np.flatnonzero(state == i)
        src = np.column_stack([s["x"], s["y"]])[own[here]]

        def terms(p):
            x, y = p[:, 0] / 1000, p[:, 1] / 1000
            return np.column_stack([np.ones(len(p)), x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3])

        coef = np.linalg.lstsq(terms(src), xy[here], rcond=None)[0]
        residual.append(float(np.sqrt(((terms(src) @ coef - xy[here]) ** 2).sum(1).mean())))
        near = np.flatnonzero((state[pairs[:, 0]] == i) | (state[pairs[:, 1]] == i))
        walls = []
        for closed, key in ((False, "rivers"), (True, "lakes")):
            for p in segments(layer[key], closed):
                q = terms(p) @ coef
                walls += [shapely.linestrings(q[j:j + 2]) for j in range(len(q) - 1)]
        if walls:
            found = shapely.STRtree(walls).query(lines[near], predicate="intersects")[0]
            hit[near[found]] = True
        for lake in layer["lakes"]:  # a centre inside a lake counts as touching it (even-odd over its rings)
            odd = np.zeros(len(xy), bool)
            for p in segments([lake], True):
                if len(p) >= 4:
                    odd ^= shapely.contains(shapely.Polygon(terms(p) @ coef), centres)
            hit[near] |= odd[pairs[near, 0]] | odd[pairs[near, 1]]
    return hit, residual


def area_water(fips: list[str]) -> tuple[list, str]:
    """River, estuary and sea polygons (longitude, latitude) of TIGER/Line AREAWATER, and the files' sha256."""
    folder = cache_dir() / "areawater"
    folder.mkdir(parents=True, exist_ok=True)

    def fetch(code):
        path = folder / f"{code}.zip"
        for attempt in range(5):
            if path.exists() and zipfile.is_zipfile(path):
                return path
            try:
                with urllib.request.urlopen(AREAWATER_URL.format(2021 if code in AREAWATER_2021 else 2020, code), timeout=300) as r:
                    data = r.read()
                if not data.startswith(b"PK"):  # the server answers a burst with an HTML refusal, status 200
                    raise OSError(f"not a zip: county {code}")
                part = path.with_suffix(".part")
                part.write_bytes(data)
                os.replace(part, path)
            except OSError:
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)
        if not (path.exists() and zipfile.is_zipfile(path)):
            raise OSError(f"could not fetch {path.name}")
        return path

    with ThreadPoolExecutor(8) as pool:
        paths = list(pool.map(fetch, sorted(fips)))
    sha, polys = hashlib.sha256(), []
    for path in paths:
        sha.update(path.read_bytes())
        with zipfile.ZipFile(path) as z:
            kinds = read_dbf(zip_member(z, ".dbf"), ["MTFCC"])[0]
            polys += [g for g, k in zip(read_shp(zip_member(z, ".shp")), kinds) if k in WIDE_WATER and not g.is_empty]
    return polys, sha.hexdigest()


def wide_water(polys: list, lon: np.ndarray, lat: np.ndarray, pairs: np.ndarray) -> np.ndarray:
    """Which pairs have at least MIN_WET_KM of their centre-to-centre line on a river, estuary or the sea."""
    ends = np.column_stack([lon, lat])
    lines = shapely.linestrings(ends[pairs.ravel()], indices=np.repeat(np.arange(len(pairs)), 2))
    polys = np.array(shapely.make_valid(np.array(polys, object)), object)
    shapely.prepare(polys)
    w, i = shapely.STRtree(lines).query(polys, predicate="intersects")
    part = shapely.length(shapely.intersection(lines[i], polys[w])) / np.maximum(shapely.length(lines[i]), 1e-12)
    a, b = ends[pairs[:, 0]], ends[pairs[:, 1]]
    step = b - a
    step[:, 0] *= np.cos(np.radians((a[:, 1] + b[:, 1]) / 2))
    km = np.hypot(step[:, 0], step[:, 1]) * 111.2
    return np.bincount(i, part, len(pairs)) * km >= MIN_WET_KM


# ---------------------------------------------------------------- commuting


def commuting() -> tuple[dict, dict, str]:
    """Workers by (home county, work county), workers by home county, and the file's sha256."""
    import openpyxl

    path = cache_dir() / "acs_commuting_flows_2016_2020_table1.xlsx"
    if not path.exists():
        with urllib.request.urlopen(FLOW_URL, timeout=600) as r:
            path.write_bytes(r.read())
    flows, residents = {}, {}
    for r in openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True):
        if not (r[0] and str(r[0]).isdigit() and r[6] is not None and isinstance(r[8], (int, float))):
            continue
        home = str(r[0]).zfill(2) + str(r[1]).zfill(3)
        residents[home] = residents.get(home, 0) + r[8]
        if str(r[4]).zfill(3).startswith("0") and str(r[5]).isdigit():  # a work place abroad has no county
            work = str(r[4])[-2:].zfill(2) + str(r[5]).zfill(3)
            flows[home, work] = flows.get((home, work), 0) + r[8]
    return flows, residents, hashlib.sha256(path.read_bytes()).hexdigest()


def tie(p: str, q: str, flows: dict, residents: dict) -> float | None:
    """(workers from p to q + from q to p) / workers living in the smaller of the two; 1 inside one county."""
    if p == q:
        return 1.0
    if p not in residents or q not in residents:  # Connecticut: the flows use planning regions, the units counties
        return None
    return min(1.0, (flows.get((p, q), 0) + flows.get((q, p), 0)) / min(residents[p], residents[q]))


# ---------------------------------------------------------------- social ties


def social_ties(pairs: list[tuple[str, str]]) -> list:
    """Facebook friendship tie of each pair of counties on a 0..1 scale: 1 inside one county, else the log of the
    scaled index between the SCI_LOW and SCI_HIGH percentiles of neighbouring county pairs; None if not in the file."""
    path = _fetch(SCI_URL, cache_dir() / "facebook_sci_us_counties.csv", "sha256", SCI_SHA256)
    wanted = {tuple(sorted(p)) for p in pairs if p[0] != p[1]}
    found = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            p = (row["user_region"], row["friend_region"])
            if p in wanted:  # the file holds both directions with one value
                found[p] = float(row["scaled_sci"])
    keys = sorted(found)
    logs = np.log([found[k] for k in keys])
    low, high = np.percentile(logs, [SCI_LOW, SCI_HIGH])
    scaled = dict(zip(keys, np.round(np.clip((logs - low) / (high - low), 0, 1), 2).tolist()))
    out = [1 if p == q else scaled.get(tuple(sorted((p, q)))) for p, q in pairs]
    return [None if v is None else int(v) if v in (0, 1) else v for v in out]


# ---------------------------------------------------------------- outlines


def rings_of(geom):
    for poly in shapely.get_parts(geom):
        if poly.geom_type == "Polygon" and not poly.is_empty:
            yield np.asarray(poly.exterior.coords), True
            for r in poly.interiors:
                yield np.asarray(r.coords), False


def encode(ring: np.ndarray) -> list[int] | None:
    q = np.rint(ring / QUANTUM).astype(np.int64)
    q = q[np.r_[True, (np.diff(q, axis=0) != 0).any(1)]]
    if len(q) > 1 and (q[0] == q[-1]).all():
        q = q[:-1]
    if len(q) < 3:
        return None
    return np.vstack([q[:1], np.diff(q, axis=0)]).ravel().tolist()


def draw(geom, full) -> list[list[int]]:
    """The quantised rings of a simplified shape; a shape too small to survive keeps its largest ring."""
    out = []
    for ring, _ in rings_of(geom):
        if abs(signed_area(ring)) >= MIN_RING and (e := encode(ring)):
            out.append(e)
    if not out:
        for g in (geom, full, shapely.envelope(full).buffer(QUANTUM, join_style="mitre")):
            outer = [r for r, is_outer in rings_of(g) if is_outer]
            if outer and (e := encode(max(outer, key=lambda r: abs(signed_area(r))))):
                return [e]
        raise ValueError("a unit has no drawable outline")
    return out


# ---------------------------------------------------------------- main


def compact(obj) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def write(path: Path, text: str) -> None:
    """Write whole or not at all: others may be reading the file."""
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def main():
    nat, state, geoid, lon, lat, own = country()
    names = nat["states"]
    n0 = len(state)
    raw = base64.b64decode(nat["bin"])
    types = {"float32": "<f4", "uint16": "<u2", "uint8": "u1"}
    a = {e["name"]: np.frombuffer(raw, types[e["type"]], e["length"], e["offset"]) for e in nat["layout"]}
    xy = np.column_stack([a["x"], a["y"]]).astype(float)
    pop = a["pop"].astype(np.int64)
    km_px = nat["frame"]["km_per_px"]

    county_list, county = [], np.zeros(n0, int)
    today, area = np.zeros(n0, int), np.zeros(n0)
    seats, offset, state_names, current_src = nat["seats"], 0, [], []
    for i, abbr in enumerate(names):
        s = json.loads((DATA / f"{abbr}.json").read_text())
        here = np.flatnonzero(state == i)
        cty = np.array(s["cty"])[own[here]]
        county[here] = len(county_list) + cty
        county_list += [[c["fips"], c["name"]] for c in s["counties"]]
        today[here] = offset + np.array(s["current"])[own[here]]
        area[here] = np.array(json.loads((DATA / "shapes" / f"{abbr}.json").read_text())["area_km2"])[own[here]]
        offset += seats[i]
        state_names.append([abbr, s["name"], seats[i]])
        m = s["current_meta"]
        current_src.append(f"| {abbr} | {m.get('label', '')} | {m.get('as_of', '')} | {m.get('source', '')} |")
    assert offset == 435

    # Block-group neighbours: shared borders, then water links.
    g = borders.load_national()
    links = g.links
    border_km = np.r_[g.border_km, np.zeros(len(g.water_links))]

    # City or town: the Census place that holds the centre of population.
    place_zip = _fetch(PLACE_URL, cache_dir() / "cb_2020_us_place_500k.zip", "sha256", PLACE_SHA256)
    with zipfile.ZipFile(place_zip) as z:
        place_geoms = read_shp(zip_member(z, ".shp"))
        place_id, place_name = read_dbf(zip_member(z, ".dbf"), ["GEOID", "NAME"])
    lonlat = shapely.points(lon, lat)
    place = locate(lonlat, place_geoms, nearest=False)

    huc_geoms, huc_codes = watersheds()
    huc_of = np.unique(huc_codes, return_inverse=True)[1]
    huc = huc_of[locate(lonlat, huc_geoms, nearest=True)]

    # Connected groups with one county, place and district.
    key = np.unique(np.column_stack([state, county, today]), axis=0, return_inverse=True)[1].ravel()
    same = (key[links[:, 0]] == key[links[:, 1]]) & (place[links[:, 0]] == place[links[:, 1]])
    inside = links[same]
    graph = sparse.coo_matrix((np.ones(len(inside)), (inside[:, 0], inside[:, 1])), shape=(n0, n0))
    _, comp = connected_components(graph, directed=False)
    adj = [[] for _ in range(n0)]
    for p, q in inside.tolist():
        adj[p].append(q)
        adj[q].append(p)
    order = np.argsort(comp, kind="stable")
    cuts = np.flatnonzero(np.diff(comp[order])) + 1
    groups = []
    for ids in np.split(order, cuts):
        groups += split(ids.tolist(), adj, xy, pop)
    print(f"{len(groups)} groups before merging", file=sys.stderr)
    groups = merge_small(groups, key, place, pop, links)
    n = len(groups)
    print(f"{n} units", file=sys.stderr)

    # Sort by state, then along a space-filling curve: neighbours get near numbers and the files pack well.
    label = np.empty(n0, int)
    for i, ids in enumerate(groups):
        label[ids] = i
    weight = pop + 1e-3
    total_w = np.bincount(label, weight, n)
    ux = np.bincount(label, weight * xy[:, 0], n) / total_w
    uy = np.bincount(label, weight * xy[:, 1], n) / total_w
    ustate = np.empty(n, int)
    ustate[label] = state
    order = np.lexsort((morton(ux, uy), ustate))
    rank = np.empty(n, int)
    rank[order] = np.arange(n)
    label, ux, uy, ustate = rank[label], ux[order], uy[order], ustate[order]

    def total(values):
        return np.bincount(label, values, n)

    def majority(values):
        """For each unit the value that holds most of its people."""
        rows, inv = np.unique(np.column_stack([label, values]), axis=0, return_inverse=True)
        people = np.bincount(inv.ravel(), pop + 1e-3)
        best = np.lexsort((-people, rows[:, 0]))
        return rows[best][np.r_[True, np.diff(rows[best][:, 0]) != 0], 1]

    upop = total(pop).astype(int)
    uplace = majority(place)
    used = sorted(set(uplace.tolist()) - {-1}, key=lambda p: place_id[p])
    renumber = {p: i for i, p in enumerate(used)}
    uhuc = majority(huc)

    # Edges between units.
    wet, frame_residual = water_crossings(names, state, own, xy, g.edges)
    across = np.flatnonzero(label[g.edges[:, 0]] != label[g.edges[:, 1]])
    water_polys, water_sha = area_water([c[0] for c in county_list])
    wet[across] |= wide_water(water_polys, lon, lat, g.edges[across])
    wet = np.r_[wet, np.ones(len(g.water_links), bool)]
    ends = np.sort(label[links], axis=1)
    cross = ends[:, 0] != ends[:, 1]
    pairs, inv = np.unique(ends[cross], axis=0, return_inverse=True)
    inv = inv.ravel()
    km = np.bincount(inv, border_km[cross])
    wet_km = np.bincount(inv, border_km[cross] * wet[cross])
    # water: at least half of the shared border is between block groups with water between them; a water link is water.
    ewater = np.where(km > 0, wet_km >= 0.5 * np.maximum(km, 1e-9), True).astype(int)
    ekm = np.where(km > 0, np.maximum(km, 0.1), 0.0)
    ridge = (uhuc[pairs[:, 0]] != uhuc[pairs[:, 1]]).astype(int)

    ucounty = majority(county)
    flows, residents, flow_sha = commuting()
    fips = [county_list[c][0] for c in ucounty.tolist()]
    flow = [tie(fips[p], fips[q], flows, residents) for p, q in pairs.tolist()]
    flow = [None if v is None else int(v) if v in (0, 1) else round(v, 3) for v in flow]

    sci = social_ties([(fips[p], fips[q]) for p, q in pairs.tolist()])

    def tidy(v):
        return [int(t) if t == int(t) else float(t) for t in v]

    def coarse(v, below):
        """One decimal under `below`, whole numbers above: the last digits carry nothing and do not pack."""
        return tidy(np.where(v < below, np.round(v, 1), np.round(v)))

    us = {
        "states": state_names,
        "n": n,
        "x": tidy(np.round(ux)),
        "y": tidy(np.round(uy)),
        "pop": upop.tolist(),
        "area": coarse(total(area), 10),
        "state": ustate.tolist(),
        "county": ucounty.tolist(),
        "counties": county_list,
        "place": [renumber.get(p, -1) for p in uplace.tolist()],
        "places": [place_name[p] for p in used],
        "today": majority(today).tolist(),
        "votes_d": total(a["pres2024_d"]).astype(int).tolist(),
        "votes_r": total(a["pres2024_r"]).astype(int).tolist(),
        "house26": house_2026(),
        "m": len(pairs),
        "a": pairs[:, 0].tolist(),
        "b": pairs[:, 1].tolist(),
        "km": coarse(ekm, 3),
        "water": ewater.tolist(),
        "ridge": ridge.tolist(),
        "flow": flow,
        "sci": sci,
    }
    ranges_sha = keep_mountain_ridges(us)

    # Outlines: block-group polygons in the plane of national.json, dissolved, then simplified together.
    with zipfile.ZipFile(borders.boundary_file()) as z:
        bg_geoms = read_shp(zip_member(z, ".shp"))
        bg_id = read_dbf(zip_member(z, ".dbf"), ["GEOID"])[0]
    row = {geo: i for i, geo in enumerate(bg_id)}
    have = np.array([geo in row for geo in geoid.tolist()])
    flat = np.empty(n0, object)
    centre_miss, inside_share = [], []
    for i, abbr in enumerate(names):
        here = np.flatnonzero((state == i) & have)
        geoms = np.array([bg_geoms[row[geo]] for geo in geoid[here].tolist()], object)
        coords = shapely.get_coordinates(geoms)
        if abbr == "HI":
            geoms = shapely.intersection(geoms, shapely.box(NW_HAWAII_LON, -90, 0, 90))
            coords = shapely.get_coordinates(geoms)
        flat[here] = shapely.set_coordinates(geoms, page_position(abbr, coords[:, 0], coords[:, 1], km_px))
        here = here[~shapely.is_empty(flat[here])]
        d = shapely.distance(flat[here], shapely.points(xy[here]))
        inside_share.append((d < 0.05).sum())
        centre_miss.append(d)
    centre_miss = np.concatenate(centre_miss)
    have &= ~np.array([f is not None and f.is_empty for f in flat])
    residual = {"units": int(have.sum()), "without_polygon": int((~have).sum()),
                "inside_own_polygon": float(sum(inside_share) / have.sum()),
                "p999_km": float(np.percentile(centre_miss, 99.9)), "max_km": float(centre_miss.max())}
    print("projection check:", residual, file=sys.stderr)

    by_unit = [[] for _ in range(n)]
    for i in np.flatnonzero(have).tolist():
        by_unit[label[i]].append(flat[i])
    full = np.empty(n, object)
    for u, geoms in enumerate(by_unit):
        if not geoms and any(flat[i] is not None for i in np.flatnonzero(label == u)):
            # All of it was clipped away (the uninhabited islands): put its centre on a neighbour, off no page.
            other = pairs[(pairs == u).any(1)].ravel()
            near = other[other != u][0]
            us["x"][u], us["y"][u] = us["x"][near], us["y"][near]
            ux[u], uy[u] = us["x"][u], us["y"][u]
        if not geoms:  # water only, no polygon: a small square at its centre
            geoms = [shapely.box(ux[u] - 0.2, uy[u] - 0.2, ux[u] + 0.2, uy[u] + 0.2)]
        full[u] = shapely.union_all(geoms)
        if shapely.distance(full[u], shapely.Point(ux[u], uy[u])) > FAR_CENTRE:
            inner = shapely.point_on_surface(full[u])
            us["x"][u], us["y"][u] = tidy(np.round([inner.x, inner.y]))
    simple = shapely.coverage_simplify(full, SIMPLIFY)

    state_rings = []
    for i in range(len(names)):
        here = np.flatnonzero(ustate == i)
        merged = shapely.union_all(shapely.make_valid(simple[here]))
        rings = [encode(r) for r, _ in rings_of(merged) if abs(signed_area(r)) >= 4 * MIN_RING]
        state_rings.append([r for r in rings if r])

    shapes = {
        "v": 1,
        "q": QUANTUM,
        "encoding": "units[i] and states[s] are lists of rings. A ring is [x0,y0,dx1,dy1,...]: integers, multiply by q "
                    "for km in the frame of national.json (y up); each later pair is the step from the point before; "
                    "the closing point is left out. Outer rings and holes are mixed: fill with the even-odd rule. "
                    "units follow us.json, states follow us.json states.",
        "units": [draw(simple[u], full[u]) for u in range(n)],
        "states": state_rings,
    }

    rivers, rivers_sha = keep_major_water(us, on_the_edge(shapes["units"]))
    OUT.mkdir(parents=True, exist_ok=True)
    texts = {"us.json": compact(us), "shapes.json": compact(shapes)}
    sizes = {}
    for name, text in texts.items():
        write(OUT / name, text)
        sizes[name] = (len(text.encode()), len(gzip.compress(text.encode(), 9)))

    # ------------------------------------------------------------ checks
    u_adj = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    whole = connected_components(u_adj, directed=False)[0]
    bg_links = links[label[links[:, 0]] == label[links[:, 1]]]
    broken = int((borders.pieces(label, bg_links, n) != 1).sum())
    assert whole == 1 and broken == 0 and int(upop.sum()) == int(pop.sum())
    assert (ustate[label] == state).all()
    dc = 689545
    summary = {
        "n": n, "m": len(pairs), "places": len(used), "pop_total": int(upop.sum()),
        "pop_is_apportionment_2020_base_minus_DC": int(upop.sum()) == 331449281 - dc,
        "pop_max": int(upop.max()), "pop_median": int(np.median(upop)), "units_over_cap": int((upop > MERGED_CAP).sum()),
        "water_edges": int(sum(us["water"])), "rivers": rivers, "ridge_edges": int(sum(us["ridge"])),
        "flow_missing": sum(v is None for v in flow), "sci_missing": sum(v is None for v in sci), "water_link_edges": int((km == 0).sum()),
        "disconnected_units": broken, "graph_pieces": int(whole),
        "layer_frame_fit_rms_km_max": round(max(frame_residual), 2),
        "bytes_gzip": sizes,
    }
    print(json.dumps(summary, indent=1))

    sha = hashlib.sha256()
    for f in sorted((cache_dir() / "wbd_hu8").iterdir()):
        sha.update(f.read_bytes())
    census = ("Public domain: \"Copyright protection is not available for any work of the United States Government "
              "(Title 17 U.S.C., Section 105)\" (TIGER/Line 2020 technical documentation, 1.2)")
    write(OUT / "SOURCES.md", f"""# Sources of the playground data

Built by `scripts/build_play_graph.py`. Downloads made and licence pages read on {RETRIEVED}.
"Data date" is the vintage, or the file date the server reports, or the date of the pinned commit.

| Input | Used for | Source | Data date | Licence |
| --- | --- | --- | --- | --- |
| 2020 centres of population of block groups (`site/data/national.json`) | `pop`, `x`, `y` | U.S. Census Bureau, {CENPOP_URL} | 2020; file of 2021-11-16 | {census} |
| Block-group outlines `cb_2020_us_bg_500k` (sha256 `{borders.BOUNDARY_SHA256}`) | `shapes.json` | {borders.BOUNDARY_URL} | 2020; file of 2023-05-19 | {census} |
| Shared borders and water links (`site/data/national_borders.json`), block-group areas (`site/data/shapes/<ST>.json`) | `a`, `b`, `km`, `area` | derived here from the outlines above | 2020 | derived from public-domain data |
| Places `cb_2020_us_place_500k` (sha256 `{PLACE_SHA256}`) | `place`, `places` | {PLACE_URL} | 2020; file of 2023-05-19 | {census} |
| TIGER/Line 2020 AREAWATER, one zip per county (sha256 of all, in county order, `{water_sha}`) | `water` | {AREAWATER_URL.format(2020, '<county FIPS>')} (counties {' and '.join(AREAWATER_2021)}: the 2021 files, as the server refuses the 2020 ones) | 2020; files of 2021-02 | {census} |
| Rivers and lakes (`site/data/layers/<ST>.json`) | `water` | Natural Earth 10m, https://github.com/nvkelso/natural-earth-vector at `ca96624a56` | commit of 2022-06-02 | "All versions of Natural Earth raster + vector map data found on this website are in the public domain." (`LICENSE.md`) |
| House votes 2026 by district (`data/house_2026.csv`) | `house26` | Wikipedia, 2026 United States House of Representatives elections, https://en.wikipedia.org/wiki/2026_United_States_House_of_Representatives_elections, read on 2026-12-26 | 2026-11-03 and runoffs | CC BY-SA 4.0 |
| Size of rivers: Natural Earth 10m river centre lines, `scalerank` (sha256 of .shp and .dbf `{rivers_sha}`) | `water` | https://cdn.jsdelivr.net/gh/nvkelso/natural-earth-vector@ca96624a56/10m_physical/ne_10m_rivers_lake_centerlines.shp | commit of 2022-06-02 | public domain |
| Mountain ranges: Natural Earth 10m geography regions, kind `Range/mtn` (sha256 of .shp and .dbf `{ranges_sha}`) | `ridge` | {RANGES_URL.format('shp')} | commit of 2022-06-02 | public domain |
| Watershed Boundary Dataset, eight-digit units (sha256 of the extracted files `{sha.hexdigest()}`) | `ridge` | U.S. Geological Survey, {WBD_URL.format(1).replace('_01_', '_<01..22>_')} | files of 2025-01 | "Data from The National Map is free and in the public domain." Requested credit: "Data available from U.S. Geological Survey, National Geospatial Program." ([USGS terms](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)) |
| ACS county-to-county commuting flows 2016-2020, table 1 (sha256 `{flow_sha}`) | `flow` | U.S. Census Bureau, {FLOW_URL} | 2016-2020; file of 2023-06-30 | U.S. government work, public domain (17 U.S.C. 105). The table states no licence of its own |
| Social Connectedness Index, US county pairs (`us_counties.csv`, sha256 `{SCI_SHA256}`) | `sci` | Meta, {SCI_PAGE} | resource of 2026-05-11 | "Public Domain / No restrictions (CC0)" (license id `other-pd-nr`, as the dataset's API record states) |
| 2024 president votes by block group (`site/data/<ST>.json`) | `votes_d`, `votes_r` | estimates from Dave's Redistricting / Redistricting Data Hub county totals on a VEST pattern carried by the ALARM Project (method in each state file, `meta`); https://github.com/dra2020/vtd_data, https://github.com/alarm-redist/census-2020 | 2024 election | CC BY-SA 4.0 (ALARM; DRA, which adds "YOU AGREE NOT TO SELL ANY OF THIS DATA UNDER ANY CIRCUMSTANCES"). VEST CC BY 4.0, as stated by DRA and ALARM; the VEST pages themselves were not reachable |
| District of each block group today (`site/data/<ST>.json`) | `today` | U.S. Census Bureau, TIGER/Line 2026, 120th Congressional Districts, https://www2.census.gov/geo/tiger/TIGER2026/CD/ (`tl_2026_<fips>_cd120.zip`, sha256 pinned in `scripts/build_current_districts.py`); block groups assigned by centre of population | 2026; files of 2026-11-09 | U.S. government work, public domain (17 U.S.C. 105) |
| Map names and dates (`site/data/<ST>.json`) | the table below | https://github.com/rpivo/gerrymandering-map at `1ce47ff`, `data/sources/states.csv` | commit of 2026-11-06 | MIT License, Copyright (c) 2026 Ryan Pivovar (text in `site/data/SOURCES.md`) |

## Notes

* `place` holds incorporated places and census designated places. A town that the Census Bureau records only as a
  county subdivision (much of New England) is not a place here.
* `water` is 1 when at least half of the shared border lies between block groups with water between them, and for every
  water link. Water between two block groups: their centre-to-centre line crosses a Natural Earth river or lake, or
  runs at least {MIN_WET_KM} km over a TIGER/Line river, estuary or sea polygon. Narrow creeks do not count.
* Only major rivers count in `water`: rank 7 or better in Natural Earth (the Mississippi is 1, the Fox River 8), six smaller ones that
  carry barges (Illinois, Cumberland, Monongahela, Kanawha, Tombigbee, Saint Johns), and others when at least 40 % of their borders are
  a state line. Water without a named river counts on the coast. The rank stands in for width, which
  this data does not hold.
* `house26` is the Democratic share of the two-party vote in each of the 435 districts of 2026, in the order of `today`. It is null where
  one of the two parties had no candidate (19 districts). In Alaska the runner-up, an independent, stands in for the Democrat.
* `ridge` is 1 when the two units lie mostly in different eight-digit watershed units and the point halfway between them
  is in a mountain range of Natural Earth. Flat states have none. It follows the watershed of
  each unit, not the exact divide, and some watershed boundaries follow rivers or coasts rather than high ground.
* `flow` is the commuting tie of the two units' counties, from 0 to 1: workers who live in one and work in the other,
  both directions, divided by the workers living in the county with fewer of them. 1 inside one county. It has no
  signal within a county. It is `null` where it could not be had: {sum(v is None for v in flow):,} edges, all between a
  Connecticut county and another county (the flows use Connecticut's planning regions, the units its old counties).
* `sci` measures **friendships on Facebook (Meta) only, not all social ties**: people without an account, and ties kept
  elsewhere, are not in it. It is the relative probability that two users of two counties are friends. Per edge it is 1
  inside one county; else the logarithm of the index, from 0 at percentile {SCI_LOW} to 1 at percentile {SCI_HIGH} of
  neighbouring county pairs. It is `null` where the file has no value for the pair: {sum(v is None for v in sci):,} edges (Connecticut,
  whose planning regions the file uses in place of the old counties, and some very small counties). The index is per
  pair of users, so counties with many people score low against small neighbours.
* The Northwestern Hawaiian Islands (no residents) are not drawn. The water links that join Alaska and Hawaii to the
  rest come from `national_borders.json`; they make the graph one piece and are not real borders.
* A unit can hold parts of more than one city or town after small units join; `place` is the one with most people.
* People total {int(upop.sum()):,}: the 2020 count of the 50 states (the District of Columbia is not in the data).
* Outlines are simplified ({SIMPLIFY} km) and rounded ({QUANTUM} km); islands under {MIN_RING:g} km2 are not drawn.
  Alaska and Hawaii are insets, as in `national.json`. {residual['inside_own_polygon']:.1%} of block-group centres of
  `national.json` fall inside their own projected outline (within 50 m).

## Districts of today

| State | Map | As of | Source |
| --- | --- | --- | --- |
""" + "\n".join(current_src) + "\n")


if __name__ == "__main__":
    main()
