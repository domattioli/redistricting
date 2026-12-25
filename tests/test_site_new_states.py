"""Browser checks of "The whole US" (site/regions/).

Every map read from the page is counted again from the block groups with tests/recount.py, which shares no
code with the page. The numbers a visitor sees must equal that count.
"""
import functools
import json
import re

import numpy as np
import pytest

from recount import DATA, components, kept_people, recount
from test_borderless_plan import DIVISIONS, REGIONS, VOTES, counted, country, plan, stored
from test_site_pages import PHONE, chromium, data_url, site_url, visit  # noqa: F401  (fixtures)

IDLE = "S.run === 0"
MOVING = {"reduced_motion": "no-preference"}


def draw(page, button="#draw"):
    page.click(button)
    page.wait_for_function(IDLE, timeout=60_000)


def grouping(page):
    """New state of each of the 435 districts."""
    return np.array(page.evaluate("Array.from(S.map)"))


@functools.lru_cache(maxsize=None)
def old_state_of_units():
    """Position of each block group's state in the list of the page."""
    abbr = [s[0] for s in stored("borderless.json")["states"]]
    return np.array([abbr.index(s) for s in country()["states"]])[country()["state"]]


@functools.lru_cache(maxsize=None)
def land_parts():
    """Part of each block group within its district when only shared land borders count, not the listed water links."""
    borders = country()["borders"]
    return components(len(plan()), borders[plan()[borders[:, 0]] == plan()[borders[:, 1]]])


def own_share(page):
    """Percent of its people that each of today's states keeps on the map in view, in the page's order."""
    order = [country()["states"].index(s[0]) for s in stored("borderless.json")["states"]]
    each = kept_people(np.array(order)[grouping(page)[plan()]], country())[1]
    return np.array(each)[order]


def check_against_recount(page, n):
    """Count the drawn map again and compare every number on the page with it."""
    states = grouping(page)[plan()]
    r = recount("US", states, k=n, country=country())
    assert r["missed_units"] == 0 and r["empty"] == [] and not r["pieces_unknown"]
    assert set(r["pieces"]) == {1}, r["loose_pieces"][:3]
    people = np.array(r["people"])
    ratio = people.max() / people.min()
    assert page.inner_text("#tRatio") == (f"{ratio:.2f}×" if ratio < 10 else f"{ratio:.1f}×")
    assert page.evaluate("G.pieces") == n
    listed = [int(t.replace(",", "")) for t in page.locator("#rows td:nth-child(2)").all_inner_texts()]
    assert sorted(listed) == sorted(people.tolist())
    lived = country()["pop"] > 0  # as for split counties, land without people does not count
    held = [len(np.unique(states[lived & (old_state_of_units() == s)])) for s in range(50)]
    if "cut up" in page.inner_text("#tCutName"):
        assert page.inner_text("#tCut") == f"{sum(h > 1 for h in held)} of 50"
        assert page.inner_text("#tCutSub").endswith(f"{max(held)} parts")
    mixed = [len(np.unique(old_state_of_units()[lived & (states == s)])) for s in range(n)]
    assert page.inner_text("#tPieceSub") == f"from {max(mixed)} old states"
    assert page.inner_text("#tPiece") == page.evaluate("s => G.names[s]", int(np.argmax(mixed)))
    colors, neighbours = page.evaluate("[G.colors, G.next.map(x => [...x])]")
    borders = country()["borders"]
    touch = np.unique(states[borders], axis=0)
    assert all(b in neighbours[a] for a, b in touch.tolist() if a != b)
    assert not any(colors[a] == colors[b] for a in range(n) for b in neighbours[a]), "neighbours have different colours"
    return people


# ---------------------------------------------------------------- one press


def test_one_press_draws_50_equal_states_in_one_piece(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    states = stored("borderless.json")["states"]
    people = [s[3] for s in states]
    assert page.inner_text("#tRatio") == f"{max(people) / min(people):.1f}×"
    assert page.inner_text("#tPieceSub") == "California" and page.inner_text("#tCutSub") == "Wyoming"
    assert page.inner_text("#draw") == "Draw 50 states"
    draw(page)
    sizes = np.bincount(grouping(page), minlength=50)
    assert sorted(sizes) == [8] * 15 + [9] * 35, "whole districts, one more or less"
    people = check_against_recount(page, 50)
    assert people.max() / people.min() < 1.2
    made_of = page.locator("#rows td:nth-child(3)").all_inner_texts()
    assert any(re.search(r", \+\d+\smore$", t) for t in made_of) and not any(re.search(r"\+\d+$", t) for t in made_of)
    names = page.locator("#rows button").all_inner_texts()
    assert len(set(names)) == 50 and "" not in names
    assert page.problems == []


@pytest.mark.parametrize("n, seed", [(2, 1), (4, 1), (9, 3), (12, 2), (37, 1), (60, 5)])
def test_any_number_of_states_is_equal_and_in_one_piece(visit, n, seed):  # noqa: F811
    page = visit(f"regions/#states={n}&size=equal&map={seed}")
    sizes = np.bincount(grouping(page), minlength=n)
    assert sizes.max() - sizes.min() <= 1
    check_against_recount(page, n)
    assert page.problems == []


def test_the_page_says_that_water_links_join_states_and_draws_them(visit):  # noqa: F811
    """On shared land borders alone many states fall apart, so the page must not claim those."""
    page = visit("regions/#states=50&map=1")
    d, us, states = stored("borderless.json"), country(), grouping(page)[plan()]
    borders = us["borders"]
    root = components(len(states), borders[states[borders[:, 0]] == states[borders[:, 1]]])
    on_land = sum(len(np.unique(root[states == s])) == 1 for s in range(50))
    assert on_land == 15
    page.locator("#method").evaluate("e => { e.closest('details').open = true; }")
    text = page.inner_text("#method")
    assert "true" not in text and "true borders" not in page.evaluate("document.documentElement.outerHTML")
    water = plan()[np.unique(np.sort(us["water"], axis=1), axis=0)]
    inside = water[:, 0] == water[:, 1]
    apart = sum(len(np.unique(land_parts()[plan() == k])) > 1 for k in range(435))
    assert f"{inside.sum()} links join shores and islands inside {apart} of the 435 districts" in text
    assert (~inside).sum() == 2 == len(d["water"])
    assert re.search(r"half are under 7 km, the longest is 1,687 km \(Hawaii\)", text)
    # Every line that the data file lists is on the map, as dots.
    drawn = page.get_attribute("#l-sea", "d")
    for _, x, y, u, v in d["links"]["lines"]:
        assert f"M{round(x * 20)} {round(y * 20)}L{round(u * 20)} {round(v * 20)}" in drawn
    assert page.evaluate("getComputedStyle(document.getElementById('l-sea')).strokeDasharray") != "none"


@pytest.mark.parametrize("states, seed", [(50, 1), (50, 2), (60, 3), (12, 4), (4, 5), (2, 6)])
def test_a_new_state_has_a_name_that_is_true(visit, states, seed):  # noqa: F811
    """The old name, a landscape most of which lies here, the old state with a direction, or the largest city or county."""
    page = visit(f"regions/#states={states}&map={seed}")
    d, owner, names = stored("borderless.json"), grouping(page), page.evaluate("G.names")
    assert len(set(names)) == states and all(names)
    old = {s[1]: i for i, s in enumerate(d["states"])}
    lands = {name: [(c[:-3], c[-2:]) for c in at] for name, at in page.evaluate("LANDS.map(([n, at]) => [n, at.map(c => c.join(' '))])")}
    county = {(name, d["states"][s][0]): held for s, name, held in d["counties"]}
    made = np.zeros((states, 50))
    for block, held in enumerate(d["from"]):
        for state, people in zip(held[::2], held[1::2]):
            made[owner[block], state] += people
    kinds = set()
    for s, name in enumerate(names):
        way, _, rest = name.partition(" ")
        if name in old:
            kinds.add("old")
            assert made[s, old[name]] > d["states"][old[name]][3] / 2
            land = {b: d["spot"][b][2] ** 2 for b in np.flatnonzero(owner == s)}
            assert sum(v for b, v in land.items() if d["from"][b][0] == old[name]) >= 0.4 * sum(land.values()), "not on other states' land"
            assert made[s, old[name]] > made[s].sum() / 2
        elif name in lands:
            kinds.add("landscape")
            here = [owner[max(zip(county[c][1::2], county[c][::2]), key=lambda x: x[0])[1]] == s for c in lands[name]]
            assert sum(here) > len(here) / 2, name
        elif way in ("Northern", "Southern", "Eastern", "Western") and rest in old:
            kinds.add("direction")
            assert made[s, old[rest]] > made[s].sum() / 2
            axis, sign = {"Eastern": (0, 1), "Western": (0, -1), "Southern": (1, 1), "Northern": (1, -1)}[way]
            spots = np.array(d["spot"])
            away = [sign * np.average(spots[on][:, axis], weights=spots[on][:, 2] ** 2) for on in
                    (np.flatnonzero((owner == t) & (np.arange(435) < 432)) for t in range(states) if t == s or made[t, old[rest]] > d["states"][old[rest]][3] / 10)]
            mine = np.flatnonzero((owner == s) & (np.arange(435) < 432))
            assert sign * np.average(spots[mine][:, axis], weights=spots[mine][:, 2] ** 2) >= max(away) - 1e-6, f"{name} lies furthest that way"
        else:
            top = max((c for c in d["cities"] if owner[c[3]] == s), key=lambda c: c[2], default=None)
            assert top and name in (top[0], f"{top[0]}, {top[1]}", f"{top[0]} City") or " County, " in name
    assert "landscape" in kinds and (states < 50 or kinds >= {"old", "landscape", "direction"})
    assert not page.problems


def test_no_two_landscapes_share_a_name_and_none_is_a_state(visit):  # noqa: F811
    lands = visit("regions/").evaluate("LANDS.map(l => l[0])")
    assert len(set(lands)) == len(lands) and not set(lands) & {s[1] for s in stored("borderless.json")["states"]}


def test_the_engine_never_leaves_a_state_in_two_pieces(visit):  # noqa: F811
    """All sizes, straight from the engine; the pieces are counted here from the listed borders."""
    page = visit("regions/")
    d = stored("borderless.json")
    links = np.array(d["pair"] + [v for a, b, _ in d["water"] for v in (a, b)]).reshape(-1, 2)
    for n in (2, 3, 5, 8, 13, 21, 29, 34, 44, 50, 55, 60):
        for seed in (11, 12):
            owner = np.array(page.evaluate(
                "([n, seed]) => { let r; const w = Engine.draw(tool, D, Engine.equal(435, n), seed, false,"
                " { steps: 300, tries: 4, polish: true, heat: .4 }); do { r = w.next(); } while (!r.done);"
                " return Array.from(r.value.map); }", [n, seed]))
            assert sorted(np.bincount(owner, minlength=n)) == sorted(435 // n + (i < 435 % n) for i in range(n))
            root = np.arange(435)
            inside = links[owner[links[:, 0]] == owner[links[:, 1]]]
            for _ in range(435):
                low = root.copy()
                np.minimum.at(low, inside[:, 0], root[inside[:, 1]])
                np.minimum.at(low, inside[:, 1], low[inside[:, 0]])
                if np.array_equal(low, root):
                    break
                root = low
            assert len(np.unique(root)) == n, (n, seed)


def test_todays_sizes_keep_seats_and_most_people(visit):  # noqa: F811
    page = visit("regions/")
    draw(page, "#sizeToday")
    d = stored("borderless.json")
    assert np.bincount(grouping(page), minlength=50).tolist() == [s[2] for s in d["states"]]
    check_against_recount(page, 50)
    order = [country()["states"].index(s[0]) for s in d["states"]]
    share, each = kept_people(np.array(order)[grouping(page)[plan()]], country())
    assert min(each) > 25, "no state stands somewhere else than its people"
    assert page.inner_text("#tCut") == f"{share:.1f}%"
    assert share > 80
    assert sorted(page.locator("#rows button").all_inner_texts()) == sorted(s[1] for s in d["states"])
    assert page.inner_text("#draw") == "Draw 50 states", "the main button always draws equal states"
    page.click("#less")
    draw(page)
    assert len(set(grouping(page))) == 49


@pytest.mark.parametrize("seed", [7, 20])
def test_todays_sizes_never_lose_a_state(visit, seed):  # noqa: F811
    """With these two numbers the first search ends with a state that has none of its own people."""
    page = visit(f"regions/#states=50&size=today&map={seed}")
    assert own_share(page).min() > 25
    check_against_recount(page, 50)
    assert sorted(page.locator("#rows button").all_inner_texts()) == sorted(s[1] for s in stored("borderless.json")["states"])


@pytest.mark.parametrize("seed, stop", [(1, 60), (1, 5), (3, 1210), (7, 4195)])
def test_a_stopped_map_names_no_state_after_people_who_live_elsewhere(visit, seed, stop):  # noqa: F811
    page = visit(f"regions/#states=50&size=today&map={seed}&stop={stop}&data={stored('borderless.json')['build']}")
    names, today = page.evaluate("G.names"), [s[1] for s in stored("borderless.json")["states"]]
    share, people = own_share(page), np.array([s[3] for s in stored("borderless.json")["states"]])
    named = np.array([name == old for name, old in zip(names, today)])
    assert (share[named] >= 25).all() and (share[~named] < 25).all() and not named.all()
    assert not set(today) & {n for n, own in zip(names, named) if not own}
    assert len(set(names)) == 50
    kept = (share / 100 * people)[named].sum() / people.sum()
    assert page.inner_text("#tCut") == f"{100 * kept:.1f}%"
    check_against_recount(page, 50)
    assert page.problems == []


def test_todays_sizes_are_not_claimed_after_land_was_added(visit):  # noqa: F811
    page = visit("regions/#states=50&size=today&map=1")
    assert page.inner_text("#say") .startswith("50 states with today’s House seats. 9")
    page.evaluate("""() => { S.sel = D.states.findIndex(s => s[0] === 'WY');
      for (let d = 0; d < 435 && S.plan.moves.length < 3; d++) if (S.map[d] !== S.sel) add(d); }""")
    page.click("#showToday")
    page.click("#showNew")
    assert "House seats" not in page.inner_text("#say") and page.inner_text("#say").startswith("50 states. The biggest has ")
    assert "moves=" in page.url
    page.reload()
    page.wait_for_function("window.__ready === true")
    assert "House seats" not in page.inner_text("#say")


# ---------------------------------------------------------------- while it draws


WATCH = """() => { window.frames_ = []; const land = document.getElementById('newLand');
  const old = S.view === 'new' ? null : D.from.map(f => S.today.colors[f[0]]).map(c => COLORS[c]);
  new MutationObserver(list => frames_.push([performance.now(), list.filter(m => m.target.getAttribute('fill') !==
    (m.oldValue || old && old[m.target.dataset.d])).map(m => +m.target.dataset.d)]))
    .observe(land, { subtree: true, attributes: true, attributeFilter: ['fill'], attributeOldValue: true }); }"""


@pytest.mark.parametrize("button", ["#draw", "#sizeToday"])
def test_colours_change_seldom_while_drawing(visit, button):  # noqa: F811
    """WCAG 2.3.1 allows three flashes a second. A flash is two changes, so at most three changes a second are safe."""
    page = visit("regions/", **MOVING)
    page.evaluate(WATCH)
    draw(page, button)
    frames = page.evaluate("frames_")
    assert len(frames) >= 5, "the visitor sees the map grow"
    for block in range(435):
        times = np.array([at for at, changed in frames if block in changed])
        assert all(((times >= t) & (times < t + 1000)).sum() <= 3 for t in times), block
    share = [len(changed) / 435 for _, changed in frames[1:]]
    if button == "#draw":                                                # five cuts of the country in half come first
        assert max(share[:5]) < 0.75, "about half of the land keeps its colour in a cut"
        share = share[5:]
    assert np.median(share) < 0.3, "most of the land keeps its colour from frame to frame"


def test_old_numbers_are_not_shown_while_drawing(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    page.click("#draw")
    page.wait_for_function("S.map !== null && S.now > 0", timeout=60_000)
    seen = page.evaluate("[S.run !== 0, document.getElementById('rows').checkVisibility({ visibilityProperty: true })]")
    assert seen == [True, False]
    page.wait_for_function(IDLE, timeout=60_000)
    assert page.is_visible("#rows") and page.inner_text("table:has(#rows) thead th:nth-child(3)") == "Made of"


def test_a_link_is_drawn_in_short_slices(visit):  # noqa: F811
    """The page stays alive while it draws the map of a link: a timer keeps running and the words stay."""
    count = """window.beats = 0; setInterval(() => { const e = document.getElementById('loading');
      if (typeof S !== 'undefined' && S.plan && e && !e.hidden && /Loading the map/.test(e.textContent)) beats++; }, 5);"""
    page = visit("regions/#states=50&size=today&map=1", init=count)
    assert page.evaluate("beats") >= 5
    assert page.is_hidden("#loading") and page.is_enabled("#draw")
    check_against_recount(page, 50)


def test_a_second_link_during_the_first_one_wins(visit):  # noqa: F811
    page = visit("regions/#states=50&size=today&map=1", ready="typeof S !== 'undefined' && S.plan !== null")
    page.evaluate("location.hash = 'states=4&map=2'")
    page.wait_for_function("window.__ready === true && S.run === 0 && S.plan.n === 4")
    assert page.is_enabled("#draw") and page.is_hidden("#loading") and "states=4" in page.url
    check_against_recount(page, 4)


def test_the_number_of_states_waits_for_the_draw_button(visit):  # noqa: F811
    page = visit("regions/#states=20&map=1", **MOVING)
    before = grouping(page)
    page.locator("#count").fill("30")
    page.click("#less")
    page.wait_for_timeout(100)
    assert page.evaluate("S.run") == 0 and np.array_equal(grouping(page), before)
    assert page.inner_text("#draw") == "Draw 29 states" and page.inner_text("#countOut") == "29"
    draw(page)
    assert "stop=" not in page.url and "states=29" in page.url
    check_against_recount(page, 29)


# ---------------------------------------------------------------- stop, undo, reload


def test_stop_keeps_a_whole_map_and_reload_brings_it_back(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    page.click("#draw")
    page.wait_for_function("S.map !== null && S.now > 0")
    assert page.inner_text("#draw") == "Stop"
    page.click("#draw")
    page.wait_for_function(IDLE)
    assert "stop=" in page.url and page.inner_text("#say").startswith("Stopped.")
    check_against_recount(page, 50)
    stopped = grouping(page)
    page.reload()
    page.wait_for_function("window.__ready === true")
    assert np.array_equal(grouping(page), stopped)
    assert page.problems == []


def test_undo_and_redo_walk_through_the_maps(visit):  # noqa: F811
    page = visit("regions/")
    draw(page)
    first = grouping(page)
    draw(page)
    second = grouping(page)
    assert not np.array_equal(first, second), "a second press draws another map"
    page.click("#undo")
    assert np.array_equal(grouping(page), first) and "map=1" in page.url
    page.click("#undo")
    assert page.evaluate("S.view") == "today" and "#" not in page.url
    assert page.is_disabled("#undo")
    page.click("#redo")
    page.click("#redo")
    assert np.array_equal(grouping(page), second)
    assert page.is_disabled("#redo")


def test_a_draw_after_undo_gives_a_new_map(visit):  # noqa: F811
    page = visit("regions/")
    draw(page)
    draw(page)
    page.click("#undo")
    page.wait_for_timeout(600)
    draw(page)
    assert "map=3" in page.url


def test_a_double_click_draws(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    page.dblclick("#draw")
    page.wait_for_timeout(200)
    page.wait_for_function(IDLE, timeout=60_000)
    assert page.evaluate("S.view") == "new" and "map=1" in page.url and "stop=" not in page.url


def test_todays_lines_can_be_switched_on_before_the_first_frame(visit):  # noqa: F811
    page = visit("regions/#states=60&map=1", **MOVING)
    page.locator("#count").fill("5")
    page.evaluate("() => { document.getElementById('draw').click(); document.getElementById('oldLines').click(); }")
    page.wait_for_function(IDLE, timeout=60_000)
    check_against_recount(page, 5)
    assert page.problems == []


def test_the_pointer_says_which_state_is_there_today(visit):  # noqa: F811
    """Scottsbluff, Nebraska, lies in a block that is mostly Wyoming and Colorado."""
    page = visit("regions/#states=50&map=1")
    assert page.evaluate("oldAt(D.state_lines.spot[D.states.findIndex(s => s[0] === 'NE')], '')") == "Nebraska"
    said = page.evaluate("D.states.map((s, i) => [s[1], oldAt(D.state_lines.spot[i], '')])")
    assert sum(a == b for a, b in said) >= 48, said


def test_undo_while_drawing_returns_to_the_map_before(visit):  # noqa: F811
    page = visit("regions/#states=20&map=4", **MOVING)
    before = grouping(page)
    page.click("#draw")
    page.wait_for_timeout(300)
    page.click("#undo")
    page.wait_for_timeout(300)
    assert np.array_equal(grouping(page), before)
    assert page.inner_text("#draw") == "Draw 20 again"


def test_fast_presses_leave_one_finished_map(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    for button in ("#draw", "#draw", "#more", "#more", "#sizeToday", "#less", "#showToday", "#showNew", "#draw"):
        page.click(button, no_wait_after=True)
    page.wait_for_function(IDLE, timeout=60_000)
    n = page.evaluate("S.plan.n")
    assert page.inner_text("#countOut") == str(n)
    check_against_recount(page, n)
    assert page.problems == []


def test_a_drawing_cut_short_by_the_next_one_leaves_no_step_to_undo(visit):  # noqa: F811
    page = visit("regions/#states=20&map=2", **MOVING)
    before = grouping(page)
    for button in ("#sizeToday", "#sizeToday", "#sizeToday"):
        page.click(button)
        page.wait_for_timeout(150)
    page.wait_for_function(IDLE, timeout=60_000)
    assert page.evaluate("S.plan.n") == 50
    page.click("#undo")
    assert page.inner_text("#countOut") == "20" and np.array_equal(grouping(page), before)
    assert page.is_disabled("#undo")


@pytest.mark.parametrize("bad, n", [
    ("states=999&map=-4", 50), ("states=50&map=x&stop=99999999", 50), ("states=7&moves=1.2.3_x_900.2", 7), ("states=7&moves=0.99", 7),
    ("size=today&states=3", 50), ("states=", 50), ("nothing", 0), ("size=today", 0), ("states=5&moves=" + "0.1_" * 3000, 5),
    ("states=9&map=2&moves=1.4_9.4", 9)])
def test_a_broken_link_still_gives_a_valid_page_and_says_so(visit, bad, n):  # noqa: F811
    page = visit("regions/#" + bad)
    assert page.evaluate("S.view === 'new' ? S.plan.n : 0") == n
    if n:
        check_against_recount(page, n)
        assert "moves=" not in page.url
        whole = visit(f"regions/#states={n}&size={'today' if 'today' in bad else 'equal'}&map={page.evaluate('S.plan.seed')}")
        assert np.array_equal(grouping(whole), grouping(page)), "the readable part of the link counts"
        assert "not readable" not in whole.inner_text("#say")
    assert page.inner_text("#say").startswith("Part of link not readable.") == (bad != "nothing")
    assert page.problems == []


def test_undo_after_the_arrow_keys_leaves_no_broken_panel(visit):  # noqa: F811
    """The cursor is a block on a new map and a state on today's map; the one must not be taken for the other."""
    page = visit("regions/")
    draw(page)
    for back in ("#undo", "#showToday"):
        page.focus("#map")
        for _ in range(3):
            page.keyboard.press("ArrowRight")
        assert page.evaluate("S.cur") >= 50
        page.click(back)
        page.focus("#map")
        page.keyboard.press("Enter")
        assert page.is_hidden("#pick") and page.problems == []
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Enter")
        assert page.inner_text("#pName") in [s[1] for s in stored("borderless.json")["states"]]
        assert re.fullmatch(r"[\d,]+ people, \d+ House seats?", page.inner_text("#pPeople"))
        page.click("#redo" if back == "#undo" else "#showNew")
    assert page.problems == []


def test_a_link_from_older_map_data_says_so(visit):  # noqa: F811
    page = visit("regions/#states=9&map=2&stop=40&moves=3.1&data=00000000")
    assert "older map data" in page.inner_text("#say")
    check_against_recount(page, 9)


# ---------------------------------------------------------------- change something


def test_land_moves_only_where_both_states_stay_whole(visit):  # noqa: F811
    page = visit("regions/#states=50&map=2")
    before = grouping(page)
    seen = set()
    for district in range(0, 435, 9):
        for state in (int(before[(district + 40) % 435]), int(before[(district + 3) % 435])):
            now = grouping(page)
            page.evaluate("([s, d]) => { S.sel = s; S.take = true; add(d); }", [state, district])
            after = grouping(page)
            word = page.inner_text("#say")
            seen.add(word.split()[0] + (" cut" if "in two" in word else ""))
            if np.array_equal(now, after):
                assert re.search("Already in|does not touch|in two|all .* has left", word), word
            else:
                assert (now != after).sum() == 1 and after[district] == state and "people moved" in word
    assert {"Already", "That", "That cut"} <= seen and "moves=" in page.url
    check_against_recount(page, 50)
    moved = grouping(page)
    page.reload()
    page.wait_for_function("window.__ready === true")
    assert np.array_equal(grouping(page), moved)


def test_a_visitor_adds_land_with_the_mouse(visit):  # noqa: F811
    page = visit("regions/#states=12&map=1")
    page.locator("#rows button").first.click()
    assert page.is_visible("#pick")
    page.click("#take")
    spot = page.evaluate("""() => {
      for (let d = 0; d < 432; d++) {
        if (S.map[d] === S.sel || D.spot[d][2] < 6) continue;
        const own = G.members[S.map[d]].filter(x => x !== d), touch = [...near[d].keys()].some(i => i % 2 === 0 && S.map[near[d][i]] === S.sel);
        if (!touch || !Engine.onePiece(own, S.map.map((s, x) => x === d ? -1 : s), S.map[d], near)) continue;
        const m = document.getElementById('map').getScreenCTM();
        return [D.spot[d][0] * m.a + m.e, D.spot[d][1] * m.d + m.f, d];
      } }""")
    before = grouping(page)
    page.mouse.click(spot[0], spot[1])
    after = grouping(page)
    assert np.flatnonzero(before != after).tolist() == [spot[2]]
    check_against_recount(page, 12)
    page.click("#undo")
    assert np.array_equal(grouping(page), before)


def test_a_visitor_adds_land_by_touch_without_leaving_the_map(visit):  # noqa: F811
    page = visit("regions/#states=9", **PHONE)
    assert page.is_hidden("#take")
    aim = """want => { const m = document.getElementById('map').getScreenCTM();
      for (let d = 0; d < 432; d++) {
        const own = G.members[S.map[d]].filter(x => x !== d), touch = [...near[d].keys()].some(i => i % 2 === 0 && S.map[near[d][i]] === S.sel);
        const free = S.map[d] !== S.sel && touch && Engine.onePiece(own, S.map.map((s, x) => x === d ? -1 : s), S.map[d], near);
        if (D.spot[d][2] > 8 && (want === 'state' ? D.from[d][0] === 12 : free)) return [D.spot[d][0] * m.a + m.e, D.spot[d][1] * m.d + m.f, d];
      } }"""
    page.touchscreen.tap(*page.evaluate(aim, "state")[:2])
    assert page.inner_text("#take") == "Add land"
    words = page.inner_text("#pPeople")
    assert words.endswith(f", {(grouping(page) == page.evaluate('S.sel')).sum()} districts")
    for state in ("Add land", "Done"):
        stage, take = (page.locator(e).bounding_box() for e in ("#stage", "#take"))
        assert page.inner_text("#take") == state and stage["y"] >= 0
        assert take["y"] >= stage["y"] + stage["height"] and take["y"] + take["height"] <= 844, "the map and the button share one screen"
        if state == "Add land":
            page.tap("#take")
    assert page.evaluate("scrollY") == 0 and page.inner_text("#say").startswith("Pick an outlined piece")
    x, y, block = page.evaluate(aim, "land")
    before = grouping(page)
    page.touchscreen.tap(x, y)
    assert np.flatnonzero(before != grouping(page)).tolist() == [block]
    check_against_recount(page, 9)


# ---------------------------------------------------------------- official regions, counties, votes


@pytest.mark.parametrize("choice, groups", [("4", REGIONS), ("5", None)], ids=["regions", "divisions"])
def test_official_regions_show_their_own_numbers(visit, choice, groups):  # noqa: F811
    page = visit("regions/")
    people = {s[0]: s[3] for s in stored("borderless.json")["states"]}
    groups = groups or {name: sum(people[s] for s in members.split()) for name, members in DIVISIONS.items()}
    page.click("#official summary")
    page.select_option("#compare", choice)
    text = page.inner_text("#cmpText")
    assert text.startswith(f"{len(groups)} Census ") and f"{max(groups.values()) / min(groups.values()):.1f}×" in text
    assert page.get_attribute("#l-cmp", "d")
    draw(page, "#cmpDraw")
    check_against_recount(page, len(groups))
    same = int(re.search(r"(\d+)% of people", page.inner_text("#cmpText")).group(1))
    from scipy.optimize import linear_sum_assignment
    column = 4 if choice == "4" else 5
    rows = stored("borderless.json")["states"]
    names = sorted({s[column] for s in rows})
    table = np.zeros((len(names), len(names)))
    old = np.array([names.index(s[column]) for s in rows])[old_state_of_units()]
    np.add.at(table, (grouping(page)[plan()], old), country()["pop"])
    assert same == round(100 * table[linear_sum_assignment(-table)].sum() / table.sum())
    page.select_option("#compare", "")
    assert page.is_hidden("#cmpCard") and page.get_attribute("#l-cmp", "d") == ""


def test_find_a_county_names_the_right_new_state(visit):  # noqa: F811
    page = visit("regions/#states=30&map=1")
    names = page.evaluate("G.names")
    abbr, codes = country()["states"], country()["county"]
    for typed, fips in (("Cook, IL", "17031"), ("st. louis city, mo", "29510"), ("Baltimore (county), MD", "24005"), ("cook county, il", "17031")):
        page.fill("#county", typed)
        page.press("#county", "Enter")
        mine = codes == fips
        assert mine.any() and abbr
        held = np.bincount(grouping(page)[plan()[mine]], weights=country()["pop"][mine], minlength=30)
        shown = page.inner_text("#cOut")
        assert shown.startswith("In " + names[held.argmax()])
        assert shown.count("%") == (0 if (held > 0).sum() == 1 else (held > 0).sum())
    for typed, answer in (("Nowhere, ZZ", "Not found"), ("Washington, D.C.", "not on this map")):
        page.fill("#county", typed)
        page.press("#county", "Enter")
        assert answer in page.inner_text("#cOut")


def test_find_a_state_or_a_city_and_keep_it_in_view(visit):  # noqa: F811
    page = visit("regions/#states=50&map=1")
    d = stored("borderless.json")
    page.fill("#county", "texas")
    page.press("#county", "Enter")
    texas = [s[1] for s in d["states"]].index("Texas")

    def shown():
        lived = old_state_of_units() == texas
        held = np.bincount(grouping(page)[plan()[lived]], weights=country()["pop"][lived], minlength=50)
        text = page.inner_text("#cOut")
        assert text.startswith(f"Texas is now: {page.evaluate('G.names')[held.argmax()]} {round(100 * held.max() / held.sum())}%")
        assert text.count("%") == (held > 0).sum() and page.evaluate("S.sel") == held.argmax()
        assert page.get_attribute("#l-old", "d"), "its old outline is on the map"
    shown()
    draw(page)                                                           # the place stays picked on the next map
    shown()
    page.click("#showToday")
    assert page.inner_text("#pName") == "Texas"
    page.click("#showNew")
    for typed in ("Chicago", "Chicago, IL"):
        page.fill("#county", typed)
        page.press("#county", "Enter")
        block = next(c[3] for c in d["cities"] if c[0] == "Chicago")
        assert page.evaluate("S.sel") == grouping(page)[block]
        assert page.inner_text("#cOut") == f"The center of Chicago is in {page.evaluate('G.names')[grouping(page)[block]]}."
    page.fill("#county", "")
    page.press("#county", "Enter")
    assert page.inner_text("#cOut") == "" and not page.get_attribute("#l-old", "d")
    assert page.problems == []


def test_a_place_typed_while_a_map_is_drawn_is_picked_at_the_end(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    page.click("#draw")
    page.fill("#county", "Texas")
    page.press("#county", "Enter")
    page.wait_for_function(IDLE, timeout=60_000)
    assert page.inner_text("#cOut").startswith("Texas is now: ") and page.get_attribute("#l-old", "d") and page.is_visible("#pick")


def test_the_note_is_true_after_land_was_moved(visit):  # noqa: F811
    page = visit("regions/#states=50&size=today&map=1")
    assert "as many House seats" in page.inner_text("#note")
    page.evaluate("""() => { S.sel = 0; for (let d = 0; d < 435 && !S.plan.moves.length; d++) if (S.map[d] !== 0) add(d); }""")
    assert "House seats" not in page.inner_text("#note") and "You moved land" in page.inner_text("#note")
    assert ": 1 state gets 218, 1 gets 217." in visit("regions/#states=2&map=1").inner_text("#note")


def test_a_picture_of_the_map_can_be_saved(visit, tmp_path):  # noqa: F811
    from PIL import Image
    page = visit("regions/#states=9&map=2")
    with page.expect_download() as got:
        page.click("#save")
    got.value.save_as(tmp_path / "map.png")
    picture = Image.open(tmp_path / "map.png").convert("RGB")
    assert picture.size == (1950, 1330) and got.value.suggested_filename == "new-states-9-map-2.png"
    assert len(picture.getcolors(3_000_000)) > 50, "the map is in it"
    at = page.evaluate("[D.spot[270], COLORS[G.colors[S.map[270]]]]")
    assert page.inner_text("#say") == "Picture saved." and at[1]


def test_votes_are_loaded_only_on_request_and_never_change_the_map(visit):  # noqa: F811
    page = visit("regions/")
    draw(page)
    before = grouping(page)
    assert not any("votes" in u for u in page.urls)
    assert not re.search(r"vote|party|race|pres20", page.evaluate("document.getElementById('engine').textContent")
                         .split("\n", 3)[3], re.I), "the drawing code reads no votes"
    page.click("#votes summary")
    page.wait_for_function("/This map/.test(document.getElementById('vOut').textContent)")
    votes = stored("borderless_votes.json")
    for year in VOTES:
        page.select_option("#year", year)
        d, r = (np.bincount(before, weights=votes["districts"][year][p], minlength=50) for p in "dr")
        assert f"This map: Democratic {(d > r).sum()}, Republican {(d < r).sum()} states." in page.inner_text("#vOut")
        close = (np.abs(d - r) < (d + r) / 100).sum()
        assert f"{close} of them within one point" in page.inner_text("#vOut")
    assert "Never used to draw" in page.inner_text("#votes")
    assert np.array_equal(grouping(page), before)


# ---------------------------------------------------------------- network


def test_a_failed_load_says_so_and_can_be_tried_again(visit):  # noqa: F811
    blocked = []

    def block(context):
        context.route("**/borderless.json", lambda route: route.abort() if not blocked else route.continue_())

    page = visit("regions/", ready="!document.getElementById('again').hidden", before=block)
    assert page.inner_text("#loadText") == "The map did not load."
    assert page.is_disabled("#draw")
    blocked.append("over")
    page.click("#again")
    page.wait_for_function("window.__ready === true")
    draw(page)
    check_against_recount(page, 50)


def test_data_can_come_from_another_address_set_by_the_host_only(visit, data_url):  # noqa: F811
    page = visit("regions/?data-base=https://example.invalid/", init=f"window.REDISTRICTING_DATA_BASE = {json.dumps(data_url)};",
                 ready="window.__ready === true")
    assert [u for u in page.urls if u.endswith("borderless.json")] == [data_url + "/borderless.json"]
    assert not any("example.invalid" in u.split("?")[0] for u in page.urls)


# ---------------------------------------------------------------- keyboard, touch, small screens


def test_the_map_works_from_the_keyboard(visit):  # noqa: F811
    page = visit("regions/#states=20&map=1")
    page.focus("#map")
    page.keyboard.press("ArrowRight")
    where = page.evaluate("S.cur")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("S.cur") != where and page.inner_text("#say")
    page.keyboard.press("Enter")
    assert page.evaluate("S.sel === S.map[S.cur]") and page.is_visible("#pick")
    page.keyboard.press("+")
    assert page.evaluate("V.w") < 975
    page.keyboard.press("-")
    page.keyboard.press("Escape")
    assert page.is_hidden("#pick")
    reached = set()
    for _ in range(4):
        for key in ("ArrowUp", "ArrowRight", "ArrowDown", "ArrowDown", "ArrowLeft"):
            page.keyboard.press(key)
            reached.add(page.evaluate("S.cur"))
    assert len(reached) > 8
    page.focus("#count")
    page.keyboard.press("ArrowRight")
    draw(page)
    assert page.inner_text("#countOut") == "21" and len(set(grouping(page))) == 21


def test_touch_picks_a_state_and_targets_are_large(visit):  # noqa: F811
    page = visit("regions/", **PHONE)
    page.tap("#draw")
    page.wait_for_function(IDLE, timeout=60_000)
    spot = page.evaluate("""() => { const m = document.getElementById('map').getScreenCTM(), d = 0;
      let best = 0; D.spot.forEach((p, i) => { if (i < 432 && p[2] > D.spot[best][2]) best = i; });
      const p = D.spot[best]; return [p[0] * m.a + m.e, p[1] * m.d + m.f, S.map[best]]; }""")
    page.touchscreen.tap(spot[0], spot[1])
    assert page.evaluate("S.sel") == spot[2] and page.is_visible("#pick")
    small = page.evaluate("""() => [...document.querySelectorAll('button, select, input, summary')]
      .filter(e => e.checkVisibility()).map(e => [e.id || e.textContent, (e.type === 'checkbox' ? e.closest('label') : e).getBoundingClientRect()])
      .filter(([, r]) => r.height < 43.5).map(x => x[0])""")
    assert small == []


@pytest.mark.parametrize("width", [280, 320, 390, 768])
def test_no_sideways_scrolling_before_or_after_drawing(visit, width):  # noqa: F811
    page = visit("regions/", viewport={"width": width, "height": 700}, is_mobile=True, has_touch=True)
    for _ in range(2):
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        draw(page)
    box = page.locator("#stage").bounding_box()
    assert box["y"] < 320, "the map starts on the first screen"
    page.click("#votes summary")
    page.locator("#method").evaluate("e => { e.closest('details').open = true; }")
    page.click("#official summary")
    page.select_option("#compare", "5")
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_the_chosen_theme_is_kept(visit):  # noqa: F811
    page = visit("regions/", color_scheme="light")
    page.click("#theme")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.reload()
    page.wait_for_function("window.__ready === true")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"


def test_the_page_says_what_the_numbers_rest_on(visit):  # noqa: F811
    page = visit("regions/")
    page.locator("#method").evaluate("e => { e.closest('details').open = true; }")
    text, people = page.inner_text("#method"), counted()["people"]
    for number in people[432:]:
        assert f"{number:,}" in text
    lower = np.array(people[:432])
    gap = float(re.search(r"within ([\d.]+)%", text).group(1))
    assert abs(gap - 100 * np.abs(lower / lower.mean() - 1).max()) < 0.006
    assert "District of Columbia" in text and "State solver" in text and "Census Bureau" in text
    assert "again and again" in text and "thousands of times" not in text, "two states take 240 steps, not thousands"
    shown = page.evaluate("document.querySelector('main').innerText")
    assert len(shown.split("Method and sources")[0].split()) < 330, "almost no prose outside the fold"


# ---------------------------------------------------------------- four ways to divide the country


def test_numbers_of_the_four_maps_are_true():
    """Districts inside today's states are counted state by state; the lines between the states are the same on both maps."""
    n = stored("us_districts.json")["numbers"]
    seats = {a: s["seats"] for a, s in stored("us.json")["states"].items()}
    km, inside = {}, {}
    for name, field in (("official", "current"), ("solver", "plan")):
        people, split, inside[name] = [], 0, 0.0
        for state, k in seats.items():
            base = stored(f"{state}.json")
            r = recount(state, np.unique(base[field], return_inverse=True)[1] if k > 1 else np.zeros(base["n"], int))
            assert len(r["people"]) == k
            people += list(r["people"])
            split += r["counties_split"]
            inside[name] += r["border_cut_km"]
        assert [n[name]["most_people"], n[name]["least_people"], n[name]["counties_split"]] == [max(people), min(people), split]
        assert n[name]["districts"] == len(people) == 435 and n[name]["over_state_lines"] == 0
        km[name] = n[name]["border_km"]
    assert km["official"] - km["solver"] == pytest.approx(inside["official"] - inside["solver"], abs=2)
    r = recount("US", plan(), k=435, country=country())
    lived = country()["pop"] > 0
    over = sum(len(np.unique(old_state_of_units()[lived & (plan() == d)])) > 1 for d in range(435))
    b = n["borderless"]
    assert [b["most_people"], b["least_people"], b["counties_split"], b["over_state_lines"]] == [max(r["people"]), min(r["people"]), r["counties_split"], over]
    assert b["border_km"] == pytest.approx(r["border_cut_km"], abs=2)


def test_the_four_buttons_show_four_maps(visit):  # noqa: F811
    page = visit("regions/")
    n = stored("us_districts.json")["numbers"]
    assert page.locator("#wayRows tr.hi th").inner_text() == "Today" and page.is_hidden("#oldBox")
    paths = {"today": page.get_attribute("#l-house", "d")}
    for button, view, name in (("#showSolver", "solver", "New districts"), ("#showNone", "across", "Across states")):
        page.click(button)
        assert page.url.endswith("#view=" + view) and page.get_attribute(button, "aria-pressed") == "true"
        assert page.locator("#wayRows tr.hi th").inner_text() == name and page.is_hidden("#draw")
        paths[view] = page.get_attribute("#l-house", "d")
        numbers = n["borderless" if view == "across" else "solver"]
        assert page.inner_text("#tCut") == f"{numbers['counties_split']:,}"
    assert page.evaluate("[G.pieces, new Set(G.names).size]") == [435, 435]
    lit = page.evaluate("ROADS.land.map((p, d) => p.getAttribute('fill') === 'var(--panel-2)' ? -1 : d).filter(d => d >= 0)")
    lived = country()["pop"] > 0
    assert lit == [d for d in range(435) if len(np.unique(old_state_of_units()[lived & (plan() == d)])) > 1]
    assert f"{len(lit)} of 435 do" in page.inner_text("#say") and page.is_checked("#oldLines")
    lines = page.get_attribute("#l-new", "d")
    page.uncheck("#oldLines")  # a country without states
    assert page.url.endswith("#view=none") and page.get_attribute("#l-new", "d") == "" != lines
    assert page.locator("#wayRows tr.hi th").inner_text() == "No states" and "No states" in page.inner_text("#say")
    page.click("#showNew")  # no map yet, so the button draws one
    page.wait_for_function("S.map !== null && " + IDLE, timeout=60_000)
    check_against_recount(page, 50)
    assert "#states=50" in page.url and page.locator("#wayRows tr.hi td").first.inner_text() == page.inner_text("#tRatio")
    assert len({*paths.values()}) == 3 and page.get_attribute("#l-house", "d") == paths["across"]
    page.uncheck("#house")
    assert page.get_attribute("#l-house", "d") == ""
    page.click("#showNone")
    assert page.get_attribute("#l-house", "d") == paths["across"], "without states the districts are the map"
    assert page.problems == []


def test_a_place_and_a_picked_district_without_states(visit):  # noqa: F811
    page = visit("regions/#view=none")
    page.fill("#county", "Chicago")
    page.press("#county", "Enter")
    home = next(c[3] for c in stored("borderless.json")["cities"] if c[0] == "Chicago")
    assert page.evaluate("S.sel") == home and page.is_hidden("#take")
    assert page.inner_text("#cOut") == f"The center of Chicago is in {page.evaluate('G.names')[home]}."
    assert page.evaluate("Math.abs(G.pop[S.sel] - 760000) < 40000")
    assert page.problems == []


def test_a_view_link_during_a_run_ends_the_run(visit):  # noqa: F811
    page = visit("regions/", **MOVING)
    page.click("#draw")
    page.evaluate("location.hash = 'view=solver'")
    page.wait_for_function("S.view === 'solver' && " + IDLE)
    page.wait_for_timeout(1500)
    assert page.evaluate("S.view") == "solver" and page.problems == []
