"""Each solve of the whole country must start clean, and Stop must end it."""
import functools
import http.server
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
def page(visit):
    page = visit("fair-lines/#WY")
    page.wait_for_function("document.getElementById('loading').hidden")
    page.evaluate("""() => { const Real = window.Worker; window.solvers = 0;
        window.Worker = class extends Real {
            constructor(...a) { super(...a); window.solvers++; }
            terminate() { window.solvers--; super.terminate(); } }; }""")
    yield page
    page.close()


def log_shows(page, text):
    page.wait_for_function("t => document.getElementById('natLog').textContent.includes(t)", arg=text, polling=20, timeout=60000)


def test_a_stop_before_the_first_map_does_not_show_the_solve_before_it(page):
    page.click("#btnNatSolve")
    log_shows(page, "Making people equal")
    page.click("#btnNatStop")
    log_shows(page, "Stopped early.")
    page.evaluate("Worker.prototype.postMessage = () => {}")  # the solver never gets its work, so there is no first map
    page.click("#btnNatSolve")
    log_shows(page, "Drawing…")
    page.wait_for_timeout(600)  # an earlier press would count as the second half of a double press
    page.click("#btnNatStop")
    assert page.text_content("#natLog") == "Stopped before the first map."
    assert page.text_content("#natChip") == "solver map in each state"
    assert page.is_disabled("#natShowFree")  # no borderless map to show
    assert page.evaluate("window.solvers") == 0


def test_two_clicks_during_the_download_start_one_solve(page):
    page.evaluate("() => { const b = document.getElementById('btnNatSolve'); b.click(); setTimeout(() => b.click(), 20); }")
    log_shows(page, "Making people equal")
    assert page.evaluate("window.solvers") == 1
    page.click("#btnNatStop")
    assert page.evaluate("window.solvers") == 0  # Stop leaves no solver behind
