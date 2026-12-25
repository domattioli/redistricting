"""Compare the maps: every map and every number of the page is counted again from the data files."""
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
NUMBERS = json.loads((DATA / "compare" / "numbers.json").read_text())
KINDS = ["official", "solver", "short", "county", "quick"]


def same_grouping(a, b):
    return len(set(zip(a, b))) == len(set(a)) == len(set(b))


def test_every_state_with_two_or_more_districts_is_there():
    assert sorted(NUMBERS["states"]) == MANY == sorted(p.stem for p in (DATA / "compare").glob("??.json"))
    assert NUMBERS["columns"] == ["border_km", "counties_split", "moved_pct", "to_middle_km"]


@pytest.mark.parametrize("state", MANY)
def test_numbers_and_maps_are_true(state):
    doc, base = json.loads((DATA / "compare" / f"{state}.json").read_text()), json.loads((DATA / f"{state}.json").read_text())
    pop, at = np.array(base["pop"], float), np.column_stack([base["x"], base["y"]])
    assert doc["k"] == SEATS[state] and list(doc["maps"]) == KINDS == list(NUMBERS["states"][state])
    labels = {name: np.frombuffer(base64.b64decode(text), "u1").astype(int) for name, text in doc["maps"].items()}
    assert same_grouping(labels["official"], base["current"]) and same_grouping(labels["solver"], base["plan"])
    for name, m in labels.items():
        km, split, moved, middle = NUMBERS["states"][state][name]
        r = recount(state, m)
        assert km == pytest.approx(r["border_cut_km"], abs=0.11, rel=1e-3) and split == r["counties_split"]
        if name != "official":
            assert set(r["pieces"]) == {1} and abs(r["worst_deviation_pct"]) <= 0.1005, name
        assert moved == pytest.approx(100 * pop[m != labels["official"]].sum() / pop.sum(), abs=0.06)
        far = 0
        for d in range(doc["k"]):
            on = m == d
            far += (pop[on] * np.hypot(*(at[on] - np.average(at[on], axis=0, weights=pop[on])).T)).sum()
        assert middle == pytest.approx(far / pop.sum(), abs=0.06)


def test_table_plot_and_map(visit):  # noqa: F811
    page = visit("compare/")
    all_states = NUMBERS["states"].values()
    for name in KINDS:
        assert page.inner_text(f"#c-{name}0 b") == f"{round(sum(s[name][0] for s in all_states)):,} km"
        assert page.inner_text(f"#c-{name}1 b") == f"{sum(s[name][1] for s in all_states):,}"
    assert page.locator("#plot circle").count() == 5 and page.is_hidden("#map")
    shorter = sum(s["short"][0] < s["official"][0] for s in all_states)
    page.click("#b-short")
    assert f"Shorter borders in {shorter} of 44 states." in page.inner_text("#say")
    page.select_option("#state", "NE")
    page.wait_for_function("S.state === 'NE' && document.getElementById('loading').hidden")
    assert page.is_visible("#map") and page.is_hidden("#plot") and page.url.endswith("#NE&map=short")
    assert page.inner_text("#c-short0 b") == f"{round(NUMBERS['states']['NE']['short'][0]):,} km"
    assert "Nebraska" in page.get_attribute("#map", "aria-label")
    assert visit("compare/#NM&map=county").evaluate("[S.state, S.pick]") == ["NM", "county"]
    assert visit("compare/#WY&map=x").evaluate("[S.state, S.pick]") == ["", "solver"]
    assert page.problems == []


def test_a_failed_state_leaves_a_true_page(visit):  # noqa: F811
    page = visit("compare/#RI&map=short", before=lambda c: c.route("**/data/OH.json", lambda route: route.abort()))
    lowest = page.evaluate("[...document.querySelectorAll('td.best')].map(e => e.id)")
    for c in range(4):  # a star is for the lowest number itself, not for one that only rounds to it
        column = {name: NUMBERS["states"]["RI"][name][c] for name in KINDS if (name, c) != ("official", 2)}
        assert {i for i in lowest if i.endswith(str(c))} == {f"c-{n}{c}" for n, x in column.items() if x == min(column.values())}
    page.select_option("#state", "OH")
    page.wait_for_function("!document.getElementById('again').hidden")
    assert "Ohio did not load" in page.inner_text("#loadText") and page.input_value("#state") == "RI"


def test_names_in_the_plot_do_not_overlap(visit):  # noqa: F811
    for width in (1360, 390):
        page = visit("compare/", viewport={"width": width, "height": 844})
        boxes = page.evaluate("[...document.querySelectorAll('#plot .name')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        for i, a in enumerate(boxes):
            for b in boxes[:i]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] + 3 or b[3] <= a[1] + 3
        assert page.evaluate("document.documentElement.scrollWidth") <= width
