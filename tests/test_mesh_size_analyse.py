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


def world(gain, states=30, seeds=4):
    """All methods of the plan. ``gain`` gives percent of lower cost for (method, stage); the rest are equal."""
    rng = np.random.default_rng(3)
    names = {m for tests in an.FAMILIES.values() for _, a, b, _ in tests for m in (a, b)}
    out = {}
    for name in sorted(names):
        out[name] = {}
        for st in range(states):
            out[name][f"S{st}"] = [
                {"seed": str(i), "pol_whole": "1", "pol_gap_pct": "0.09"}
                | {f"{g}_cost": str(1000 * np.exp((rng.normal() - gain.get((name, g), 0)) / 100)) for g in ("fin", "des", "pol")}
                | {f"{g}_{m}": str(v + rng.normal() / 1000) for g in ("fin", "des", "pol") for m, v in (("pp_mean", 0.4), ("counties_split", 8))}
                for i in range(seeds)]
    return out


def test_question_2_follows_the_rules_of_the_plan():
    mesh, cells = an.CANDIDATES
    assert an.question_2(world({})) == "no"
    assert an.question_2(world({(mesh, "pol"): 5})) == f"yes: {mesh}"
    # better than one baseline only is not enough
    assert an.question_2(world({(cells, "pol"): 5, ("page/none", "pol"): 5})) == "no"
    assert an.question_2(world({(mesh, "des"): 5})) == f"only for quick maps: {mesh}"
    assert an.question_2(world({(mesh, "des"): 5, ("metis-county/none", "des"): 5})) == "no"
    # a shorter border that is paid with worse shapes is no yes
    data = world({(mesh, "pol"): 5})
    for rows in data[mesh].values():
        for r in rows:
            r["pol_pp_mean"] = "0.35"
    assert not an.question_2(data).startswith("yes")


def test_question_1_follows_the_rules_of_the_plan():
    holds = [{"label": f"C2 {i}", "low": -1, "high": 1, "holds": True} for i in range(4)]
    county = {"label": "C1", "low": -9, "high": -4, "holds": True}
    quiet = an.question_1(world({}), holds)
    assert set(quiet.values()) == {"does not matter"} and len(quiet) == 4
    assert an.question_1(world({}))["population density"] == "not shown"  # needs family C too
    assert an.question_1(world({}), holds + [county])["county lines"] == "sets the mesh only"
    weak = county | {"high": 2, "holds": False}
    assert an.question_1(world({}), holds + [weak])["county lines"] == "does not matter"
    got = an.question_1(world({("elements-30/people+county", "pol"): 5}), holds)
    assert got["county lines"] == "sets the finished districts"
    assert got["gradation limit"].startswith("does not matter") or "harm in B6 at pol" in got["gradation limit"]
    assert "harm in B8 at fin" in an.question_1(world({("cells/people+direction", "fin"): -6}), holds)["direction of county lines"]


def test_a_dropped_method_takes_its_test_with_it():
    data = world({})
    del data["cells/people+direction"]
    assert an.question_1(data)["direction of county lines"] == "not tested"
    assert len(an.family(data, an.FAMILIES["B"], "cost")) == 14


def test_a_family_is_corrected_as_a_whole():
    rows = an.family(world({}), an.FAMILIES["B"], "cost")
    assert len(rows) == 16
    assert [r["p_holm"] for r in rows] == pytest.approx(an.holm([r["p"] for r in rows]))


def test_broken_maps_are_found():
    data = world({})
    data["metis/none"]["S3"][0]["pol_gap_pct"] = "0.2"
    data["cells/none"]["S1"][1]["pol_whole"] = "0"
    assert an.failures(data) == {"metis/none": ["S3"], "cells/none": ["S1"]}


def test_price_claims(tmp_path):
    path = tmp_path / "price.csv"
    rng, lines = np.random.default_rng(0), ["state,elements_per_district,size,not_crossed,price,price_per_district"]
    for st in range(20):
        for m in (30, 100):
            for size in ("people", "even+cap"):
                for line in ("-", "county"):
                    v = 1.2 * (0.9 if line == "county" else 1) * np.exp(rng.normal() / 100)
                    lines.append(f"S{st},{m},{size},{line},{v * (0.95 if size == 'even+cap' else 1)},{v}")
    path.write_text("\n".join(lines))
    got = {r["label"]: r for r in an.price_tests([path])}
    assert got["C1"]["mean"] == pytest.approx(100 * np.log(0.9), abs=1) and all(r["holds"] for r in got.values())
    assert len(got) == 7
    path.write_text("\n".join(lines).replace("county", "x").replace(",-,", ",county,").replace(",x,", ",-,"))
    got = {r["label"]: r for r in an.price_tests([path])}
    assert not got["C1"]["holds"] and not got["C3 county"]["holds"]
    rows = [line.split(",") for line in lines[1:]]
    for row in rows:
        row[5] = str(float(row[5]) * (0.9 if row[2] == "even+cap" else 1))
    path.write_text("\n".join([lines[0]] + [",".join(row) for row in rows]))
    assert not any(r["holds"] for r in an.price_tests([path]) if r["label"].startswith("C2"))
