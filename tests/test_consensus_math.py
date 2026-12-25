"""Check the consensus code (``mapstaple/core.py``) against slow, independent versions of the same maths.

Each reference below is written from the formulas in the module text, with plain loops, and shares no code with it.
"""
import itertools
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mapstaple import synthetic as Sy  # noqa: E402
from mapstaple.core import (agreement, align, edge_staple, entropy, fuse, majority, score_rater,  # noqa: E402
                            staple)

SEEDS = range(12)


def random_maps(seed, k=None, M=None, n=None):
    """Maps that share a hidden truth, with uneven populations (some units are empty) and uneven weights."""
    rng = np.random.default_rng(seed)
    k = k or int(rng.integers(2, 6))
    M = M or int(rng.integers(2, 7))
    n = n or int(rng.integers(20, 60))
    truth = rng.integers(0, k, n)
    noise = rng.uniform(0.05, 0.6, M)
    D = np.stack([np.where(rng.random(n) < q, rng.integers(0, k, n), truth) for q in noise])
    pop = rng.integers(0, 2000, n).astype(float)
    pop[0] += 1
    return D, k, pop, rng.uniform(0.1, 1.0, M), rng


# --- renumbering ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", SEEDS)
def test_align_shares_the_most_population_of_all_renumberings(seed):
    D, k, pop, _, _ = random_maps(seed, M=2)
    lab, ref = D
    best = max(pop[np.array(perm)[lab] == ref].sum() for perm in itertools.permutations(range(k)))
    got = align(lab, ref, pop, k)
    assert pop[got == ref].sum() == pytest.approx(best)
    # A renumbering only: two units share a district afterwards exactly when they did before.
    assert np.array_equal(got[:, None] == got[None], lab[:, None] == lab[None])


def test_align_handles_a_map_that_uses_fewer_districts():
    lab, ref = np.array([2, 2, 0, 0]), np.array([1, 1, 3, 3])
    assert np.array_equal(align(lab, ref, np.ones(4), 4), ref)


def test_agreement_counts_people_not_units_and_is_symmetric():
    a, b = np.array([0, 0, 1, 1]), np.array([1, 1, 0, 1])
    pop = np.array([10.0, 20.0, 30.0, 40.0])
    assert agreement(a, b, pop, 2) == pytest.approx(0.6)
    assert agreement(b, a, pop, 2) == pytest.approx(0.6)


# --- vote and entropy ----------------------------------------------------------------------------------------------

def test_majority_is_the_weighted_share_of_the_votes():
    V = majority(np.array([[0, 1], [0, 2], [1, 2]]), 3, w=[1, 2, 5])
    assert np.allclose(V, [[3 / 8, 5 / 8, 0], [0, 1 / 8, 7 / 8]])


def test_entropy_runs_from_zero_when_certain_to_one_when_uniform():
    W = np.array([[1, 0, 0, 0], [0.25] * 4, [0.5, 0.5, 0, 0]])
    assert np.allclose(entropy(W), [0, 1, 0.5])


# --- STAPLE --------------------------------------------------------------------------------------------------------

def slow_staple(D, k, pop, w, iters, eps=1e-6):
    M, n = len(D), len(D[0])
    mean = sum(pop) / n
    u = [p / mean for p in pop]
    W = [[sum(w[j] for j in range(M) if D[j][i] == l) / sum(w) for l in range(k)] for i in range(n)]
    for _ in range(iters):
        theta = []
        for j in range(M):
            rows = []
            for l in range(k):
                row = [eps + sum(u[i] * W[i][l] for i in range(n) if D[j][i] == s) for s in range(k)]
                rows.append([x / sum(row) for x in row])
            theta.append(rows)
        prior = [sum(u[i] * W[i][l] for i in range(n)) / sum(u) for l in range(k)]
        for i in range(n):
            joint = [prior[l] * math.prod(theta[j][l][D[j][i]] ** w[j] for j in range(M)) for l in range(k)]
            W[i] = [x / sum(joint) for x in joint]
    return np.array(W)


@pytest.mark.parametrize("seed", SEEDS)
def test_staple_matches_a_slow_independent_version(seed):
    D, k, pop, w, _ = random_maps(seed)
    got = staple(D, k, pop, w=w, iters=6, tol=0)
    assert got.iters == 6
    assert np.allclose(got.W, slow_staple(D.tolist(), k, pop.tolist(), w.tolist(), 6), atol=1e-8)


@pytest.mark.parametrize("seed", SEEDS)
def test_staple_never_lowers_the_likelihood_and_returns_probabilities(seed):
    D, k, pop, w, _ = random_maps(seed)
    r = staple(D, k, pop, w=w)
    assert np.diff(r.loglik).min() > -1e-6
    assert np.allclose(r.W.sum(1), 1) and r.W.min() >= 0
    assert np.allclose(r.theta.sum(2), 1) and r.theta.min() > 0
    assert r.prior.sum() == pytest.approx(1)


@pytest.mark.parametrize("seed", SEEDS)
def test_staple_does_not_care_how_districts_are_numbered(seed):
    D, k, pop, w, rng = random_maps(seed)
    perm = rng.permutation(k)
    a, b = staple(D, k, pop, w=w, iters=30), staple(perm[D], k, pop, w=w, iters=30)
    assert np.allclose(a.W, b.W[:, perm], atol=1e-8)


def test_copies_of_one_map_that_split_one_weight_count_as_one_map():
    # The analysis gives each of m maps from one method the weight 1/m, so a method cannot win by repetition.
    D, k, pop, _, _ = random_maps(3, M=3)
    once = staple(D, k, pop, w=[1, 1, 1], iters=20)
    copied = staple(np.stack([D[0]] * 4 + [D[1], D[2]]), k, pop, w=[0.25] * 4 + [1, 1], iters=20)
    assert np.allclose(once.W, copied.W, atol=1e-8)


def test_score_rater_by_hand():
    W = np.array([[1.0, 0.0], [0.5, 0.5], [0.0, 1.0]])
    r = score_rater(np.array([0, 0, 1]), W, pop=np.array([1.0, 2.0, 1.0]))
    assert r["expected_accuracy"] == pytest.approx((1 * 1 + 2 * 0.5 + 1 * 1) / 4)
    assert np.allclose(r["theta"], [[1, 0], [0.5, 0.5]], atol=1e-5)
    assert np.allclose(r["sensitivity"], [1, 0.5], atol=1e-5)


# --- align and fuse in turn ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("method", ["staple", "vote"])
@pytest.mark.parametrize("seed", range(4))
def test_fuse_draws_the_same_districts_however_the_maps_are_numbered(method, seed):
    P, C, tru = Sy.truth(seed, n=24, k=4)
    rng = np.random.default_rng(seed)
    L = np.stack([Sy.rater(P, C, 2.0, rng) for _ in range(5)])
    pop = rng.integers(1, 900, len(tru)).astype(float)
    # No two groups of maps have the same total weight, so no vote is tied. A tied vote goes to the lowest
    # district number, and that does depend on the numbering.
    w = np.array([1.0, 1.1, 1.23, 1.37, 1.59])
    a = fuse(L, 4, pop, w=w, method=method)
    b = fuse(np.stack([rng.permutation(4)[lab] for lab in L]), 4, pop, w=w, method=method)
    assert a.ref_index == b.ref_index
    assert agreement(a.res.labels, b.res.labels, pop, 4) == 1.0


@pytest.mark.parametrize("method", ["staple", "vote"])
def test_fuse_returns_the_shared_map_when_all_maps_agree(method):
    P, C, tru = Sy.truth(1, n=20, k=5)
    rng = np.random.default_rng(1)
    L = np.stack([rng.permutation(5)[tru] for _ in range(4)])
    f = fuse(L, 5, np.ones(len(tru)), method=method)
    assert agreement(f.res.labels, tru, np.ones(len(tru)), 5) == 1.0
    assert np.allclose(f.vote.max(1), 1)
    assert (f.D == f.D[0]).all()


@pytest.mark.parametrize("seed", range(6))
def test_fuse_ends_with_every_map_numbered_to_match_the_result(seed):
    # Poor maps make the first reference a bad guide, so the numbering has to be redone against the new estimate.
    rng = np.random.default_rng(seed)
    P, C, tru = Sy.truth(seed, n=24, k=6)
    L = np.stack([Sy.rater(P, C, 7.0, rng) for _ in range(7)])
    pop = np.ones(len(tru))
    f = fuse(L, 6, pop, rounds=50)
    assert 1 < f.rounds < 50
    for lab in f.D:
        shared = (lab == f.res.labels).sum()
        assert shared == (align(lab, f.res.labels, pop, 6) == f.res.labels).sum()


def test_fuse_stops_at_the_round_limit():
    P, C, tru = Sy.truth(2, n=20, k=5)
    rng = np.random.default_rng(2)
    L = np.stack([Sy.rater(P, C, 6.0, rng) for _ in range(6)])
    f = fuse(L, 5, np.ones(len(tru)), rounds=1)
    assert f.rounds == 1 and f.res.W.shape == (len(tru), 5)


# --- lines between neighbours --------------------------------------------------------------------------------------

def slow_edge_staple(C, w, ew, iters):
    M, E = len(C), len(C[0])
    P = [sum(w[j] * C[j][e] for j in range(M)) / sum(w) for e in range(E)]
    for _ in range(iters):
        yes, no = sum(P[e] * ew[e] for e in range(E)), sum((1 - P[e]) * ew[e] for e in range(E))
        p = [sum(P[e] * ew[e] for e in range(E) if C[j][e]) / yes for j in range(M)]
        q = [sum((1 - P[e]) * ew[e] for e in range(E) if not C[j][e]) / no for j in range(M)]
        f = yes / (yes + no)
        for e in range(E):
            a = f * math.prod((p[j] if C[j][e] else 1 - p[j]) ** w[j] for j in range(M))
            b = (1 - f) * math.prod((1 - q[j] if C[j][e] else q[j]) ** w[j] for j in range(M))
            P[e] = a / (a + b)
    return np.array(P)


def random_lines(seed):
    rng = np.random.default_rng(seed)
    M, E = int(rng.integers(3, 7)), 80
    truth = rng.random(E) < 0.3
    C = np.stack([np.where(rng.random(E) < 0.8, truth, ~truth) for _ in range(M)]).astype(int)
    return C, rng.uniform(0.3, 1.0, M), rng.uniform(0.5, 2.0, E)


@pytest.mark.parametrize("seed", SEEDS)
def test_edge_staple_matches_a_slow_independent_version(seed):
    C, w, ew = random_lines(seed)
    got = edge_staple(C, w=w, ew=ew, iters=6, tol=0)["P"]
    assert np.allclose(got, slow_edge_staple(C.tolist(), w.tolist(), ew.tolist(), 6), atol=1e-6)


@pytest.mark.parametrize("seed", SEEDS)
def test_edge_staple_treats_line_and_no_line_alike(seed):
    C, w, ew = random_lines(seed)
    a, b = edge_staple(C, w=w, ew=ew), edge_staple(1 - C, w=w, ew=ew)
    assert np.allclose(a["P"], 1 - b["P"], atol=1e-6)
    assert np.allclose(a["p"], b["q"], atol=1e-6)
