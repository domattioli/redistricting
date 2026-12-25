"""The state page (site/fair-lines/) as a visitor uses it: Stop, Undo, reload, links, a bad network, touch and keyboard.

Every number on the scorecard is compared with tests/recount.py, which counts from the data files and shares no code
with the page."""
import base64
import functools
import http.server
import json
import os
import re
import threading
from pathlib import Path

import numpy as np
import pytest
from recount import read, read_national_borders, recount

SITE = Path(__file__).resolve().parents[1] / "site"
PHONE = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
LOADED = "document.getElementById('loading').hidden && !document.getElementById('btnGen').disabled"
IDLE = "!document.getElementById('btnGen').textContent.includes('Stop')"
COUNTRY, OFFICIAL = {}, {}


@pytest.fixture(scope="module")
def site():
    """(browser, address of site/). A missing browser is a failure, not a skip."""
    from playwright.sync_api import sync_playwright

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    usual = "/opt/pw-browsers/chromium"
    executable = os.environ.get("PW_CHROMIUM") or (usual if os.path.exists(usual) else None)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable)
        yield browser, f"http://127.0.0.1:{server.server_address[1]}/fair-lines/"
        browser.close()
    server.shutdown()


@pytest.fixture
def visit(site):
    """visit(hash, **context options) opens the page in its own storage. An error on the page fails the test."""
    browser, url = site
    contexts, errors = [], []

    def open_page(where, context=None, wait=True, before=None, **options):
        if context is None:
            context = browser.new_context(**{"viewport": {"width": 1280, "height": 900}, **options})
            contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        if before:
            before(page)
        page.goto(url + where)
        if wait:
            page.wait_for_function(LOADED)
        return page

    yield open_page
    for context in contexts:
        context.close()
    assert errors == []


def shown(page):
    return page.evaluate("onScreen.state()")


def number(text):
    return float(re.sub(r"[^0-9.]", "", text))


def assert_column_is_true(page, column, real):
    """One column of the scorecard, "kv" (this map) or "off" (the official one), against a recount."""
    assert number(page.text_content(f"#{column}Dev").split("%")[0]) == pytest.approx(real["worst_deviation_pct"], abs=0.0051)
    assert number(page.text_content(f"#{column}Cut").replace("km", "")) == pytest.approx(real["border_cut_km"], abs=0.51)
    assert number(page.text_content(f"#{column}PP")) == pytest.approx(real["mean_polsby_popper"], abs=0.0051)
    assert int(page.text_content(f"#{column}Cty")) == real["counties_split"]


def official(state):
    """The recount of the official map of a state."""
    if state not in OFFICIAL:
        COUNTRY.setdefault(state, read(state))
        data = COUNTRY[state]["raw"]
        OFFICIAL[state] = recount(state, data["current"], k=data["seats"], country=COUNTRY[state])
    return OFFICIAL[state]


def assert_scorecard_is_true(page):
    """Both columns of the scorecard against an independent recount of the maps. Returns the recount of the map on screen."""
    here = shown(page)
    state = here["state"]
    COUNTRY.setdefault(state, read(state))
    real = recount(state, here["labels"], k=here["k"], country=COUNTRY[state])
    assert page.text_content("#kOut").split()[0] == str(here["k"])
    assert_column_is_true(page, "kv", real)
    if here["k"] == COUNTRY[state]["seats"]:
        assert_column_is_true(page, "off", official(state))
    else:  # nothing to compare with
        assert [page.text_content("#off" + row) for row in ("Dev", "Cut", "PP", "Cty")] == ["–"] * 4
    assert page.text_content("#offContig") == "–"
    claim = page.text_content("#kvContig")
    assert claim == ("–" if here["kind"] in ("official", "edited") else "yes" if real["all_in_one_piece"] else "no")
    return real


HOLD = """when => {       // the solver waits at the first step for which `when` is true, until window.go is set
    const solve = DistrictEngine.solve, stop = eval(when);
    DistrictEngine.solve = function* (...a) { let n = 0; for (const s of solve.apply(this, a)) { yield s;
      if (!s.partial && !window.go && stop(s, ++n)) { window.held = true; while (!window.go) yield { partial: true }; } } }; }"""


def hold(page, when):
    """Start a solve and stop the clock of the solver at a chosen step."""
    page.evaluate(HOLD, when)
    page.click("#btnGen")
    page.wait_for_function("window.held === true", timeout=90_000)
    page.wait_for_timeout(600)  # a second press within half a second counts as a double press


def paint(page):
    """One stroke with the mouse across the middle of the map."""
    page.click("#btnPaint")
    box = stage_box(page)
    page.mouse.move(box["x"] + box["width"] * 0.35, box["y"] + box["height"] * 0.4)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.5, steps=8)
    page.mouse.up()


def solve(page, clock=5):
    """Press the button with a fixed clock, which gives the start of the solver, so a test run can be repeated."""
    page.evaluate("clock => { Date.now = () => clock; }", clock)
    page.click("#btnGen")
    page.wait_for_function(IDLE, timeout=90_000)


# ---------------------------------------------------------------- Stop


@pytest.mark.parametrize("button, seats", [("#kPlus", 9), ("#kMinus", 7)])
def test_stop_before_the_first_frame_of_a_seat_change_scores_the_new_seats(visit, button, seats):
    """The map with the new number of seats is on screen at once, so Stop never leaves old labels with new seats."""
    page = visit("#CO")
    page.evaluate("""id => { document.querySelector(id).click(); document.getElementById('btnGen').click(); }""", button)
    here = shown(page)
    assert here["k"] == seats and set(here["labels"]) == set(range(seats))
    real = assert_scorecard_is_true(page)
    assert real["all_in_one_piece"] and real["empty"] == []
    assert page.text_content("#mapState") == "stopped early"


def test_stop_during_the_first_start_leaves_whole_districts(visit):
    """Early maps of a solve have districts in several pieces. Stop must repair the one on screen before it is scored."""
    page = visit("#MI")
    hold(page, "s => !s.stats.allContiguous")
    assert page.text_content("#kvContig") == "no"
    page.click("#btnGen")
    assert page.text_content("#mapState") == "stopped early"
    real = assert_scorecard_is_true(page)
    assert real["all_in_one_piece"] and real["empty"] == []


def test_a_stopped_map_says_that_it_has_no_link(visit):
    """Stop after the first finished start keeps that map. The solver cannot draw it again from a link, and nobody changed it."""
    page = visit("#CO", permissions=["clipboard-read", "clipboard-write"])
    hold(page, "s => s.best")
    page.click("#btnGen")
    assert shown(page)["kind"] == "fresh"
    assert_scorecard_is_true(page)
    page.click("#btnLink")
    page.wait_for_function("document.getElementById('shareNote').textContent !== ''")
    assert page.text_content("#shareNote") == "Link to Colorado copied. This map has no link of its own, because it was stopped."
    assert page.evaluate("navigator.clipboard.readText()").endswith("/fair-lines/#CO")


def test_a_double_press_does_not_cancel_the_solve(visit):
    page = visit("#OH")
    before, undo = page.locator("#btnGen").bounding_box(), page.locator("#btnUndo").bounding_box()
    page.evaluate(HOLD, "(s, n) => n > 5")
    middle = before["x"] + before["width"] / 2, before["y"] + before["height"] / 2
    page.mouse.click(*middle)
    page.wait_for_timeout(200)
    page.mouse.click(*middle)
    assert "Stop" in page.text_content("#btnGen")
    assert page.locator("#btnGen").bounding_box() == before and page.locator("#btnUndo").bounding_box() == undo
    page.wait_for_timeout(600)
    page.mouse.click(*middle)  # a later press does stop
    assert page.evaluate(IDLE) and shown(page)["kind"] == "stopped"


def test_more_starts_never_give_a_worse_map(visit):
    """A solve makes several maps and must return the best, not the last: with one more start, the cost cannot go up."""
    page = visit("#NV")
    costs = page.evaluate("""async () => {
        const load = async (path) => (await fetch('../data/' + path)).json(), d = await load('NV.json'), k = 4, out = [];
        const prep = DistrictEngine.prepare(d, await load('graphs/NV.json'), await load('shapes/NV.json')), km = DistrictEngine.countyKm(prep, k);
        for (const seed of [1, 2, 3, 4]) { const row = []; out.push(row);
          for (const starts of [1, 2, 3, 4, 5]) { let last; for (const s of DistrictEngine.solve(prep, k, { seed, starts, maxStarts: starts, budgetMs: 1e9 })) last = s;
            const st = DistrictEngine.stats(prep, last.labels, k); row.push([st.allContiguous && st.maxAbsDevPct < 0.15, st.cutKm + km * st.countiesSplit]); } }
        return out; }""")
    for row in costs:
        assert all(good for good, _ in row)
        assert [c for _, c in row] == sorted((c for _, c in row), reverse=True), row
    assert any(row[0][1] > row[-1][1] for row in costs)  # the later starts do find better maps


# ---------------------------------------------------------------- Undo, reload, links


def test_undo_goes_back_one_step_at_a_time(visit):
    page = visit("#CO")
    first = shown(page)
    assert page.is_disabled("#btnUndo")
    solve(page)
    second = shown(page)
    assert second["kind"] == "fresh" and second["labels"] != first["labels"]
    page.click("#kPlus")
    page.wait_for_function(IDLE, timeout=90_000)
    assert shown(page)["k"] == 9
    page.click("#btnUndo")
    assert shown(page) == second
    page.keyboard.press("Control+z")
    assert shown(page) == first
    assert page.is_disabled("#btnUndo")
    assert_scorecard_is_true(page)


def test_a_reload_keeps_the_map_and_the_choices(visit):
    page = visit("#CO")
    solve(page)
    page.click("#colLean")
    page.click("[data-el=pres2016]")
    before = shown(page)
    page.reload()
    page.wait_for_function(LOADED)
    assert shown(page) == before
    assert page.get_attribute("#colLean", "aria-pressed") == "true"
    assert page.get_attribute("[data-el=pres2016]", "aria-pressed") == "true"
    assert_scorecard_is_true(page)
    page.click("#btnReset")
    page.reload()
    page.wait_for_function(LOADED)
    assert shown(page)["kind"] == "first"


def saved(labels):
    """A saved map in the right form, so that only the check of the labels can refuse it."""
    shares = {election: [0.5] * 8 for election in ("pres2016", "pres2020", "pres2024")}
    return json.dumps({"k": 8, "kind": "fresh", "seed": 1, "shares": shares, "map": base64.b64encode(bytes(labels)).decode()})


@pytest.mark.parametrize("junk", ["{", "null", "7", saved(range(8)), saved([0] * len(json.loads((SITE / "data" / "CO.json").read_text())["pop"])), '{"k":999,"kind":"x","map":""}',
                                  '{"k":"8","kind":"<img>","seed":{},"shares":[1],"map":[]}'],
                         ids=["cut off", "null", "number", "too short", "seven empty districts", "too many seats", "wrong types"])
def test_broken_saved_data_does_no_harm(visit, junk):
    page = visit("#CO")
    page.evaluate("""junk => { for (const key of ['map.CO', 'map.ZZ', 'settings']) localStorage.setItem('fairlines.' + key, junk); }""", junk)
    page.reload()
    page.wait_for_function(LOADED)
    assert shown(page)["labels"] == json.loads((SITE / "data" / "CO.json").read_text())["plan"]
    assert_scorecard_is_true(page)
    solve(page)
    assert_scorecard_is_true(page)


def test_a_shared_link_draws_the_same_map(visit, site):
    page = visit("#CO", permissions=["clipboard-read", "clipboard-write"])
    solve(page)
    page.click("#btnLink")
    page.wait_for_function("document.getElementById('shareNote').textContent !== ''")
    assert page.text_content("#shareNote") == "Link to this map copied."
    link = page.evaluate("navigator.clipboard.readText()")
    friend = visit(link.removeprefix(site[1]))
    friend.wait_for_function(IDLE, timeout=90_000)
    assert shown(friend)["labels"] == shown(page)["labels"]
    assert friend.text_content("#verdict").startswith("New map.")
    # one wrong sign at the end of the link, or the end is missing: the page cannot know that this is the map the friend saw
    for damaged in (link[:-1] + ("A" if link[-1] != "A" else "B"), link.rpartition("-")[0]):
        friend = visit(damaged.removeprefix(site[1]))
        friend.wait_for_function(IDLE, timeout=90_000)
        assert friend.text_content("#verdict").startswith("This may not be exactly the shared map. New map.")


@pytest.mark.parametrize("address", ["#CO-8", "#CO-8-", "#CO-99-abc-1", "#CO-0-abc-1", "#co-999-ZZ-Q"])
def test_a_link_that_was_cut_off_says_so_and_opens_the_state(visit, address):
    page = visit(address)
    assert shown(page)["state"] == "CO" and shown(page)["kind"] == "first"
    assert page.text_content("#verdict").startswith("This link is not complete or has a typing error. 8 districts")
    page.evaluate("document.getElementById('verdict').textContent = ''")
    page.evaluate("address => { location.hash = address; }", address + "?")  # the same while the page is open
    page.wait_for_function("document.getElementById('verdict').textContent.startsWith('This link is not complete')")


def test_a_map_from_a_link_does_not_replace_the_visitors_own_map(visit):
    page = visit("#CO")
    paint(page)
    own = shown(page)
    assert own["kind"] == "hand"

    def follow_link():
        page.evaluate("location.hash = '#CO-8-abc-1'")
        page.wait_for_function("onScreen.state() && onScreen.state().kind === 'fresh' && " + IDLE, timeout=90_000)

    def reload():
        page.reload()
        page.wait_for_function(LOADED)

    follow_link()
    linked = shown(page)
    page.select_option("#statePick", "RI")  # leave the state and come back: still not a map of the visitor
    page.wait_for_function("(onScreen.state() || {}).state === 'RI' && " + LOADED)
    page.select_option("#statePick", "CO")
    page.wait_for_function("(onScreen.state() || {}).state === 'CO' && " + LOADED)
    assert shown(page) == linked
    reload()
    assert shown(page) == own
    follow_link()
    page.click("#btnUndo")
    assert shown(page) == own
    follow_link()
    paint(page)  # now the visitor has changed it
    changed = shown(page)
    assert changed["kind"] == "hand" and changed["labels"] != own["labels"]
    reload()
    assert shown(page) == changed


def test_back_and_unknown_addresses(visit):
    page = visit("#CO")
    page.select_option("#statePick", "RI")
    page.wait_for_function("(onScreen.state() || {}).state === 'RI' && " + LOADED)
    page.go_back()
    page.wait_for_function("(onScreen.state() || {}).state === 'CO' && " + LOADED)
    assert page.input_value("#statePick") == "CO"
    page = visit("#Wales")
    assert shown(page)["state"] == "PA"
    assert "#Wales is not a state." in page.text_content("#verdict")


# ---------------------------------------------------------------- bad network


@pytest.mark.parametrize("broken", ["us.json", "CO.json", "graphs/CO.json", "shapes/CO.json"])
@pytest.mark.parametrize("how", ["offline", "404", "cut off", "old"])
def test_a_failed_download_can_be_tried_again(visit, broken, how):
    def fail(route):
        if how == "offline":
            route.abort()
        elif how == "404":
            route.fulfill(status=404, body="not here")
        else:  # a file that ends early, or one of an older version of the site
            route.fulfill(body='{"n": 3200, "pop": [1, 2' + ("]}" if how == "old" else ""), content_type="application/json")

    page = visit("#CO", wait=False, before=lambda p: p.route("**/data/" + broken, fail))
    page.wait_for_selector("#btnRetry", state="visible")
    assert ("may be old" if how == "old" else "Check the connection") in page.text_content("#loadingText")
    page.unroute("**/data/" + broken)
    page.click("#btnRetry")
    page.wait_for_function(LOADED)
    assert_scorecard_is_true(page)


def test_a_failed_state_leaves_the_others_usable(visit):
    page = visit("#CO")
    page.route("**/data/OH.json", lambda route: route.abort())
    page.select_option("#statePick", "OH")
    page.wait_for_selector("#btnRetry", state="visible")
    page.select_option("#statePick", "RI")
    page.wait_for_function("(onScreen.state() || {}).state === 'RI' && " + LOADED)
    assert page.is_hidden("#btnRetry")
    assert_scorecard_is_true(page)


# ---------------------------------------------------------------- slider


@pytest.mark.parametrize("state", ["CO", "MI", "VA", "NM"])
def test_every_step_of_the_slider_is_whole_equal_and_counted(visit, state):
    page = visit("#" + state)
    slider = page.locator("#lcSlider")
    slider.focus()
    data = json.loads((SITE / "data" / f"{state}.json").read_text())
    steps = []
    for value in range(90, -1, -10):
        page.keyboard.press("ArrowLeft")
        page.wait_for_function("v => { const t = document.getElementById('lcOut').textContent; return !t.startsWith('Preparing') && document.getElementById('lcSlider').value === String(v)"
                               " && document.getElementById('mapState').textContent === (v ? 'between the two' : 'official map'); }", arg=value, timeout=90_000)
        page.wait_for_timeout(60)
        real = assert_scorecard_is_true(page)
        if value:
            assert real["all_in_one_piece"] and real["worst_deviation_pct"] < 0.2, value
            steps.append((np.array(shown(page)["labels"]), page.text_content("#lcOut")))
    here = np.array(shown(page)["labels"])
    assert len(set(zip(here.tolist(), data["current"]))) == data["seats"]  # the same districts, whatever their numbers
    people = np.array(data["pop"])
    for labels, text in steps:
        moved = 100 * people[labels != here].sum() / people.sum()
        assert float(text.split("%")[0]) == pytest.approx(moved, abs=0.051)
    page.keyboard.press("End")
    page.wait_for_function("document.getElementById('mapState').textContent === 'solver map'")
    assert shown(page)["labels"] == data["plan"]


def test_the_official_map_gets_no_red_tag_for_its_blurred_edges(visit):
    """New York's official districts are equal. Built from whole block groups they look 3.13% off, which is no fault of the map."""
    page = visit("#NY")
    page.locator("#lcSlider").focus()
    page.keyboard.press("Home")
    page.wait_for_function("document.getElementById('mapState').textContent === 'official map'")
    assert assert_scorecard_is_true(page)["worst_deviation_pct"] > 1
    assert page.text_content("#kvDev") == page.text_content("#offDev")
    assert page.locator("#scoreTable .pill").count() == 0
    paint(page)  # a gap that the visitor made does get the tag
    assert assert_scorecard_is_true(page)["worst_deviation_pct"] > official("NY")["worst_deviation_pct"]
    assert page.locator("#kvDev .pill").text_content() == "unequal"


# ---------------------------------------------------------------- own changes: mouse, touch, keyboard


def stage_box(page):
    page.locator("#stage").scroll_into_view_if_needed()
    return page.locator("#overlay").bounding_box()


def test_painting_with_the_mouse_is_counted_and_can_be_undone(visit):
    page = visit("#CO")
    before = shown(page)
    paint(page)
    after = shown(page)
    assert after["kind"] == "hand" and after["labels"] != before["labels"]
    assert set(after["labels"]) == set(range(8))  # no district is painted away
    assert_scorecard_is_true(page)
    page.click("#btnUndo")
    assert shown(page) == before


def test_the_word_equal_needs_a_solved_map(visit):
    """The solver makes people equal to about 0.10%. A map that someone changed, or with far too many districts, gets its number only."""
    page = visit("#CO")
    gap = page.text_content("#kvDev")
    assert f"people equal within {gap}." in page.text_content("#verdict")
    page.click("#btnDrag")
    assert "Every district is then drawn again" in page.text_content("#toolHint")
    page.focus("#overlay")
    page.keyboard.press("Shift+ArrowLeft")
    page.wait_for_function("onScreen.state().kind === 'hand'")
    assert assert_scorecard_is_true(page)["worst_deviation_pct"] < 1
    assert f"people off by up to {page.text_content('#kvDev')}." in page.text_content("#verdict") and "equal" not in page.text_content("#verdict")
    page = visit("#RI")
    page.evaluate("""() => { Date.now = () => 5; for (let i = 0; i < 37; i++) document.getElementById('kPlus').click(); }""")
    page.wait_for_function(IDLE, timeout=90_000)
    assert assert_scorecard_is_true(page)["worst_deviation_pct"] > 1
    assert "not equal" in page.text_content("#verdict") and page.text_content("#mapState") == "new map"


def test_the_brush_leaves_every_district_a_block_group(visit):
    page = visit("#WY", viewport={"width": 700, "height": 900})
    page.evaluate("""() => { for (let i = 0; i < 39; i++) document.getElementById('kPlus').click();
        document.getElementById('btnGen').click(); }""")  # many small districts, so the brush covers whole ones
    seats = shown(page)["k"]
    assert seats > 10 and page.evaluate(IDLE)
    page.click("#btnPaint")
    box = stage_box(page)
    page.mouse.move(box["x"] + 5, box["y"] + 5)
    page.mouse.down()
    for y in range(5, int(box["height"]), 12):  # paint the whole state with one district
        for x in range(5, int(box["width"]), 12):
            page.mouse.move(box["x"] + x, box["y"] + y)
    page.mouse.up()
    labels = shown(page)["labels"]
    assert set(labels) == set(range(seats))
    assert max(map(labels.count, range(seats))) > len(labels) / 3
    assert_scorecard_is_true(page)


def test_a_changed_official_map_gets_no_verdict_on_pieces(visit):
    page = visit("#CO")
    page.locator("#lcSlider").focus()
    page.keyboard.press("Home")
    page.wait_for_function("document.getElementById('mapState').textContent === 'official map'")
    assert page.text_content("#kvContig") == "–"
    assert not re.search(r"one piece|contiguous", page.text_content("#verdict"))
    paint(page)
    assert shown(page)["kind"] == "edited"
    assert_scorecard_is_true(page)
    assert not re.search(r"one piece|contiguous", page.text_content("#verdict"))


def test_a_map_that_is_not_equal_or_not_official_gets_no_bad_mark(visit):
    """The mark says which number is better. The gap of the official map comes from the block groups, so it is never judged,
    and a map with unequal districts is not finished, so nothing on it counts as better."""
    page = visit("#CO")
    marked = "[...document.querySelectorAll('#scoreTable .best')].map(e => e.id)"
    page.wait_for_function("document.getElementById('kvCut').textContent !== '–'")
    assert "kvCut" in page.evaluate(marked) and not {"offDev", "kvDev"} & set(page.evaluate(marked))
    assert "Against the official map" in page.text_content("#verdict")
    paint(page)
    assert_scorecard_is_true(page)
    assert "not equal" in page.text_content("#verdict") and "Against the official map" not in page.text_content("#verdict")
    assert page.evaluate(marked) == []


def test_votes_name_both_parties_and_the_others(visit):
    """Utah in 2016: 27% voted for others. A share of the two big parties must say so, and must name both."""
    page = visit("#UT")
    data = json.loads((SITE / "data" / "UT.json").read_text())["elections"]
    assert page.locator("dt:has(+ #kvVote)").text_content() == "Votes for the two big parties"
    for election in ("pres2016", "pres2020", "pres2024"):
        page.click(f"[data-el={election}]")
        d, r, other = (sum(data[election][party]) for party in "dro")
        assert page.text_content("#kvVote") == f"D {100 * d / (d + r):.1f}% · R {100 * r / (d + r):.1f}%"
        assert page.text_content("#kvOther") == f"{100 * other / (d + r + other):.1f}% of all votes"
    page.locator("#swing").fill("5")
    assert page.text_content("#kvVote") == f"D {100 * d / (d + r) + 5:.1f}% · R {100 * r / (d + r) - 5:.1f}%"
    assert "a share of the votes for the two big parties" in page.text_content(".votespanel .words")


def test_the_official_map_names_its_source_and_its_weak_number(visit):
    for path in (SITE / "data").glob("[A-Z][A-Z].json"):
        assert "TIGER/Line 2026, 120th Congressional Districts" in json.loads(path.read_text())["current_meta"]["source"], path.name
    page = visit("#CO")
    meta = json.loads((SITE / "data" / "CO.json").read_text())["current_meta"]
    note = page.locator("#offNote")
    assert note.is_visible() and f"Official map: {meta['label']}, {meta['as_of']}. Source: Census Bureau, 120th Congress." in note.text_content()
    small = page.locator("tr:has(#kvCty) small")
    assert small.is_visible() and small.text_content() == "official: may be a few too many"
    page.evaluate("() => { document.getElementById('kPlus').click(); document.getElementById('btnGen').click(); }")
    assert small.is_hidden()  # no official number to warn about
    page.click("text=Data and limits")
    assert page.get_by_text("Official districts: Census Bureau TIGER/Line 2026, 120th Congress").is_visible()


@pytest.mark.parametrize("state, names", [
    ("MD", {"Baltimore city", "Baltimore County"}), ("MO", {"St. Louis city", "St. Louis County"}), ("NV", {"Carson City", "Clark County"}),
    ("VA", {"Richmond city", "Richmond County", "Roanoke city", "Roanoke County", "James City County"}), ("LA", {"Iberia Parish", "Orleans Parish"}),
    ("AK", {"Yukon-Koyukuk Census Area", "North Slope Borough", "Sitka City and Borough", "Anchorage Municipality"})])
def test_the_hover_text_names_the_right_kind_of_place(visit, state, names):
    page = visit("#" + state)
    seen = page.evaluate("""() => { const map = document.getElementById('overlay'), b = map.getBoundingClientRect(), seen = new Set();
        for (let y = b.top + 2; y < b.bottom; y += 4) for (let x = b.left + 2; x < b.right; x += 4) {
          map.dispatchEvent(new PointerEvent('pointermove', { clientX: x, clientY: y, pointerType: 'mouse' }));
          const tip = document.getElementById('tip'); if (!tip.hidden) seen.add(tip.lastChild.textContent); }
        return [...seen]; }""")
    assert names <= set(seen)
    if state in ("LA", "AK"):
        assert not [name for name in seen if name.endswith("County")]


def test_the_texts_promise_no_more_than_the_maps_keep(visit):
    page = visit("#WY")
    text = page.text_content("main")
    assert "Islands count over a listed water crossing." in text  # one of them is 1,687 km long
    assert "mostly shortens borders" in text  # Pennsylvania gets longer borders between two steps
    assert "The whole country starts with straight cuts" in text and "It does not look at counties." in text
    assert "Compared with other methods" not in text  # its numbers belonged to an older solver


def test_the_saved_picture_shows_the_map_and_its_numbers(visit):
    page = visit("#CO")
    page.evaluate("""() => { const draw = CanvasRenderingContext2D.prototype.fillText; window.written = [];
        CanvasRenderingContext2D.prototype.fillText = function (text, ...a) { window.written.push(text); return draw.call(this, text, ...a); }; }""")
    with page.expect_download() as download:
        page.click("#btnPic")
    assert download.value.suggested_filename == "districts-CO.png"
    assert page.text_content("#shareNote") == "Picture saved."
    title, numbers = page.evaluate("window.written")
    real = assert_scorecard_is_true(page)
    assert title == "Colorado: solver map, 8 districts"
    assert numbers.startswith(f"Population gap {real['worst_deviation_pct']:.2f}% · counties split {real['counties_split']} · ")
    picture = base64.b64encode(Path(download.value.path()).read_bytes()).decode()
    same = page.evaluate("""async (png) => { const map = document.getElementById('map'), pad = (16 * devicePixelRatio);
        const image = await createImageBitmap(await (await fetch('data:image/png;base64,' + png)).blob()), c = document.createElement('canvas');
        c.width = image.width; c.height = image.height; const x = c.getContext('2d'); x.drawImage(image, 0, 0);
        const a = x.getImageData(pad, pad, map.width, map.height).data, b = map.getContext('2d').getImageData(0, 0, map.width, map.height).data;
        let inside = 0, other = 0; for (let i = 0; i < b.length; i += 4) if (b[i + 3] === 255) { inside++; if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 3) other++; }
        return [inside, other]; }""", picture)
    assert same[0] > 100_000 and same[1] == 0


def test_one_seat_has_no_wasted_vote_gap(visit):
    page = visit("#AK")
    assert page.text_content("#kvEG") == "–"
    solve(page)
    assert "The same map came out again" in page.text_content("#verdict")
    assert_scorecard_is_true(page)


def test_a_slow_device_draws_the_same_map(visit):
    """The solver gives way to the page every few milliseconds. How often it does that must not change the map."""
    page = visit("#NV")
    maps = page.evaluate("""async () => {
        const load = async (path) => (await fetch('../data/' + path)).json(), d = await load('NV.json');
        const prep = DistrictEngine.prepare(d, await load('graphs/NV.json'), await load('shapes/NV.json')), out = [];
        for (const budgetMs of [1e9, 0.01]) { let last, pauses = 0; for (const s of DistrictEngine.solve(prep, 4, { seed: 3, budgetMs })) { if (s.partial) pauses++; last = s; }
          out.push([pauses, Array.from(last.labels)]); }
        return out; }""")
    assert maps[0][0] == 0 and maps[1][0] > 1000  # the second run did give way often
    assert maps[0][1] == maps[1][1]


def test_undo_with_the_brush_out_is_safe(visit):
    page = visit("#CO")
    before = shown(page)
    page.click("#btnPaint")
    page.focus("#overlay")
    for way in ["Shift+ArrowRight", "Shift+ArrowDown"] * 4:
        page.keyboard.press(way)
        page.keyboard.press("Space")
    page.keyboard.press("Control+z")
    assert shown(page) == before
    page.keyboard.press("Space")
    page.wait_for_timeout(900)
    assert_scorecard_is_true(page)


def test_the_keyboard_can_solve_move_and_paint(visit):
    page = visit("#CO")
    first = shown(page)
    page.evaluate("Date.now = () => 5")
    page.focus("#btnGen")
    page.keyboard.press("Enter")
    page.wait_for_function(IDLE, timeout=90_000)
    solved = shown(page)
    assert solved["kind"] == "fresh" and solved["labels"] != first["labels"]
    page.focus("#btnPaint")
    page.keyboard.press("Enter")
    page.focus("#overlay")
    page.keyboard.press("Space")
    page.wait_for_timeout(900)
    assert shown(page) == solved  # a brush inside its own district changes nothing
    for way in ["Shift+ArrowRight", "Shift+ArrowDown"] * 4:
        page.keyboard.press(way)
        page.keyboard.press("Space")
    page.wait_for_function("document.getElementById('mapState').textContent === 'your map'")
    painted = shown(page)
    assert painted["labels"] != solved["labels"]
    assert_scorecard_is_true(page)
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.id") == "btnPaint"
    page.focus("#btnDrag")
    page.keyboard.press("Enter")
    page.focus("#overlay")
    page.keyboard.press("Shift+ArrowLeft")
    page.wait_for_timeout(1200)
    moved = shown(page)
    assert moved["labels"] != painted["labels"]
    real = assert_scorecard_is_true(page)
    assert real["all_in_one_piece"] and real["worst_deviation_pct"] < 1


def test_the_country_map_opens_a_state_with_the_keyboard(visit):
    page = visit("#CO")
    assert page.locator("#usmap path[tabindex='0']").count() == 1  # one stop for the Tab key, not fifty
    page.locator("#usmap path[tabindex='0']").focus()
    page.keyboard.press("ArrowRight")
    chosen = page.evaluate("document.activeElement.dataset.abbr")
    assert chosen and chosen != "CO"
    page.keyboard.press("Enter")
    page.wait_for_function("s => (onScreen.state() || {}).state === s && " + LOADED, arg=chosen)


def test_a_phone_scrolls_over_the_map_and_a_tap_names_the_district(visit):
    page = visit("#CO", **PHONE)
    box = stage_box(page)
    x, y = box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5
    page.touchscreen.tap(x, y)
    assert re.match(r"District \d+", page.text_content("#tip")) and page.is_visible("#tip")
    assert page.evaluate("getComputedStyle(document.getElementById('stage')).touchAction") == "pan-y"
    touch = page.context.new_cdp_session(page)
    start = page.evaluate("scrollY")
    touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, 16):
        touch.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y - 10 * i}]})
        page.wait_for_timeout(16)
    touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_function("start => scrollY > start + 80", arg=start)
    page.click("#btnPaint")  # with a tool the finger draws and the page stays where it is
    assert page.evaluate("getComputedStyle(document.getElementById('stage')).touchAction") == "none"


def test_controls_on_a_phone_are_large_enough_for_a_finger(visit):
    page = visit("#CO", **PHONE)
    small = page.evaluate("""() => [...document.querySelectorAll('button, select, input, summary')].filter(e => e.offsetParent).map(e => {
        const b = (e.closest('label.check') || e).getBoundingClientRect(); return [e.id || e.textContent.trim(), b.width, b.height]; })
        .filter(([, w, h]) => h < 43.5 || w < 43.5)""")
    assert small == []
    covered = page.evaluate("""() => { const a = document.getElementById('overlay').getBoundingClientRect();
        const b = document.querySelector('#stage .zoomctl').getBoundingClientRect(); return b.top < a.bottom && b.bottom > a.top; }""")
    assert not covered  # the zoom buttons hide no part of the map


def test_reduced_motion_solves_without_the_show(visit):
    page = visit("#CO", reduced_motion="reduce")
    before = shown(page)["labels"]
    hold(page, "(s, n) => n > 10")  # by now a visitor who likes motion would see another map
    assert "Stop" in page.text_content("#btnGen") and shown(page)["labels"] == before
    page.evaluate("window.go = true")
    page.wait_for_function(IDLE, timeout=90_000)
    assert_scorecard_is_true(page)


# ---------------------------------------------------------------- the whole country


def assert_country_is_true(page):
    """Every row of the country scorecard against a recount. Returns the recount."""
    labels = np.array(page.evaluate("onScreen.country()"))
    nation = COUNTRY.setdefault("US", COUNTRY.get("US") or read("US"))
    real = recount("US", labels, k=435, country=nation)
    crossing = sum(len(set(nation["state"][labels == district].tolist())) > 1 for district in range(435))
    assert number(page.text_content("#nsDev")) == pytest.approx(real["worst_deviation_pct"], abs=0.0051)
    assert page.text_content("#nsContig") == f"{sum(n == 1 for n in real['pieces'])} of 435"
    # The page adds up lengths stored to 0.01 km, the recount lengths stored to 0.001 km. A country map cuts about
    # 100,000 borders, and the rounding (0.0029 km each) then adds up to about 1 km, seldom to more than 4 km.
    pairs, km, _, _ = read_national_borders(SITE / "data")
    cut = km[labels[pairs[:, 0]] != labels[pairs[:, 1]]].sum()
    assert number(page.text_content("#nsCut").replace("km", "")) == pytest.approx(cut, abs=0.51)
    assert cut == pytest.approx(real["border_cut_km"], abs=5)
    assert number(page.text_content("#nsCty")) == real["counties_split"]
    assert number(page.text_content("#nsCross")) == crossing
    votes = {party: np.bincount(labels, nation_votes("pres2020", party), 435) for party in "dr"}
    assert int(page.text_content("#nsD")) == (votes["d"] > votes["r"]).sum()
    assert int(page.text_content("#nsR")) == (votes["d"] < votes["r"]).sum()
    return real


def nation_votes(election, party):
    doc = json.loads((SITE / "data" / "national.json").read_text())
    column = next(c for c in doc["layout"] if c["name"] == f"{election}_{party}")
    return np.frombuffer(base64.b64decode(doc["bin"]), column["type"], column["length"], column["offset"])


def test_the_country_solve_is_whole_at_every_stage_and_counted_right(visit):
    page = visit("#WY")
    page.evaluate("""() => { const post = Worker.prototype.postMessage;
        Worker.prototype.postMessage = function (m, ...a) { window.sent = Object.keys(m); return post.call(this, m, ...a); }; }""")
    page.click("#natViewMos")
    page.wait_for_function("document.getElementById('natLoading').hidden && !document.getElementById('natMos').hidden", timeout=60_000)
    each_state = page.text_content("#natLog")
    page.locator("#btnNatSolve").scroll_into_view_if_needed()
    page.click("#btnNatSolve")
    page.wait_for_selector("#btnNatStop", state="visible")
    page.click("#btnNatStop")  # the second press of a double press
    assert page.is_visible("#btnNatStop")
    assert set(page.evaluate("window.sent")) == {"n", "x", "y", "pop", "graph", "k", "seed", "rounds", "even"}  # no votes, no counties
    page.wait_for_function("document.getElementById('natLog').textContent.includes('Making people equal')", timeout=90_000)
    page.wait_for_timeout(1500)
    page.click("#btnNatStop")
    real = assert_country_is_true(page)
    assert real["all_in_one_piece"] and real["empty"] == []
    stopped = page.text_content("#natLog")
    assert stopped.startswith("Stopped early. 435 of 435 districts in one piece")
    assert float(re.search(r"up to ([\d.]+)%", stopped).group(1)) == pytest.approx(real["worst_deviation_pct"], abs=0.0051)
    page.click("#natShowFair")  # each map keeps its own text
    assert page.text_content("#natLog") == each_state
    assert assert_country_is_true(page)["counties_split"] < real["counties_split"]
    page.click("#natShowFree")
    assert page.text_content("#natLog") == stopped


def test_a_finished_country_map_is_counted_right(visit):
    """The whole solve, about a minute: the last map is whole and equal, and every number beside it is true."""
    page = visit("#WY")
    page.click("#btnNatSolve")
    page.wait_for_function("document.getElementById('natLog').textContent.startsWith('Done in')", timeout=600_000)
    real = assert_country_is_true(page)
    assert real["all_in_one_piece"] and real["empty"] == [] and real["worst_deviation_pct"] <= 0.5
    done = page.text_content("#natLog")
    assert done.endswith(f"435 of 435 districts in one piece, people equal within {real['worst_deviation_pct']:.2f}%.")
    page.click("#natShowFair")
    assert "Done" not in page.text_content("#natLog")
    assert_country_is_true(page)


def test_a_failed_country_download_can_be_tried_again(visit):
    page = visit("#WY", before=lambda p: p.route("**/data/national_borders.json", lambda route: route.abort()))
    page.click("#natViewMos")
    page.wait_for_selector("#natRetry", state="visible")
    page.unroute("**/data/national_borders.json")
    page.click("#natRetry")
    page.wait_for_function("document.getElementById('natLoading').hidden && !document.getElementById('natMos').hidden", timeout=60_000)
