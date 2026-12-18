"""Tests for the per-state rules table, the rules audit's limit checks and the census-year setting (added 2026-12-18)."""
import numpy as np
import pytest

from redistricting_addons import audit_rules, census_year, state_rules
from redistricting_addons.legislative import NESTED_HOUSE, NESTED_SPLIT


def test_fifty_states_complete():
    assert len(state_rules.RULES) == 50
    for st in state_rules.RULES:
        r = state_rules.rules(st)
        assert set(state_rules.FIELDS) <= set(r)
        lim = r["legislative_limits"]
        assert lim.get("binding") and any(k in lim for k in ("max_abs_pct", "max_range_pct", "mean_abs_pct"))


def test_nesting_matches_pipeline():
    for st, n in NESTED_SPLIT.items():
        assert state_rules.rules(st)["nesting"] == n
    for st in NESTED_HOUSE:
        assert str(state_rules.rules(st)["nesting"]).startswith("same")


def test_at_large_has_no_congress_target():
    for st in state_rules.AT_LARGE:
        assert state_rules.rules(st)["congress_target_range_persons"] is None
    assert state_rules.rules("PA")["congress_target_range_persons"] == 1


def test_deviations_and_limits():
    pop = np.array([100, 100, 104, 96], float)
    dev = audit_rules.deviations(pop, np.array([0, 1, 2, 3]), 4)
    assert dev["max_abs_pct"] == 4 and dev["range_pct"] == 8 and dev["mean_abs_pct"] == 2
    iowa = state_rules.rules("IA")["legislative_limits"]  # mean <= 1%, range <= 5%
    broke = {b[0] for b in audit_rules.check_limits(dev, iowa, "house")}
    assert broke == {"max_range_pct", "mean_abs_pct"}
    ga = state_rules.rules("GA")["legislative_limits"]  # Senate 1%, House 1.5%, guideline only
    assert all(not h for *_, h in audit_rules.check_limits(dev, ga, "senate"))
    assert audit_rules.check_limits(dev, state_rules.rules("NJ")["legislative_limits"], "house") == []


def test_census_year_default_and_guard(monkeypatch):
    monkeypatch.delenv("REDISTRICTING_CENSUS_YEAR", raising=False)
    assert census_year.year() == 2020
    assert census_year.fmt("blocks", fips="44")[1] == "tl_2020_44_tabblock20"
    monkeypatch.setenv("REDISTRICTING_CENSUS_YEAR", "2030")
    with pytest.raises(RuntimeError):
        census_year.src("cenpop")
    monkeypatch.setenv("REDISTRICTING_ALLOW_UNCONFIRMED", "1")
    assert census_year.src("blocks")["pop_field"] == "POP30"
    monkeypatch.setenv("REDISTRICTING_CENSUS_YEAR", "2010")
    with pytest.raises(ValueError):
        census_year.year()
