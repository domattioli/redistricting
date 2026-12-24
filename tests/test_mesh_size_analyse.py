"""The statistics of the mesh size study, on made-up results where the answer is known."""
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.mesh_size import analyse as an  # noqa: E402


def results(effect, noise, states=30, seeds=8, seed=0):
    """A baseline and a method whose cost is lower by ``effect`` percent, with states of very different size."""
    rng = np.random.default_rng(seed)
    out = {"base/none": {}, "new/x": {}}
    for st in range(states):
        size = 10 ** rng.uniform(2, 4)
        for name, factor in (("base/none", 1.0), ("new/x", np.exp(-effect / 100))):
            out[name][f"S{st}"] = [{"seed": str(i), "pol_cost": str(size * factor * np.exp(noise / 100 * rng.normal()))}
                                   for i in range(seeds)]
    return out


def one(data):
    return an.compare(data, ["new/x"], "base/none", "cost", "pol")[0]


def test_an_effect_that_matters_is_found_and_its_size_is_right():
    r = one(results(effect=5, noise=3))
    assert r["verdict"] == "better" and r["mean"] == pytest.approx(-5, abs=1) and r["low"] < -5 < r["high"]
    assert one(results(effect=-5, noise=3))["verdict"] == "worse"


def test_no_effect_is_called_too_small_or_unclear():
    assert one(results(effect=0, noise=3))["verdict"] == "too small to matter"
    assert one(results(effect=0, noise=60))["verdict"] == "unclear"
    sure_but_small = one(results(effect=1, noise=0.1))
    assert sure_but_small["p"] < 0.05 and sure_but_small["verdict"] == "too small to matter"


def test_the_interval_holds_the_truth_about_as_often_as_it_says():
    held = [r["low"] < 0 < r["high"] for r in (one(results(0, 5, seeds=2, seed=s)) for s in range(200))]
    assert 0.88 < np.mean(held) < 0.99


def test_best_of_is_the_mean_over_all_choices_of_starts():
    rng = np.random.default_rng(1)
    rows = [{"seed": str(i), "pol_cost": str(rng.random()), "pol_pp_mean": str(rng.random())} for i in range(7)]
    by_hand = np.mean([float(min(some, key=lambda r: float(r["pol_cost"]))["pol_pp_mean"]) for some in combinations(rows, 3)])
    assert an.best_of(rows, "pol_pp_mean", 3) == pytest.approx(by_hand)
    assert an.best_of(rows, "pol_pp_mean", 1) == pytest.approx(an.seed_mean(rows, "pol_pp_mean"))
    with pytest.raises(ValueError):
        an.best_of(rows, "pol_cost", 8)


def test_holm_and_sign_flip_on_small_cases():
    assert an.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert an.sign_flip(np.array([1.0, 1, 1, 1, 1])) == pytest.approx(2 / 32)
    assert an.sign_flip(np.array([1.0, -1, 1, -1])) == 1.0


def test_methods_with_other_seeds_are_not_compared():
    data = results(0, 1)
    data["new/x"]["S0"].pop()
    with pytest.raises(ValueError, match="different seeds"):
        one(data)
