""""Draw it fresh" must never end with an empty or badly unequal district."""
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


@pytest.mark.parametrize("abbr, clock", [
    ("NV", 1003),  # one of four districts ended with nobody in it
    ("NV", 1031),  # the largest gap ended at 11%
    ("UT", 1027),  # one of four districts ended with nobody in it
    ("NV", 1000),  # a start that works the first time
])
def test_a_fresh_map_has_equal_districts(visit, abbr, clock):
    data = json.loads((SITE / "data" / f"{abbr}.json").read_text())
    page = visit(f"fair-lines/#{abbr}", reduced_motion="reduce")  # solves without the animation
    page.wait_for_function("document.getElementById('loading').hidden")
    # The page seeds its random start with the clock, so a fixed clock repeats one start exactly.
    page.evaluate("""clock => { Date.now = () => clock; const stats = DistrictEngine.stats;
        DistrictEngine.stats = (prep, labels, k) => { window.scored = Array.from(labels); return stats(prep, labels, k); }; }""", clock)
    page.click("#btnGen")
    page.wait_for_selector("#logList li.done", state="attached", timeout=60000)
    page.wait_for_function("!document.getElementById('btnGen').textContent.includes('Stop')")
    people = [0] * data["seats"]
    for label, count in zip(page.evaluate("window.scored"), data["pop"]):
        people[label] += count
    equal = sum(people) / len(people)
    assert max(abs(p / equal - 1) for p in people) < 0.01, people
    assert "balanced" in page.text_content("#kvDev")
    retries = page.locator("#logList li", has_text="new random centres").count()
    assert (retries == 0) == (clock == 1000)
