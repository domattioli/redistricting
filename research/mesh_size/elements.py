"""Mesh elements made of whole block groups, and districts made of whole elements.

A mesh size function says how large a mesh element should be at every place. Here an element is not a triangle but a
connected group of whole block groups, so every element border is a real Census border and nothing is lost when a
plan goes from elements back to block groups.

**Size as a load.** An element of size ``h`` covers ``h**2`` square kilometres. A block group of area ``a`` therefore
fills the share ``a / h**2`` of an element, and an element is full when the shares of its block groups add up to 1.
Every size rule is a choice of this load: ``h`` from a size field, area alone (elements of uniform size) or people
alone (elements of equal people; this is the same as ``h = sqrt(people per element / density)``).

**Meshing.** :func:`build_elements` cuts the graph of block groups into parts of load 1 with short borders (METIS,
Karypis and Kumar 1998), each county on its own when elements must not cross a county line. Then every part is split
into its connected pieces, and pieces that are too small join the neighbour with the longest common border.

**Districts.** :func:`start` cuts the graph of elements into districts with people as weight and border length as edge
weight, and gives every block group the district of its element. Balance to the last person is left to the finisher
that all methods of this study share.
"""
from __future__ import annotations

from heapq import heapify, heappop, heappush

import numpy as np
import pymetis
from scipy import sparse
from scipy.sparse.csgraph import connected_components

__all__ = ["loads", "build_elements", "element_graph", "partition_graph", "adapt", "start", "quality"]

METIS_SUM = 10_000_000  # METIS wants whole numbers; weights are scaled to about this sum


def loads(state, h=None, rule: str = "size", per_district: float | None = None) -> np.ndarray:
    """The share of an element that every block group fills.

    ``rule`` is "size" (``area / h**2``), "uniform" (area) or "people". With ``per_district`` the loads are scaled so
    that the state gets ``per_district * k`` elements: ``h`` then only says where elements are larger or smaller.
    """
    if rule == "size":
        q = state.area_km2 / np.broadcast_to(np.asarray(h, float), (state.n,)) ** 2
    elif rule == "uniform":
        q = state.area_km2.astype(float)
    elif rule == "people":
        q = state.pop.astype(float)
    else:
        raise ValueError(f"unknown rule {rule!r}")
    if per_district is None:
        if rule != "size":
            raise ValueError(f"rule {rule!r} needs per_district")
        return q
    return q * (per_district * state.k / q.sum())


def _links(state):
    """All neighbour pairs with their border length: real borders, then water links with length 0."""
    pairs = np.vstack([state.edges, np.asarray(state.water_links, np.int64).reshape(-1, 2)])
    return pairs, np.r_[state.border_km, np.zeros(len(pairs) - len(state.edges))]


def _symmetric(pairs, km, n) -> sparse.csr_matrix:
    """Symmetric matrix of border lengths; a pair without a border (water) keeps a tiny entry so that it stays a link."""
    km = np.maximum(km, 1e-6)
    return sparse.csr_matrix((np.r_[km, km], (np.r_[pairs[:, 0], pairs[:, 1]], np.r_[pairs[:, 1], pairs[:, 0]])),
                             shape=(n, n))


def partition_graph(km: sparse.csr_matrix, weight, parts: int, seed: int = 0, ufactor: int = 30,
                    recursive: bool = False, ncuts: int = 1) -> np.ndarray:
    """METIS cut of a graph in ``parts`` of about equal ``weight`` (within ``ufactor`` / 1000) with short borders."""
    if parts <= 1 or km.shape[0] <= 1:
        return np.zeros(km.shape[0], np.int64)
    weight = np.asarray(weight, float)
    w = np.rint(weight * (METIS_SUM / max(weight.sum(), 1e-12))).astype(np.int64)
    e = np.maximum(1, np.rint(km.data * (METIS_SUM / max(km.data.sum(), 1e-12)))).astype(np.int64)
    options = dict(seed=int(seed), ufactor=int(ufactor), ncuts=int(ncuts))
    if not recursive and connected_components(km, directed=False)[0] == 1:
        options["contig"] = 1
    graph = pymetis.CSRAdjacency(km.indptr.tolist(), km.indices.tolist())
    _, part = pymetis.part_graph(int(parts), graph, vweights=w.tolist(), eweights=e.tolist(), recursive=recursive,
                                 options=pymetis.Options(**options))
    return np.asarray(part, np.int64)


def _merge_small(piece, load, pairs, km, least: float) -> np.ndarray:
    """Join pieces with a load below ``least``, smallest first, to the neighbour with the longest common border."""
    count = int(piece.max()) + 1
    size = np.bincount(piece, weights=load, minlength=count).tolist()
    touching: list[dict[int, float]] = [{} for _ in range(count)]
    ends = piece[pairs]
    for (a, b), length in zip(ends.tolist(), km.tolist()):
        if a != b:
            touching[a][b] = touching[b][a] = touching[a].get(b, 0.0) + length
    into = list(range(count))
    waiting = [(size[i], i) for i in range(count) if size[i] < least]
    heapify(waiting)
    while waiting:
        weight, i = heappop(waiting)
        if into[i] != i or weight != size[i] or not touching[i]:
            continue  # merged, grown, or alone on its island or in its county
        j = max(touching[i], key=lambda t: (touching[i][t], -size[t], -t))
        into[i] = j
        size[j] += size[i]
        for t, length in touching[i].items():
            del touching[t][i]
            if t != j:
                touching[j][t] = touching[t][j] = touching[j].get(t, 0.0) + length
        touching[i] = {}
        if size[j] < least:
            heappush(waiting, (size[j], j))
    for i in range(count):
        while into[i] != into[into[i]]:
            into[i] = into[into[i]]
    return np.array(into, np.int64)[piece]


def build_elements(state, load, seed: int = 0, county_lines: bool = True, whole_county: float = 0.0,
                   least: float = 0.35, ufactor: int = 100) -> np.ndarray:
    """Element number ``0..m-1`` of every block group; every element is connected on real borders and water links.

    ``load`` comes from :func:`loads`. With ``county_lines`` no element crosses a county line, and a county that fills
    less than about one element is one element. ``whole_county`` also keeps every county whole that has fewer people
    than this share of a district. A block group that is larger than an element alone stays one element: the mesh
    cannot be finer than the data. ``least`` is the smallest load an element may have if it has a neighbour to join.
    """
    n, load = state.n, np.asarray(load, float)
    pairs, km = _links(state)
    if whole_county and not county_lines:
        raise ValueError("whole_county needs county_lines")
    if county_lines:
        cid = np.unique(state.county, return_inverse=True)[1].ravel()
        inside = cid[pairs[:, 0]] == cid[pairs[:, 1]]
        pairs, km = pairs[inside], km[inside]
        whole = np.bincount(cid, weights=state.pop) < whole_county * state.pop.sum() / state.k
    graph = _symmetric(pairs, km, n)
    # A block group that fills an element alone is taken out first. Every connected area that is left (a county, or a
    # part of it) is cut on its own.
    alone = load >= 1
    if county_lines:
        alone &= ~whole[cid]
    free = ~alone[pairs[:, 0]] & ~alone[pairs[:, 1]]
    _, area = connected_components(_symmetric(pairs[free], km[free], n), directed=False)
    part, used = np.zeros(n, np.int64), 0
    order = np.argsort(area, kind="stable")
    for units in np.split(order, np.flatnonzero(np.diff(area[order])) + 1):
        parts = min(max(1, int(round(load[units].sum()))), len(units))
        if county_lines and whole[cid[units[0]]]:
            parts = 1
        if parts > 1:
            part[units] = used + partition_graph(graph[units][:, units], load[units], parts, seed, ufactor,
                                                 recursive=parts <= 8)
        else:
            part[units] = used
        used += parts
    same = part[pairs[:, 0]] == part[pairs[:, 1]]
    _, piece = connected_components(_symmetric(pairs[same], km[same], n), directed=False)
    return np.unique(_merge_small(piece, load, pairs, km, least), return_inverse=True)[1].ravel()


def element_graph(state, element, county_pull: float = 0.0):
    """``(people, km, links)`` of the graph of elements: people per element, border lengths, neighbour pairs.

    ``county_pull`` makes a border inside a county count ``1 + county_pull`` times its length, so that the cut
    prefers county lines. The lengths are then no longer kilometres, but weights.
    """
    pairs, km = _links(state)
    if county_pull:
        km = km * np.where(state.county[pairs[:, 0]] == state.county[pairs[:, 1]], 1 + county_pull, 1)
    m = int(element.max()) + 1
    ends = element[pairs]
    out = ends[:, 0] != ends[:, 1]
    graph = _symmetric(ends[out], km[out], m)
    return np.bincount(element, weights=state.pop, minlength=m), graph


def _power(state, element, people, graph, seed: int) -> np.ndarray:
    """Districts of elements with the solver of this repository (balanced power diagram and refinement)."""
    from redistricting.solver import partition

    m = len(people)
    w = np.maximum(state.pop.astype(float), 1e-9)
    mass = np.bincount(element, weights=w, minlength=m)
    xy = np.column_stack([np.bincount(element, weights=w * state.xy_km[:, d], minlength=m) / mass for d in (0, 1)])
    _, first = np.unique(element, return_index=True)
    adj = graph.copy()
    adj.data[:] = 1
    return partition(xy, people, state.k, adj, county=state.county[first], seed=seed, init="random" if seed else "rcb",
                     tol=0.02, border=graph).labels


def adapt(state, labels, element, hops: int = 2) -> np.ndarray:
    """Elements for a second look at a plan: fine near the district borders, one large element inside each district.

    Elements of ``element`` that touch a district border, or are within ``hops`` neighbours of one that does, stay as
    they are. All other elements of a district are joined (one element per connected piece).
    """
    pairs, km = _links(state)
    m = int(element.max()) + 1
    ends = element[pairs]
    near = np.zeros(m, bool)
    near[ends[labels[pairs[:, 0]] != labels[pairs[:, 1]]].ravel()] = True
    for _ in range(hops):
        touch = near[ends[:, 0]] | near[ends[:, 1]]
        near[ends[touch].ravel()] = True
    deep = ~near[element]
    same = (ends[:, 0] == ends[:, 1]) | (deep[pairs[:, 0]] & deep[pairs[:, 1]]
                                         & (labels[pairs[:, 0]] == labels[pairs[:, 1]]))
    return connected_components(_symmetric(pairs[same], km[same], state.n), directed=False)[1]


def start(state, seed: int = 0, h=None, *, rule: str = "size", per_district: float | None = None,
          county_lines: bool = True, whole_county: float = 0.0, county_pull: float = 0.0, method: str = "recursive",
          ufactor: int = 10, least: float = 0.35, finer=(), hops: int = 2) -> np.ndarray:
    """District ``0..k-1`` of every block group from a cut of the graph of elements.

    ``rule`` "none" leaves the elements out: every block group is its own element. ``method`` is "kway" or "recursive"
    (METIS), or "power" (the solver of this repository on elements).

    ``finer`` lists more rounds: each number is how many times smaller the elements of that round are than those of the
    first (0: block groups). In every round only the elements near a district border are free (:func:`adapt`).
    """
    if method not in ("kway", "recursive", "power"):
        raise ValueError(f"unknown method {method!r}")

    def mesh(times):
        if rule == "none" or not times:
            return np.arange(state.n)
        load = times * loads(state, h, rule, per_district)
        return build_elements(state, load, seed, county_lines, whole_county / times, least)

    def cut(element):
        people, graph = element_graph(state, element, county_pull)
        if len(people) < state.k:
            raise ValueError(f"{len(people)} elements are too few for {state.k} districts")
        if method == "power":
            return _power(state, element, people, graph, seed)[element]
        return partition_graph(graph, people, state.k, seed, ufactor, recursive=method == "recursive")[element]

    labels = cut(mesh(1))
    for times in finer:
        labels = cut(adapt(state, labels, mesh(times), hops))
    return labels


def quality(state, element, load) -> dict:
    """How well the elements follow the wanted size, and how compact they are on the real outlines."""
    m = int(element.max()) + 1
    size = np.bincount(element, weights=load, minlength=m)
    units = np.bincount(element, minlength=m)
    ends = element[state.edges]
    cut = ends[:, 0] != ends[:, 1]
    around = np.bincount(element, weights=state.outer_km, minlength=m)
    around += np.bincount(ends[cut].ravel(), weights=np.repeat(state.border_km[cut], 2), minlength=m)
    shape = 4 * np.pi * np.bincount(element, weights=state.area_km2, minlength=m) / np.maximum(around, 1e-9) ** 2
    many = units > 1  # a single block group is as large as the data makes it
    q = np.quantile(size[many], [0.1, 0.5, 0.9]) if many.any() else np.full(3, np.nan)
    return {"elements": m, "wanted": float(load.sum()), "single_units": int((~many).sum()),
            "load_p10": float(q[0]), "load_median": float(q[1]), "load_p90": float(q[2]),
            "polsby_popper": float(shape[many].mean()) if many.any() else float("nan")}
