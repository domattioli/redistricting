"""Offline solves on the real block groups of small and mid-sized states (``site/data``)."""
import json
from functools import lru_cache
from pathlib import Path

import networkx as nx
import numpy as np
import pytest
from scipy import sparse

from redistricting.solver import partition

SITE_DATA = Path(__file__).resolve().parents[1] / "site" / "data"

# State -> (House seats after the 2020 Census, resident population in the 2020 Census).
STATES = {
    "WY": (1, 576_851), "ND": (1, 779_094), "VT": (1, 643_077),
    "HI": (2, 1_455_271), "RI": (2, 1_097_379), "NH": (2, 1_377_529), "ME": (2, 1_362_359), "ID": (2, 1_839_106),
    "MT": (2, 1_084_225), "WV": (2, 1_793_716), "NM": (3, 2_117_522), "IA": (4, 3_190_369),
}


@lru_cache(maxsize=None)
def _state(abbr):
    d = json.loads((SITE_DATA / f"{abbr}.json").read_text())
    graph = nx.empty_graph(d["n"])
    graph.add_edges_from(zip(d["edges"][::2], d["edges"][1::2]))
    return d, graph


@lru_cache(maxsize=None)
def _solve(abbr, k, init="rcb"):
    d, graph = _state(abbr)
    adj = sparse.csr_matrix(nx.to_scipy_sparse_array(graph, nodelist=range(d["n"]), format="csr", dtype=float))
    xy = np.column_stack([d["x"], d["y"]])
    return partition(xy, d["pop"], k, adj, county=np.array(d["cty"]), seed=int(d["fips"]), init=init).labels


def _check(abbr, k, init):
    """Contiguity and completeness; returns the district populations, recounted in plain Python."""
    d, graph = _state(abbr)
    labels = _solve(abbr, k, init).tolist()
    assert len(labels) == d["n"] and set(labels) == set(range(k))
    pops = [0] * k
    for lab, people in zip(labels, d["pop"]):
        pops[lab] += people
    for i in range(k):
        assert nx.is_connected(graph.subgraph([u for u, lab in enumerate(labels) if lab == i]))
    return pops


@pytest.mark.parametrize("init", ["rcb", "random"])
@pytest.mark.parametrize("abbr", STATES)
def test_congressional_plan(abbr, init):
    seats, people = STATES[abbr]
    pops = _check(abbr, seats, init)
    assert sum(pops) == people
    ideal = people / seats
    assert max(abs(p / ideal - 1) for p in pops) <= 0.001  # the solver's default tolerance


@pytest.mark.parametrize("abbr,k", [("NH", 24), ("ME", 35), ("RI", 38), ("HI", 25), ("ID", 35), ("VT", 30), ("ND", 47)])
def test_plan_with_as_many_districts_as_the_state_senate(abbr, k):
    pops = _check(abbr, k, "rcb")
    ideal = sum(pops) / k
    assert max(abs(p - ideal) for p in pops) <= max(_state(abbr)[0]["pop"])  # within one block group


def test_hawaii_needs_its_water_links():
    d, graph = _state("HI")
    land = graph.copy()
    land.remove_edges_from(zip(d["bridges"][::2], d["bridges"][1::2]))
    assert not nx.is_connected(land) and nx.is_connected(graph)
    labels = _solve("HI", 2)
    on_land = [nx.number_connected_components(land.subgraph(np.flatnonzero(labels == i).tolist())) for i in range(2)]
    assert max(on_land) > 1  # one district must cross water; ``_check`` proves it is one piece with the links


@pytest.mark.parametrize("abbr", ["ME", "IA"])
def test_most_counties_stay_whole(abbr):
    d, _ = _state(abbr)
    districts = {}
    for lab, county, people in zip(_solve(abbr, STATES[abbr][0]).tolist(), d["cty"], d["pop"]):
        if people > 0:
            districts.setdefault(county, set()).add(lab)
    whole = sum(len(s) == 1 for s in districts.values())
    assert whole >= 0.7 * len(districts)


@pytest.mark.parametrize("abbr", ["RI", "ID", "IA"])
def test_default_start_hardly_depends_on_the_seed(abbr):
    d, graph = _state(abbr)
    adj = sparse.csr_matrix(nx.to_scipy_sparse_array(graph, nodelist=range(d["n"]), format="csr", dtype=float))
    xy, w, k = np.column_stack([d["x"], d["y"]]), np.array(d["pop"], float), STATES[abbr][0]
    base = _solve(abbr, k)
    for seed in (1, 2):
        other = partition(xy, w, k, adj, county=np.array(d["cty"]), seed=seed).labels
        assert w[base == other].sum() >= 0.95 * w.sum()
