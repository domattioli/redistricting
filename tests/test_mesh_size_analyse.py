"""The statistics of the mesh size study, on made-up results where the answer is known."""
import csv
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.mesh_size import analyse as an  # noqa: E402
from research.mesh_size import run  # noqa: E402


@pytest.fixture(autouse=True)
def fewer_draws(monkeypatch):
    monkeypatch.setattr(an, "DRAWS", 2000)  # a fifth of the real number, for speed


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


STAGES = ("fin", "des", "pol")


def world(gain, states=30, seeds=4, methods=None):
    """All methods of the plan. ``gain`` gives percent of lower cost for (method, stage); the rest are equal.

    ``states`` is a number of states or state -> seeds. Every start takes one second.
    """
    rng = np.random.default_rng(3)
    names = methods or {m for tests in an.FAMILIES.values() for _, a, b, _ in tests for m in (a, b)}
    states = states if isinstance(states, dict) else {f"S{st}": range(seeds) for st in range(states)}
    out = {}
    for name in sorted(names):
        out[name] = {}
        for st, its_seeds in states.items():
            out[name][st] = [
                {"state": st, "method": name.split("/", 1)[0], "inputs": name.split("/", 1)[1], "seed": str(i),
                 "pol_whole": "1", "pol_gap_pct": "0.09", "raw_seconds": "0.2", "fin_seconds": "0.1", "des_seconds": "0.2",
                 "pol_seconds": "0.7"}
                | {f"{g}_cost": str(1000 * np.exp((rng.normal() - gain.get((name, g), 0)) / 100)) for g in STAGES}
                | {f"{g}_{m}": str(v + rng.normal() / 1000) for g in STAGES for m, v in (("pp_mean", 0.4), ("counties_split", 8))}
                for i in its_seeds]
    return out


def heldout_world(gain):
    """Made-up results with the methods, the states and the seeds of the held-out run."""
    seeds = run.seeds_of(run.HELDOUT_SEEDS)
    return world(gain, {st: run.seeds_for(st, seeds, True) for st in run.heldout_states()}, methods=run.HELDOUT)


def printed(data, tmp_path, monkeypatch, capsys, *args):
    """What the command prints for ``data``."""
    rows = [r for states in data.values() for lines in states.values() for r in lines]
    with (tmp_path / "heldout.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    monkeypatch.setattr(an, "RESULTS", tmp_path)
    an.main(["heldout.csv", "--plan", *args])
    return capsys.readouterr().out


def answer(text):
    return text.split("question 2:")[1].strip()


def test_question_2_follows_the_rules_of_the_plan():
    mesh, cells = an.CANDIDATES
    assert an.question_2(world({})) == "no"
    assert an.question_2(world({(mesh, "pol"): 5})) == f"yes: {mesh}"
    assert an.answer(world({(mesh, "des"): 5}), "quick maps") == f"yes: {mesh}" and an.answer(world({}), "quick maps") == "no"
    assert an.answer(world({(mesh, "pol"): 5}), "quick maps") == "no"
    assert an.question_2(world({(mesh, "pol"): 5, (mesh, "des"): 5})) == f"yes: {mesh}"
    assert an.question_2(world({(m, "pol"): -6 for m in an.CANDIDATES})) == "no"  # worse, not only equal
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


def claim(label, low, high):
    mean = (low + high) / 2
    return {"label": label, "mean": mean, "low": low, "high": high, "verdict": an.price_verdict(mean, low, high, 0.01)}


def claims(**changed):
    """The tests of family C, all without a difference, except the ones in ``changed`` (C1, or one of C2)."""
    return [claim(label, *changed.get(label[:2], (-1, 1)) if label != "C2 county" else (-1, 1)) for label in ("C1", "C2 county", "C2 -")]


def test_question_1_follows_the_rules_of_the_plan():
    quiet = an.question_1(world({}), claims())
    assert set(quiet.values()) == {"does not matter"} and len(quiet) == 5
    without = an.question_1(world({}))  # these two choices need family C too
    assert [name for name, v in without.items() if v == "not shown"] == ["size rule", "county lines"]
    assert an.question_1(world({}), claims()[:-1])["size rule"] == "not shown"
    for choice, label in (("county lines", "C1"), ("size rule", "C2")):
        assert an.question_1(world({}), claims(**{label: (-9, -4)}))[choice] == "sets the mesh only"
        assert an.question_1(world({}), claims(**{label: (-9, 2)}))[choice] == "not shown"
        assert an.question_1(world({}), claims(**{label: (-2.9, -1)}))[choice] == "does not matter"
    assert an.question_1(world({}), claims(C1=(4, 9)))["county lines"] == "not shown, and it does harm in C1"
    assert an.question_1(world({}), claims(C2=(4, 9)))["size rule"] == "sets the mesh only"
    got = an.question_1(world({("elements-30/people+county", "pol"): 5}), claims())
    assert got["county lines"] == "sets the finished districts"
    assert "harm in B6 at pol" in got["gradation limit"]
    direction = "direction of county lines"
    assert "harm in B8 at fin" in an.question_1(world({("cells/people+direction", "fin"): -6}), claims())[direction]
    start = an.question_1(world({("cells/people+direction", "fin"): 6}), claims())
    assert start[direction] == "gives a better balanced start only"


def test_one_size_decides_every_test_on_the_price():
    v = an.price_verdict
    assert v(-3.1, -4, -2, 0.01) == v(3.1, 2, 4, 0.01) == "matters"
    assert v(-2.5, -2.9, -2, 0.01) == v(0, -2.9, 2.9, 1) == "no difference that matters"
    assert v(-2.9, -4, -2, 0.01) == v(-4, -9, 1, 0.01) == v(2, 0.5, 3.5, 0.01) == v(-3.1, -4, -2, 0.06) == "unclear"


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


SIZES = ("people", "even", "even+cap", "people, border lengths ignored")


def price_lines(states, value):
    """A file of the price check. ``value(elements per district, size, line, measure)`` is the price in every state."""
    measures = ("price", "price_per_district", "price_strict")
    rng, lines = np.random.default_rng(0), [",".join(("state", "elements_per_district", "size", "not_crossed") + measures)]
    for st in states:
        for m in (30, 100):
            for size in SIZES:
                for line in ("-", "county"):
                    prices = [value(m, size, line, name) * np.exp(rng.normal() / 100) for name in measures]
                    lines.append(",".join(map(str, (st, m, f'"{size}"', line, *prices))))
    return "\n".join(lines)


def price_answers(tmp_path, value, states=tuple(f"S{st}" for st in range(20))):
    path = tmp_path / "price.csv"
    path.write_text(price_lines(states, value))
    return {r["label"]: r for r in an.price_tests([path], states)}


def test_price_tests_compare_the_right_elements(tmp_path):
    pairs = {  # label -> the only elements that are 10% dearer
        "C1": (30, "people", "county"), "C2 -": (100, "even+cap", "-"), "C2 county": (100, "even+cap", "county"),
        "C3": (30, SIZES[3], "-"), "S C2 at 30 -": (30, "even+cap", "-"), "S C2 at 30 county": (30, "even+cap", "county"),
        "S C1 at 100": (100, "people", "county"), "S C3 county": (30, SIZES[3], "county"), "S C3 at 100": (100, SIZES[3], "-"),
        "S no limit 30 -": (30, "even", "-"), "S no limit 30 county": (30, "even", "county"),
        "S no limit 100 -": (100, "even", "-"), "S no limit 100 county": (100, "even", "county")}
    seen = set()
    for label, dear in pairs.items():
        got = price_answers(tmp_path, lambda m, size, line, name: 1.32 if (m, size, line) == dear else 1.2)
        assert got[label]["mean"] == pytest.approx(100 * np.log(1.1), abs=1) and got[label]["verdict"] == "matters"
        others = {name for name, r in got.items() if r["verdict"] == "matters" and name != label}
        assert not {name for name in others if got[name]["mean"] > 0} - {"S C1 even+cap"}
        seen |= set(got)
    assert seen == set(pairs) | {"S C1 even+cap"}


def test_the_price_tests_are_corrected_as_one_family(tmp_path):
    got = price_answers(tmp_path, lambda *a: 1.2)
    for side in (False, True):
        for measure in an.PRICES:
            group = [r["of"][measure] for label, r in got.items() if label.startswith("S") == side]
            assert len(group) == (10 if side else 4)
            assert [x["p_holm"] for x in group] == pytest.approx(an.holm([x["p"] for x in group]))


def test_a_price_verdict_needs_both_measures(tmp_path):
    def got(per_district, strict):
        prices = {"price": 1.2, "price_per_district": per_district, "price_strict": strict}
        return price_answers(tmp_path, lambda m, size, line, name: prices[name] if line == "county" else 1.2)["C1"]["verdict"]

    assert got(1.0, 1.0) == "matters" and got(1.2, 1.2) == "no difference that matters"
    assert got(1.0, 1.2) == got(1.2, 1.0) == got(1.0, 1.4) == "unclear"
    empty = "S0,30,\"people\",county,"
    for lost, verdict in ((1, "matters"), (2, "unclear")):  # a state without any square for the strict measure
        text = price_lines([f"S{st}" for st in range(20)], lambda m, size, line, name: 1.0 if line == "county" else 1.2)
        lines = text.split("\n")
        for st in range(lost):
            at = next(i for i, line in enumerate(lines) if line.startswith(empty.replace("S0", f"S{st}")))
            lines[at] = lines[at].rsplit(",", 1)[0] + ",nan"
        (tmp_path / "price.csv").write_text("\n".join(lines))
        r = an.price_tests([tmp_path / "price.csv"], [f"S{st}" for st in range(20)])[0]
        assert r["verdict"] == verdict and r["of"]["price_strict"]["states"] == 20 - lost


def test_a_candidate_without_lines_does_not_win():
    mesh, cells = an.CANDIDATES
    data = world({})
    del data[mesh]
    assert an.question_2(data) == f"not shown (not tested: {mesh})"
    assert an.question_2({m: v for m, v in data.items() if m != cells}) == "not tested"
    no_baselines = world({(mesh, "pol"): 5, (mesh, "des"): 5})
    for name in ("metis/none", "page/none", "metis-county/none"):
        del no_baselines[name]
    assert an.question_2(no_baselines) == "not tested"
    one_baseline = world({(mesh, "pol"): 5, (mesh, "des"): 5})
    del one_baseline["metis/none"]
    assert an.question_2(one_baseline) == "not tested"


def test_a_method_with_broken_maps_in_many_states_is_dropped(tmp_path, monkeypatch, capsys):
    mesh = an.CANDIDATES[0]
    data = heldout_world({(mesh, "pol"): 5})
    assert answer(printed(data, tmp_path, monkeypatch, capsys)) == f"yes: {mesh}"
    states = list(data[mesh])
    data[mesh][states[0]][0]["pol_whole"] = "0"
    text = printed(data, tmp_path, monkeypatch, capsys)
    assert answer(text) == f"yes: {mesh}" and f"{mesh}: {states[0]} left out" in text
    for st in states[:10]:
        data[mesh][st][0]["pol_whole"] = "0"
    text = printed(data, tmp_path, monkeypatch, capsys)
    assert answer(text) == f"not shown (not tested: {mesh})" and f"{mesh}: DROPPED" in text


def test_lost_lines_count_as_failures(tmp_path, monkeypatch, capsys):
    mesh = an.CANDIDATES[0]
    data = heldout_world({(mesh, "pol"): 5})
    states = list(data[mesh])
    del data[mesh][states[0]]
    text = printed(data, tmp_path, monkeypatch, capsys)
    assert f"{mesh}: {states[0]} left out (lines missing: {states[0]})" in text and answer(text) == f"yes: {mesh}"
    data[mesh][states[1]].pop()  # one seed is enough
    text = printed(data, tmp_path, monkeypatch, capsys)
    assert f"{mesh}: DROPPED (lines missing: {states[0]}, {states[1]})" in text
    assert answer(text) == f"not shown (not tested: {mesh})"
    del data["cells/none"]
    assert "cells/none: DROPPED (lines missing: all states)" in printed(data, tmp_path, monkeypatch, capsys)


def test_the_price_needs_every_held_out_state(tmp_path, monkeypatch, capsys):
    states = run.heldout_states()
    monkeypatch.setattr(an, "RESULTS", tmp_path)
    (tmp_path / "price.csv").write_text(price_lines(states, lambda *a: 1.2))
    an.main(["price.csv", "--price"])
    assert "32 states" in capsys.readouterr().out
    (tmp_path / "price.csv").write_text(price_lines(states[:-1], lambda *a: 1.2))
    with pytest.raises(SystemExit, match=f"without {states[-1]}"):
        an.main(["price.csv", "--price"])
    (tmp_path / "price.csv").write_text(price_lines(states + ["WI"], lambda *a: 1.2))
    with pytest.raises(SystemExit, match="have WI too many"):
        an.main(["price.csv", "--price"])


def test_the_plan_command_answers_both_questions(tmp_path, monkeypatch, capsys):
    data = heldout_world({})
    text = printed(data, tmp_path, monkeypatch, capsys)
    assert "question 1 (without family C):" in text and "county lines: not shown" in text and answer(text) == "no"
    assert "faster, for quick maps: no" in text
    (tmp_path / "price.csv").write_text(
        price_lines(run.heldout_states(), lambda m, size, line, name: 1.0 if line == "county" else 1.2))
    text = printed(data, tmp_path, monkeypatch, capsys, "--price-files", "price.csv")
    assert "county lines: sets the mesh only" in text and "size rule: does not matter" in text
    assert "with 30 elements per district: no lines" in text
    cut = printed(data, tmp_path, monkeypatch, capsys, "--drop", "cells/people+direction")
    assert "cells/people+direction: DROPPED (stop rule)" in cut and "direction of county lines: not tested" in cut
    del data["rcb/none"]
    assert "rcb/none: DROPPED (lines missing" in printed(data, tmp_path, monkeypatch, capsys)
    assert "lines missing" not in printed(data, tmp_path, monkeypatch, capsys, "--drop", "rcb/none")
    with pytest.raises(SystemExit):
        printed(data, tmp_path, monkeypatch, capsys, "--drop", "cells/people")


def test_more_seconds_do_not_make_a_winner():
    mesh, _ = an.CANDIDATES
    for stage, against, won in (("pol", "metis/none", f"yes: {mesh}"), ("des", "metis-county/none", f"only for quick maps: {mesh}")):
        data = world({(mesh, stage): 3})  # the best of two of four starts is about 0.6% better than their mean
        assert an.question_2(data) == won and an.same_time(data, mesh, against, stage)["starts"] == 1
        for rows in data[mesh].values():
            for r in rows:
                r["raw_seconds"] = "0.7" if stage == "pol" else "0.45"
        r = an.same_time(data, mesh, against, stage)
        assert r["starts"] == 2 and r["ratio"] == pytest.approx(1.5) and r["firm"] and an.question_2(data) == won
        by_hand = an.differences(data[mesh], data[against], "cost", stage, 1, 2)[1]
        assert r["mean"] == pytest.approx(by_hand.mean()) and by_hand.mean() > -2.7
        data = world({(mesh, stage): 2.4})
        assert an.question_2(data) == won
        for rows in data[mesh].values():
            for r in rows:
                r["raw_seconds"] = "0.7" if stage == "pol" else "0.45"
        assert an.question_2(data) == ("not shown" if stage == "pol" else "no")
        for rows in data[mesh].values():
            for r in rows:
                r["raw_seconds"] = "9"
        assert an.same_time(data, mesh, against, stage)["firm"] is False  # more starts than there are seeds


def test_the_solver_of_the_state_page_has_all_its_seconds_in_one_place():
    data = world({})
    for rows in data["page/none"].values():
        for r in rows:
            r.update(raw_seconds="", fin_seconds="", des_seconds="", pol_seconds="0.5")
    assert an.same_time(data, an.CANDIDATES[0], "page/none", "pol")["ratio"] == pytest.approx(2)


def test_one_state_cannot_carry_a_yes():
    mesh, _ = an.CANDIDATES
    data = world({(mesh, "pol"): 1.6})
    for r in data[mesh]["S0"]:
        r["pol_cost"] = str(float(r["pol_cost"]) * 0.7)
    assert {r["verdict"] for r in an.family(data, an.FAMILIES["A"], "cost") if r["method"] == mesh} == {"better"}
    assert an.question_2(data) == "not shown"
    r = an.same_time(data, mesh, "metis/none", "pol")
    others = np.delete(an.differences(data[mesh], data["metis/none"], "cost", "pol")[1], 0)
    assert r["worst"] == pytest.approx(others.mean()) and r["median"] > -2 > r["mean"]


def test_quick_maps_must_not_pay_with_shape_or_counties():
    mesh, _ = an.CANDIDATES
    for column, bad in (("des_pp_mean", "0.35"), ("des_counties_split", "12")):
        data = world({(mesh, "des"): 5})
        for rows in data[mesh].values():
            for r in rows:
                r[column] = bad
        assert an.question_2(data) == "no"
