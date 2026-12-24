"""The pilot in docs/publication: its sampler, its graph builder and its arithmetic, checked by other means.

networkx recounts every plan, a second sampler written here in plain Python must give the same distribution, and the
published decision is worked out again from the stored seat counts.
"""
import importlib.util
import json
import shutil
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "docs" / "publication" / "pilot"
spec = importlib.util.spec_from_file_location("run_pilot", PILOT / "run_pilot.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)

compiler = pytest.mark.skipif(not (shutil.which("cc") or shutil.which("gcc")), reason="needs a C compiler")


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(pilot, "CACHE", tmp_path)


def grid(nx_, ny):
    g = nx.convert_node_labels_to_integers(nx.grid_2d_graph(nx_, ny), ordering="sorted")
    return g, np.array(sorted(tuple(sorted(e)) for e in g.edges))


@compiler
def test_every_plan_is_balanced_and_in_one_piece():
    g, edges = grid(12, 10)
    pop = np.random.default_rng(3).integers(50, 150, 120).astype(float)
    for seed in range(12):
        _, _, stats, plan = pilot.sample(edges, pop, 5, moves=60 + seed, burn=0, keep=1, tol=0.08, seed=seed)
        people = np.bincount(plan, weights=pop, minlength=5)
        assert np.abs(people / (pop.sum() / 5) - 1).max() <= 0.08
        assert all(nx.is_connected(g.subgraph(np.flatnonzero(plan == d))) for d in range(5))
        assert stats[-1, 0] == sum(plan[a] != plan[b] for a, b in edges)
        assert (stats[:, 2] == 0).all() and np.allclose(stats[:, 3], 0)


@compiler
def test_the_statistics_match_a_recount():
    """Votes, county splits and pieces on another graph, counted again with networkx for the last plan."""
    g, edges = grid(12, 10)
    rng = np.random.default_rng(5)
    pop, a, b = rng.integers(50, 150, 120).astype(float), rng.random(120), rng.random(120)
    county = np.arange(120) // 24
    sparse_edges = edges[rng.random(len(edges)) < 0.75]
    h = nx.Graph()
    h.add_nodes_from(range(120))
    h.add_edges_from(sparse_edges.tolist())
    seen = set()
    for seed in range(6):
        share, seats, stats, plan = pilot.sample(edges, pop, 5, votes=[(a, b), (b, a)], county=county,
                                                 reference=sparse_edges, moves=80, burn=0, keep=1, tol=0.08, seed=seed)
        want = [a[plan == d].sum() / (a + b)[plan == d].sum() for d in range(5)]
        assert np.allclose(share[-1], want)
        assert seats[-1].tolist() == [sum(w > 0.5 for w in want), sum(w < 0.5 for w in want)]
        assert stats[-1, 1] == sum(len(set(plan[county == c])) - 1 for c in range(5))
        pieces = [list(nx.connected_components(h.subgraph(np.flatnonzero(plan == d)))) for d in range(5)]
        assert stats[-1, 2] == sum(len(p) > 1 for p in pieces)
        cut_off = pop.sum() - sum(max(pop[list(c)].sum() for c in p) for p in pieces)
        assert stats[-1, 3] == pytest.approx(100 * cut_off / pop.sum())
        seen.add(tuple(plan))
    assert len(seen) == 6


@compiler
def test_votes_never_steer_the_sampler():
    _, edges = grid(12, 10)
    rng = np.random.default_rng(1)
    one, two = ([(rng.random(120), rng.random(120))] for _ in range(2))
    plans = [pilot.sample(edges, np.ones(120), 5, votes=v, moves=200, burn=0, keep=10, tol=0.1, seed=9)[3]
             for v in (one, two)]
    assert (plans[0] == plans[1]).all()


def slow_split(g, rng):
    """One random split of a 3 x 4 grid into 5 to 7 units each: random weights, maximum spanning tree, random
    edge among those that leave such sizes."""
    while True:
        for e in g.edges:
            g.edges[e]["w"] = rng.random()
        t = nx.maximum_spanning_tree(g, weight="w")
        sides = []
        for e in list(t.edges):
            t.remove_edge(*e)
            part = frozenset(nx.node_connected_component(t, 0))
            t.add_edge(*e)
            if 5 <= len(part) <= 7:
                sides.append(part)
        if sides:
            return sides[rng.integers(len(sides))]


@compiler
def test_a_second_sampler_gives_the_same_distribution():
    """With two districts every move is a fresh draw, so plan frequencies can be compared directly."""
    g, edges = grid(3, 4)
    rng = np.random.default_rng(2)
    slow = Counter(slow_split(g, rng) for _ in range(8000))
    fast = Counter()
    for seed in range(8000):
        plan = pilot.sample(edges, np.ones(12), 2, moves=2, burn=0, keep=1, tol=0.17, seed=seed)[3]
        fast[frozenset(np.flatnonzero(plan == plan[0]).tolist())] += 1
    gap = sum(abs(slow[k] - fast[k]) for k in set(slow) | set(fast)) / 16000
    halves = Counter(slow_split(g, rng) for _ in range(8000))
    noise = sum(abs(slow[k] - halves[k]) for k in set(slow) | set(halves)) / 16000
    assert gap < noise + 0.02, (gap, noise)


def test_borders_and_corners():
    """Four squares around one point: each touches two others along a side and the fourth only at the corner."""
    def square(x, y):
        return [np.array([[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]], float)]
    four = {0: square(0, 0), 1: square(1, 0), 2: square(0, 1), 3: square(1, 1), 4: square(5, 5)}
    assert pilot.touching(four, corners=False) == {(0, 1), (0, 2), (1, 3), (2, 3)}
    assert pilot.touching(four, corners=True) == {(0, 1), (0, 2), (1, 3), (2, 3), (0, 3), (1, 2)}


def test_islands_get_the_fewest_links():
    xy = np.array([[0, 0], [1, 0], [2, 0], [10, 0], [11, 0], [2, 3]], float)
    assert pilot.join_islands(6, {(0, 1), (1, 2), (3, 4)}, xy) == {(2, 5), (2, 3)}


def test_the_exact_test():
    same = np.tile([[2, 2, 3, 3]], (8, 1))
    assert pilot.exact_p(same, same) == (0.0, 1.0)
    gap, p = pilot.exact_p(same, same + 2)
    assert gap == 1.0 and p == pytest.approx(2 / 12870)
    assert pilot.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "b": 0.06, "c": 0.06})


def test_the_published_decision_follows_from_the_stored_counts():
    """Works the whole result out again from the seat counts per chain, without the pilot's own report code."""
    path = PILOT / "results.json"
    if not path.exists():
        pytest.skip("the pilot has not been run")
    doc = json.loads(path.read_text(encoding="utf-8"))
    picks = np.array([[i in c for i in range(16)] for c in __import__("itertools").combinations(range(16), 8)])
    raw = {}
    for st, s in doc["states"].items():
        for arm, r in s["arms"].items():
            if arm == "border":
                continue
            h = np.array(s["arms"]["border"]["seat_counts"][0] + r["seat_counts"][0], float)
            assert (h.sum(axis=1) == 1000).all()
            pooled = np.cumsum(h[:8].sum(axis=0) - h[8:].sum(axis=0)) / 8000
            assert r["ks"] == pytest.approx(np.abs(pooled).max(), abs=1e-9)
            total = h.sum(axis=0)
            a = picks @ h
            gaps = np.abs(np.cumsum(2 * a - total, axis=1)).max(axis=1) / 8000
            raw[st, arm] = np.mean(gaps >= np.abs(pooled).max() - 1e-9)
            assert r["p"] == pytest.approx(raw[st, arm], abs=1e-9)
    family = {k: p for k, p in raw.items() if k[1] in ("tiger", "corner", "centres")}
    order = sorted(family, key=family.get)
    hits, still = set(), True
    for i, k in enumerate(order):  # Holm: stop at the first test that misses its level
        still = still and family[k] * (len(order) - i) < 0.05
        if still and doc["states"][k[0]]["arms"][k[1]]["ks"] >= 0.10:
            hits.add(k)
    d = doc["decision"]
    assert hits == {(st, a) for a in ("tiger", "corner", "centres") for st in d["material_states"][a]}
    ordinary = {st for st, a in hits if a != "centres"} - set(d["states_left_out"])
    assert sorted(ordinary) == sorted(d["states_with_an_ordinary_choice_that_matters"])
    left_out = {st for st, s in doc["states"].items() if s["arms"]["again"]["ks"] >= 0.05
                or any(r["rhat"] > 1.05 for r in s["arms"].values())}
    assert left_out <= set(d["states_left_out"])
    want = "not valid" if len(d["states_left_out"]) > 2 else "pass" if len(ordinary) >= 3 else "fail"
    assert d["result"] == want
