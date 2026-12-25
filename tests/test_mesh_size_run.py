"""The benchmark of the mesh size study: its baselines, its use of the state page's solver, and its runner."""
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from redistricting.solver import partition  # noqa: E402
from research.mesh_size import baselines, run  # noqa: E402
from research.mesh_size.common import engine, finish, load, polish, score  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


@pytest.fixture(scope="module")
def colorado():
    return load("CO")


def same_districts(a, b, k):
    return len(np.unique(np.column_stack([a, b]), axis=0)) == k == len(np.unique(a)) == len(np.unique(b))


def test_rcb_start_is_the_first_stage_of_the_package_solver(colorado):
    s = colorado
    whole = partition(s.xy_km, s.pop, s.k, s.adj, county=s.county, border=s.border, seed=0).labels
    assert np.array_equal(finish(s, baselines.rcb_start(s, 0)), whole)


def test_engine_start_is_what_solve_plans_stores(colorado, tmp_path):
    s = colorado
    subprocess.run(["node", str(ROOT / "scripts" / "solve_plans.js"), str(tmp_path), "--starts", "2", "--seed", "2", "CO"],
                   check=True, capture_output=True)
    stored = json.loads((tmp_path / "CO.json").read_text())
    runs = engine(s, [{"kind": "start", "seed": 2, "nth": n} for n in (0, 1)])
    assert not same_districts(runs[0]["labels"], runs[1]["labels"], s.k)
    best = min(runs, key=lambda r: r["cost"])
    assert best is runs[1]  # seed 2 is taken because its second start wins, so that `nth` is tested too
    assert same_districts(best["labels"], stored, s.k)


def test_polish_keeps_the_rules_lowers_the_cost_and_repeats(colorado):
    s = colorado
    start = finish(s, baselines.random_start(s, 3))
    before = run.measure(s, start, 0.0, polish(s, [start], [0], rounds=0)[0]["county_km"])
    for settings in ({}, run.DESCENT):
        a, b = polish(s, [start, start], [7, 7], **settings)
        assert np.array_equal(a["labels"], b["labels"])
        got = run.measure(s, a["labels"], 0.0, a["county_km"])
        assert got["whole"] and got["gap_pct"] <= 0.1 + 1e-9
        assert got["cost"] == pytest.approx(a["cost"], abs=1e-6)  # the formula here is the one the page ranks by
        assert got["cost"] < before["cost"]


def test_polish_refuses_a_district_in_pieces(colorado):
    s = colorado
    torn = finish(s, baselines.rcb_start(s, 0))
    ends = torn[s.links]
    inner = next(u for u in range(s.n) if (ends[(s.links == u).any(axis=1)] == torn[u]).all())
    torn[inner] = (torn[inner] + 1) % s.k
    assert not score(s, torn)["all_whole"]
    with pytest.raises(RuntimeError, match="whole districts"):
        polish(s, [torn], [0])


@pytest.mark.parametrize("name", list(baselines.STARTS))
def test_baselines_repeat_and_differ_between_seeds(colorado, name):
    s, start = colorado, baselines.STARTS[name]
    a, b = start(s, 0), start(s, 1)
    assert np.array_equal(a, start(s, 0))
    assert not same_districts(a, b, s.k)
    assert a.shape == (s.n,) and a.min() >= 0 and a.max() < s.k


def test_runner_goes_on_where_it_stopped(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    args = ["--set", "tuning", "--states", "CO", "--methods", "metis", "--out", "t.csv", "--seeds"]
    run.main(args + ["0-1"])
    first = (tmp_path / "t.csv").read_text()
    monkeypatch.setattr(run, "run_batch", lambda state, start, seeds, real=run.run_batch: seeds == [2] and real(state, start, seeds))
    run.main(args + ["0-2"])  # only the missing seed runs
    both = (tmp_path / "t.csv").read_text()
    assert both.startswith(first)
    rows = list(csv.DictReader(both.splitlines()))
    assert [r["seed"] for r in rows] == ["0", "1", "2"]
    assert {(r["state"], r["method"], r["inputs"]) for r in rows} == {("CO", "metis", "none")}
    assert all(float(r["pol_gap_pct"]) <= 0.1 and r["pol_whole"] == "1" and len(r["commit"]) >= 12 for r in rows)


def test_a_crash_leaves_no_line_and_does_not_stop_the_others(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setitem(run.baselines.STARTS, "metis", lambda state, seed: 1 / 0)
    args = ["--set", "tuning", "--states", "CO", "--methods", "metis,metis-county", "--out", "t.csv", "--seeds", "0"]
    assert run.main(args) == 1
    row, = csv.DictReader((tmp_path / "t.csv").read_text().splitlines())
    assert row["method"] == "metis-county"


def test_the_page_solver_has_lines_of_its_own(tmp_path, monkeypatch, colorado):
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    run.main(["--set", "tuning", "--states", "CO", "--methods", "page", "--out", "t.csv", "--seeds", "0"])
    row, = csv.DictReader((tmp_path / "t.csv").read_text().splitlines())
    direct = engine(colorado, [{"kind": "start", "seed": 1, "nth": 0}])[0]
    assert float(row["pol_cost"]) == pytest.approx(direct["cost"], abs=1e-4)
    assert row["raw_cost"] == row["fin_cost"] == row["des_cost"] == "" and row["method"] == "page"


def test_large_heldout_states_run_the_first_half_of_the_seeds():
    seeds = list(range(8))
    large = [st for st in run.heldout_states() if run.seeds_for(st, seeds, True) == seeds[:4]]
    assert large == ["CA", "FL", "NY", "TX"]
    assert run.seeds_for("OH", seeds, True) == seeds == run.seeds_for("PA", seeds, False)


def test_the_plan_the_runner_and_the_method_list_name_the_same_methods():
    known = run.methods()
    assert set(run.HELDOUT) <= set(known) and len(set(run.HELDOUT)) == len(run.HELDOUT)
    text = (run.HERE / "plan.md").read_text(encoding="utf-8")
    for name in run.HELDOUT:
        method, inputs = name.split("/")
        short = f"`/{inputs}`" if method == "elements-100" else f"`{method}`" if inputs == "none" and method != "cells" else f"`{name}`"
        assert short in text or f"`{name}`" in text, name
    listed = text.split("touched once: ")[1].split(".")[0].replace("\n", " ").split(",")
    assert [s.strip() for s in listed] == run.heldout_states()


def test_heldout_states_need_the_reviewed_plan(tmp_path, monkeypatch):
    held = run.heldout_states()
    assert len(held) == 32 and not set(held) & set(run.TUNING)
    monkeypatch.setattr(run, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(run, "PLAN", tmp_path / "plan.md")
    run.PLAN.write_text("a plan")
    monkeypatch.setattr(run, "run_batch", lambda *a: pytest.fail("a held-out state was run"))
    with pytest.raises(SystemExit, match="need --plan-sha"):
        run.main(["--set", "heldout", "--methods", "metis", "--out", "h.csv"])
    with pytest.raises(SystemExit, match="need --plan-sha"):
        run.main(["--set", "heldout", "--methods", "metis", "--out", "h.csv", "--plan-sha", "0" * 64])
    monkeypatch.setattr(run, "commit_now", lambda strict: "x")
    right = ["--set", "heldout", "--plan-sha", hashlib.sha256(b"a plan").hexdigest()]
    for wrong in (["--seeds", "0-7", "--out", "heldout.csv"], ["--seeds", "0-5", "--out", "again.csv"]):
        with pytest.raises(SystemExit, match="one held-out run"):
            run.main(right + wrong)
    with pytest.raises(SystemExit, match="not in the tuning set"):
        run.main(["--set", "tuning", "--states", held[0], "--methods", "metis", "--out", "h.csv"])
    assert not run.RESULTS.exists()
