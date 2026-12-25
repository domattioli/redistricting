"""Route 1: one mesh element is one district.

``start`` grows ``k`` cells over the block groups. A cell holds the units that are nearest to its centre, and every
centre moves to the middle of its cell until nothing changes (Lloyd's method, a centroidal Voronoi mesh). The size
function ``h`` (km per unit) can enter in two ways:

* ``weight``: units pull their centre with a weight made of ``h``. In the plane a centroidal mesh with density w has
  cells of size w^(-1/4), so the density h^-4 should give cells of size h.
* ``metric="size"``: distances are measured in units of ``h``. Every cell is then a disc of about the same size in the
  stretched space, which is what a mesh generator with a size function does.

Distances run over the graph of real shared borders and water links, so cells go around bays instead of across them.
Two more inputs can change that distance: a price for crossing a county line (a soft hard edge), and a direction, which
makes it dearer to travel across the nearby county lines or towards the state outline than along them.

Votes, race and party are never read here.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from redistricting.solver import balanced_assign, random_centers, rcb

from .fields import size_field

WEIGHTS = ("people", "h-2", "h-4", "area")
_middles: dict = {}  # the last few distance tables, see _table


def _direction(state, reach: float, outline: bool) -> np.ndarray:
    """One symmetric 2 by 2 matrix per unit, trace 0 and size at most 1, that points across the lines nearby.

    ``outline=False`` looks at county lines, weighted with their km of border, ``outline=True`` at the state outline.
    ``reach`` is the distance in km at which the effect of the nearest line has fallen to 1/e.
    """
    if outline:
        rim = np.flatnonzero(state.outer_km > 0)
        spot, km = state.xy_km[rim], np.ones(len(rim))
    else:
        i, j = state.edges.T
        line = state.county[i] != state.county[j]
        i, j, km = i[line], j[line], state.border_km[line]
        spot = (state.xy_km[i] + state.xy_km[j]) / 2
    out = np.zeros((state.n, 2, 2))
    if not len(spot):
        return out
    far, who = cKDTree(spot).query(state.xy_km, k=min(8, len(spot)))
    far, who = far.reshape(state.n, -1), who.reshape(state.n, -1)
    across = state.xy_km[:, None, :] - spot[who] if outline else (state.xy_km[i] - state.xy_km[j])[who]
    angle = 2 * np.arctan2(across[..., 1], across[..., 0])  # doubled, so that a direction and its opposite agree
    pull = km[who] * np.exp((far[:, :1] - far) / reach)
    pull = pull / pull.sum(axis=1, keepdims=True) * np.exp(-far[:, :1] / reach)
    out[:, 0, 0] = (pull * np.cos(angle)).sum(axis=1)
    out[:, 0, 1] = out[:, 1, 0] = (pull * np.sin(angle)).sum(axis=1)
    out[:, 1, 1] = -out[:, 0, 0]
    return out


def edge_lengths(state, h, metric: str = "km", county_cost: float = 0.0, stretch: float = 0.0,
                 stretch_outline: float = 0.0) -> sparse.csr_matrix:
    """The graph on which cells are measured: length in km of the step between two neighbours, changed by the inputs.

    ``county_cost`` is added for every step over a county line, as a part of the local size ``h``.
    ``stretch`` > 0 makes steps across nearby county lines dearer (and steps along them cheaper by the same factor);
    ``stretch_outline`` does the same for the state outline. Neither changes the area of a cell.
    """
    links = np.vstack([state.edges, state.water_links]).astype(np.int64)
    i, j = links.T
    step = state.xy_km[i] - state.xy_km[j]
    length = np.linalg.norm(step, axis=1) + 1e-6
    size = np.sqrt(h[i] * h[j])
    if stretch or stretch_outline:
        turn = np.zeros((state.n, 2, 2))
        reach = float(np.median(h)) / 4
        if stretch:
            turn = turn + stretch * _direction(state, reach, outline=False)
        if stretch_outline:
            turn = turn + stretch_outline * _direction(state, reach, outline=True)
        m = (turn[i] + turn[j]) / 2
        # length in the metric exp(m): for a matrix with trace 0 this is cosh(r) I + sinh(r)/r m
        r = np.sqrt(np.maximum(-np.linalg.det(m), 0))
        along = np.einsum("ni,nij,nj->n", step, m, step)
        factor = np.where(r > 1e-12, np.sinh(r) / np.maximum(r, 1e-12), 1.0)
        length = np.sqrt(np.maximum(np.cosh(r) * length ** 2 + factor * along, 1e-12))
    if county_cost:
        length = length + county_cost * size * (state.county[i] != state.county[j])
    if metric == "size":
        length = length * float(np.median(h)) / size
    elif metric != "km":
        raise ValueError(f"unknown metric {metric!r} (use 'km' or 'size')")
    return sparse.csr_matrix((length, (i, j)), shape=(state.n, state.n))


def unit_weights(state, h, weight: str) -> np.ndarray:
    """How strongly every unit pulls the centre of its cell. ``h-4`` is the density that should give cells of size h."""
    if weight == "people":
        return state.pop.astype(float)
    area = np.maximum(state.area_km2, 1e-6)
    if weight == "area":
        return area
    if weight in ("h-2", "h-4"):
        w = area * (h / np.median(h)) ** float(weight[1:])
        return w / w.sum() * state.pop.sum()
    raise ValueError(f"unknown weight {weight!r} (use one of {', '.join(WEIGHTS)})")


def _table(state, graph, spots: int = 1200):
    """``(ids, dist2)``: possible centres spread evenly over people, and their squared distance to every unit."""
    key = (state.abbr, state.n, hash(graph.data.tobytes()))
    if key not in _middles:
        m = min(spots, state.n)
        part = rcb(state.xy_km, state.pop + state.pop.sum() / state.n / 10, m)
        order = np.lexsort((state.pop, part))
        ids = np.sort(order[np.r_[np.flatnonzero(np.diff(part[order])), state.n - 1]])  # the largest unit of each part
        d = dijkstra(graph, directed=False, indices=ids)
        far = d[np.isfinite(d)].max()
        while len(_middles) >= 4:
            _middles.pop(next(iter(_middles)))
        _middles[key] = ids, np.where(np.isfinite(d), d, 10 * far).astype(np.float32) ** 2
    return _middles[key]


def start(state, seed: int, h=None, *, metric: str = "km", weight: str = "h-4", balance: bool = True,
          county_cost: float = 0.0, stretch: float = 0.0, stretch_outline: float = 0.0, max_iter: int = 40,
          tol: float = 0.002) -> np.ndarray:
    """One district number (0 to k-1) per unit: ``k`` cells of size ``h``, before the common finisher.

    ``h`` is the wanted cell size in km per unit (the square root of its area); without it ``fields.size_field`` makes
    one from people alone, for one cell per district and without a gradation limit. ``seed`` draws the first centres,
    so different seeds give different maps. With ``balance`` every cell gets the same number of people (to ``tol``) by
    moving the lines between cells; without it the size function alone decides how many people a cell gets.
    """
    h = size_field(state, g=None) if h is None else np.asarray(h, float)
    if h.shape != (state.n,) or not np.all(np.isfinite(h)) or np.any(h <= 0):
        raise ValueError("h must be one positive number per unit")
    pop, k = state.pop.astype(float), state.k
    graph = edge_lengths(state, h, metric, county_cost, stretch, stretch_outline)
    pull = unit_weights(state, h, weight)
    spots, dist2 = _table(state, graph)
    rng = np.random.default_rng([seed, 7])
    first = random_centers(state.xy_km, pop, k, rng)
    centre = _distinct(cKDTree(state.xy_km[spots]).query(first, k=min(k, len(spots)))[1].reshape(k, -1))
    v, seen = None, set()
    for _ in range(max_iter):
        labels, v = _assign(dist2[centre].T.astype(float), pop, v, balance, max(tol, 0.01))
        new = _middle(dist2, spots, labels, pull, centre)
        if tuple(new) in seen or np.array_equal(new, centre):
            break
        seen.add(tuple(new))
        centre = new
    return _assign(dist2[centre].T.astype(float), pop, v, balance, tol)[0].astype(np.int64)


def _distinct(choices) -> np.ndarray:
    """The nearest spot for every centre that no other centre has taken."""
    taken: list[int] = []
    for row in choices:
        taken.append(int(next(s for s in row if s not in taken)))
    return np.array(taken)


def _assign(d2, pop, v, balance, tol):
    if not balance:
        return np.argmin(d2, axis=1), None
    return balanced_assign(d2, pop, v=v, tol=tol)


def _middle(dist2, spots, labels, pull, centre):
    """The spot inside every cell with the smallest weighted sum of squared distances to its units."""
    new = centre.copy()
    for c in range(len(centre)):
        own = np.flatnonzero(labels[spots] == c)
        units = np.flatnonzero(labels == c)
        if own.size and units.size:
            new[c] = own[np.argmin(dist2[np.ix_(own, units)] @ pull[units])]
    return new
