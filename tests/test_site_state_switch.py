"""The state on screen must always be the state chosen last, however slow the downloads are."""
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


LOADED = "document.getElementById('loading').hidden && document.getElementById('logList').children.length > 0"


@pytest.fixture
def held(visit):
    """Rhode Island is open; downloads of Ohio wait in `requests` until the test lets them go on."""
    page, requests = visit("fair-lines/#RI"), []
    page.wait_for_function(LOADED)
    page.route("**/data/OH.json", lambda route: requests.append(route))
    yield page, requests
    page.close()


def assert_shows(page, abbr, name):
    data = json.loads((SITE / "data" / f"{abbr}.json").read_text())
    assert page.input_value("#statePick") == abbr
    assert page.inner_text("#stateTitle") == name
    kicker = page.text_content("#stateKicker")
    assert f"{data['seats']} seat" in kicker and f"{data['n']:,} block groups" in kicker
    assert page.text_content("#kOut").split()[0] == str(data["seats"])


def test_a_slow_download_does_not_replace_a_later_choice(held):
    page, requests = held
    page.select_option("#statePick", "OH")
    page.select_option("#statePick", "WY")
    page.wait_for_function("document.getElementById('stateKicker').textContent.includes('1 seat ')")
    with page.expect_response("**/data/OH.json"):
        requests[0].continue_()
    page.wait_for_timeout(1500)  # the page would need this long to put the late file on screen
    assert_shows(page, "WY", "Wyoming")


def test_a_solve_started_during_the_download_does_not_draw_on_the_new_state(held):
    page, requests = held
    page.select_option("#statePick", "OH")
    page.evaluate("document.getElementById('btnGen').click()")  # still solves Rhode Island
    page.wait_for_timeout(100)
    requests[0].continue_()
    page.wait_for_function(LOADED + " && document.getElementById('stateKicker').textContent.includes('15 seats')")
    page.wait_for_timeout(1500)
    assert_shows(page, "OH", "Ohio")
    assert "Stop" not in page.inner_text("#btnGen")
    assert page.text_content("#mapState") == "solver map"
