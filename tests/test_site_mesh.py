"""Mesh to map: the shipped maps are counted again from the data files, and the page shows what they hold."""
import base64
import json
from pathlib import Path

import numpy as np
import pytest

from recount import recount
from test_site_pages import chromium, site_url, visit  # noqa: F401  (fixtures)

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
SEATS = {a: s["seats"] for a, s in json.loads((DATA / "us.json").read_text())["states"].items()}
MANY = sorted(a for a, seats in SEATS.items() if seats > 1)


def unpack(text, kind):
    return np.frombuffer(base64.b64decode(text), kind).astype(int)


def test_every_state_with_two_or_more_districts_has_its_maps():
    assert sorted(p.stem for p in (DATA / "mesh").glob("*.json")) == MANY


@pytest.mark.parametrize("state", MANY)
def test_maps_are_what_the_page_says(state):
    mesh, base = (json.loads((DATA / f / f"{state}.json").read_text()) for f in ("mesh", ""))
    county, pop = np.array(base["cty"]), np.array(base["pop"])
    assert mesh["k"] == SEATS[state] and set(mesh["kinds"]) == {"30c", "30", "100c", "100"}
    for name, m in mesh["kinds"].items():
        block, done = unpack(m["block"], "<u2"), unpack(m["done"], "u1")
        assert len(block) == len(done) == base["n"]
        assert set(block) == set(range(m["blocks"])) and len(m["first"]) == m["blocks"]
        if name.endswith("c"):
            assert len(set(zip(block, county))) == m["blocks"], f"{name}: a block crosses a county line"
        first = np.array(m["first"])[block]
        r = recount(state, done)
        assert all(p == 1 for p in r["pieces"]), f"{name}: a finished district is in several pieces"
        assert abs(r["worst_deviation_pct"]) <= 0.1005
        assert r["counties_split"] == m["done_numbers"]["split"]
        r1 = recount(state, first)
        assert m["first_numbers"]["split"] == r1["counties_split"]
        assert m["first_numbers"]["gap"] == pytest.approx(abs(r1["worst_deviation_pct"]), abs=0.006)
        assert m["first_numbers"]["whole"] == all(p == 1 for p in r1["pieces"])
        assert m["moved"] == pytest.approx(100 * pop[first != done].sum() / pop.sum(), abs=0.06)


def test_steps_meshes_and_links(visit):  # noqa: F811
    page = visit("mesh/#NE")
    kinds = json.loads((DATA / "mesh" / "NE.json").read_text())["kinds"]
    assert page.inner_text("#v0") == str(kinds["30c"]["blocks"])
    page.click("#s2")
    page.wait_for_function("S.step === 2")
    assert page.inner_text("#v3") == str(kinds["30c"]["done_numbers"]["split"])
    assert page.evaluate("Array.from(S.lab[2])") == unpack(kinds["30c"]["done"], "u1").tolist()
    page.click("#b100")
    page.uncheck("#keep")
    assert page.evaluate("location.hash") == "#NE&blocks=100&cross=1&step=3"
    assert page.evaluate("Array.from(S.lab[0])") == unpack(kinds["100"]["block"], "<u2").tolist()
    page.click("#play")
    page.wait_for_function("S.step === 2 && S.timer === 0", timeout=10_000)
    page.select_option("#state", "NM")
    page.wait_for_function("S.abbr === 'NM' && document.getElementById('loading').hidden")
    assert "New Mexico" in page.get_attribute("#map", "aria-label")
    assert page.problems == []


def test_an_unknown_state_or_one_with_a_single_district_opens_pennsylvania(visit):  # noqa: F811
    for link in ("mesh/#WY", "mesh/#XX&step=9"):
        assert visit(link).evaluate("S.abbr") == "PA"
