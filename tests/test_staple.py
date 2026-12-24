"""Tests for mapstaple (numpy + scipy only)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mapstaple.core import agreement, align, edge_staple, entropy, fuse, majority, score_rater, staple  # noqa: E402
from mapstaple import synthetic as Sy  # noqa: E402


def test_align_recovers_permutation():
    rng = np.random.default_rng(0)
    lab = rng.integers(0, 5, 200)
    perm = np.array([3, 0, 4, 1, 2])
    assert np.array_equal(align(perm[lab], lab, np.ones(200), 5), lab)
    assert agreement(perm[lab], lab, np.ones(200), 5) == 1.0


def test_staple_downweights_bad_rater():
    rng = np.random.default_rng(1)
    n, k = 2000, 4
    truth = rng.integers(0, k, n)
    good = [np.where(rng.random(n) < 0.95, truth, rng.integers(0, k, n)) for _ in range(3)]
    bad = [rng.integers(0, k, n) for _ in range(4)]          # pure noise
    D = np.stack(good + bad)
    r = staple(D, k)
    sens = r.sensitivity().mean(1)
    assert sens[:3].min() > 0.9 and sens[3:].max() < 0.4
    assert np.mean(r.labels == truth) > np.mean(majority(D, k).argmax(1) == truth)
    assert np.allclose(r.W.sum(1), 1)
    assert entropy(r.W).max() <= 1 + 1e-9


def test_score_rater_held_out():
    n, k = 500, 3
    rng = np.random.default_rng(2)
    truth = rng.integers(0, k, n)
    W = np.eye(k)[truth]
    s = score_rater(truth, W)
    assert abs(s["expected_accuracy"] - 1) < 1e-9 and np.allclose(s["sensitivity"], 1, atol=1e-4)


def test_edge_staple_label_free():
    rng = np.random.default_rng(3)
    E = 1000
    truth = rng.random(E) < 0.1
    C = np.stack([np.where(rng.random(E) < 0.9, truth, ~truth) for _ in range(5)]).astype(float)
    r = edge_staple(C)
    assert np.mean((r["P"] > 0.5) == truth) > 0.97


def test_synthetic_staple_not_worse_than_vote():
    r = Sy.scenario_quality(9.0, trials=3)
    assert r["staple"].mean() <= r["vote"].mean() + 0.01


def test_fuse_is_label_invariant():
    P, C, tru = Sy.truth(0, n=24, k=4)
    rng = np.random.default_rng(4)
    L = np.stack([Sy.rater(P, C, 1.0, rng) for _ in range(5)])
    f = fuse(L, 4, np.ones(len(tru)))
    assert Sy.error(f.res.labels, tru, 4) < 0.1


def test_entropy_is_zero_with_one_district():
    assert np.array_equal(entropy(np.ones((3, 1))), np.zeros(3))


def test_edge_staple_when_all_maps_agree_on_every_pair():
    for said in (0.0, 1.0):
        r = edge_staple(np.full((3, 5), said))
        assert np.allclose(r["P"], said, atol=1e-5)
        assert all(np.isfinite(r[name]).all() for name in ("p", "q", "prior"))
