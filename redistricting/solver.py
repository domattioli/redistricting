"""Equal-population, compact, contiguous partition of a population mesh.

Three stages, each a standard tool of meshing / domain decomposition:

1. **Balanced geodesic centroidal power diagram** (capacity-constrained Lloyd
   relaxation). Seeded by recursive coordinate bisection, alternate (a) the
   *transportation problem* "assign units to the k centres minimising
   population-weighted squared distance, P/k people each" -- solved in its
   dual, whose optimum is a power diagram (additively weighted Voronoi), by
   damped Newton with a district-graph-Laplacian Jacobian -- and (b) moving
   every centre to its district's population centroid. Distances are
   geodesic along the population mesh. The fixed point is a capacity-
   constrained centroidal Voronoi tessellation: the relaxation that smooths
   meshes, with population as the density (Hess et al. 1965; Du, Faber &
   Gunzburger 1999; Cohen-Addad, Klein & Young 2018).
2. **Contiguity on the mesh graph.** Convex cells in the plane can still be cut
   by water or a state's concavities; every district keeps its most populous
   connected piece over the population mesh and detached pieces join the
   neighbour they share most edges with.
3. **Boundary refinement** (Fiduccia-Mattheyses style, as in METIS): single
   boundary units move between neighbouring districts whenever the move lowers
   the sum of squared population deviations, the cheapest move in moment of
   inertia (and county splits) first, never disconnecting a district.

Inputs are positions and head-counts only, so the result cannot encode a
partisan or racial target; everything is deterministic, so plans are reproducible.
"""
from __future__ import annotations

from heapq import heapify, heappop, heappush
from dataclasses import dataclass, field

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

__all__ = ["PartitionResult", "partition", "balanced_assign", "kmeans_pp", "random_centers"]


@dataclass
class PartitionResult:
    labels: np.ndarray
    centers: np.ndarray
    lloyd_iterations: int
    moves: int
    history: list = field(default_factory=list)  # per-iteration inertia


def kmeans_pp(xy: np.ndarray, w: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    """Population-weighted k-means++ seeding."""
    p = w / w.sum()
    centers = [xy[rng.choice(len(xy), p=p)]]
    d2 = np.sum((xy - centers[0]) ** 2, axis=1)
    for _ in range(1, k):
        q = w * d2
        if q.sum() <= 0:
            q = w.astype(float).copy()
        c = xy[rng.choice(len(xy), p=q / q.sum())]
        centers.append(c)
        d2 = np.minimum(d2, np.sum((xy - c) ** 2, axis=1))
    return np.array(centers)


def random_centers(xy: np.ndarray, w: np.ndarray, k: int, rng: np.random.Generator, min_sep: float = 0.5) -> np.ndarray:
    """``k`` distinct units drawn with probability proportional to population, at least ``min_sep`` apart.

    The same draw as the State solver toy's "random starting centres" (page.html ``randomCenters``).
    """
    n = len(xy)
    p = np.maximum(w, 0).astype(float)
    p = p / p.sum() if p.sum() > 0 else np.full(n, 1.0 / n)
    chosen: list[int] = []
    cand = rng.choice(n, size=min(n, 64 * k + 400), p=p)
    for c in cand:
        if len(chosen) == k:
            break
        if chosen and np.min(np.sum((xy[chosen] - xy[c]) ** 2, axis=1)) < min_sep ** 2:
            continue
        if c not in chosen:
            chosen.append(int(c))
    for c in rng.permutation(n):  # fallback for tiny or degenerate inputs
        if len(chosen) == k:
            break
        if c not in chosen:
            chosen.append(int(c))
    return xy[np.array(chosen)].astype(float)


def rcb(xy, w, k: int, turn: float = 0.0) -> np.ndarray:
    """Recursive coordinate bisection by population along the principal axis.

    The classic mesh-partitioning seed: split the units at the weighted
    quantile ``floor(k/2)/k`` along their principal axis, recurse on both sides.
    Deterministic, balanced to within one unit per cut, and roughly compact.
    ``turn`` (radians) turns every cut away from the principal axis, which gives another deterministic start.
    """
    labels = np.zeros(len(xy), np.int64)

    def rec(ids, kk, base):
        if kk == 1 or ids.size == 0:
            labels[ids] = base
            return
        p, q = xy[ids], w[ids]
        ww = q + 1e-9
        mu = np.average(p, axis=0, weights=ww)
        cov = np.cov((p - mu).T, aweights=ww) if ids.size > 2 else np.eye(2)
        axis = np.linalg.eigh(cov)[1][:, -1]
        if turn:
            axis = np.array([axis[0] * np.cos(turn) - axis[1] * np.sin(turn), axis[0] * np.sin(turn) + axis[1] * np.cos(turn)])
        t = (p - mu) @ axis
        o = np.argsort(t, kind="stable")
        k1 = kk // 2
        cum = np.cumsum(q[o])
        cut = int(np.searchsorted(cum, cum[-1] * k1 / kk)) + 1
        # each side keeps at least one unit per district it must still be cut into
        cut = min(max(cut, k1), ids.size - (kk - k1))
        rec(ids[o[:cut]], k1, base)
        rec(ids[o[cut:]], kk - k1, base + k1)

    rec(np.arange(len(xy)), k, 0)
    return labels


def balanced_assign(dist2, w, v=None, tol: float = 0.002, m: int = 12, max_steps: int | None = None):
    """Equal-population power-diagram assignment by exact dual coordinate ascent.

    Units go to ``argmin_j |x - c_j|^2 - v_j`` (a power diagram with weights
    ``v``). This is the dual of the transportation problem "assign units to
    centres minimising population-weighted squared distance with P/k people
    each" (``dist2`` is the n-by-k squared distance, Euclidean or geodesic).
    Each step takes the worst-balanced district and shifts its weight by
    exactly the margin that sheds (or gains) the population it is off by --
    the units nearest to the moving power boundary transfer first. Only units
    that have that district among their ``m`` nearest centres are touched.
    Returns ``(labels, v)``; ``v`` warm-starts the next Lloyd iteration.
    """
    n, k = dist2.shape
    v = np.zeros(k) if v is None else np.asarray(v, float).copy()
    m = min(max(m, 2), k)
    while True:
        (labels, v), starved = _ascent(dist2, w, v, tol, m, max_steps)
        if not starved or m >= k:
            return labels, v
        m = min(2 * m, k)


def _newton(d2, idx, w, v, target, tol, iters: int = 150, band_q: float = 0.2, lm: float = 0.05):
    """Damped, regularised Newton on the transport dual (Kitagawa, Merigot & Thibert 2019).

    The Jacobian of district populations w.r.t. the power weights is a graph
    Laplacian over adjacent districts, weighted by the population in a thin
    band on each shared power boundary. Solving it moves every weight at once,
    so imbalance diffuses across the district graph (cf. Hu & Blake diffusion
    load balancing) instead of hopping one district per step. Levenberg-
    Marquardt damping, a per-weight trust region and a backtracking line search
    keep it stable on discrete units; it stops when no step helps.
    """
    n, m = idx.shape
    k = len(v)
    rows = np.arange(n)

    def state(vv):
        s = d2 - vv[idx]
        o = np.argpartition(s, 1, axis=1)[:, :2]
        s0, s1 = s[rows, o[:, 0]], s[rows, o[:, 1]]
        swap = s1 < s0
        b = np.where(swap, o[:, 1], o[:, 0])
        c = np.where(swap, o[:, 0], o[:, 1])
        lab = idx[rows, b]
        return lab, idx[rows, c], np.abs(s1 - s0), np.bincount(lab, weights=w, minlength=k)

    live = w > 0
    lab, sec, gap, pops = state(v)
    err = np.max(np.abs(pops / target - 1))
    for _ in range(iters):
        if err <= tol or not live.any():
            break
        eps = max(float(np.quantile(gap[live], band_q)), 1e-12)
        band = (gap < eps) & live
        cw = w[band] / eps
        K = np.zeros((k, k))
        np.add.at(K, (lab[band], sec[band]), -cw)
        np.add.at(K, (sec[band], lab[band]), -cw)
        dg = -K.sum(axis=1)
        K[np.diag_indices(k)] = dg
        K += lm * np.diag(dg + dg.mean() + 1e-12)
        dv = np.linalg.solve(K, target - pops)
        dv = np.clip(dv - dv.mean(), -4 * eps, 4 * eps)
        ss0 = np.sum((pops / target - 1) ** 2)
        for step in (1.0, 0.5, 0.25, 0.125, 0.0625):
            r = state(v + step * dv)
            e = np.max(np.abs(r[3] / target - 1))
            if np.sum((r[3] / target - 1) ** 2) < ss0 or e < err:
                v = v + step * dv
                lab, sec, gap, pops = r
                err = e
                break
        else:
            break
    return v


def _best(labels, v, pops, target, best_err, best_lab, best_v):
    if np.max(np.abs(pops / target - 1)) <= best_err:
        return labels.astype(np.int64), v
    return best_lab.astype(np.int64), best_v


def _ascent(dist2, w, v, tol, m, max_steps):
    n, k = dist2.shape
    target = w.sum() / k
    idx = np.argpartition(dist2, m - 1, axis=1)[:, :m] if m < k else np.tile(np.arange(k), (n, 1))
    d2 = np.take_along_axis(dist2, idx, axis=1)
    v = _newton(d2, idx, w, v, target, tol)
    # rows (and slot) in which each district is a candidate
    flat = idx.ravel()
    order = np.argsort(flat, kind="stable")
    bounds = np.searchsorted(flat[order], np.arange(k + 1))
    cand_rows = [order[bounds[j]:bounds[j + 1]] // m for j in range(k)]
    cand_slot = [order[bounds[j]:bounds[j + 1]] % m for j in range(k)]
    s = d2 - v[idx]
    best = np.argmin(s, axis=1)
    labels = idx[np.arange(n), best]
    pops = np.bincount(labels, weights=w, minlength=k)
    best_err, best_lab, best_v = np.inf, labels.copy(), v.copy()
    max_steps = max_steps if max_steps is not None else 10 * k
    for _ in range(max_steps):
        dev = pops / target - 1
        j = int(np.argmax(np.abs(dev)))
        if abs(dev[j]) < best_err:
            best_err, best_lab, best_v = abs(dev[j]), labels.copy(), v.copy()
        if abs(dev[j]) <= tol:
            break
        need = abs(pops[j] - target)
        r, sl = cand_rows[j], cand_slot[j]
        if r.size == 0:
            return _best(labels, v, pops, target, best_err, best_lab, best_v), True
        sr = s[r]
        sj = sr[np.arange(r.size), sl]
        lr = labels[r]
        if dev[j] > 0:  # shed: lowering v_j by delta releases members with margin < delta
            sel = lr == j
            other = sr[sel].copy()
            other[np.arange(sel.sum()), sl[sel]] = np.inf
            margin = other.min(axis=1) - sj[sel]
        else:  # gain: raising v_j by delta captures non-members with margin < delta
            sel = lr != j
            margin = sj[sel] - sr[sel].min(axis=1)
        if margin.size == 0:
            return _best(labels, v, pops, target, best_err, best_lab, best_v), True
        wi = w[r[sel]]
        o = np.argsort(margin, kind="stable")
        cum = np.cumsum(wi[o])
        if cum[-1] < need:  # candidate pool cannot cover the deficit/excess: widen it
            return _best(labels, v, pops, target, best_err, best_lab, best_v), True
        t = int(np.argmin(np.abs(cum - need)))
        lo = margin[o[t]]
        hi = margin[o[t + 1]] if t + 1 < o.size else lo + 1.0
        delta = 0.5 * (lo + hi) if hi > lo else lo + 1e-9 * (1 + abs(lo))
        v[j] += -delta if dev[j] > 0 else delta
        # incremental update of the touched rows
        s[r, sl] = d2[r, sl] - v[j]
        nb = np.argmin(s[r], axis=1)
        newlab = idx[r, nb]
        ch = newlab != lr
        if ch.any():
            np.subtract.at(pops, lr[ch], w[r[ch]])
            np.add.at(pops, newlab[ch], w[r[ch]])
            labels[r[ch]] = newlab[ch]
        best[r] = nb
    return _best(labels, v, pops, target, best_err, best_lab, best_v), False


def _inertia(xy, w, labels, centers) -> float:
    return float(np.sum(w * np.sum((xy - centers[labels]) ** 2, axis=1)))


def _centroids(xy, w, labels, k, fallback):
    tot = np.bincount(labels, weights=w, minlength=k)
    cx = np.bincount(labels, weights=w * xy[:, 0], minlength=k)
    cy = np.bincount(labels, weights=w * xy[:, 1], minlength=k)
    c = fallback.copy()
    ok = tot > 0
    c[ok, 0], c[ok, 1] = cx[ok] / tot[ok], cy[ok] / tot[ok]
    return c


def _dist2(xy, centers, graph):
    """Squared distance from every unit to every centre: Euclidean, or geodesic over ``graph``."""
    if graph is None:
        return np.sum((xy[:, None, :] - centers[None, :, :]) ** 2, axis=2)
    _, src = cKDTree(xy).query(centers)
    d = dijkstra(graph, directed=False, indices=src).T
    big = np.nanmax(np.where(np.isfinite(d), d, np.nan)) * 10 if np.isfinite(d).any() else 1.0
    return np.where(np.isfinite(d), d, big) ** 2


def lloyd_power(xy, w, k, rng, graph=None, max_iter: int = 40, tol_km: float = 0.05, tol: float = 0.002,
                init: str = "rcb", turn: float = 0.0):
    """Capacity-constrained Lloyd iteration; returns (labels, centers, iters, history).

    With ``graph`` (edge weights = lengths) distances are geodesic along the
    population mesh, so districts flow around bays and lakes instead of across
    them -- a geodesic centroidal Voronoi tessellation of the mesh.

    ``init="rcb"`` (default) starts from the centroids of a recursive
    coordinate bisection, plus a 1 m jitter drawn from ``rng`` -- so different
    seeds give (nearly) the same plan; ``turn`` turns the cuts. ``init="random"`` starts from ``k``
    population-weighted random units drawn from ``rng``: different seeds give
    genuinely different local optima (for ensembles / seed-sensitivity runs).
    """
    if init == "random":
        if rng is None:
            raise ValueError("init='random' needs an rng")
        centers = random_centers(xy, w, k, rng)
    elif init == "rcb":
        centers = _centroids(xy, w, rcb(xy, w, k, turn), k, xy[:k].astype(float))
        if rng is not None:  # optional tiny deterministic jitter, for n_init restarts
            centers = centers + rng.normal(scale=1e-3, size=centers.shape)
    else:
        raise ValueError(f"unknown init {init!r} (use 'rcb' or 'random')")
    labels, v = None, None
    hist = []
    it = 0
    for it in range(1, max_iter + 1):
        # warm start: weights are relative to centres, so keep them as centres drift
        new, v = balanced_assign(_dist2(xy, centers, graph), w, v=v, tol=max(tol, 0.01))
        c = _centroids(xy, w, new, k, centers)
        shift = float(np.max(np.linalg.norm(c - centers, axis=1)))
        stable = labels is not None and np.array_equal(new, labels)
        labels, centers = new, c
        hist.append(_inertia(xy, w, labels, centers))
        if shift < tol_km or stable or (it >= 8 and abs(hist[-2] - hist[-1]) < 1e-4 * hist[-1]):
            break
    labels, v = balanced_assign(_dist2(xy, centers, graph), w, v=v, tol=tol)
    hist.append(_inertia(xy, w, labels, centers))
    return labels, centers, it, hist


def enforce_contiguity(labels, adj: sparse.csr_matrix, w, k):
    """Give every district a single connected piece over ``adj``.

    Every district keeps its most populous piece. The other pieces go, smallest first, to the neighbour they share
    the most edges with. A detached piece without any neighbour in ``adj`` stays where it is.
    """
    labels = np.array(labels, dtype=np.int64)
    coo = sparse.triu(adj, 1).tocoo()
    r, c = coo.row, coo.col
    same = labels[r] == labels[c]
    n = len(labels)
    count, comp = connected_components(sparse.coo_matrix((np.ones(same.sum()), (r[same], c[same])), shape=(n, n)),
                                       directed=False)
    if count == np.unique(labels).size:
        return labels
    # Work on the pieces: people (a tiny term breaks ties by size), district, and shared edges with other pieces.
    first = np.full(count, n)
    np.minimum.at(first, comp, np.arange(n))
    people = np.bincount(comp, weights=np.asarray(w, float) + 1e-9, minlength=count).tolist()
    district = labels[first].tolist()
    first = first.tolist()
    touching: list[dict[int, int]] = [{} for _ in range(count)]
    pair, times = np.unique(np.sort(np.column_stack([comp[r[~same]], comp[c[~same]]]), axis=1), axis=0, return_counts=True)
    for (i, j), t in zip(pair.tolist(), times.tolist()):
        touching[i][j] = touching[j][i] = t
    held: list[set[int]] = [set() for _ in range(k)]
    for i, d in enumerate(district):
        held[d].add(i)
    into = list(range(count))  # the piece that has taken over piece i
    waiting = [(people[i], first[i], i) for i in range(count) if len(held[district[i]]) > 1 and touching[i]]
    heapify(waiting)

    def main_piece(d):
        return min(held[d], key=lambda i: (-people[i], first[i]))

    while waiting:
        weight, _, i = heappop(waiting)
        d = district[i]
        if into[i] != i or weight != people[i] or len(held[d]) == 1 or main_piece(d) == i:
            continue  # merged, grown, or the piece its district keeps
        edges = {}
        for j, t in touching[i].items():
            edges[district[j]] = edges.get(district[j], 0) + t
        new = min(edges, key=lambda e: (-edges[e], e))
        # Join piece i with every piece of district `new` that it touches.
        before = main_piece(new)
        held[d].discard(i)
        district[i] = new
        group = [i] + [j for j in touching[i] if district[j] == new]
        keep = max(group, key=lambda j: len(touching[j]))
        for j in group:
            if j == keep:
                continue
            held[new].discard(j)
            into[j] = keep
            people[keep] += people[j]
            first[keep] = min(first[keep], first[j])
            for other, t in touching[j].items():
                del touching[other][j]
                if other != keep:
                    touching[keep][other] = touching[other][keep] = touching[keep].get(other, 0) + t
            touching[j] = {}
        held[new].add(keep)
        for j in {keep, before if into[before] == before else keep}:
            if touching[j]:
                heappush(waiting, (people[j], first[j], j))
    for i in range(count):  # follow the chain of takeovers to its end
        while into[i] != into[into[i]]:
            into[i] = into[into[i]]
    return np.array(district, np.int64)[np.array(into)[comp]]


def _fill_empty(labels, xy, w, k, adj):
    """Give every district at least one unit by halving the most populous one.

    The balanced assignment can end with districts that have no units: when
    there are few units per district, when one unit is larger than an ideal
    district, or when units lie very far apart. Needs ``len(labels) >= k``.
    """
    labels = labels.copy()
    while True:
        size = np.bincount(labels, minlength=k)
        empty = np.flatnonzero(size == 0)
        if empty.size == 0:
            return labels
        pops = np.bincount(labels, weights=w, minlength=k)
        ids = np.flatnonzero(labels == np.argmax(np.where(size > 1, pops, -1.0)))
        labels[ids[rcb(xy[ids], w[ids], 2) == 1]] = empty[0]
        labels = enforce_contiguity(labels, adj, w, k)


def _leaving_with(u, district, labels, indptr, indices, w) -> list[int]:
    """The units that must leave ``district`` when unit ``u`` does, so that the rest of it stays connected.

    Usually only ``u``. If ``u`` is the only way to some other units (an islet, a water unit, a peninsula), the
    district keeps the most populous part and the other parts go with ``u``.
    """
    goal = [v for v in indices[indptr[u] : indptr[u + 1]] if labels[v] == district]
    if len(goal) <= 1:
        return [u]
    seen = {u}
    parts = []
    for start in goal:
        if start in seen:
            continue
        seen.add(start)
        part, missing = [start], sum(v not in seen for v in goal)
        for a in part:  # grows while it is read: breadth-first search
            if not missing and not parts:
                return [u]
            for v in indices[indptr[a] : indptr[a + 1]]:
                if v not in seen and labels[v] == district:
                    seen.add(v)
                    part.append(v)
                    missing -= v in goal
        parts.append(part)
    if len(parts) == 1:
        return [u]
    stays = max(range(len(parts)), key=lambda i: (w[parts[i]].sum(), len(parts[i])))
    return [u] + [int(v) for i, part in enumerate(parts) if i != stays for v in part]


def refine(labels, xy, w, k, adj: sparse.csr_matrix, county=None, tol: float = 0.001,
           county_weight: float = 0.5, max_passes: int = 2000, movable=None, border=None, border_weight: float = 10.0):
    """Batched FM-style boundary refinement; returns (labels, moves).

    Each pass scores every boundary move (unit u: district a -> adjacent b)
    that lowers the sum of squared population deviations, then applies the
    cheapest ones -- by moment-of-inertia increase, plus ``county_weight`` per
    county newly split -- greedily, at most one move per district per pass so
    every applied move's gain stays exact (the parallel-FM trick of
    partitioners like METIS/ParMETIS). A move never disconnects a district that
    was connected: units that hang on the moving unit go with it. When no single
    move helps, two neighbouring districts swap units instead, which corrects
    differences smaller than one unit. Stops at ``tol`` or when nothing helps.
    ``movable`` (optional boolean mask) restricts which units may change district.
    ``border`` (optional, symmetric matrix of shared border lengths) adds the
    relative change of both districts' border length to the cost of a move.
    """
    labels = labels.copy()
    target = w.sum() / k
    pops = np.bincount(labels, weights=w, minlength=k).astype(float)
    sx = np.bincount(labels, weights=w * xy[:, 0], minlength=k)
    sy = np.bincount(labels, weights=w * xy[:, 1], minlength=k)
    indptr, indices = adj.indptr, adj.indices
    coo = sparse.triu(adj, 1).tocoo()
    er, ec = coo.row, coo.col
    if county is not None:
        _, cid = np.unique(county, return_inverse=True)
        cid = cid.ravel()
        cd = sparse.coo_matrix((w, (cid, labels)), shape=(cid.max() + 1, k)).toarray()
    c0 = np.column_stack([sx, sy]) / np.maximum(pops, 1e-12)[:, None]
    r2 = np.average(np.sum((xy - c0[labels]) ** 2, axis=1), weights=np.maximum(w, 1e-12)) or 1.0

    if border is not None:
        bo = sparse.csr_matrix(border).tocoo()
        whole = np.bincount(bo.row, weights=bo.data, minlength=len(w))
        known = {}  # border tables of the present labels; ``move`` empties it

    def borders():
        """Border length of every unit with every district, and of every district with the others."""
        if not known:
            known["unit"] = np.bincount(bo.row * k + labels[bo.col], weights=bo.data, minlength=len(w) * k)
            cut = labels[bo.row] != labels[bo.col]
            known["district"] = np.bincount(labels[bo.row[cut]], weights=bo.data[cut], minlength=k) + 1e-9
        return known["unit"], known["district"]

    def cost(u, src, dst):
        """What moving each unit u from district src to dst does to compactness and counties (lower is better)."""
        cen = np.column_stack([sx, sy]) / np.maximum(pops, 1e-12)[:, None]
        score = (np.sum((xy[u] - cen[dst]) ** 2, axis=1) - np.sum((xy[u] - cen[src]) ** 2, axis=1)) / r2
        if county is not None:
            cu = cid[u]
            score = score + county_weight * ((cd[cu, dst] <= 0).astype(float) - (cd[cu, src] <= w[u]).astype(float))
        if border is not None:
            shared, length = borders()
            score = score + border_weight * ((2 * shared[u * k + src] - whole[u]) / length[src]
                                             + (whole[u] - 2 * shared[u * k + dst]) / length[dst])
        return score

    def gain(a, b, people):
        """Change in the sum of squared deviations when ``people`` move from district a to b."""
        return ((pops[a] - people - target) ** 2 + (pops[b] + people - target) ** 2
                - (pops[a] - target) ** 2 - (pops[b] - target) ** 2)

    def move(units, a, b):
        labels[units] = b
        if border is not None:
            known.clear()
        for sums, values in ((pops, w[units]), (sx, w[units] * xy[units, 0]), (sy, w[units] * xy[units, 1])):
            sums[a] -= values.sum()
            sums[b] += values.sum()
        if county is not None:
            np.subtract.at(cd, (cid[units], a), w[units])
            np.add.at(cd, (cid[units], b), w[units])

    def boundary():
        """Every unit that touches another district, and that district."""
        cut = labels[er] != labels[ec]
        pair = np.unique(np.column_stack([np.r_[er[cut], ec[cut]], np.r_[labels[ec[cut]], labels[er[cut]]]]), axis=0)
        ok = w[pair[:, 0]] > 0
        if movable is not None:
            ok &= movable[pair[:, 0]]
        return pair[ok, 0], pair[ok, 1]

    def swap(u, dst):
        """Exchange one unit each between the worst district that can be helped and a neighbour."""
        src = labels[u]
        for a in np.argsort(-np.abs(pops / target - 1), kind="stable"):
            if abs(pops[a] / target - 1) <= tol:
                return 0
            found = []
            for b in np.unique(dst[src == a]):
                here, there = u[(src == a) & (dst == b)], u[(src == b) & (dst == a)]
                if not there.size:
                    continue
                net = w[here][:, None] - w[there][None, :]
                worst = np.maximum(np.abs(pops[a] - net - target), np.abs(pops[b] + net - target))
                ok = gain(a, b, net) < -1e-9 * target ** 2
                ok &= worst < max(abs(pops[a] - target), abs(pops[b] - target))
                i, j = np.nonzero(ok)
                price = cost(here, a, b)[i] + cost(there, b, a)[j]
                # as cheap as possible, but a swap that reaches the tolerance goes first
                price = price + 10 * (worst[i, j] > tol * target)
                found += zip(price.tolist(), [int(b)] * i.size, here[i].tolist(), there[j].tolist())
            for _, b, p, q in sorted(found)[:200]:
                if len(_leaving_with(p, a, labels, indptr, indices, w)) > 1:
                    continue
                labels[p] = b  # q must be able to leave b with p in it, and must touch what is left of a
                fine = (labels[indices[indptr[q] : indptr[q + 1]]] == a).any() \
                    and len(_leaving_with(q, b, labels, indptr, indices, w)) == 1
                labels[p] = a
                if fine:
                    move(np.array([p]), a, b)
                    move(np.array([q]), b, a)
                    return 2
        return 0

    moves = 0
    for _ in range(max_passes):
        dev = pops / target - 1
        if np.max(np.abs(dev)) <= tol:
            break
        u, dst = boundary()
        if u.size == 0:
            break
        src = labels[u]
        good = (gain(src, dst, w[u]) < -1e-9 * target ** 2) & (pops[src] - w[u] > 0)
        applied = 0
        if good.any():
            gu, gd, gs = u[good], dst[good], src[good]
            # worst districts first, then cheapest move
            urgency = np.maximum(np.abs(dev[gs]), np.abs(dev[gd]))
            touched = np.zeros(k, bool)
            for i in np.lexsort((cost(gu, gs, gd), -np.round(urgency, 4))):
                a_, b_ = gs[i], gd[i]
                if touched[a_] or touched[b_]:
                    continue
                units = np.array(_leaving_with(int(gu[i]), a_, labels, indptr, indices, w))
                if units.size > 1:
                    people = w[units].sum()
                    if gain(a_, b_, people) >= -1e-9 * target ** 2 or pops[a_] - people <= 0:
                        continue
                    if movable is not None and not movable[units].all():
                        continue
                move(units, a_, b_)
                touched[a_] = touched[b_] = True
                applied += units.size
                if touched.all():
                    break
        if applied == 0:
            applied = swap(u, dst)
        moves += applied
        if applied == 0:
            break
    return labels, moves


def partition(xy, w, k: int, adj: sparse.csr_matrix, county=None, seed: int = 0, n_init: int = 1,
              tol: float = 0.001, max_iter: int = 40, county_weight: float = 0.5,
              geodesic: bool = True, init: str = "rcb", border=None, border_weight: float = 10.0) -> PartitionResult:
    """Equal-population, compact, contiguous k-partition of weighted graph nodes.

    ``adj`` says which units are neighbours; ``border`` (optional) how long their shared borders are.
    ``n_init`` starts are tried: with ``init="rcb"`` the first is the plain bisection and each next one turns its cuts
    further, up to half a turn. With ``border`` every start is finished and the one with the smallest sum of (district
    border length / mean of all starts) and (split counties / mean of all starts) is kept, among those that are within
    1.2 times the tolerance or the best balance found. Without ``border`` the smallest moment of inertia is finished.
    """
    xy, w = np.asarray(xy, float), np.asarray(w, float)
    n = len(xy)
    if k < 1 or k > n:
        raise ValueError(f"k={k} must be in [1, n_units={n}]")
    if k == 1:
        return PartitionResult(np.zeros(n, np.int64), _centroids(xy, w, np.zeros(n, np.int64), 1, xy[:1]), 0, 0)
    graph = None
    if geodesic:
        coo = sparse.triu(adj, 1).tocoo()
        length = np.linalg.norm(xy[coo.row] - xy[coo.col], axis=1) + 1e-6
        graph = sparse.csr_matrix((length, (coo.row, coo.col)), shape=adj.shape)

    def finish(labels, centers, iters, hist):
        labels = _fill_empty(enforce_contiguity(labels, adj, w, k), xy, w, k, adj)
        labels, moves = refine(labels, xy, w, k, adj, county=county, tol=tol, county_weight=county_weight,
                               border=border, border_weight=border_weight)
        labels = enforce_contiguity(labels, adj, w, k)  # refine never disconnects; belt and braces
        return PartitionResult(labels, _centroids(xy, w, labels, k, centers), iters, moves, hist)

    if border is not None:
        i, j = sparse.triu(border, 1).nonzero()
        km = np.asarray(sparse.csr_matrix(border)[i, j]).ravel()
    found = []
    for trial in range(n_init):
        rng = np.random.default_rng([seed, trial])
        labels, centers, iters, hist = lloyd_power(xy, w, k, rng, graph=graph, max_iter=max_iter, init=init,
                                                   turn=np.pi * trial / n_init)
        if border is None:  # keep the start with the smallest moment of inertia and finish only that one
            if not found or hist[-1] < found[0].history[-1]:
                found = [PartitionResult(labels, centers, iters, 0, hist)]
        else:
            found.append(finish(labels, centers, iters, hist))
    if border is None:
        return finish(found[0].labels, found[0].centers, found[0].lloyd_iterations, found[0].history)
    if n_init == 1:
        return found[0]
    off = np.array([np.abs(np.bincount(r.labels, w, k) * k / w.sum() - 1).max() for r in found])
    length = np.array([km[r.labels[i] != r.labels[j]].sum() for r in found])
    split = np.zeros(n_init) if county is None else np.array([_counties_split(r.labels, w, county) for r in found])
    score = length / max(length.mean(), 1e-12) + split / max(split.mean(), 1e-12)
    score[off > 1.2 * max(tol, off.min())] = np.inf
    return found[int(np.argmin(score))]


def _counties_split(labels, w, county) -> int:
    """Counties with people in more than one district."""
    held = np.unique(np.column_stack([np.unique(county, return_inverse=True)[1], labels])[w > 0], axis=0)
    return int((np.bincount(held[:, 0]) > 1).sum())
