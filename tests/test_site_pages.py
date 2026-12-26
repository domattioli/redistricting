"""Browser checks of the pages in site/ (Playwright for Python with Chromium).

The site is served under /projects/imaginary-maps/, as on the public host, and
every request outside that path is a 404.  Any console error, page error or
failed request fails the test that saw it.  Maps read from a page are checked
again here in Python against the shipped data files.

A missing browser is a failure, not a skip.  Set PW_CHROMIUM to a Chromium
executable to choose one.
"""
import functools
import http.server
import json
import os
import re
import threading
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from recount import read, recount

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
MOUNT = "/projects/imaginary-maps/"
FONT_HOSTS = ("https://fonts.googleapis.com/", "https://fonts.gstatic.com/")
DESKTOP = {"viewport": {"width": 1280, "height": 900}}
PHONE = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
READY = {
    "": "document.readyState === 'complete'",
    "fair-lines/": "document.getElementById('loading').hidden",
    "draw/": "window.__ready === true",
    "regions/": "window.__ready === true",
    "state/": "window.__ready === true",
}


# ---------------------------------------------------------------- server and browser


def serve(folder, mount="/"):
    """Serve `folder` at `mount` on a free port; other paths are 404."""

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def translate_path(self, path):
            if not path.startswith(mount):
                return str(folder / "__outside_the_mount__")
            return super().translate_path("/" + path[len(mount):])

        def end_headers(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            super().end_headers()

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture(scope="module")
def site_url():
    server, origin = serve(SITE, MOUNT)
    yield origin + MOUNT
    server.shutdown()


@pytest.fixture(scope="module")
def data_url():
    """A second server that holds only the data files, for window.REDISTRICTING_DATA_BASE."""
    server, origin = serve(SITE / "data")
    yield origin
    server.shutdown()


@pytest.fixture(scope="module")
def chromium():
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        pytest.fail("Playwright for Python is missing. Run: pip install playwright", pytrace=False)
    chosen, usual = os.environ.get("PW_CHROMIUM"), "/opt/pw-browsers/chromium"
    path = chosen or (usual if os.path.exists(usual) else None)
    with sync_playwright() as playwright:
        browser, reason = None, ""
        try:
            browser = playwright.chromium.launch(executable_path=path)
        except Error as error:
            reason = str(error).splitlines()[0]
        if browser is None:
            pytest.fail(
                f"Chromium did not start (executable: {path or 'the Playwright build'}). "
                "Set PW_CHROMIUM to a Chromium executable, or run: playwright install chromium. "
                f"Playwright said: {reason}", pytrace=False)
        yield browser
        browser.close()


@pytest.fixture
def visit(chromium, site_url):
    """visit(path) opens a page, waits until it is ready and records every problem."""
    contexts = []

    def open_page(path, ready=None, init=None, before=None, **options):
        context = chromium.new_context(**{**DESKTOP, "reduced_motion": "reduce", **options})
        contexts.append(context)
        page = context.new_page()
        page.problems, page.urls = [], []
        # The tests do not depend on the network: Google Fonts get an empty answer.
        for host in FONT_HOSTS:
            context.route(host + "**", lambda route: route.fulfill(body="", content_type="text/css"))
        if init:
            page.add_init_script(init)
        if before:
            before(context)
        page.on("console", lambda m: page.problems.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page.problems.append(f"page error: {e}"))
        page.on("request", lambda r: page.urls.append(r.url))
        page.on("requestfailed", lambda r: page.problems.append(f"request failed: {r.url}"))
        page.on("response", lambda r: page.problems.append(f"HTTP {r.status}: {r.url}")
                if r.status >= 400 else None)
        page.goto(site_url + path)
        toy = path.split("?")[0].split("#")[0]
        page.wait_for_function(ready or READY[toy], timeout=30_000)
        return page

    yield open_page
    for context in contexts:
        context.close()


# ---------------------------------------------------------------- independent map checks


@functools.lru_cache(maxsize=None)
def state_data(state):
    return json.loads((SITE / "data" / f"{state}.json").read_text())


def measure(labels, state, seats):
    """Recount a map from the data file: districts, pieces, deviation, cut links, split counties."""
    d = state_data(state)
    labels, pop = np.asarray(labels), np.asarray(d["pop"])
    edges = np.asarray(d["edges"]).reshape(-1, 2)
    assert len(labels) == d["n"]
    assert sorted(set(labels.tolist())) == list(range(seats))
    same = labels[edges[:, 0]] == labels[edges[:, 1]]
    inner = edges[same]
    graph = coo_matrix((np.ones(len(inner)), (inner[:, 0], inner[:, 1])), shape=(d["n"],) * 2)
    people = np.bincount(labels, pop, minlength=seats)
    held = np.unique(np.stack([d["cty"], labels], axis=1)[pop > 0], axis=0)
    return {
        "pieces": connected_components(graph, directed=False)[0],
        "deviation": 100 * np.abs(people / (pop.sum() / seats) - 1).max(),
        "cut": 100 * (1 - same.mean()),
        "split": int((np.bincount(held[:, 0]) > 1).sum()),
    }


# ---------------------------------------------------------------- loading


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
@pytest.mark.parametrize("path", ["", "fair-lines/#WY", "draw/?state=WY", "regions/", "state/#NE"])
def test_page_loads_without_errors(visit, site_url, path, size, scheme):
    page = visit(path, color_scheme=scheme, **size)
    page.wait_for_load_state("networkidle")
    assert page.problems == []
    outside = [u for u in page.urls if not u.startswith((site_url, "data:", "blob:"))]
    assert outside == [], "no page loads anything from another host"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "scrolls sideways"
    brightness = page.evaluate(
        "getComputedStyle(document.body).backgroundColor.match(/\\d+/g).slice(0, 3)"
        ".reduce((sum, v) => sum + +v, 0) / 3")
    assert brightness > 200 if scheme == "light" else brightness < 80


def test_landing_page_links_and_pictures_resolve(visit, site_url):
    page = visit("")
    cards = page.eval_on_selector_all("a.card", "cards => cards.map(a => a.href)")
    assert [c.removeprefix(site_url) for c in cards] == ["play/", "draw/"]
    for i, url in enumerate(cards):
        page.locator("a.card").nth(i).click()
        page.wait_for_url(url + "*")
        assert page.title()
        page.go_back()
    for picture in page.locator("img").all():
        picture.scroll_into_view_if_needed()
        page.wait_for_function("img => img.complete && img.naturalWidth > 0", arg=picture.element_handle())
        assert picture.get_attribute("alt")
    # The older demos keep their addresses and stay linked.
    older = page.eval_on_selector_all("footer p a", "links => links.map(a => a.href)")
    assert [u.removeprefix(site_url) for u in older] == ["state/", "regions/", "fair-lines/"]
    for url in older:
        assert page.request.get(url).ok, url
    # The other footer links lead to files of this repository.
    footer = page.eval_on_selector_all("footer nav a", "links => links.map(a => a.href)")
    repository = "https://github.com/domattioli/ImaginaryMaps"
    assert footer[0] == repository + "#readme" and (ROOT / "README.md").is_file()
    for url in footer[1:]:
        assert (ROOT / url.removeprefix(repository + "/blob/main/")).is_file(), url


@pytest.mark.parametrize("slash", ["", "/"], ids=["no-slash", "slash"])
@pytest.mark.parametrize("path", ["fair-lines/#WY", "draw/?state=WY"], ids=["fair-lines", "draw"])
def test_data_base_moves_every_data_request(visit, site_url, data_url, path, slash):
    page = visit(path, init=f"window.REDISTRICTING_DATA_BASE = {data_url + slash!r};")
    assert page.problems == []
    assert data_url + "/WY.json" in page.urls
    assert not [u for u in page.urls if u.startswith(site_url + "data/")]


@pytest.mark.parametrize("path", ["fair-lines/?{}#WY", "draw/?state=WY&{}"], ids=["fair-lines", "draw"])
def test_a_link_cannot_change_where_the_data_comes_from(visit, site_url, data_url, path):
    page = visit(path.format("data-base=" + data_url + "/"))
    assert page.problems == []
    assert site_url + "data/WY.json" in page.urls
    assert not [u for u in page.urls if u.startswith(data_url)]


@pytest.mark.parametrize("query", ["state=../../../evil", "region=layers/WY", "state=WYO", "state="])
def test_draw_requests_no_data_for_anything_but_a_state_code(visit, query):
    page = visit(f"draw/?{query}")
    assert page.problems == []
    assert not [u for u in page.urls if ".json" in u.lower()]
    assert page.evaluate("S.data.abbr") == "PA"  # the state inside the page


HOSTILE = '<img src=x onerror="window.__ran=1">'


def test_text_from_the_data_files_stays_text(visit):
    def poison(route):
        data = route.fetch().json()
        for county in data.get("counties") or []:
            county["name"] = HOSTILE
        for election in (data.get("elections") or {}).values():
            election["label"] = HOSTILE
        if data.get("current_meta"):
            data["current_meta"].update(label=HOSTILE, as_of="2024" + HOSTILE)
        route.fulfill(json=data, headers={"Access-Control-Allow-Origin": "*"})

    def before(context):
        context.route("**/data/WY.json", poison)

    draw = visit("draw/?state=WY", before=before)
    draw.evaluate("S.labels.fill(0); refreshAll()")  # the scorecard of a complete map names the election and the official plan
    assert draw.text_content("#scorenote").count(HOSTILE) == 3 and HOSTILE in draw.text_content("#el")
    fair = visit("fair-lines/#WY", before=before)
    fair.locator("#overlay").hover()
    assert HOSTILE + " County" in fair.text_content("#tip")
    for page in (draw, fair):
        assert page.locator("img").count() == 0
        assert page.evaluate("window.__ran") is None


# ---------------------------------------------------------------- deep links


@pytest.mark.parametrize("state", ["RI", "HI", "WY"])
def test_fair_lines_opens_the_state_in_the_link(visit, state):
    page = visit(f"fair-lines/#{state}")
    d = state_data(state)
    assert page.inner_text("#stateTitle") == d["name"]
    assert page.input_value("#statePick") == state
    kicker = page.text_content("#stateKicker")
    assert f"{d['seats']} seat" in kicker and f"{d['n']:,} block groups" in kicker
    assert page.text_content("#kOut").split()[0] == str(d["seats"])
    shown = measure(d["plan"], state, d["seats"])
    assert page.text_content("#kvDev").split("%")[0] == f"{shown['deviation']:.2f}"
    whole = recount(state, d["plan"], country=read(state))["all_in_one_piece"]
    assert page.text_content("#kvContig") == ("yes" if whole else "no")
    assert page.problems == []


@pytest.mark.parametrize("state", ["RI", "HI", "WY"])
def test_draw_opens_the_state_in_the_link(visit, state):
    page = visit(f"draw/?state={state}")
    d = state_data(state)
    assert page.evaluate("[S.data.abbr, S.prep.n, S.k]") == [state, d["n"], d["seats"]]
    assert page.text_content("#sub").startswith(f"{d['name']}: {d['seats']} district{'s' if d['seats'] > 1 else ''}, ")
    assert page.evaluate("Array.from(S.officialLabels)") == d["current"]
    assert page.problems == []


def test_unknown_state_code_leaves_fair_lines_usable(visit):
    page = visit("fair-lines/#ZZ")
    assert page.inner_text("#stateTitle") == "Pennsylvania"
    assert page.problems == []


def test_unknown_state_code_leaves_draw_usable(visit):
    page = visit("draw/?state=ZZ")
    assert page.text_content("#msg") == "This link names no known state, so this is Pennsylvania."
    assert page.evaluate("[S.data.abbr, S.k]") == ["PA", 17]
    # An unknown code goes into no request, so nothing fails.
    assert not [u for u in page.urls if "ZZ.json" in u] and page.problems == []


# ---------------------------------------------------------------- fair-lines: solver and slider

def solve(page, clock):
    """Press "Draw a new map" with a fixed clock (the page seeds its start from the clock)."""
    page.evaluate("clock => { Date.now = () => clock; }", clock)
    page.click("#btnGen")
    page.wait_for_selector("#logList li.done", state="attached", timeout=60_000)  # the steps are inside a closed fold
    page.wait_for_function("!document.getElementById('btnGen').textContent.includes('Stop')")
    return page.evaluate("onScreen.state()")


@pytest.mark.parametrize("state", ["NM", "HI", "SC"])
def test_fair_lines_solve_is_balanced_contiguous_and_repeatable(visit, state):
    page = visit(f"fair-lines/#{state}")
    seats = state_data(state)["seats"]
    first = solve(page, 1_000_000)
    found = measure(first["labels"], state, seats)
    assert first["k"] == seats
    assert found["deviation"] < 0.5
    # The scorecard shows the numbers of this very map.
    assert page.text_content("#kvDev").split("%")[0] == f"{found['deviation']:.2f}"
    assert page.text_content("#kvCty") == str(found["split"])
    # In one piece on the real borders, and the length of those borders.
    real = recount(state, first["labels"], country=read(state))
    assert real["all_in_one_piece"], real["pieces"]
    assert page.text_content("#kvCut") == f"{real['border_cut_km']:,.0f} km"
    # The same start gives the same map, and the page says so. Another start gives another map in a state with several good
    # maps; in New Mexico the best of eight starts is one and the same map.
    assert solve(page, 1_000_000)["labels"] == first["labels"]
    assert "The same map came out again." in page.text_content("#verdict")
    if state == "SC":
        assert solve(page, 2_000_000)["labels"] != first["labels"]
        assert "The same map" not in page.text_content("#verdict")
    assert page.problems == []


def test_least_change_slider_ends_at_the_official_and_the_fair_map(visit):
    page = visit("fair-lines/#NM")
    d = state_data("NM")

    def slide(value):
        page.evaluate("""value => { const s = document.getElementById('lcSlider');
          s.value = value; s.dispatchEvent(new Event('input')); s.dispatchEvent(new Event('change')); }""", value)
        words = {0: "Official", 100: "Solver map"}.get(value, "% of people are in a different district")
        page.wait_for_function("w => document.getElementById('lcOut').textContent.includes(w)", arg=words)
        return page.evaluate("onScreen.state().labels")

    def same_map(a, b):
        return len(set(zip(a, b))) == len(set(a)) == len(set(b))

    official, middle, fair = slide(0), slide(50), slide(100)
    assert fair == d["plan"]
    assert same_map(official, d["current"])
    slide(50)
    # The page states the share of people whose district differs from the official one.
    moved = sum(p for p, a, b in zip(d["pop"], middle, official) if a != b) / sum(d["pop"])
    numbers = measure(middle, "NM", 3)
    text = page.text_content("#lcOut")
    assert text.startswith(f"{100 * moved:.1f}% of people")
    border = recount("NM", middle, country=read("NM"))["border_cut_km"]
    assert f"{border:,.0f} km of borders between districts" in text
    assert f"worst population gap {numbers['deviation']:.2f}%" in text
    assert page.problems == []


def test_scorecard_counts_votes_and_seats_correctly(visit):
    page = visit("fair-lines/#NM")
    d = state_data("NM")
    for election in ("pres2016", "pres2020", "pres2024"):
        page.click(f"[data-el={election}]")
        dem = np.bincount(d["plan"], d["elections"][election]["d"])
        rep = np.bincount(d["plan"], d["elections"][election]["r"])
        assert page.text_content("#stD") == str((dem > rep).sum())
        assert page.text_content("#stR") == str((rep > dem).sum())
        share = 100 * dem.sum() / (dem + rep).sum()
        assert page.text_content("#kvVote") == f"D {share:.1f}% · R {100 - share:.1f}%"  # of the two parties; the label says so
        # Wasted votes: all votes for the loser, and the winner's votes above half.
        half = (dem + rep) / 2
        wasted_dem = np.where(dem > rep, dem - half, dem).sum()
        wasted_rep = np.where(dem > rep, rep, rep - half).sum()
        gap = 100 * (wasted_dem - wasted_rep) / (dem + rep).sum()
        assert abs(gap) >= 0.5
        assert page.text_content("#kvEG") == f"{abs(gap):.1f}% → {'R' if gap > 0 else 'D'}"
    assert page.problems == []


# ---------------------------------------------------------------- draw


def test_draw_finish_completes_a_started_map(visit):
    page = visit("draw/?state=NM")
    # Click the block group nearest the north-west corner, then accept the district that grows.
    spot = page.evaluate("""() => {
      const P = S.prep, V = S.V, box = document.getElementById('ov').getBoundingClientRect();
      let best = 0;
      for (let i = 0; i < P.n; i++) if (P.y[i] - P.x[i] > P.y[best] - P.x[best]) best = i;
      return [box.left + V.ux[best] / V.dpr, box.top + V.uy[best] / V.dpr];
    }""")
    page.mouse.click(*spot)
    assert page.is_visible("#prop")
    page.keyboard.press("Enter")
    assert page.text_content("#dcount") == "1 of 3"
    started = page.evaluate("Array.from(S.labels)")
    assert set(started) == {-1, 0}

    page.click("#finish")
    page.wait_for_function("S.sol && S.sol.stage === 'done' && !S.running", timeout=30_000)
    finished = page.evaluate("Array.from(S.sol.labels)")
    found = measure(finished, "NM", 3)
    assert found["pieces"] == 3
    assert found["deviation"] < 0.5, "the page's default tolerance"
    # Finish may adjust the border of the drawn district, within the 10% budget, and no more.
    pop = np.asarray(state_data("NM")["pop"])
    drawn = np.asarray(page.evaluate("Array.from(S.labels)"))
    mine = drawn >= 0
    changed = pop[mine & (np.asarray(finished) != drawn)].sum()
    budget = float(page.input_value("#budget")) / 100
    assert changed <= budget * pop[mine].sum()
    assert page.problems == []


# ---------------------------------------------------------------- regions


def regions_map(page):
    """The new state of each of the 435 districts, and the districts and pieces of each new state."""
    d = json.loads((SITE / "data" / "borderless.json").read_text())
    owner = np.array(page.evaluate("Array.from(S.map)"))
    links = np.array(d["pair"] + [v for a, b, _ in d["water"] for v in (a, b)]).reshape(-1, 2)
    links = links[owner[links[:, 0]] == owner[links[:, 1]]]
    graph = coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), shape=(435, 435))
    return np.bincount(owner, minlength=50).tolist(), connected_components(graph, directed=False)[0]


def test_regions_page_controls_and_simulator_work(visit):
    """More about this page, with an independent recount: tests/test_site_new_states.py."""
    page = visit("regions/")
    seats = page.evaluate("D.states.map(s => s[2])")
    assert sum(seats) == 435
    page.click("#sizeToday")
    page.wait_for_function("S.run === 0", timeout=30_000)
    assert regions_map(page) == (seats, 50), "each new state keeps its seats and is one piece"

    lines = "document.getElementById('l-old').getAttribute('d') + document.getElementById('l-new').getAttribute('d')"
    before = page.evaluate(lines)
    page.check("#oldLines")
    assert page.evaluate(lines) != before
    page.click("#showToday")
    assert page.get_attribute("#showToday", "aria-pressed") == "true"
    assert page.get_attribute("#showNew", "aria-pressed") == "false"
    page.click("#showNew")

    page.locator("#rows button").first.click()
    assert page.locator("#rows tr.hi").count() == 1

    drawn = page.evaluate("Array.from(S.map)")
    page.click("#sizeToday")
    page.wait_for_function("S.run === 0", timeout=30_000)
    assert page.evaluate("Array.from(S.map)") != drawn
    assert regions_map(page) == (seats, 50)
    page.click("#undo")
    assert page.evaluate("Array.from(S.map)") == drawn
    assert page.problems == []


# ---------------------------------------------------------------- keyboard


@pytest.mark.parametrize("path, wanted", [
    ("", {"themeBtn"}),
    ("fair-lines/#NM", {"themeBtn", "natViewMos", "natSize", "btnNatSolve", "statePick", "btnGen", "kMinus", "kPlus", "stZin", "colDistrict",
                        "showCur", "showMesh", "btnLink", "btnPic", "lcSlider", "btnDrag", "btnPaint", "btnReset", "el-pres2020", "swing"}),
    ("draw/?state=WY", {"theme", "t-seed", "t-pan", "cmode", "tol", "el", "v-mine", "v-off", "budget"}),
    ("regions/", {"theme", "draw", "less", "count", "more", "sizeToday", "map", "zin", "showToday", "showSolver", "showNew", "showNone", "house", "oldLines",
                  "compare", "county", "year", "scroll"}),
    ("state/#NE", {"theme", "state", "go", "v-one", "v-all", "v-agree"} | {"b-" + m for m in ("official", "solver", "short", "county", "cuts", "mesh", "mix")}
     | {"x-" + m for m in ("official", "solver", "short", "county", "cuts", "mesh")}),
], ids=["landing", "fair-lines", "draw", "regions", "state"])
def test_tab_key_reaches_the_main_controls(visit, path, wanted):
    page = visit(path)
    if path == "regions/":
        page.locator("#votes").evaluate("e => { e.open = true; }")
        page.locator("#official").evaluate("e => { e.open = true; }")
        page.click("#draw")  # the buttons under the map come with the first new map
        page.wait_for_function("S.map !== null && S.run === 0", timeout=30_000)
        page.evaluate("document.activeElement.blur()")
    reached, links = set(), set()
    for _ in range(100):
        page.keyboard.press("Tab")
        here = page.evaluate("[document.activeElement.id, document.activeElement.pathname || '']")
        reached.add(here[0])
        links.add(here[1])
        if wanted <= reached and path:
            break
    assert wanted <= reached, wanted - reached
    if not path:
        assert {MOUNT + p for p in ("play/", "draw/", "state/", "regions/", "fair-lines/")} <= links


def test_landing_says_the_problem_and_shows_the_first_demo_on_a_phone(visit):
    page = visit("", **PHONE)
    assert "voting district" in page.inner_text(".lede") and "redrawn" in page.inner_text(".lede")
    first = page.locator("a.card").first.bounding_box()
    assert first["y"] + first["height"] <= PHONE["viewport"]["height"]
    second = page.locator("a.card h2").nth(1).bounding_box()
    assert second["y"] + second["height"] <= PHONE["viewport"]["height"]
    for picture in page.locator("img").all():
        assert picture.get_attribute("width") == "800" and picture.get_attribute("height") == "400"


def test_a_focused_button_works_with_the_enter_key(visit):
    page = visit("regions/")
    page.focus("#draw")
    page.keyboard.press("Enter")
    page.wait_for_function("S.map !== null && S.run === 0", timeout=30_000)
    assert page.get_attribute("#showNew", "aria-pressed") == "true"


@pytest.mark.parametrize("name", ["index.html", "play/index.html", "draw/index.html", "fair-lines/index.html", "regions/index.html", "state/index.html"])
def test_every_page_starts_with_its_doctype(name):
    """Without this line a browser lays the page out by its old rules."""
    assert re.match(r'<!doctype html>\s*<html lang="en">', (SITE / name).read_text(encoding="utf-8"), re.I)


def test_numbers_on_the_paint_buttons_can_be_read():
    """WCAG asks for a contrast of 4.5 between the number and the color of its district, in both themes."""
    def light(color):
        parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4) for w, p in zip((0.2126, 0.7152, 0.0722), parts))

    html = (SITE / "fair-lines" / "index.html").read_text(encoding="utf-8")
    themes = re.findall(r"((?:--d\d: *#[0-9a-f]{6}; *)+)\s*--on-d: *(#[0-9a-f]{6})", html)
    assert len(themes) == 3
    for colors, number in themes:
        fills = re.findall(r"#[0-9a-f]{6}", colors)
        assert len(fills) == 8
        for fill in fills:
            low, high = sorted((light(fill), light(number)))
            assert (high + 0.05) / (low + 0.05) >= 4.5, f"{number} on {fill}"
