"""Drawing helpers: block groups as Voronoi cells of their population centres, clipped to the state outline
(the repo has no block-group polygons offline; cells are an approximation of the real shapes)."""
from __future__ import annotations

import numpy as np


def cells(x, y, outline):
    from scipy.spatial import Voronoi
    from shapely.geometry import MultiPolygon, Polygon
    from shapely.ops import unary_union
    P = np.column_stack([x, y])
    span = np.ptp(P, 0).max()
    c = P.mean(0)
    far = c + 4 * span * np.array([[1, 1], [1, -1], [-1, 1], [-1, -1]])
    jitter = np.random.default_rng(0).normal(0, 1e-6, P.shape)  # duplicate centres
    vor = Voronoi(np.r_[P + jitter, far])
    polys = []
    for poly in outline:
        for ring in poly:
            if len(ring) >= 4:
                pg = Polygon(ring)
                polys.append(pg if pg.is_valid else pg.buffer(0))
    from scipy.spatial import cKDTree
    from shapely.geometry import MultiPoint, Point
    nn = cKDTree(P).query(P, 2)[0][:, 1]
    reach = float(np.median(nn)) * 4
    clip = unary_union(polys).buffer(1.5) if polys else None
    have_outline = clip is not None
    if clip is None or np.mean([clip.contains(Point(p)) for p in P[:: max(1, len(P) // 400)]]) < 0.95:
        # outline missing or partial: clip to the union of discs around the centres (a rough land mask)
        rr = np.maximum(3.0 * nn, 1.5 * np.median(nn))
        clip = unary_union([Point(p).buffer(r, 12) for p, r in zip(P, rr)])
        have_outline = False
    out = []
    for i in range(len(P)):
        reg = vor.regions[vor.point_region[i]]
        if -1 in reg or not reg:
            out.append(np.zeros((0, 2)))
            continue
        cell = Polygon(vor.vertices[reg])
        cell = cell.intersection(clip)
        if not have_outline:
            cell = cell.intersection(Point(P[i]).buffer(max(reach, 6 * nn[i]), 16))
        if cell.is_empty:
            cell = Polygon(vor.vertices[reg]).intersection(Point(P[i]).buffer(max(reach, 6 * nn[i]), 16))
        if isinstance(cell, MultiPolygon) or cell.geom_type == "GeometryCollection":
            geoms = [g for g in getattr(cell, "geoms", []) if g.geom_type == "Polygon"]
            cell = max(geoms, key=lambda g: g.area) if geoms else Polygon(vor.vertices[reg])
        out.append(np.asarray(cell.exterior.coords))
    return out


def district_lines(cells_, lab, edges=None):
    """Segments between cells with different labels (shared Voronoi edges), for outlines."""
    from collections import defaultdict
    owner = defaultdict(set)
    segs = {}
    for i, c in enumerate(cells_):
        for a, b in zip(c[:-1], c[1:]):
            key = tuple(sorted([tuple(np.round(a, 3)), tuple(np.round(b, 3))]))
            owner[key].add(i)
            segs[key] = (a, b)
    out = []
    for key, own in owner.items():
        own = list(own)
        if len(own) == 2 and lab[own[0]] != lab[own[1]]:
            out.append(segs[key])
        elif len(own) == 1:
            pass
    return np.array(out) if out else np.zeros((0, 2, 2))


def palette(k):
    import matplotlib
    base = list(matplotlib.colormaps["tab20"].colors) + list(matplotlib.colormaps["tab20b"].colors) + \
        list(matplotlib.colormaps["Set3"].colors)
    return np.array(base[:k] if k <= len(base) else base * (k // len(base) + 1))[:k]


def greedy_colors(lab, edges, k, ncol=8):
    """Graph-colour districts so neighbours differ (good for many districts with few colours)."""
    nb = [set() for _ in range(k)]
    for a, b in edges:
        la, lb = lab[a], lab[b]
        if la != lb:
            nb[la].add(lb)
            nb[lb].add(la)
    if k <= ncol:
        return np.arange(k)
    col = -np.ones(k, int)
    count = np.zeros(ncol * 3, int)
    for d in sorted(range(k), key=lambda d: -len(nb[d])):
        used = {col[x] for x in nb[d]}
        free = [c for c in range(ncol) if c not in used] or [c for c in range(ncol, ncol * 3) if c not in used]
        c = min(free, key=lambda c: count[c])
        col[d] = c
        count[c] += 1
    return col
