"""After Stop, the scorecard must describe the map that is on screen."""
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


def pieces(labels, edges):
    """How many districts are in one piece."""
    parent = list(range(len(labels)))

    def root(i):
        while parent[i] != i:
            parent[i] = i = parent[parent[i]]
        return i

    for a, b in edges:
        if labels[a] == labels[b]:
            parent[root(a)] = root(b)
    roots = {}
    for i, label in enumerate(labels):
        roots.setdefault(label, set()).add(root(i))
    return sum(len(r) == 1 for r in roots.values())


def test_stop_scores_the_unfinished_map(visit):
    data = json.loads((SITE / "data" / "PA.json").read_text())
    seats = data["seats"]
    page = visit("fair-lines/#PA")
    page.wait_for_function("document.getElementById('loading').hidden")
    # Record each map that the solver hands to the page; the last one stays on screen after Stop.
    page.evaluate("""() => { const run = DistrictEngine.run; DistrictEngine.run = (...args) => {
        const steps = run(...args);
        return { next() { const r = steps.next(); if (r.value) window.shown = Array.from(r.value.labels); return r; } }; }; }""")
    page.click("#btnGen")
    page.wait_for_function("document.querySelectorAll('#logList li').length >= 4")
    page.click("#btnGen")
    page.wait_for_timeout(300)
    assert "Stop" not in page.inner_text("#btnGen")
    labels = page.evaluate("window.shown")

    people = [0] * seats
    for label, count in zip(labels, data["pop"]):
        people[label] += count
    equal = sum(people) / seats
    gap = max(abs(p / equal - 1) for p in people) * 100
    assert gap > 0.2, "the solve must be stopped before it is finished"
    assert float(page.text_content("#kvDev").split("%")[0]) == pytest.approx(gap, abs=0.0051)
    edges = list(zip(data["edges"][::2], data["edges"][1::2]))
    assert page.text_content("#kvContig") == ("yes" if pieces(labels, edges) == seats else "no")
    assert page.text_content("#mapState") == "your map"
    assert page.text_content("#stDelta") != "the fair map"
