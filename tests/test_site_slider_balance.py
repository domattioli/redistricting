"""The slider and "Move centres" promise balanced districts, so they must deliver them."""
import functools
import http.server
import json
import os
import threading
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[1] / "site"


@pytest.fixture(scope="module")
def visit():
    """visit(path, **context options) opens a page of site/. A missing browser is a failure, not a skip."""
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

        def open_page(path, **options):
            page = browser.new_page(**{"viewport": {"width": 1280, "height": 900}, **options})
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/{path}")
            return page

        yield open_page
        browser.close()
    server.shutdown()


@pytest.fixture
def virginia(visit):
    """Virginia, the state with the largest gaps before the fix; `scored` is the map on screen."""
    page = visit("fair-lines/#VA")
    page.wait_for_function("document.getElementById('loading').hidden")
    page.evaluate("""() => { const stats = DistrictEngine.stats;
        DistrictEngine.stats = (prep, labels, k) => { window.scored = Array.from(labels); return stats(prep, labels, k); }; }""")
    yield page
    page.close()


def largest_gap(page):
    """The population gap of the map on screen in percent, counted from the data file."""
    data = json.loads((SITE / "data" / "VA.json").read_text())
    people = [0] * data["seats"]
    for label, count in zip(page.evaluate("window.scored"), data["pop"]):
        people[label] += count
    equal = sum(people) / len(people)
    gap = max(abs(p / equal - 1) for p in people) * 100
    assert float(page.text_content("#kvDev").split("%")[0]) == pytest.approx(gap, abs=0.0051)
    return gap


@pytest.mark.parametrize("position", [80, 50, 20])
def test_slider_maps_have_equal_districts(virginia, position):
    page = virginia
    page.locator("#lcSlider").fill(str(position))
    page.wait_for_function("document.getElementById('lcPlot').hasAttribute('hidden') === false", timeout=60000)
    page.wait_for_timeout(300)
    assert page.text_content("#mapState") != "fair map"
    assert largest_gap(page) < 1


def test_a_moved_centre_leaves_equal_districts(virginia):
    page = virginia
    page.click("#btnDrag")
    page.locator("#overlay").scroll_into_view_if_needed()
    box = page.locator("#overlay").bounding_box()
    held = False
    for y in range(int(box["y"]) + 20, int(box["y"] + box["height"]), 22):  # look for the handle of a centre
        for x in range(int(box["x"]) + 20, int(box["x"] + box["width"]), 22):
            page.mouse.move(x, y)
            page.mouse.down()
            held = page.evaluate("document.getElementById('stage').style.cursor") == "grabbing"
            if held:
                break
            page.mouse.up()
        if held:
            break
    assert held
    page.mouse.move(x - 60, y + 20, steps=3)
    page.mouse.up()
    page.wait_for_timeout(500)
    assert largest_gap(page) < 1
