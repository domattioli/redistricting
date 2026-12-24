"""The draw page must name official districts by the number they have in their own state."""
import functools
import http.server
import json
import os
import re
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


@pytest.mark.parametrize("query, states", [
    ("?region=PA", ["PA", "NJ", "DE", "MD", "WV"]),
    ("?region=CA", ["CA", "OR", "NV", "AZ"]),
    ("?region=TX", ["TX", "OK", "LA", "AR", "NM"]),
    ("?state=NJ", ["NJ"]),
])
def test_hover_text_names_the_district_of_the_state(visit, query, states):
    # What each state's own file says: the districts of every (county, population) pair.
    known = {}
    for abbr in states:
        data = json.loads((SITE / "data" / f"{abbr}.json").read_text())
        for county, people, district in zip(data["cty"], data["pop"], data["current"]):
            name = data["counties"][county]["name"]
            known.setdefault((abbr, name, people), set()).add(district + 1)

    page = visit(f"draw/{query}")
    page.wait_for_function("window.__ready === true", timeout=60000)
    page.locator("#ov").scroll_into_view_if_needed()
    texts = page.evaluate("""() => {
        const map = document.getElementById('ov'), box = map.getBoundingClientRect(), seen = new Set();
        for (let y = 4; y < box.height; y += 14) for (let x = 4; x < box.width; x += 14) {
            map.dispatchEvent(new PointerEvent('pointermove', { clientX: box.left + x, clientY: box.top + y, pointerId: 1, bubbles: true }));
            seen.add(document.getElementById('hover').textContent);
        }
        return [...seen]; }""")
    checked = set()
    for text in texts:
        found = re.match(r"(?:([A-Z]{2}) · )?(.*) Co\..* · ([\d,]+) people · official (\d+)$", text)
        if not found:
            continue
        abbr, county, people, district = found.groups()
        key = (abbr or states[0], county, int(people.replace(",", "")))
        assert int(district) in known[key], text
        checked.add(key[0])
    assert checked == set(states)
