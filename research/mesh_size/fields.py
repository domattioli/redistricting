"""Mesh size functions for districting: how large should a mesh element be at every block group?

``size_field(state, inputs)`` returns one length ``h`` in km per block group. ``h`` is the square root of the area an
element should have there, so an element at ``x`` covers ``h(x) ** 2`` square km and holds ``rho(x) * h(x) ** 2``
people. (A regular hexagon of that area has a side of 0.62 h, an equilateral triangle an edge of 1.52 h.)

The population part is ``h = sqrt(people per element / rho)`` with the smoothed density ``rho``. Two limits follow:

* gradation: ``h`` may not change by more than ``g`` km per km along the graph of block groups. The result is the
  largest field below the wish that keeps this limit (Persson 2006), found with one shortest-path run.
* data resolution: an element cannot be smaller than the block group it holds. This limit comes last and holds in
  place: next to a very large block group the size may jump by more than ``g``. (Spreading the limit to the neighbours
  would keep ``g`` everywhere, but in Colorado it leaves room for 126 elements where 1,600 were asked for.)

``inputs`` names the inputs that take part and their weights: 0 is off, 1 is full effect. The default is population
alone. Race, party, votes and incumbents are not inputs and must never become inputs (constitution, Principle I).

``state`` needs: ``k, pop, xy_km, edges, border_km, water_links, water_km, area_km2`` (see ``common.py``).
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import splu

__all__ = ["size_field", "density", "limit_gradation", "unit_size", "element_count", "links"]

POPULATION_ONLY = {"population": 1.0}


def links(state) -> tuple[np.ndarray, np.ndarray]:
    """``(pairs, km)``: neighbours over real borders and water links, and the distance between their centres."""
    pairs = np.vstack([state.edges, state.water_links]).astype(np.int64)
    km = np.linalg.norm(state.xy_km[pairs[:, 0]] - state.xy_km[pairs[:, 1]], axis=1)
    return pairs, np.maximum(km, 1e-3)


def unit_size(state) -> np.ndarray:
    """Square root of the area of every block group in km, at least 0.1 km (a block group without a polygon has none)."""
    return np.maximum(np.sqrt(np.maximum(state.area_km2, 0.0)), 0.1)


def _matrix(n, pairs, values):
    i, j = pairs.T
    return sparse.csr_matrix((np.r_[values, values], (np.r_[i, j], np.r_[j, i])), shape=(n, n))


def density(state, length_km=0.0, steps: int = 4) -> np.ndarray:
    """People per square km at every block group, smoothed over ``length_km`` (one number or one per block group).

    The smoothing is heat flow between neighbours: people move across a shared border in proportion to its length.
    ``length_km`` is the standard deviation of the spread along one axis. Nobody is lost, ``sum(rho * area)`` stays the
    population, and nothing flows across water that has no link.
    """
    area = np.maximum(state.area_km2, 1e-4)
    rho = np.asarray(state.pop, float) / area
    length = np.broadcast_to(np.asarray(length_km, float), rho.shape)
    if not (length > 0).any():
        return rho
    pairs, km = links(state)
    size = unit_size(state)
    i, j = pairs.T
    wet = slice(len(state.edges), None)
    width = np.r_[state.border_km, 0.5 * np.minimum(size[i[wet]], size[j[wet]])]  # a water link has no border
    flow = width / km * 0.25 * (length[i] ** 2 + length[j] ** 2)  # diffusivity length^2 / 2, mean of both ends
    a = _matrix(len(rho), pairs, flow)
    laplace = sparse.diags(np.asarray(a.sum(1)).ravel()) - a
    solve = splu(sparse.csc_matrix(sparse.diags(area) + laplace / steps)).solve
    for _ in range(steps):
        rho = solve(area * rho)
    return np.maximum(rho, 0.0)


def limit_gradation(state, h, g: float | None) -> np.ndarray:
    """The largest field that is nowhere above ``h`` and changes by at most ``g`` per km between neighbours."""
    h = np.asarray(h, float)
    if g is None:
        return h.copy()
    pairs, km = links(state)
    n = len(h)
    # min over j of h[j] + g * distance(i, j): a shortest path from one extra node that reaches j at cost h[j]
    all_pairs = np.vstack([pairs, np.column_stack([np.full(n, n), np.arange(n)])])
    graph = _matrix(n + 1, all_pairs, np.r_[g * km, h])
    return dijkstra(graph, directed=False, indices=n)[:n]


def element_count(state, h) -> float:
    """How many elements a mesh with size ``h`` has: every block group adds its area divided by ``h ** 2``."""
    return float(np.sum(np.maximum(state.area_km2, 0.0) / np.asarray(h) ** 2))


def size_field(state, inputs=None, per_district: float = 1.0, smooth: float = 0.3, smooth_km: float | None = None,
               g: float | None = 0.3, units: float = 1.0) -> np.ndarray:
    """Element size ``h`` in km at every block group, for ``per_district`` elements per district.

    ``smooth`` is the smoothing length of the density as a share of the element size, so it is long in the country and
    short in a city; 0.29 is the spread of a square element itself. ``smooth_km`` replaces it with a fixed length.
    ``g`` is the gradation limit (None: no limit) and ``units`` the lower limit in block group sizes (0: no limit).
    The field is scaled so that a mesh with these sizes has ``per_district * k`` elements, as far as the lower limit
    allows (``element_count`` tells). Both limits take people per element away from the equal share: with one element
    per district use ``g=None``.
    """
    weights = POPULATION_ONLY if inputs is None else inputs
    unknown = set(weights) - {"population"}
    if unknown:
        raise ValueError(f"unknown inputs: {sorted(unknown)}")
    wanted = per_district * state.k
    area = np.maximum(state.area_km2, 0.0)
    even, largest, people = np.sqrt(area.sum() / wanted), np.sqrt(area.sum()), np.sum(state.pop) / wanted
    rho = np.full(len(area), np.sum(state.pop) / area.sum())
    weight = float(weights.get("population", 0.0))
    if weight:
        if smooth_km is not None or not smooth:
            rho = density(state, smooth_km or 0.0)
        else:
            for _ in range(4):  # the smoothing length depends on the element size and the other way round
                h = np.minimum(np.sqrt(people / np.maximum(rho, 1e-9)), largest)
                rho = density(state, smooth * h)
    wish = np.minimum(np.sqrt(people / np.maximum(rho, 1e-9)), largest)
    wish = even * (wish / even) ** weight
    least = units * unit_size(state)

    def field(scale):
        return np.maximum(limit_gradation(state, scale * wish, g), least)

    low, high = 1e-3, 1e3
    for _ in range(40):
        middle = np.sqrt(low * high)
        low, high = (middle, high) if element_count(state, field(middle)) > wanted else (low, middle)
    return field(np.sqrt(low * high))
