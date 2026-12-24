"""scripts/verify_site.py must report every failure except a blocked Google Fonts request."""
import importlib.util
import os
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_site.py"
FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono">'


@pytest.fixture(scope="module")
def errors_of():
    """errors_of(html) loads a page and returns what the verifier's `watch` records."""
    from playwright.sync_api import sync_playwright  # a missing package or browser is a failure

    spec = importlib.util.spec_from_file_location("verify_site", SCRIPT)
    verify_site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify_site)
    usual = "/opt/pw-browsers/chromium"
    path = os.environ.get("PW_CHROMIUM") or (usual if os.path.exists(usual) else None)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=path)

        def load(html):
            page, errors = browser.new_page(), []
            verify_site.watch(page, errors)
            page.route("**/*", lambda route: route.abort())  # no host answers but the two below
            page.route("http://site.test/", lambda route: route.fulfill(body=html, content_type="text/html"))
            page.route("http://site.test/gone.png", lambda route: route.fulfill(status=404, body=""))
            page.goto("http://site.test/")
            page.wait_for_load_state("networkidle")
            page.close()
            return errors

        yield load
        browser.close()


def test_a_blocked_font_is_not_an_error(errors_of):
    assert errors_of("<!doctype html>" + FONT) == []


@pytest.mark.parametrize("broken, sign", [
    ('<script src="https://missing.invalid/lib.js"></script>', "requestfailed: https://missing.invalid/lib.js"),
    ('<img src="gone.png" alt="">', "HTTP 404: http://site.test/gone.png"),
    ("<script>throw new Error('ERR_ in a page error')</script>", "pageerror: ERR_ in a page error"),
    ("<script>console.error('ERR_ in the console')</script>", "ERR_ in the console"),
])
def test_every_other_failure_is_reported(errors_of, broken, sign):
    assert sign in errors_of("<!doctype html>" + FONT + broken)
