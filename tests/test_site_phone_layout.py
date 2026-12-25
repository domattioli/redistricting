"""Every page must fit a phone screen and name its language."""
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


@pytest.mark.parametrize("path", ["", "fair-lines/#WY", "draw/?state=WY", "regions/", "regions/#view=none", "state/", "state/#NE&map=mix&view=agree"])
def test_page_uses_the_width_of_a_phone(visit, path):
    page = visit(path, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page.wait_for_load_state("networkidle")
    # Without a viewport tag a phone lays the page out about 980 px wide and shrinks it.
    assert page.evaluate("innerWidth") == 390
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert page.evaluate("document.documentElement.lang") == "en"
