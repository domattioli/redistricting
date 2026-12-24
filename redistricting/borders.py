"""Real shared borders of Census block groups, and what "contiguous" means here.

Two block groups are neighbours when their polygons share a stretch of border of positive length. Touching at a
single corner does not count. The polygons come from the Census Bureau's 2020 cartographic boundary file
``cb_2020_us_bg_500k`` (1:500,000). That file is cut at the shore of the oceans and the Great Lakes, so a border that
lies in open sea or in a Great Lake does not exist in it. Rivers and smaller lakes are not cut out: the block groups
on both sides meet on a line in the water and count as neighbours.

A piece of land that touches nothing else in its state, and a block group without a polygon (water only, no people),
is joined to the rest by a listed *water link*. A district is contiguous when it is one piece on real borders plus
those water links (:func:`pieces`).

The graphs themselves are in ``site/data/graphs/<ST>.json`` (:func:`load_graph`). :func:`read_boundary_file` and
:func:`shared_borders` derive them again from the Census file with shapely, and ``scripts/check_borders.py`` compares.
"""
from __future__ import annotations

import base64
import json
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.csgraph import connected_components

from .data import _fetch, cache_dir

__all__ = ["BOUNDARY_URL", "BOUNDARY_SHA256", "BorderGraph", "boundary_file", "read_boundary_file", "shared_borders",
           "outline_shapes", "load_graph", "load_national", "load_shapes", "pieces",
           "polsby_popper", "site_borders"]

BOUNDARY_URL = "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_bg_500k.zip"
BOUNDARY_SHA256 = "318e550249833310f32b4752961f3f557d19db5fb199aa9b4316b548dd5fee46"
DATA_DIR = Path(__file__).resolve().parents[1] / "site" / "data"
GRAPH_DIR = DATA_DIR / "graphs"
R_EARTH_KM = 6371.0088


def boundary_file() -> Path:
    """The zipped 2020 block-group boundary file (104 MB), downloaded once and checked against its pinned sha256."""
    return _fetch(BOUNDARY_URL, cache_dir() / "cb_2020_us_bg_500k.zip", "sha256", BOUNDARY_SHA256)


def read_boundary_file(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """``(geoids, outlines)``: 12-digit GEOID and boundary lines (MultiLineString, lon/lat) of every block group."""
    with zipfile.ZipFile(path) as z:
        stem = next(n[:-4] for n in z.namelist() if n.endswith(".shp"))
        shp, dbf = z.read(stem + ".shp"), z.read(stem + ".dbf")

    # dBase III: record count, header length and record length, then one 32-byte descriptor per field.
    count, header, width = struct.unpack_from("<IHH", dbf, 4)
    at = 1  # the first byte of a record is its deletion flag
    for pos in range(32, header - 1, 32):
        name, size = dbf[pos:pos + 11].rstrip(b"\0").split(b"\0")[0], dbf[pos + 16]
        if name == b"GEOID":
            break
        at += size
    else:
        raise ValueError(f"{path}: no GEOID column")
    first = header + at
    geoids = np.array([dbf[p:p + size].decode("ascii").strip() for p in range(first, first + count * width, width)])

    # Shapefile: records follow each other after a 100-byte header, in the order of the dBase rows.
    lines, owner, pos, row = [], [], 100, 0
    while pos < len(shp):
        words = struct.unpack_from(">i", shp, pos + 4)[0]
        kind = struct.unpack_from("<i", shp, pos + 8)[0]
        if kind == 5:
            nparts, npoints = struct.unpack_from("<2i", shp, pos + 44)
            starts = np.frombuffer(shp, "<i4", nparts, pos + 52)
            points = np.frombuffer(shp, "<f8", 2 * npoints, pos + 52 + 4 * nparts).reshape(-1, 2)
            for ring in np.split(points, starts[1:]):
                lines.append(ring)
                owner.append(row)
        elif kind != 0:
            raise ValueError(f"{path}: record {row + 1} has shape type {kind}, not polygon")
        pos += 8 + 2 * words
        row += 1
    if row != count:
        raise ValueError(f"{path}: {row} shapes but {count} table rows")
    sizes = np.array([len(r) for r in lines])
    rings = shapely.linestrings(np.concatenate(lines), indices=np.repeat(np.arange(len(lines)), sizes))
    outlines = np.full(count, None, dtype=object)
    shapely.multilinestrings(rings, indices=np.array(owner), out=outlines)
    return geoids, outlines


def _length_km(lines: np.ndarray) -> np.ndarray:
    """Great-circle length in km of lon/lat line geometries (points in a collection count as zero)."""
    lines = np.asarray(lines, dtype=object)
    count, owner = len(lines), np.arange(len(lines))
    while (multi := shapely.get_type_id(lines) >= 4).any():
        single = ~multi
        parts, at = shapely.get_parts(lines[multi], return_index=True)
        lines, owner = np.r_[lines[single], parts], np.r_[owner[single], owner[multi][at]]
    line = shapely.get_type_id(lines) == 1
    xy, at = shapely.get_coordinates(lines[line], return_index=True)
    lon, lat = np.radians(xy).T
    same = at[1:] == at[:-1]
    h = np.sin(np.diff(lat) / 2) ** 2 + np.cos(lat[1:]) * np.cos(lat[:-1]) * np.sin(np.diff(lon) / 2) ** 2
    step = 2 * R_EARTH_KM * np.arcsin(np.sqrt(h))
    return np.bincount(owner[line][at[1:][same]], weights=step[same], minlength=count)


def shared_borders(outlines: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(pairs, km)``: every pair ``i < j`` of outlines with a common stretch of border, and its length."""
    tree = shapely.STRtree(outlines)
    left, right = tree.query(outlines, predicate="intersects")
    keep = left < right
    left, right = left[keep], right[keep]
    km = np.zeros(len(left))
    for s in range(0, len(left), 50_000):
        part = slice(s, s + 50_000)
        common = shapely.intersection(outlines[left[part]], outlines[right[part]])
        km[part] = _length_km(common)
    keep = km > 0
    pairs = np.column_stack([left[keep], right[keep]])
    order = np.lexsort((pairs[:, 1], pairs[:, 0]))
    return pairs[order], km[keep][order]


def outline_shapes(outlines: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(area_km2, perimeter_km)`` on the sphere of every outline from :func:`read_boundary_file`.

    Shapefile rings run clockwise around land and counter-clockwise around holes, so the signed ring areas add up.
    """
    rings, owner = shapely.get_parts(outlines, return_index=True)
    xy, ring = shapely.get_coordinates(rings, return_index=True)
    # Lambert's cylindrical projection keeps areas: x = longitude, y = sin(latitude). Start every ring at its first
    # corner: the numbers stay small, so nothing is lost in rounding.
    first = np.flatnonzero(np.r_[True, ring[1:] != ring[:-1]])
    x, y = np.radians(xy[:, 0]), np.sin(np.radians(xy[:, 1]))
    x, y = x - x[first][ring], y - y[first][ring]
    same = ring[1:] == ring[:-1]
    cross = (y[:-1] * x[1:] - x[:-1] * y[1:])[same] / 2
    area = R_EARTH_KM ** 2 * np.bincount(owner[ring[1:][same]], weights=cross, minlength=len(outlines))
    return area, _length_km(outlines)


def load_shapes(abbr: str, folder: str | Path = DATA_DIR / "shapes") -> tuple[np.ndarray, np.ndarray]:
    """``(area_km2, outer_km)`` per block group from ``site/data/shapes/<ST>.json`` (scripts/build_unit_shapes.py)."""
    d = json.loads((Path(folder) / f"{abbr}.json").read_text(encoding="utf-8"))
    return np.array(d["area_km2"], float), np.array(d["outer_km"], float)


@dataclass
class BorderGraph:
    """Neighbours of the block groups of a state, in the order of ``site/data/<ST>.json`` (the Census file's order),
    or of the whole country, in the order of ``site/data/national.json``."""

    n: int
    edges: np.ndarray  # (m, 2) pairs i < j that share a border
    border_km: np.ndarray  # (m,) length of that border
    water_links: np.ndarray  # (w, 2) pairs joined across water
    water_link_km: np.ndarray  # (w,) distance between their centres

    @property
    def links(self) -> np.ndarray:
        """Real borders, then water links: the pairs that count as neighbours."""
        return np.vstack([self.edges, self.water_links])

    def adjacency(self, water: bool = True) -> sparse.csr_matrix:
        e = self.links if water else self.edges
        a = sparse.csr_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])),
                              shape=(self.n, self.n))
        a.data[:] = 1
        return a

    def lengths(self) -> sparse.csr_matrix:
        """Shared border length in km of every pair of neighbours, as a symmetric matrix (water links have none)."""
        i, j = self.edges.T
        return sparse.csr_matrix((np.tile(self.border_km, 2), (np.r_[i, j], np.r_[j, i])), shape=(self.n, self.n))


def load_graph(abbr: str, folder: str | Path = GRAPH_DIR) -> BorderGraph:
    """The stored graph of a state, ``site/data/graphs/<ST>.json``."""
    g = json.loads((Path(folder) / f"{abbr}.json").read_text(encoding="utf-8"))
    return BorderGraph(
        n=g["n"],
        edges=np.array(g["edges"], np.int64).reshape(-1, 2),
        border_km=np.array(g["border_km"], float),
        water_links=np.array(g["water_links"], np.int64).reshape(-1, 2),
        water_link_km=np.array(g["water_link_km"], float),
    )


def _unleb128(data: np.ndarray) -> np.ndarray:
    data = data.astype(np.int64)
    last = data < 128
    group = np.concatenate([[0], np.cumsum(last)[:-1]])
    place = np.arange(len(data)) - np.flatnonzero(np.r_[True, last[:-1]])[group]
    out = np.zeros(int(last.sum()), np.int64)
    np.add.at(out, group, (data & 127) << (7 * place))
    return out


def load_national(path: str | Path = DATA_DIR / "national_borders.json") -> BorderGraph:
    """The stored graph of the 50 states together, also across state lines (``scripts/build_national_borders.py``)."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    raw, kinds = base64.b64decode(d["bin"]), {"uint8": "u1", "uint16": "<u2"}
    a = {e["name"]: np.frombuffer(raw, kinds[e["type"]], e["length"], e["offset"]) for e in d["layout"]}
    forward = a["fwd"].astype(np.int64)
    steps, start = np.cumsum(_unleb128(a["adj"])), np.cumsum(forward) - forward
    source = np.repeat(np.arange(d["n"]), forward)
    target = source + steps - np.repeat(np.r_[0, steps][start], forward)
    return BorderGraph(
        n=d["n"],
        edges=np.column_stack([source, target]),
        border_km=_unleb128(a["km"]) / 100,
        water_links=np.array(d["water_links"], np.int64).reshape(-1, 2),
        water_link_km=np.array(d["water_link_km"], float),
    )


def site_borders(abbr: str, pop: np.ndarray) -> BorderGraph | None:
    """The stored graph of a state, or None when ``pop`` is not the list of its 2020 block groups.

    The graph file has no names of units, only the order of ``site/data/<ST>.json``; the same people in the same
    order show that ``pop`` has that order too.
    """
    site = DATA_DIR / f"{abbr}.json"
    if not site.exists() or not (GRAPH_DIR / f"{abbr}.json").exists():
        return None
    if json.loads(site.read_text(encoding="utf-8"))["pop"] != np.asarray(pop).tolist():
        return None
    return load_graph(abbr)


def polsby_popper(labels: np.ndarray, graph: BorderGraph, area_km2: np.ndarray, outer_km: np.ndarray,
                  k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(score, area, perimeter)`` of every district, on the Census shapes of its block groups."""
    labels = np.asarray(labels, np.int64)
    ends = labels[graph.edges]
    cut = ends[:, 0] != ends[:, 1]
    perimeter = np.bincount(labels, weights=outer_km, minlength=k)
    perimeter += np.bincount(ends[cut].ravel(), weights=np.repeat(graph.border_km[cut], 2), minlength=k)
    area = np.bincount(labels, weights=area_km2, minlength=k)
    return 4 * np.pi * area / np.maximum(perimeter, 1e-12) ** 2, area, perimeter


def pieces(labels: np.ndarray, links: np.ndarray, k: int | None = None) -> np.ndarray:
    """Number of connected pieces of every district ``0..k-1`` over the neighbour pairs ``links``."""
    labels = np.asarray(labels, np.int64)
    links = np.asarray(links, np.int64).reshape(-1, 2)
    k = int(labels.max()) + 1 if k is None else k
    inside = links[labels[links[:, 0]] == labels[links[:, 1]]]
    n = len(labels)
    graph = sparse.coo_matrix((np.ones(len(inside)), (inside[:, 0], inside[:, 1])), shape=(n, n))
    _, comp = connected_components(graph, directed=False)
    held = np.unique(np.column_stack([labels, comp]), axis=0)
    return np.bincount(held[:, 0], minlength=k)
