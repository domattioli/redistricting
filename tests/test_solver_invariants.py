"""Properties every partition must have, checked without the solver's own helpers.

Populations are recounted in plain Python and contiguity is decided by networkx,
so a mistake in the solver's bookkeeping cannot hide itself.
"""
import hashlib
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
import pytest
from scipy import sparse
from scipy.spatial import Delaunay

from redistricting.solver import enforce_contiguity, partition, refine

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- independent checks
def _csr(graph):
    return sparse.csr_matrix(nx.to_scipy_sparse_array(graph, nodelist=range(len(graph)), format="csr", dtype=float))


def _grid(nx_, ny):
    """Positions and 4-neighbour graph of ``nx_`` by ``ny`` units; unit ``i`` is at ``(i % nx_, i // nx_)``."""
    graph = nx.relabel_nodes(nx.grid_2d_graph(nx_, ny), lambda p: p[1] * nx_ + p[0])
    ids = np.arange(nx_ * ny)
    return np.column_stack([ids % nx_, ids // nx_]).astype(float), graph


def _scattered(n, seed):
    """Random points joined by their Delaunay edges, like the population mesh of a state."""
    xy = np.random.default_rng(seed).uniform(0, 100, (n, 2))
    graph = nx.empty_graph(n)
    for a, b, c in Delaunay(xy).simplices.tolist():
        graph.add_edges_from([(a, b), (b, c), (a, c)])
    return xy, graph


def _recount(labels, w, k):
    pops = [0.0] * k
    for lab, people in zip(labels.tolist(), w.tolist()):
        pops[lab] += people
    return pops


def _pieces(labels, graph, k):
    return [nx.number_connected_components(graph.subgraph(np.flatnonzero(labels == d).tolist())) for d in range(k)]


def _sum_sq(labels, w, k):
    ideal = sum(w.tolist()) / k
    return sum((p - ideal) ** 2 for p in _recount(labels, w, k))


def _splits(labels, w, county):
    """Districts beyond the first in each county, counting populated units only."""
    seen = defaultdict(set)
    for lab, people, c in zip(labels.tolist(), w.tolist(), county.tolist()):
        if people > 0:
            seen[c].add(lab)
    return sum(len(s) - 1 for s in seen.values())


def _same_plan(a, b):
    """Equal up to the numbering of the districts."""
    return len(set(zip(a.tolist(), b.tolist()))) == len(set(a.tolist())) == len(set(b.tolist()))


def _weights(kind, n, seed):
    rng = np.random.default_rng(seed)
    if kind == "equal":
        return np.full(n, 1000.0)
    if kind == "uniform":
        return rng.integers(500, 2500, n).astype(float)
    if kind == "skewed":  # log-normal, as block groups are
        return np.ceil(np.exp(rng.normal(7, 0.6, n)))
    if kind == "zeros":  # a quarter of the units is water, parks or airports
        return np.where(rng.random(n) < 0.25, 0, rng.integers(1, 3000, n)).astype(float)
    raise ValueError(kind)


# ---------------------------------------------------------------- partition
@pytest.mark.parametrize("init", ["rcb", "random"])
@pytest.mark.parametrize("kind", ["equal", "uniform", "skewed", "zeros"])
@pytest.mark.parametrize("k", [2, 3, 7, 12])
def test_partition_is_complete_balanced_and_contiguous(k, kind, init):
    for seed in range(2):
        xy, graph = _scattered(500, seed) if seed else _grid(25, 20)
        w = _weights(kind, 500, seed)
        r = partition(xy, w, k, _csr(graph), seed=seed, init=init, tol=0.001)
        assert r.labels.shape == (500,)
        assert sorted(set(r.labels.tolist())) == list(range(k))
        assert _pieces(r.labels, graph, k) == [1] * k
        pops = _recount(r.labels, w, k)
        ideal = sum(w.tolist()) / k
        assert sum(pops) == sum(w.tolist())
        # Units are indivisible: either the tolerance is met or the largest unit bounds what is left.
        assert max(abs(p - ideal) for p in pops) <= max(0.001 * ideal, 1.5 * w.max())


def test_partition_meets_the_tolerance_when_units_are_small():
    xy, graph = _scattered(3000, 4)
    w = _weights("uniform", 3000, 4)
    for k in (2, 5, 9):
        pops = _recount(partition(xy, w, k, _csr(graph), tol=0.002).labels, w, k)
        assert max(abs(p / (w.sum() / k) - 1) for p in pops) <= 0.002


@pytest.mark.parametrize("seed", range(8))
def test_two_districts_on_a_path_take_the_best_cut(seed):
    # A path has only n - 1 contiguous two-way splits, so the optimum is known by enumeration.
    n = 40
    w = _weights("skewed", n, seed)
    xy = np.column_stack([np.arange(n), np.zeros(n)]).astype(float)
    labels = partition(xy, w, 2, _csr(nx.path_graph(n)), tol=0.0).labels
    best = min(abs(sum(w[:cut].tolist()) - w.sum() / 2) for cut in range(1, n))
    assert abs(_recount(labels, w, 2)[0] - w.sum() / 2) == best


def test_centers_are_the_population_centroids():
    xy, graph = _scattered(400, 7)
    w = _weights("skewed", 400, 7)
    r = partition(xy, w, 5, _csr(graph))
    for d in range(5):
        units = r.labels == d
        np.testing.assert_allclose(r.centers[d], (w[units, None] * xy[units]).sum(axis=0) / w[units].sum(), rtol=1e-9)


def test_partition_does_not_change_its_inputs():
    xy, graph = _grid(12, 10)
    w, adj = _weights("uniform", 120, 0), _csr(graph)
    county = (xy[:, 0] // 4).astype(int)
    before = [a.copy() for a in (xy, w, county, adj.data, adj.indices, adj.indptr)]
    partition(xy, w, 4, adj, county=county)
    for a, b in zip(before, (xy, w, county, adj.data, adj.indices, adj.indptr)):
        assert np.array_equal(a, b)


def test_plan_does_not_depend_on_map_position_or_unit_of_population():
    xy, graph = _scattered(400, 11)
    w = _weights("uniform", 400, 11)
    plan = partition(xy, w, 6, _csr(graph)).labels
    assert _same_plan(plan, partition(xy + [4096.0, -1024.0], w, 6, _csr(graph)).labels)
    assert _same_plan(plan, partition(xy, 8 * w, 6, _csr(graph)).labels)


def test_more_restarts_never_give_a_worse_inertia():
    xy, graph = _scattered(400, 2)
    w = _weights("uniform", 400, 2)
    inertia = [partition(xy, w, 6, _csr(graph), init="random", n_init=n).history[-1] for n in (1, 3, 6)]
    assert inertia[0] >= inertia[1] >= inertia[2]


# ---------------------------------------------------------------- determinism
def test_same_seed_gives_the_same_plan():
    xy, graph = _scattered(400, 5)
    w, county = _weights("skewed", 400, 5), (xy[:, 0] // 20).astype(int)
    for init in ("rcb", "random"):
        a, b = (partition(xy, w, 6, _csr(graph), county=county, seed=42, init=init) for _ in range(2))
        assert np.array_equal(a.labels, b.labels)
        assert np.array_equal(a.centers, b.centers)
        assert a.moves == b.moves and a.history == b.history


def test_random_start_depends_on_the_seed():
    xy, graph = _scattered(400, 5)
    w = _weights("skewed", 400, 5)
    plans = [partition(xy, w, 6, _csr(graph), seed=s, init="random").labels for s in range(6)]
    distinct = [p for i, p in enumerate(plans) if not any(_same_plan(p, q) for q in plans[:i])]
    assert len(distinct) >= 3


_CHILD = """
import hashlib, sys
sys.path[:0] = [{root!r}, {tests!r}]
from test_solver_invariants import plan_digest
print(plan_digest())
"""


def plan_digest():
    """Hash of two plans with text county codes; run here and in fresh interpreters."""
    xy, graph = _scattered(300, 9)
    w = _weights("skewed", 300, 9)
    county = np.array([f"{int(x // 25):02d}-{int(y // 25):02d}" for x, y in xy])
    h = hashlib.sha256()
    for init in ("rcb", "random"):
        h.update(partition(xy, w, 5, _csr(graph), county=county, seed=3, init=init).labels.astype("<i8").tobytes())
    return h.hexdigest()


def test_same_plan_in_separate_processes():
    code = _CHILD.format(root=str(ROOT), tests=str(ROOT / "tests"))
    digests = {plan_digest()}
    for hash_seed in ("0", "1", "4242"):
        run = subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONHASHSEED": hash_seed},
                             capture_output=True, text=True, timeout=60)
        assert run.returncode == 0, run.stderr
        digests.add(run.stdout.strip())
    assert len(digests) == 1


# ---------------------------------------------------------------- enforce_contiguity
def test_enforce_contiguity_leaves_one_piece_per_district():
    for seed in range(20):
        xy, graph = _grid(9, 8)
        labels = np.random.default_rng(seed).integers(0, 4, 72)  # noise: dozens of pieces
        w = _weights("uniform", 72, seed)
        fixed = enforce_contiguity(labels, _csr(graph), w, 4)
        assert _pieces(fixed, graph, 4) == [1] * 4


def test_enforce_contiguity_keeps_the_most_populous_piece():
    # Path 0..8. District 0 holds units 0-2 (three units, 30 people) and unit 6 (500 people).
    w = np.array([10.0, 10, 10, 100, 100, 100, 500, 100, 100])
    labels = np.array([0, 0, 0, 1, 1, 1, 0, 2, 2])
    fixed = enforce_contiguity(labels, _csr(nx.path_graph(9)), w, 3)
    assert fixed.tolist() == [1, 1, 1, 1, 1, 1, 0, 2, 2]


def test_enforce_contiguity_uses_the_neighbour_with_most_shared_edges():
    # Unit 4 is the centre of a 3 by 3 grid; three of its four neighbours are in district 2.
    _, graph = _grid(3, 3)
    graph.add_edges_from([(9, 0), (9, 10)])  # the main piece of district 0
    labels = np.array([0, 1, 1, 2, 0, 2, 2, 2, 2, 0, 0])
    fixed = enforce_contiguity(labels, _csr(graph), np.ones(11), 3)
    assert fixed.tolist() == [0, 1, 1, 2, 2, 2, 2, 2, 2, 0, 0]


def test_enforce_contiguity_moves_the_smallest_piece_first():
    # Units 1 and 2 are both detached. Moving the one person in unit 1 repairs
    # both; starting with unit 2 would move six people.
    labels, w = np.array([0, 1, 0, 1]), np.array([100.0, 1, 5, 100])
    assert enforce_contiguity(labels, _csr(nx.path_graph(4)), w, 2).tolist() == [0, 0, 0, 1]


def test_enforce_contiguity_returns_a_contiguous_plan_unchanged():
    xy, graph = _grid(10, 6)
    labels = (xy[:, 0] // 4).astype(np.int64)
    fixed = enforce_contiguity(labels, _csr(graph), np.ones(60), 3)
    assert np.array_equal(fixed, labels) and fixed is not labels


# ---------------------------------------------------------------- refine
@pytest.mark.parametrize("seed", range(12))
def test_refine_lowers_imbalance_without_breaking_districts(seed):
    rng = np.random.default_rng(seed)
    k = int(rng.integers(2, 6))
    xy, graph = _grid(11, 9)
    w = _weights("zeros", 99, seed)
    start = enforce_contiguity(rng.integers(0, k, 99), _csr(graph), w, k)
    start_copy = start.copy()
    end, moves = refine(start, xy, w, k, _csr(graph))
    assert np.array_equal(start, start_copy)
    assert _pieces(end, graph, k) == [1] * k
    assert _sum_sq(end, w, k) <= _sum_sq(start, w, k)
    assert np.sum(end != start) <= moves
    assert (moves == 0) == np.array_equal(end, start)
    # Moving nobody cannot help, so a unit without people only moves along with a populated unit next to it
    # (when its district could not reach it any more).
    moved = graph.subgraph(np.flatnonzero(end != start).tolist())
    assert all(w[list(group)].sum() > 0 for group in nx.connected_components(moved))


@pytest.mark.parametrize("seed", range(6))
def test_refine_stops_only_when_no_single_move_helps(seed):
    rng = np.random.default_rng(100 + seed)
    k = 4
    xy, graph = _grid(9, 8)
    w = _weights("uniform", 72, seed)
    labels, _ = refine(enforce_contiguity(rng.integers(0, k, 72), _csr(graph), w, k), xy, w, k, _csr(graph), tol=0.0)
    now = _sum_sq(labels, w, k)
    for u in graph:
        for d in {int(labels[v]) for v in graph[u]} - {int(labels[u])}:
            trial = labels.copy()
            trial[u] = d
            if _pieces(trial, graph, k)[labels[u]] == 1:
                assert _sum_sq(trial, w, k) >= now - 1e-6 * (w.sum() / k) ** 2


def test_refine_never_splits_a_district_that_is_already_in_pieces():
    for seed in range(15):
        rng = np.random.default_rng(seed)
        xy, graph = _grid(8, 8)
        labels = rng.integers(0, 3, 64)
        end, _ = refine(labels, xy, _weights("uniform", 64, seed), 3, _csr(graph))
        assert all(b <= a for a, b in zip(_pieces(labels, graph, 3), _pieces(end, graph, 3)))


def test_refine_moves_only_movable_units():
    xy, graph = _grid(12, 6)
    w = _weights("uniform", 72, 1)
    start = (xy[:, 0] >= 3).astype(np.int64)  # 18 units against 54
    free, moves = refine(start, xy, w, 2, _csr(graph))
    assert moves > 0
    movable = xy[:, 1] < 3
    end, moves = refine(start, xy, w, 2, _csr(graph), movable=movable)
    assert moves > 0 and np.array_equal(end[~movable], start[~movable])
    assert _sum_sq(end, w, 2) < _sum_sq(start, w, 2)
    frozen, moves = refine(start, xy, w, 2, _csr(graph), movable=np.zeros(72, bool))
    assert moves == 0 and np.array_equal(frozen, start)


def test_refine_leaves_a_plan_within_tolerance_alone():
    xy, graph = _grid(10, 4)
    start = (xy[:, 0] >= 5).astype(np.int64)
    end, moves = refine(start, xy, np.full(40, 7.0), 2, _csr(graph))
    assert moves == 0 and np.array_equal(end, start)


def test_county_weight_lowers_county_splits():
    # Summed over meshes, because a soft preference may lose on a single one.
    totals = {}
    for weight in (0.0, 0.5, 5.0):
        totals[weight] = 0
        for seed in range(6):
            xy, graph = _scattered(600, seed)
            w = _weights("uniform", 600, seed)
            county = (xy[:, 0] // 20 + 5 * (xy[:, 1] // 20)).astype(int)
            start = enforce_contiguity((xy[:, 0] // 26).astype(np.int64), _csr(graph), w, 4)
            end, _ = refine(start, xy, w, 4, _csr(graph), county=county, county_weight=weight)
            totals[weight] += _splits(end, w, county)
    assert totals[5.0] <= totals[0.5] < totals[0.0]


# ---------------------------------------------------------------- edge cases
@pytest.mark.parametrize("k", [0, -1, 7])
def test_impossible_number_of_districts_is_refused(k):
    xy, graph = _grid(3, 2)
    with pytest.raises(ValueError, match="k="):
        partition(xy, np.ones(6), k, _csr(graph))


def test_unknown_start_is_refused():
    xy, graph = _grid(3, 2)
    with pytest.raises(ValueError, match="init"):
        partition(xy, np.ones(6), 2, _csr(graph), init="best")


def test_one_district_takes_everything():
    xy, graph = _grid(5, 4)
    w = _weights("uniform", 20, 0)
    r = partition(xy, w, 1, _csr(graph))
    assert r.labels.tolist() == [0] * 20 and r.moves == 0
    np.testing.assert_allclose(r.centers, [np.average(xy, axis=0, weights=w)])


def test_single_unit():
    r = partition([[3.0, 4.0]], [12], 1, sparse.csr_matrix((1, 1)))
    assert r.labels.tolist() == [0] and r.centers.tolist() == [[3.0, 4.0]]


def test_two_units_two_districts():
    r = partition([[0.0, 0.0], [1.0, 0.0]], [5, 9], 2, _csr(nx.path_graph(2)))
    assert sorted(r.labels.tolist()) == [0, 1]


@pytest.mark.parametrize("missing", [0, 1, 2])
def test_nearly_as_many_districts_as_units(missing):
    xy, graph = _grid(5, 4)
    k = 20 - missing
    labels = partition(xy, np.ones(20), k, _csr(graph)).labels
    sizes = sorted(np.bincount(labels, minlength=k).tolist())
    assert sizes[0] == 1 and sum(sizes) == 20  # no district is empty
    assert _pieces(labels, graph, k) == [1] * k


def test_unit_larger_than_an_ideal_district_stands_alone():
    xy, graph = _grid(20, 20)
    w = np.full(400, 100.0)
    w[210] = 1.5 * 100 * 399  # 60 % of all people live in one unit
    labels = partition(xy, w, 5, _csr(graph)).labels
    assert np.flatnonzero(labels == labels[210]).tolist() == [210]
    assert _pieces(labels, graph, 5) == [1] * 5
    others = [p for d, p in enumerate(_recount(labels, w, 5)) if d != labels[210]]
    assert max(others) - min(others) <= 200  # the rest is shared equally, to two units


def test_separate_islands_become_separate_districts():
    left, graph = _grid(6, 6)
    islands = nx.disjoint_union(graph, graph)
    xy = np.vstack([left, left + [30.0, 0.0]])
    labels = partition(xy, np.ones(72), 2, _csr(islands)).labels
    assert len(set(labels[:36].tolist())) == len(set(labels[36:].tolist())) == 1
    assert labels[0] != labels[36]
    labels = partition(xy, np.ones(72), 4, _csr(islands)).labels
    assert _pieces(labels, islands, 4) == [1] * 4
    assert set(labels[:36].tolist()).isdisjoint(labels[36:].tolist())


def test_islands_are_joined_only_over_their_bridge():
    left, graph = _grid(6, 6)
    islands = nx.disjoint_union(graph, graph)
    xy = np.vstack([left, left + [30.0, 0.0]])
    bridged = islands.copy()
    bridged.add_edge(17, 36 + 12)  # unit (5, 2) of the left island to unit (0, 2) of the right one
    labels = partition(xy, np.ones(72), 3, _csr(bridged)).labels
    assert _pieces(labels, bridged, 3) == [1] * 3
    crossing = set(labels[:36].tolist()) & set(labels[36:].tolist())
    assert len(crossing) == 1  # 36 + 36 units cannot make three districts of 24 without crossing
    assert labels[17] == labels[48] == crossing.pop()
