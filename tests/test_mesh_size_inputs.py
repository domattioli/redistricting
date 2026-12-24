"""Checks of research/mesh_size/inputs/, written by research/mesh_size/build_inputs.py."""
import json
from pathlib import Path

import numpy as np
import pytest

from redistricting.data import STATES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "mesh_size" / "inputs"
UNIT_ARRAYS = ("place", "cousub", "state_line_km", "cz")
EDGE_ARRAYS = ("edge_county", "edge_place", "edge_cousub", "edge_road", "edge_river", "edge_lake")
ABBR = [s.abbr for s in STATES]


def site(abbr):
    return json.loads((ROOT / "site" / "data" / f"{abbr}.json").read_text())


def pairs(abbr):
    return np.array(json.loads((ROOT / "site" / "data" / "graphs" / f"{abbr}.json").read_text())["edges"]).reshape(-1, 2)


def test_all_states_have_a_file():
    assert len(ABBR) == 50
    assert sorted(p.stem for p in OUT.glob("??.npz")) == sorted(ABBR)


@pytest.mark.parametrize("abbr", ABBR)
def test_state_arrays(abbr):
    d, edges = site(abbr), pairs(abbr)
    n, m = d["n"], len(edges)
    with np.load(OUT / f"{abbr}.npz") as z:
        for key in UNIT_ARRAYS:
            assert z[key].shape == (n,), key
        for key in EDGE_ARRAYS:
            assert z[key].shape == (m,) and z[key].dtype == bool, key
        assert np.isfinite(z["state_line_km"]).all() and (z["state_line_km"] >= 0).all()
        i, j = edges.T
        cty = np.array(d["cty"])
        np.testing.assert_array_equal(z["edge_county"], cty[i] != cty[j])
        for name in ("place", "cousub"):
            at = z[name]
            assert at.min() >= -1 and at.max() < len(z[f"{name}_geoid"])
            np.testing.assert_array_equal(z[f"edge_{name}"], at[i] != at[j])


@pytest.mark.parametrize("abbr", ["PA", "WI", "CO", "LA", "MA"])
def test_share_of_people_in_a_place(abbr):
    pop = np.array(site(abbr)["pop"])
    with np.load(OUT / f"{abbr}.npz") as z:
        share = pop[z["place"] >= 0].sum() / pop.sum()
    assert 0.3 <= share <= 1


def test_commuting_flows():
    with np.load(OUT / "commute_county.npz") as z:
        home, work, workers = z["home"], z["work"], z["workers"]
    assert home.shape == work.shape == workers.shape
    assert (workers > 0).all()
    assert (home // 1000 <= 56).all() and (work // 1000 <= 56).all()
    from_allegheny = home == 42003
    assert work[from_allegheny][workers[from_allegheny].argmax()] == 42003


def test_total_size():
    assert sum(p.stat().st_size for p in OUT.iterdir()) < 10e6
