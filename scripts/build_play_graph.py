#!/usr/bin/env python3
"""Build the coarse unit graph of the whole-US playground (docs/PLAYGROUND.md, "Unit graph").

    python scripts/build_play_graph.py     # writes site/data/play/us.json, shapes.json and SOURCES.md

A unit is a connected group of 2020 block groups with one state, county, city or town and district of today's map,
of about 12,000 people at most. Larger groups are split by growing parts from spread seeds; very small ones join a
neighbour of the same state, county and district. Downloads go to the cache folder of redistricting/data.py.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import heapq
import io
import json
import math
import struct
import sys
import time
import urllib.request
import zipfile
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
    cz, today, area = np.zeros(n0, int), np.zeros(n0, int), np.zeros(n0)
    seats, offset, state_names, current_src = nat["seats"], 0, [], []
    for i, abbr in enumerate(names):
        s = json.loads((DATA / f"{abbr}.json").read_text())
        layer = json.loads((DATA / "layers" / f"{abbr}.json").read_text())
        here = np.flatnonzero(state == i)
        cty = np.array(s["cty"])[own[here]]
        county[here] = len(county_list) + cty
        county_list += [[c["fips"], c["name"]] for c in s["counties"]]
        cz[here] = np.array(layer["cz"])[cty]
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
        "cz": majority(cz).tolist(),
        "today": majority(today).tolist(),
        "votes_d": total(a["pres2024_d"]).astype(int).tolist(),
        "votes_r": total(a["pres2024_r"]).astype(int).tolist(),
        "m": len(pairs),
        "a": pairs[:, 0].tolist(),
        "b": pairs[:, 1].tolist(),
        "km": coarse(ekm, 3),
        "water": ewater.tolist(),
        "ridge": ridge.tolist(),
        "flow": flow,
    }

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
        flat[here] = shapely.set_coordinates(geoms, page_position(abbr, coords[:, 0], coords[:, 1], km_px))
        d = shapely.distance(flat[here], shapely.points(xy[here]))
        inside_share.append((d < 0.05).sum())
        centre_miss.append(d)
    centre_miss = np.concatenate(centre_miss)
    residual = {"units": int(have.sum()), "without_polygon": int((~have).sum()),
                "inside_own_polygon": float(sum(inside_share) / have.sum()),
                "p999_km": float(np.percentile(centre_miss, 99.9)), "max_km": float(centre_miss.max())}
    print("projection check:", residual, file=sys.stderr)

    by_unit = [[] for _ in range(n)]
    for i in np.flatnonzero(have).tolist():
        by_unit[label[i]].append(flat[i])
    full = np.empty(n, object)
    for u, geoms in enumerate(by_unit):
        if not geoms:  # water only, no polygon: a small square at its centre
            geoms = [shapely.box(ux[u] - 0.2, uy[u] - 0.2, ux[u] + 0.2, uy[u] + 0.2)]
        full[u] = shapely.union_all(geoms)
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

    OUT.mkdir(parents=True, exist_ok=True)
    texts = {"us.json": compact(us), "shapes.json": compact(shapes)}
    sizes = {}
    for name, text in texts.items():
        (OUT / name).write_text(text, encoding="utf-8")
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
        "water_edges": int(ewater.sum()), "ridge_edges": int(ridge.sum()),
        "flow_missing": sum(v is None for v in flow), "water_link_edges": int((km == 0).sum()),
        "disconnected_units": broken, "graph_pieces": int(whole),
        "layer_frame_fit_rms_km_max": round(max(frame_residual), 2),
        "bytes_gzip": sizes,
    }
    print(json.dumps(summary, indent=1))

    sha = hashlib.sha256()
    for f in sorted((cache_dir() / "wbd_hu8").iterdir()):
        sha.update(f.read_bytes())
    (OUT / "SOURCES.md").write_text(f"""# Sources of the playground data

Built by `scripts/build_play_graph.py` on {time.strftime('%Y-%m-%d', time.gmtime())}.

| Input | Used for | Source | Licence |
| --- | --- | --- | --- |
| 2020 block groups: people, centres (`site/data/national.json`) | `pop`, `x`, `y` | U.S. Census Bureau, 2020 Centers of Population | public domain |
| Block-group outlines `cb_2020_us_bg_500k` (sha256 `{borders.BOUNDARY_SHA256}`) | `shapes.json` | {borders.BOUNDARY_URL} | public domain |
| Shared borders and water links (`site/data/national_borders.json`) | `a`, `b`, `km` | derived from the outlines above | public domain |
| Places `cb_2020_us_place_500k` (sha256 `{PLACE_SHA256}`) | `place`, `places` | {PLACE_URL} | public domain |
| Watershed Boundary Dataset, eight-digit units (sha256 of the extracted files `{sha.hexdigest()}`) | `ridge` | U.S. Geological Survey, {WBD_URL.format(1).replace('_01_', '_<01..22>_')} | public domain (USGS asks for the credit "U.S. Geological Survey") |
| ACS county-to-county commuting flows 2016-2020, table 1 (sha256 `{flow_sha}`) | `flow` | U.S. Census Bureau, {FLOW_URL} | public domain (U.S. government work) |
| Block-group areas (`site/data/shapes/<ST>.json`) | `area` | derived from the outlines above | public domain |
| Rivers and lakes (`site/data/layers/<ST>.json`) | `water` | Natural Earth 10m, nvkelso/natural-earth-vector@ca96624a56 | public domain |
| Commuting zones (`site/data/layers/<ST>.json`) | `cz` | Fowler 2024, csfowler/CommutingZones2020@90109bc2c9 | see that repository |
| 2024 president votes by block group (`site/data/<ST>.json`) | `votes_d`, `votes_r` | estimates; method in each state file, `meta` | CC BY-SA 4.0 (ALARM, DRA); VEST CC BY 4.0 |
| District of each block group today (`site/data/<ST>.json`) | `today` | per state, below | see each source |

## Notes

* `place` holds incorporated places and census designated places. A town that the Census Bureau records only as a
  county subdivision (much of New England) is not a place here.
* `water` is 1 when at least half of the shared border lies between block groups whose centre-to-centre line crosses a
  river or lake, and for every water link. Natural Earth holds large rivers and lakes only.
* `ridge` is 1 when the two units lie mostly in different eight-digit watershed units. It follows the watershed of
  each unit, not the exact divide, and some watershed boundaries follow rivers or coasts rather than high ground.
* `flow` is the commuting tie of the two units' counties, from 0 to 1: workers who live in one and work in the other,
  both directions, divided by the workers living in the county with fewer of them. 1 inside one county. It has no
  signal within a county. It is `null` where it could not be had: {sum(v is None for v in flow):,} edges, all between a
  Connecticut county and another county (the flows use Connecticut's planning regions, the units its old counties).
* `sci` (social ties) is not in this build.
* A unit can hold parts of more than one city or town after small units join; `place` is the one with most people.
* People total {int(upop.sum()):,}: the 2020 count of the 50 states (the District of Columbia is not in the data).
* Outlines are simplified ({SIMPLIFY} km) and rounded ({QUANTUM} km); islands under {MIN_RING:g} km2 are not drawn.
  Alaska and Hawaii are insets, as in `national.json`. {residual['inside_own_polygon']:.1%} of block-group centres of
  `national.json` fall inside their own projected outline (within 50 m).

## Districts of today

| State | Map | As of | Source |
| --- | --- | --- | --- |
""" + "\n".join(current_src) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
