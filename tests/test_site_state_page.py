"""The state page (site/fair-lines/) as a visitor uses it: Stop, Undo, reload, links, a bad network, touch and keyboard.

Every number on the scorecard is compared with tests/recount.py, which counts from the data files and shares no code
with the page."""
import functools
import http.server
import json
import os
import re
import threading
from pathlib import Path

import pytest
from recount import read, recount

SITE = Path(__file__).resolve().parents[1] / "site"
PHONE = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
LOADED = "document.getElementById('loading').hidden && !document.getElementById('btnGen').disabled"
IDLE = "!document.getElementById('btnGen').textContent.includes('Stop')"
COUNTRY = {}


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


def assert_scorecard_is_true(page):
    """The scorecard against an independent recount of the map on screen. Returns the recount."""
    here = shown(page)
    state = here["state"]
    COUNTRY.setdefault(state, read(state))
    real = recount(state, here["labels"], k=here["k"], country=COUNTRY[state])
    assert page.text_content("#kOut").split()[0] == str(here["k"])
    assert number(page.text_content("#kvDev").split("%")[0]) == pytest.approx(real["worst_deviation_pct"], abs=0.0051)
    assert number(page.text_content("#kvCut").replace("km", "")) == pytest.approx(real["border_cut_km"], abs=0.51)
    assert number(page.text_content("#kvPP")) == pytest.approx(real["mean_polsby_popper"], abs=0.0051)
    assert int(page.text_content("#kvCty")) == real["counties_split"]
    claim = page.text_content("#kvContig")
    assert claim == ("–" if here["kind"] in ("official", "edited") else "yes" if real["all_in_one_piece"] else "no")
    return real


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
    page = visit("#CO")
    page.click("#btnGen")
    page.wait_for_function("/^(centres|equal)/.test((document.querySelector('#logList li:last-child .what') || {}).textContent || '')"
                           " || document.getElementById('logList').children.length > 3")
    page.click("#btnGen")
    assert page.text_content("#mapState") in ("stopped early", "new fair map")
    real = assert_scorecard_is_true(page)
    assert real["all_in_one_piece"] and real["empty"] == []


def test_a_solve_keeps_the_best_of_its_starts(visit):
    """A run compares several finished maps and must show the best, not the last. So must Stop after the first one."""
    page = visit("#CO")
    page.evaluate("""() => { const solve = DistrictEngine.solve; window.finished = [];
        DistrictEngine.solve = function* (...a) { let best = null;
          for (const s of solve.apply(this, a)) { if (s.best && s.best !== best) { best = s.best; finished.push([best.stats.maxAbsDevPct, best.stats.cutKm]); } yield s; } }; }""")
    solve(page)
    maps = page.evaluate("finished")
    assert len(maps) >= 1
    km = number(page.text_content("#kvCut").replace("km", ""))
    real = assert_scorecard_is_true(page)
    assert real["worst_deviation_pct"] < 0.15 and real["all_in_one_piece"]
    assert km <= min(m[1] for m in maps) * 1.05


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


@pytest.mark.parametrize("junk", ["{", "null", "7", '{"k":8,"kind":"fresh","map":"AAAA"}', '{"k":999,"kind":"x","map":""}',
                                  '{"k":"8","kind":"<img>","seed":{},"shares":[1],"map":[]}'])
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
    assert "rounds numbers" not in friend.text_content("#verdict")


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
    assert visit("#co-999-ZZ-Q")  # nonsense after the state opens the state or the default, without an error


# ---------------------------------------------------------------- bad network


@pytest.mark.parametrize("broken", ["us.json", "CO.json", "graphs/CO.json", "shapes/CO.json"])
@pytest.mark.parametrize("how", ["offline", "404", "cut off"])
def test_a_failed_download_can_be_tried_again(visit, broken, how):
    def fail(route):
        if how == "offline":
            route.abort()
        elif how == "404":
            route.fulfill(status=404, body="not here")
        else:
            route.fulfill(body='{"n": 3200, "pop": [1, 2', content_type="application/json")

    page = visit("#CO", wait=False, before=lambda p: p.route("**/data/" + broken, fail))
    page.wait_for_selector("#btnRetry", state="visible")
    assert "Check the connection" in page.text_content("#loadingText")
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


@pytest.mark.parametrize("state", ["CO", "MI", "MD"])
def test_every_step_of_the_slider_is_whole_equal_and_counted(visit, state):
    page = visit("#" + state)
    slider = page.locator("#lcSlider")
    slider.focus()
    official = json.loads((SITE / "data" / f"{state}.json").read_text())["current"]
    pop = read(state)["pop"]
    for value in range(90, -1, -10):
        page.keyboard.press("ArrowLeft")
        page.wait_for_function("v => { const t = document.getElementById('lcOut').textContent; return !t.startsWith('Preparing') && document.getElementById('lcSlider').value === String(v)"
                               " && document.getElementById('mapState').textContent === (v ? 'between the two' : 'official map'); }", arg=value, timeout=90_000)
        page.wait_for_timeout(60)
        real = assert_scorecard_is_true(page)
        if value:
            assert real["all_in_one_piece"] and real["worst_deviation_pct"] < 0.2, value
    here = shown(page)["labels"]
    assert len(set(zip(here, official))) == len(set(official))  # the same districts, whatever their numbers
    page.keyboard.press("End")
    page.wait_for_function("document.getElementById('mapState').textContent === 'fair map'")
    assert shown(page)["labels"] == json.loads((SITE / "data" / f"{state}.json").read_text())["plan"]
    assert int(pop.sum()) > 0


# ---------------------------------------------------------------- own changes: mouse, touch, keyboard


def stage_box(page):
    page.locator("#stage").scroll_into_view_if_needed()
    return page.locator("#overlay").bounding_box()


def test_painting_with_the_mouse_is_counted_and_can_be_undone(visit):
    page = visit("#CO")
    before = shown(page)
    page.click("#btnPaint")
    box = stage_box(page)
    page.mouse.move(box["x"] + box["width"] * 0.35, box["y"] + box["height"] * 0.4)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.5, steps=8)
    page.mouse.up()
    after = shown(page)
    assert after["kind"] == "hand" and after["labels"] != before["labels"]
    assert set(after["labels"]) == set(range(8))  # no district is painted away
    assert_scorecard_is_true(page)
    page.click("#btnUndo")
    assert shown(page) == before


def test_a_changed_official_map_gets_no_verdict_on_pieces(visit):
    page = visit("#CO")
    page.locator("#lcSlider").focus()
    page.keyboard.press("Home")
    page.wait_for_function("document.getElementById('mapState').textContent === 'official map'")
    assert page.text_content("#kvContig") == "–"
    assert not re.search(r"one piece|contiguous", page.text_content("#verdict"))
    page.click("#btnPaint")
    box = stage_box(page)
    page.mouse.move(box["x"] + box["width"] * 0.35, box["y"] + box["height"] * 0.4)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.5, steps=8)
    page.mouse.up()
    assert shown(page)["kind"] == "edited"
    assert_scorecard_is_true(page)
    assert not re.search(r"one piece|contiguous", page.text_content("#verdict"))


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
    page.click("#btnGen")
    page.wait_for_timeout(300)
    if "Stop" in page.text_content("#btnGen"):
        assert shown(page)["labels"] == before
    page.wait_for_function(IDLE, timeout=90_000)
    assert_scorecard_is_true(page)


# ---------------------------------------------------------------- the whole country


def test_the_country_solve_is_whole_at_every_stage_and_counted_right(visit):
    page = visit("#WY")
    page.click("#btnNatSolve")
    page.wait_for_function("document.getElementById('natLog').textContent.includes('Making people equal')", timeout=90_000)
    page.wait_for_timeout(1500)
    page.click("#btnNatStop")
    labels = page.evaluate("onScreen.country()")
    COUNTRY.setdefault("US", read("US"))
    real = recount("US", labels, k=435, country=COUNTRY["US"])
    assert real["all_in_one_piece"] and real["empty"] == []
    log = page.text_content("#natLog")
    assert log.startswith("Stopped early. 435 of 435 districts in one piece")
    assert float(re.search(r"up to ([\d.]+)%", log).group(1)) == pytest.approx(real["worst_deviation_pct"], abs=0.0051)


def test_a_failed_country_download_can_be_tried_again(visit):
    page = visit("#WY", before=lambda p: p.route("**/data/national_borders.json", lambda route: route.abort()))
    page.click("#natViewMos")
    page.wait_for_selector("#natRetry", state="visible")
    page.unroute("**/data/national_borders.json")
    page.click("#natRetry")
    page.wait_for_function("document.getElementById('natLoading').hidden && !document.getElementById('natMos').hidden", timeout=60_000)
