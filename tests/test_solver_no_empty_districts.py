"""Regression tests: ``partition`` returns ``k`` districts, none of them without units."""
import json
from pathlib import Path

import numpy as np
import pytest
from scipy import sparse

from redistricting.solver import partition, rcb

SITE_DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def _adjacency(edges, n):
    e = np.asarray(edges, int).reshape(-1, 2)
    a = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n))
    return a.tocsr()


def _grid(nx, ny):
    """Unit positions and 4-neighbour adjacency of an ``nx`` by ``ny`` grid."""
    ids = np.arange(nx * ny).reshape(ny, nx)
    edges = np.vstack([np.column_stack([ids[:, :-1].ravel(), ids[:, 1:].ravel()]),
                       np.column_stack([ids[:-1].ravel(), ids[1:].ravel()])])
    return np.column_stack([ids.ravel() % nx, ids.ravel() // nx]).astype(float), _adjacency(edges, nx * ny)


def _state(abbr):
    d = json.loads((SITE_DATA / f"{abbr}.json").read_text())
    xy = np.column_stack([d["x"], d["y"]]).astype(float)
    return xy, np.array(d["pop"], float), np.array(d["cty"]), _adjacency(d["edges"], d["n"]), int(d["fips"])


def _is_connected(units, adj):
    """Flood fill from one unit; independent of the solver's own component search."""
    left = set(units.tolist())
    stack = [left.pop()]
    while stack:
        a = stack.pop()
        for b in adj.indices[adj.indptr[a]:adj.indptr[a + 1]].tolist():
            if b in left:
                left.remove(b)
                stack.append(b)
    return not left


def _assert_k_populated_connected_districts(labels, w, k, adj):
    assert labels.min() >= 0 and labels.max() < k
    units = np.bincount(labels, minlength=k)
    assert np.flatnonzero(units == 0).size == 0, f"districts without units: {np.flatnonzero(units == 0).tolist()}"
    assert np.bincount(labels, weights=w, minlength=k).min() > 0
    assert all(_is_connected(np.flatnonzero(labels == d), adj) for d in range(k))


@pytest.mark.parametrize("abbr,k", [("AK", 8), ("AK", 10), ("AK", 20), ("WY", 62)])
def test_real_state_with_many_units_per_district(abbr, k):
    # 20 districts is the size of the Alaska senate, 62 that of the Wyoming house.
    xy, w, county, adj, fips = _state(abbr)
    r = partition(xy, w, k, adj, county=county, seed=fips)
    _assert_k_populated_connected_districts(r.labels, w, k, adj)


@pytest.mark.parametrize("k", [5, 8])
def test_one_unit_larger_than_the_ideal_district(k):
    xy, adj = _grid(20, 20)
    w = np.full(400, 100.0)
    w[0] = 1.5 * 100 * 399  # 60 % of the population in one corner unit
    r = partition(xy, w, k, adj)
    _assert_k_populated_connected_districts(r.labels, w, k, adj)
    assert np.sum(r.labels == r.labels[0]) == 1  # the huge unit is a district of its own
    # The other k - 1 districts share the rest equally, to within two ordinary units.
    rest = np.delete(np.bincount(r.labels, weights=w, minlength=k), r.labels[0])
    assert np.max(np.abs(rest - 100 * 399 / (k - 1))) <= 200


@pytest.mark.parametrize("init", ["rcb", "random"])
def test_few_units_per_district(init):
    xy, adj = _grid(6, 5)
    w = np.random.default_rng(0).integers(1, 100, 30).astype(float)
    for k in range(2, 31):
        _assert_k_populated_connected_districts(partition(xy, w, k, adj, init=init).labels, w, k, adj)


@pytest.mark.parametrize("init", ["rcb", "random"])
def test_as_many_districts_as_units(init):
    xy, adj = _grid(4, 4)
    w = np.ceil(10.0 ** np.random.default_rng(1).uniform(0, 4, 16))
    labels = partition(xy, w, 16, adj, init=init).labels
    assert sorted(labels.tolist()) == list(range(16))


def test_rcb_uses_every_label():
    xy, _ = _grid(5, 4)
    w = np.ceil(10.0 ** np.random.default_rng(2).uniform(0, 4, 20))
    for k in range(1, 21):
        assert np.unique(rcb(xy, w, k)).tolist() == list(range(k))
