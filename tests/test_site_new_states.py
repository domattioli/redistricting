"""Browser checks of "Re-draw the states" (site/regions/).

Every map read from the page is counted again from the block groups with tests/recount.py, which shares no
code with the page. The numbers a visitor sees must equal that count.
"""
import functools
import json
import re

import numpy as np
import pytest

from recount import kept_people, recount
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


def check_against_recount(page, n):
    """Count the drawn map again and compare every number on the page with it."""
    states = grouping(page)[plan()]
    r = recount("US", states, k=n, country=country())
    assert r["missed_units"] == 0 and r["empty"] == [] and not r["pieces_unknown"]
    assert set(r["pieces"]) == {1}, r["loose_pieces"][:3]
    people = np.array(r["people"])
    assert page.inner_text("#tRatio") == f"{people.max() / people.min():.2f}×" or people.max() > 10 * people.min()
    assert page.inner_text("#tPiece") == f"{n} of {n}"
    listed = [int(t.replace(",", "")) for t in page.locator("#rows td:nth-child(2)").all_inner_texts()]
    assert sorted(listed) == sorted(people.tolist())
    lived = country()["pop"] > 0  # as for split counties, land without people does not count
    held = [len(np.unique(states[lived & (old_state_of_units() == s)])) for s in range(50)]
    if "cut up" in page.inner_text("#tCutName"):
        assert page.inner_text("#tCut") == f"{sum(h > 1 for h in held)} of 50"
        assert page.inner_text("#tCutSub").endswith(f"{max(held)} parts")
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
    page.click("#less")
    page.wait_for_function(IDLE)
    assert page.get_attribute("#sizeEqual", "aria-pressed") == "true", "49 states cannot have today's sizes"
    assert len(set(grouping(page))) == 49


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
    for button in ("#draw", "#draw", "#more", "#more", "#sizeToday", "#sizeEqual", "#less", "#showToday", "#showNew", "#draw"):
        page.click(button, no_wait_after=True)
    page.wait_for_function(IDLE, timeout=60_000)
    n = page.evaluate("S.plan.n")
    assert page.inner_text("#countOut") == str(n)
    check_against_recount(page, n)
    assert page.problems == []


def test_a_drawing_cut_short_by_the_next_one_leaves_no_step_to_undo(visit):  # noqa: F811
    page = visit("regions/#states=20&map=2", **MOVING)
    before = grouping(page)
    for _ in range(3):
        page.click("#more")
        page.wait_for_timeout(150)
    page.wait_for_function(IDLE, timeout=60_000)
    assert page.evaluate("S.plan.n") == 23
    page.click("#undo")
    assert page.inner_text("#countOut") == "20" and np.array_equal(grouping(page), before)
    assert page.is_disabled("#undo")


@pytest.mark.parametrize("bad", ["states=999&map=-4", "states=50&map=x&stop=99999999", "states=7&moves=1.2.3_x_900.2",
                                 "states=7&moves=0.99", "size=today&states=3", "states=", "nothing", "states=5&moves=" + "0.1_" * 3000])
def test_a_broken_link_still_gives_a_valid_page(visit, bad):  # noqa: F811
    page = visit("regions/#" + bad)
    if page.evaluate("S.view") == "new":
        check_against_recount(page, page.evaluate("S.plan.n"))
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


# ---------------------------------------------------------------- official regions, counties, votes


@pytest.mark.parametrize("choice, groups", [("4", REGIONS), ("5", None)], ids=["regions", "divisions"])
def test_official_regions_show_their_own_numbers(visit, choice, groups):  # noqa: F811
    page = visit("regions/")
    people = {s[0]: s[3] for s in stored("borderless.json")["states"]}
    groups = groups or {name: sum(people[s] for s in members.split()) for name, members in DIVISIONS.items()}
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
    for typed, fips in (("Cook, IL", "17031"), ("st. louis city, mo", "29510"), ("Baltimore, MD", "24005")):
        page.fill("#county", typed)
        page.press("#county", "Enter")
        mine = codes == fips
        assert mine.any() and abbr
        held = np.bincount(grouping(page)[plan()[mine]], weights=country()["pop"][mine], minlength=30)
        shown = page.inner_text("#cOut")
        assert shown.startswith("In " + names[held.argmax()])
        assert shown.count("%") == (0 if (held > 0).sum() == 1 else (held > 0).sum())
    page.fill("#county", "Nowhere, ZZ")
    page.press("#county", "Enter")
    assert "No county by that name" in page.inner_text("#cOut")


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
    page.wait_for_function(IDLE)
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
    assert "District of Columbia" in text and "Fair Lines" in text and "Census Bureau" in text
    shown = page.evaluate("document.querySelector('main').innerText")
    assert len(shown.split("Method and sources")[0].split()) < 330, "almost no prose outside the fold"
