"""Starting partitions, starting centres and the equal-population assignment."""
import networkx as nx
import numpy as np
import pytest
from scipy import sparse
from scipy.optimize import linprog

from redistricting.solver import balanced_assign, kmeans_pp, random_centers, rcb


def _points(n, seed, side=100.0):
    rng = np.random.default_rng(seed)
    return rng.uniform(0, side, (n, 2)), rng.integers(500, 2500, n).astype(float)


def _dist2(xy, centers):
    return ((xy[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)


def _rows(points):
    return {tuple(p) for p in points.tolist()}


# ---------------------------------------------------------------- rcb
@pytest.mark.parametrize("k", [1, 2, 3, 5, 8, 13, 16])
def test_rcb_is_balanced_to_one_unit_per_cut(k):
    for seed in range(4):
        xy, w = _points(700, seed)
        labels = rcb(xy, w, k)
        pops = [w[labels == d].sum() for d in range(k)]
        assert sorted(set(labels.tolist())) == list(range(k))
        assert max(abs(p - w.sum() / k) for p in pops) <= np.ceil(np.log2(k)) * w.max()


def test_rcb_cuts_across_the_long_axis():
    ids = np.arange(12 * 4)
    xy = np.column_stack([ids % 12, ids // 12]).astype(float)
    labels = rcb(xy, np.ones(48), 2)
    left = xy[:, 0] < 6
    assert len(set(labels[left].tolist())) == len(set(labels[~left].tolist())) == 1
    assert labels[left][0] != labels[~left][0]


def test_rcb_halves_can_be_separated_by_a_line():
    xy, w = _points(300, 3)
    labels = rcb(xy, w, 2)
    # Feasibility of a separating line n.x <= c - 1 on one side and n.x >= c + 1 on the other.
    sign = np.where(labels == 0, 1.0, -1.0)
    rows = np.column_stack([sign[:, None] * xy, -sign])
    res = linprog(np.zeros(3), A_ub=rows, b_ub=-np.full(300, 1e-3), bounds=[(None, None)] * 3, method="highs")
    assert res.status == 0


def test_rcb_is_repeatable():
    xy, w = _points(300, 8)
    assert np.array_equal(rcb(xy, w, 7), rcb(xy.copy(), w.copy(), 7))


# ---------------------------------------------------------------- starting centres
@pytest.mark.parametrize("draw", [kmeans_pp, random_centers])
def test_centres_are_distinct_populated_units(draw):
    xy, w = _points(400, 1)
    w[::3] = 0
    for seed in range(10):
        c = draw(xy, w, 15, np.random.default_rng(seed))
        assert c.shape == (15, 2)
        assert len(_rows(c)) == 15
        assert _rows(c) <= _rows(xy[w > 0])


@pytest.mark.parametrize("draw", [kmeans_pp, random_centers])
def test_centres_follow_the_generator(draw):
    xy, w = _points(400, 1)
    a, b, other = (draw(xy, w, 8, np.random.default_rng(s)) for s in (5, 5, 6))
    assert np.array_equal(a, b) and not np.array_equal(a, other)


def test_random_centres_keep_their_distance():
    xy, w = _points(2000, 2, side=20.0)
    for seed in range(10):
        c = random_centers(xy, w, 12, np.random.default_rng(seed), min_sep=2.0)
        d = np.sqrt(_dist2(c, c))[np.triu_indices(12, 1)]
        assert d.min() >= 2.0


def test_random_centres_favour_populous_units():
    xy, _ = _points(1000, 3)
    w = np.where(np.arange(1000) < 100, 9.0, 1.0)  # a tenth of the units holds half of the people
    populous = _rows(xy[:100])
    drawn = [tuple(c) for seed in range(300) for c in random_centers(xy, w, 2, np.random.default_rng(seed)).tolist()]
    share = np.mean([c in populous for c in drawn])
    assert share == pytest.approx(0.5, abs=0.08)  # 600 draws: standard error 0.02


def test_random_centres_can_use_every_unit():
    xy, _ = _points(12, 4, side=1.0)  # closer together than the default separation
    for w in (np.ones(12), np.zeros(12)):
        c = random_centers(xy, w, 12, np.random.default_rng(0))
        assert _rows(c) == _rows(xy)


# ---------------------------------------------------------------- balanced_assign
@pytest.mark.parametrize("k", [2, 5, 12])
def test_assignment_is_a_balanced_power_diagram(k):
    for seed in range(4):
        xy, w = _points(2500, seed)
        d2 = _dist2(xy, xy[np.random.default_rng(seed).choice(2500, k, replace=False)])
        labels, v = balanced_assign(d2, w, tol=0.01)
        pops = np.array([w[labels == d].sum() for d in range(k)])
        assert np.max(np.abs(pops / (w.sum() / k) - 1)) <= 0.01
        power = d2 - v
        # nobody would be closer to another centre once the weights are taken off
        assert np.max(power[np.arange(2500), labels] - power.min(axis=1)) <= 1e-9 * d2.max()


@pytest.mark.parametrize("seed", range(4))
def test_assignment_is_the_cheapest_for_its_populations(seed):
    # Independent optimum: the transportation problem as a linear programme,
    # with the district populations that the assignment ended up with.
    n, k = 70, 4
    xy, w = _points(n, seed)
    d2 = _dist2(xy, xy[np.random.default_rng(seed).choice(n, k, replace=False)])
    labels, _ = balanced_assign(d2, w)
    pops = np.array([w[labels == d].sum() for d in range(k)])
    of_unit = sparse.kron(sparse.eye(n), np.ones((1, k)))
    of_district = sparse.kron(np.ones((1, n)), sparse.eye(k))
    lp = linprog(d2.ravel(), A_eq=sparse.vstack([of_unit, of_district]).tocsr(), b_eq=np.r_[w, pops], method="highs")
    assert lp.status == 0
    assert np.sum(w * d2[np.arange(n), labels]) == pytest.approx(lp.fun, rel=1e-6)


def test_assignment_without_imbalance_is_the_nearest_centre():
    left, right = np.array([[0.0, 0], [1, 0], [0, 1]]), np.array([[9.0, 0], [8, 0], [9, 1]])
    d2 = _dist2(np.vstack([left, right]), np.array([[0.0, 0.0], [9.0, 0.0]]))
    labels, _ = balanced_assign(d2, np.ones(6))
    assert labels.tolist() == [0, 0, 0, 1, 1, 1]


def test_assignment_moves_the_units_nearest_to_the_boundary():
    # Ten units on a line, centres at the ends, all people on the left: the cut
    # must shift from the middle to the point that halves the population.
    xy = np.column_stack([np.arange(10.0), np.zeros(10)])
    w = np.array([40.0, 40, 40, 40, 10, 10, 10, 10, 30, 90])
    labels, v = balanced_assign(_dist2(xy, xy[[0, 9]]), w)
    assert labels.tolist() == [0, 0, 0, 0, 1, 1, 1, 1, 1, 1]
    assert v[1] > v[0]


def test_warm_start_keeps_the_balance():
    xy, w = _points(2000, 6)
    centers = xy[:6]
    _, v = balanced_assign(_dist2(xy, centers), w, tol=0.01)
    v_before = v.copy()
    labels, _ = balanced_assign(_dist2(xy, centers + 0.5), w, v=v, tol=0.01)
    assert np.array_equal(v, v_before)  # the caller's weights are not overwritten
    pops = np.array([w[labels == d].sum() for d in range(6)])
    assert np.max(np.abs(pops / pops.mean() - 1)) <= 0.01


def test_power_cells_of_a_full_grid_are_connected():
    # Cells of a planar power diagram are convex; these are many units wide, so each is one piece.
    ids = np.arange(40 * 30)
    xy = np.column_stack([ids % 40, ids // 40]).astype(float)
    grid = nx.relabel_nodes(nx.grid_2d_graph(40, 30), lambda p: p[1] * 40 + p[0])
    for seed in range(5):
        rng = np.random.default_rng(seed)
        labels, _ = balanced_assign(_dist2(xy, rng.uniform([0, 0], [39, 29], (6, 2))), rng.integers(1, 9, 1200) * 1.0)
        for d in range(6):
            assert nx.is_connected(grid.subgraph(np.flatnonzero(labels == d).tolist()))
