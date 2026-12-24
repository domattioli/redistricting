"""The shared part of the mesh size study: reading, finishing and scoring a state."""
import dataclasses
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recount import recount  # noqa: E402

from redistricting.solver import rcb  # noqa: E402
from research.mesh_size.common import finish, load, score  # noqa: E402

TUNING = ["PA", "WI", "CO", "LA", "MA"]


def stored(st):
    return np.array(json.loads((ROOT / "site" / "data" / f"{st}.json").read_text(encoding="utf-8"))["plan"])


def assert_same(ours, theirs):
    assert ours["pieces"] == theirs["pieces"]
    assert ours["all_whole"] == theirs["all_in_one_piece"]
    assert ours["counties_split"] == theirs["counties_split"]
    assert ours["county_extra_parts"] == theirs["county_splits_extra"]
    assert ours["worst_deviation_pct"] == pytest.approx(theirs["worst_deviation_pct"], abs=1e-9)
    assert ours["polsby_popper_mean"] == pytest.approx(theirs["mean_polsby_popper"], abs=1e-9)
    assert ours["polsby_popper_min"] == pytest.approx(min(v for v in theirs["polsby_popper"] if v is not None), abs=1e-9)
    assert ours["border_km"] == pytest.approx(theirs["border_cut_km"], abs=1e-6)


@pytest.mark.parametrize("st", TUNING)
def test_score_agrees_with_the_recount_on_the_stored_plan_and_on_a_rough_one(st):
    s = load(st)
    assert_same(score(s, stored(st)), recount(st, stored(st)))
    # a cut by coordinates is neither whole nor equal, so the bad cases are compared too
    rough = rcb(s.xy_km, np.ones(s.n), s.k)
    assert_same(score(s, rough), recount(st, rough))
    # an empty district and districts in many pieces
    rough = np.random.default_rng(0).integers(0, s.k - 1, s.n)
    ours = score(s, rough)
    assert ours["pieces"][-1] == 0 and not ours["all_whole"]
    assert_same(ours, recount(st, rough))


def test_a_state_carries_no_votes_and_no_districts():
    s = load("CO")
    names = {f.name for f in dataclasses.fields(s)}
    assert not names & {"elections", "plan", "current", "raw"}
    assert s.pop.shape == (s.n,) and s.xy_km.shape == (s.n, 2) and s.k == 8
    assert (s.edges[:, 0] < s.edges[:, 1]).all() and len(s.border_km) == len(s.edges)


def test_finish_makes_any_start_whole_and_equal():
    s = load("CO")
    for start in (rcb(s.xy_km, np.ones(s.n), s.k), np.zeros(s.n, int)):
        before = start.copy()
        done = finish(s, start, seed=0)
        assert np.array_equal(start, before)
        got = score(s, done)
        assert got["all_whole"]
        assert got["worst_deviation_pct"] <= 0.1 + 1e-9
        assert np.array_equal(done, finish(s, start, seed=1))


def test_labels_that_are_not_a_plan_are_refused():
    s = load("CO")
    for bad in (np.zeros(s.n - 1, int), np.full(s.n, s.k), np.full(s.n, -1), np.full(s.n, 0.5)):
        with pytest.raises(ValueError):
            score(s, bad)
