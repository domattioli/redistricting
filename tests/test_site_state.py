"""One state, many maps: every map and number is counted again from the data files, and STAPLE is checked against mapstaple."""
import base64
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from mapstaple import core
from recount import recount
from test_site_pages import chromium, site_url, visit  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
SEATS = {a: s["seats"] for a, s in json.loads((DATA / "us.json").read_text())["states"].items()}
MANY = sorted(a for a, seats in SEATS.items() if seats > 1)
NUMBERS = json.loads((DATA / "maps" / "numbers.json").read_text())
KINDS = ["official", "solver", "short", "county", "cuts", "mesh", "mix"]
DONE = "!S.job && document.getElementById('loading').hidden"


def same_grouping(a, b):
    return len(set(zip(a, b))) == len(set(a)) == len(set(b))


def base(state):
    return json.loads((DATA / f"{state}.json").read_text())


def stored(state):
    doc, mesh = (json.loads((DATA / f / f"{state}.json").read_text()) for f in ("maps", "mesh"))
    assert doc["k"] == mesh["k"] == SEATS[state] and set(mesh["kinds"]) == {"30c"}
    out = {name: np.frombuffer(base64.b64decode(text), "u1").astype(int) for name, text in doc["maps"].items()}
    end = np.frombuffer(base64.b64decode(mesh["kinds"]["30c"]["done"]), "u1").astype(int)
    assert same_grouping(out["mesh"], end), "the picture of the steps must end in the map of the table"
    return out, mesh["kinds"]["30c"]


def node(state, jobs):
    run = subprocess.run(["node", str(ROOT / "scripts" / "combine_maps.js")], input=json.dumps({"state": state, "jobs": jobs}),
                         capture_output=True, text=True, check=True, timeout=300)
    return json.loads(run.stdout)


def legal(state, labels):
    r = recount(state, labels)
    assert set(r["pieces"]) == {1} and r["empty"] == [] and abs(r["worst_deviation_pct"]) <= 0.1005
    return r


def test_every_state_with_two_or_more_districts_is_there():
    assert sorted(NUMBERS["states"]) == MANY
    for folder in ("maps", "mesh"):
        assert sorted(p.stem for p in (DATA / folder).glob("??.json")) == MANY
    assert NUMBERS["columns"] == ["border_km", "counties_split", "moved_pct"]


@pytest.mark.parametrize("state", MANY)
def test_numbers_and_maps_are_true(state):
    (maps, mesh), b = stored(state), base(state)
    pop = np.array(b["pop"], float)
    assert set(maps) == set(KINDS) == set(NUMBERS["states"][state])
    assert same_grouping(maps["official"], b["current"]) and same_grouping(maps["solver"], b["plan"])
    for name, m in maps.items():
        km, split, moved = NUMBERS["states"][state][name]
        r = recount(state, m) if name == "official" else legal(state, m)
        assert km == pytest.approx(r["border_cut_km"], abs=0.11, rel=1e-3) and split == r["counties_split"], name
        now = core.align(m, maps["official"], pop, SEATS[state])
        assert moved == pytest.approx(100 * pop[now != maps["official"]].sum() / pop.sum(), abs=0.06), name
    block = np.frombuffer(base64.b64decode(mesh["block"]), "<u2")
    assert set(block) == set(range(mesh["blocks"])) and len(mesh["first"]) == mesh["blocks"]
    assert len(set(zip(block, b["cty"]))) == mesh["blocks"], "a block crosses a county line"


@pytest.mark.parametrize("state", ["PA", "NH", "IA", "MD"])
def test_staple_on_the_page_is_the_staple_of_this_repository(state):
    maps, _ = stored(state)
    pop, used = np.array(base(state)["pop"], float), [maps[m] for m in ("solver", "short", "county", "cuts", "mesh")]
    ours = node(state, [{"kind": "mix", "maps": [m.tolist() for m in used]}])[0]
    theirs = core.fuse(np.array(used), SEATS[state], pop)
    lived = pop > 0
    assert same_grouping(np.array(ours["guess"])[lived], np.asarray(theirs.res.labels)[lived])
    legal(state, np.array(ours["labels"]))


def test_what_the_page_says_about_all_states_is_true():
    km = {m: sum(s[m][0] for s in NUMBERS["states"].values()) for m in KINDS}
    assert max(km["solver"], km["short"], km["mesh"]) < km["mix"] < min(km["county"], km["cuts"])


def test_first_view_one_map_and_all_states(visit):  # noqa: F811
    page = visit("state/")
    assert page.evaluate("[S.state, S.pick, S.show]") == ["PA", "mix", "all"]
    assert page.locator("#grid button").count() == 7
    page.click("#b-short")
    assert page.is_visible("#map") and page.is_hidden("#grid")
    for c, x in enumerate(NUMBERS["states"]["PA"]["short"][:2]):
        assert page.inner_text(f"#c-short{c} b") == (f"{round(x):,} km" if c == 0 else str(x))
    page.select_option("#state", "")
    page.wait_for_function("S.state === ''")
    states = NUMBERS["states"].values()
    for name in KINDS:
        assert page.inner_text(f"#c-{name}0 b") == ("–" if name == "mesh" else f"{(sum(round(10 * s[name][0]) for s in states) + 5) // 10:,} km")   # tenths, halves up: a float sum can land under .5
    assert page.locator("#plot circle").count() == 6
    page.select_option("#state", "NE")
    page.wait_for_function("S.state === 'NE' && " + DONE)
    assert page.url.endswith("#NE&map=short") and "Nebraska" in page.get_attribute("#map", "aria-label")
    assert page.problems == []


def test_a_live_run_gives_a_legal_map_and_true_numbers(visit):  # noqa: F811
    page = visit("state/#NH&map=solver")
    for name in ("solver", "short", "county", "cuts"):
        page.click("#b-" + name)
        page.click("#go")
        page.wait_for_function(f"S.mine.{name} && " + DONE, timeout=60_000)
        r = legal("NH", np.array(page.evaluate(f"Array.from(S.lab.{name})")))
        assert page.inner_text(f"#c-{name}0 b") == f"{round(r['border_cut_km']):,} km"
        assert page.inner_text(f"#c-{name}1 b") == str(r["counties_split"])
    page.click("#back")
    page.wait_for_function(DONE)
    assert page.evaluate("Array.from(S.lab.solver)") == stored("NH")[0]["solver"].tolist()
    assert page.problems == []


def test_ticking_maps_combines_them_again(visit):  # noqa: F811
    page = visit("state/#NE&map=mix")
    first = page.evaluate("Array.from(S.lab.mix)")
    for name in ("cuts", "mesh", "county"):
        page.uncheck("#x-" + name)
        page.wait_for_function(DONE, timeout=60_000)
    assert page.evaluate("S.mix") == ["solver", "short"] and page.is_disabled("#x-solver") and page.is_disabled("#x-short")
    legal("NE", np.array(page.evaluate("Array.from(S.lab.mix)")))
    assert "mix=solver.short" in page.url
    again = visit("state/" + page.url[page.url.index("#"):])
    again.wait_for_function(DONE, timeout=60_000)
    assert again.evaluate("Array.from(S.lab.mix)") == page.evaluate("Array.from(S.lab.mix)")
    for name in ("cuts", "mesh", "county"):
        page.check("#x-" + name)
        page.wait_for_function(DONE, timeout=60_000)
    assert page.evaluate("Array.from(S.lab.mix)") == first
    assert page.problems == again.problems == []


def test_steps_of_the_mix_and_of_the_mesh_can_be_watched_and_stopped(visit):  # noqa: F811
    page = visit("state/#NE&map=mix", reduced_motion="no-preference")
    page.click("#go")
    page.wait_for_function("S.job && S.job.lab")
    assert "guess of STAPLE" in page.inner_text("#say")
    page.wait_for_function(DONE, timeout=60_000)
    page.click("#b-mesh")
    page.click("#go")
    page.wait_for_function("S.job && S.job.blocks")
    page.click("#go")
    assert page.evaluate("S.job") is None and same_grouping(page.evaluate("Array.from(S.lab.mesh)"), stored("NE")[0]["mesh"])
    assert page.problems == []


def test_where_they_agree_counts_people(visit):  # noqa: F811
    page = visit("state/#NE&map=mix&view=agree")
    maps, _ = stored("NE")
    pop = np.array(base("NE")["pop"], float)
    used = [core.align(maps[m], maps["official"], pop, SEATS["NE"]) for m in ("solver", "short", "county", "cuts", "mesh")]
    share = 100 * pop[np.all(np.array(used) == used[0], axis=0)].sum() / pop.sum()
    said = int(page.inner_text("#under").split("% of people")[0].split()[-1])
    assert abs(said - share) <= 1, "the page numbers the districts by the combined map or by the official one"


def test_links_that_make_no_sense_open_a_working_page(visit):  # noqa: F811
    assert visit("state/#NM&map=county").evaluate("[S.state, S.pick]") == ["NM", "county"]
    page = visit("state/#WY&map=x&view=y&mix=solver.z")
    assert page.evaluate("S.state") in ("", "PA") and page.evaluate("S.mix.length") >= 2 and page.problems == []


def test_a_failed_state_leaves_a_true_page(visit):  # noqa: F811
    page = visit("state/#RI&map=short", before=lambda c: c.route("**/data/OH.json", lambda route: route.abort()))
    lowest = page.evaluate("[...document.querySelectorAll('td.best')].map(e => e.id)")
    for c in range(3):  # a star is for the lowest number itself, not for one that only rounds to it
        column = {n: page.evaluate(f"S.num.{n}[{c}]") for n in KINDS if n != "official"}
        assert {i for i in lowest if i.endswith(str(c))} <= {f"c-{n}{c}" for n, x in column.items() if x == min(column.values())}
    page.select_option("#state", "OH")
    page.wait_for_function("!document.getElementById('again').hidden")
    assert "Ohio did not load" in page.inner_text("#loadText") and page.input_value("#state") == "RI"


def test_a_failed_run_says_so_and_can_be_repeated(visit):  # noqa: F811
    down = [True]
    page = visit("state/#NH&map=short", before=lambda c: c.route("**/data/graphs/NH.json", lambda route: route.abort() if down[0] else route.continue_()))
    page.click("#go")
    page.wait_for_function("document.getElementById('say').textContent.includes('did not work')")
    down[0] = False
    page.click("#go")
    page.wait_for_function("S.mine.short && " + DONE, timeout=60_000)


def test_names_in_the_plot_do_not_overlap(visit):  # noqa: F811
    for width in (1360, 390):
        page = visit("state/", viewport={"width": width, "height": 844})
        page.select_option("#state", "")
        page.wait_for_function("S.state === ''")
        boxes = page.evaluate("[...document.querySelectorAll('#plot .name')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        assert len(boxes) == 6
        for i, a in enumerate(boxes):
            for b in boxes[:i]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] + 3 or b[3] <= a[1] + 3
        assert page.evaluate("document.documentElement.scrollWidth") <= width
