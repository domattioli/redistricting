"""Regression tests: ``enforce_contiguity`` repairs every detached piece that has a neighbour."""
import numpy as np
import pytest
from scipy import sparse

from redistricting.solver import enforce_contiguity, partition


def _adjacency(edges, n):
    e = np.asarray(edges, int).reshape(-1, 2)
    a = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n))
    return a.tocsr()


def _grid_edges(nx, ny):
    ids = np.arange(nx * ny).reshape(ny, nx)
    return np.vstack([np.column_stack([ids[:, :-1].ravel(), ids[:, 1:].ravel()]),
                      np.column_stack([ids[:-1].ravel(), ids[1:].ravel()])])


def _pieces(units, adj):
    """Number of connected pieces of ``units``, by flood fill (independent of the solver)."""
    left, n = set(units.tolist()), 0
    while left:
        n += 1
        stack = [left.pop()]
        while stack:
            a = stack.pop()
            for b in adj.indices[adj.indptr[a]:adj.indptr[a + 1]].tolist():
                if b in left:
                    left.remove(b)
                    stack.append(b)
    return n


@pytest.mark.parametrize("isolated_pop", [1.0, 6.0])
def test_isolated_unit_does_not_block_other_repairs(isolated_pop):
    # Path 0-1-2-3-4-5 and a unit 6 without neighbours. Unit 3 is a detached
    # piece of district 0 inside district 1; unit 2 one of district 1 beside it.
    adj = _adjacency([(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)], 7)
    w = np.array([5.0, 5, 5, 5, 5, 5, isolated_pop])
    labels = np.array([0, 0, 1, 0, 1, 1, 0])
    fixed = enforce_contiguity(labels, adj, w, 2)
    path = np.arange(6)
    assert _pieces(path[fixed[:6] == 0], adj) == 1
    assert _pieces(path[fixed[:6] == 1], adj) == 1
    assert fixed[6] == 0  # there is nothing it could join


def test_more_than_two_hundred_detached_pieces():
    adj = _adjacency(_grid_edges(30, 30), 900)
    labels = np.random.default_rng(0).integers(0, 4, 900)
    assert sum(_pieces(np.flatnonzero(labels == d), adj) for d in range(4)) > 400
    fixed = enforce_contiguity(labels, adj, np.ones(900), 4)
    assert [_pieces(np.flatnonzero(fixed == d), adj) for d in range(4)] == [1, 1, 1, 1]


def test_partition_with_isolated_units_keeps_the_mainland_contiguous():
    # A 6 by 3 grid plus one light unit that no edge reaches.
    rng = np.random.default_rng(0)
    xy = np.vstack([np.column_stack([np.arange(18) % 6, np.arange(18) // 6]), [[2.5, 1.5]]]).astype(float)
    adj = _adjacency(_grid_edges(6, 3), 19)
    for seed in range(40):
        w = np.r_[rng.integers(1, 50, 18), 1].astype(float)
        labels = partition(xy, w, 3, adj, seed=seed, init="random").labels
        for d in range(3):
            # 0 when the isolated unit is a district of its own
            assert _pieces(np.flatnonzero(labels[:18] == d), adj) <= 1, f"seed {seed}, district {d}"
