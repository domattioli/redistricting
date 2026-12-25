"""embed/README.md and embed/manifest.json must describe the site that is really shipped."""
import functools
import http.server
import json
import os
import re
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
README = (ROOT / "embed" / "README.md").read_text()
MANIFEST = json.loads((ROOT / "embed" / "manifest.json").read_text())
STATE_FILES = sorted((SITE / "data").glob("[A-Z][A-Z].json"))


def megabytes(*paths):
    files = [f for p in paths for f in ([p] if p.is_file() else p.rglob("*")) if f.is_file()]
    return sum(f.stat().st_size for f in files) / 1e6


def files_of(entry):
    """The shipped files that a "path" of the manifest stands for."""
    path = entry["path"]
    if path.startswith("("):
        return [SITE / "draw" / "index.html"]
    if "<ST>" in path:
        return sorted(ROOT.glob(path.replace("<ST>", "[A-Z][A-Z]")))
    return [ROOT / path]


def policy(landing=False, play=False):
    """The Content-Security-Policy that the README lists, as {directive: sources}."""
    section = README.split("## Content-Security-Policy")[1].split("\n## ")[0]
    found = {}
    for bullet in re.findall(r"^- (.*)$", section, re.M):
        if bullet.startswith("landing page") and not landing:
            continue
        if bullet.startswith("`play/`") and not play:
            continue
        for directive, sources in re.findall(r"`((?:script|style|font|worker|img|connect)-src) ([^`]+)`", bullet):
            found.setdefault(directive, set()).update(sources.split())
    return found


def test_sizes_and_file_counts_are_right():
    totals = MANIFEST["totals"]
    whole, data = megabytes(SITE), megabytes(SITE / "data")
    assert totals["site_mb"] == pytest.approx(whole, abs=0.06)
    assert totals["site_data_mb"] == pytest.approx(data, abs=0.06)
    assert totals["site_without_data_mb"] == pytest.approx(whole - data, abs=0.06)
    assert f"`site/` is {totals['site_mb']} MB, of which `site/data/` is {totals['site_data_mb']} MB" in README
    for toy in MANIFEST["toys"]:
        for entry in toy["data"]["files"]:
            found = files_of(entry)
            assert found, entry["path"]
            assert entry["mb"] == pytest.approx(megabytes(*found), abs=0.06), entry["path"]
            count = re.match(r"(?:same )?(\d+) files", entry.get("note", ""))
            if count:
                assert int(count.group(1)) == len(found), entry["path"]
        fetched = [f for e in toy["data"]["files"] if not e["path"].startswith("(") for f in files_of(e)]
        assert toy["data"]["total_mb"] == pytest.approx(megabytes(*fetched), abs=0.06), toy["id"]


def test_state_file_range_is_right():
    note = MANIFEST["toys"][0]["data"]["files"][1]["note"]
    low, high = map(float, re.search(r"([\d.]+) to ([\d.]+) MB each", note).groups())
    sizes = [megabytes(f) for f in STATE_FILES]
    assert low == pytest.approx(min(sizes), abs=0.005)
    assert high == pytest.approx(max(sizes), abs=0.05)
    assert f"<ST>.json x{len(STATE_FILES)}" in README


def test_readme_tree_names_every_part_of_the_site():
    tree = README.split("```")[1]
    parts = {p.name for p in SITE.iterdir()} - {"README.md", "SYNC.json"}
    assert {name for name in parts if name not in tree} == set()


@pytest.fixture(scope="module")
def strict_site():
    """The site served with the documented policy; anything the policy does not name is refused."""
    from playwright.sync_api import sync_playwright  # a missing package or browser is a failure

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def end_headers(self):
            rules = policy(landing=self.path == "/", play=self.path.startswith("/play/"))
            text = "; ".join(f"{name} {' '.join(sorted(sources))}" for name, sources in rules.items())
            self.send_header("Content-Security-Policy", "default-src 'none'; " + text)
            super().end_headers()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    usual = "/opt/pw-browsers/chromium"
    path = os.environ.get("PW_CHROMIUM") or (usual if os.path.exists(usual) else None)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=path)
        yield browser, f"http://127.0.0.1:{server.server_address[1]}/"
        browser.close()
    server.shutdown()


def until(page, test):
    """Wait for a condition without eval, which the policy forbids."""
    for _ in range(300):
        if page.evaluate(test):
            return
        page.wait_for_timeout(50)
    raise AssertionError("timed out: " + test)


@pytest.mark.parametrize("path, ready, data", [
    ("", "document.readyState === 'complete'", []),
    ("fair-lines/#WY", "document.getElementById('loading').hidden", ["data/us.json", "data/WY.json", "data/graphs/WY.json", "data/shapes/WY.json"]),
    ("play/", "window.__ready === true", ["data/play/us.json", "data/play/shapes.json", "data/play/presets.json"]),
    ("draw/", "window.__ready === true", []),
    ("draw/?state=WY", "window.__ready === true", ["data/WY.json", "data/graphs/WY.json", "data/layers/WY.json", "data/shapes/WY.json"]),
    ("regions/", "window.__ready === true", ["data/borderless.json", "data/us_districts.json"]),
    ("state/#NE", "window.__ready === true", ["data/us.json", "data/maps/numbers.json", "data/NE.json", "data/maps/NE.json"]),
])
def test_page_works_under_the_documented_policy(strict_site, path, ready, data):
    browser, url = strict_site
    page = browser.new_page()
    problems, requests = [], []
    for font_host in ("https://fonts.googleapis.com/**", "https://fonts.gstatic.com/**"):
        page.route(font_host, lambda route: route.fulfill(body="", content_type="text/css"))
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.goto(url + path)
    until(page, ready)
    page.wait_for_load_state("networkidle")
    assert problems == []
    fetched = [r.removeprefix(url) for r in requests if r.startswith(url + "data/")]
    assert sorted(fetched) == sorted(data)
    assert all(r.startswith((url, "data:", "blob:")) for r in requests), requests
    if path:
        assert page.evaluate("[...document.fonts].filter(f => f.status === 'loaded').length") > 0
    if path.startswith("fair-lines"):  # the size overlay is a data: image, the national solve a blob: worker
        page.click("#natSize")
        until(page, "document.getElementById('natSfLegend').hidden === false")
        page.click("#natViewMos")
        page.click("#btnNatSolve")
        until(page, "/Making people equal/.test(document.getElementById('natLog').textContent)")
        assert problems == []
    page.close()
