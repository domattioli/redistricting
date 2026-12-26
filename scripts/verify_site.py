#!/usr/bin/env python3
"""Playwright smoke test of site/: python scripts/verify_site.py [--shots]
Serves site/ under the SUBPATH /projects/imaginary-maps/ (any request outside that prefix is a 404, so a leading-slash URL
or a ../ escape in a page fails the test) and a second, CORS-enabled data-only server on another port.
Checks, with zero console errors and zero 4xx/failed requests:
  subpath run: landing links; fair-lines PA solve + national view; draw seeds + Finish, ?state=OH and ?region=PA; regions; state.
  override run: window.REDISTRICTING_DATA_BASE (init script) points fair-lines and draw at the second server; the data
  requests really go there and none go to the first server's /data/. A ?data-base= link must have no effect.
--shots also renews the pictures in docs/img and site/img; --thumbs renews only the two landing thumbnails (site/img/*.webp).
Set PW_CHROMIUM to a chromium executable if Playwright's pinned build is not installed."""
import functools, http.server, io, os, re, shutil, sys, threading
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PREFIX = "/projects/imaginary-maps/"


def iframe(toy, src):
    """The first iframe that embed/README.md recommends for a toy, pointed at src."""
    guide = (ROOT / "embed" / "README.md").read_text()
    found = re.search(r'<iframe src="/projects/imaginary-maps/' + toy + r'/[^"]*"(.*?</iframe>)', guide, re.S)
    return f'<iframe src="{src}"' + found.group(1)


SHOTS = "--shots" in sys.argv
THUMBS = SHOTS or "--thumbs" in sys.argv
# Google Fonts are external and optional: without them the pages fall back to system fonts
FONT_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com")
fails = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def serve(directory, prefix="/", cors=False):
    """Static server for `directory`, mounted at URL `prefix`; everything outside the prefix is 404."""
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass

        def translate_path(self, path):
            if not path.startswith(prefix):
                return str(directory / "__outside_mount__")
            return super().translate_path("/" + path[len(prefix):])

        def end_headers(self):
            if cors:
                self.send_header("Access-Control-Allow-Origin", "*")
            super().end_headers()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(directory)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def watch(pg, errs):
    """Collect in `errs` every console error, page error and failed request of a page and its frames.
    Only a request to Google Fonts may fail."""
    def font(url):
        return urlsplit(url).hostname in FONT_HOSTS
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and not font(m.location.get("url") or "") else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("requestfailed", lambda r: errs.append("requestfailed: " + r.url) if not font(r.url) else None)
    pg.on("response", lambda r: errs.append(f"HTTP {r.status}: {r.url}") if r.status >= 400 and not font(r.url) else None)


def thumbnail(png, name):
    """Save a picture of a map as the 800x400 landing thumbnail site/img/<name>.webp, trimmed to the map."""
    from PIL import Image, ImageChops
    im = Image.open(io.BytesIO(png)).convert("RGB")
    ground = im.getpixel((4, 4))
    box = ImageChops.difference(im, Image.new("RGB", im.size, ground)).point(lambda v: 255 if v > 12 else 0).getbbox()
    im = im.crop(box)
    scale = min(776 / im.width, 376 / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    out = Image.new("RGB", (800, 400), ground)
    out.paste(im, ((800 - im.width) // 2, (400 - im.height) // 2))
    out.save(SITE / "img" / f"{name}.webp", quality=80, method=6)


def solve(frame):
    """Press "Draw a new map" on fair-lines and wait for the last step. True if the page then ended the run."""
    frame.click("#btnGen")
    frame.wait_for_selector("#logList li.done", state="attached", timeout=180000)
    frame.wait_for_timeout(500)
    return "Stop" not in frame.inner_text("#btnGen")


def main():
    all_reqs = []
    srv, origin = serve(SITE, PREFIX)
    dsrv, dorigin = serve(SITE / "data", "/", cors=True)  # data-only server for the override run
    base = origin + PREFIX
    with sync_playwright() as p:
        exe = os.environ.get("PW_CHROMIUM")
        args = ["--disable-features=LocalNetworkAccessChecks"]  # lets the cross-origin host test (localhost -> 127.0.0.1) run
        b = p.chromium.launch(executable_path=exe, args=args) if exe else p.chromium.launch(args=args)

        def page(path, w=1360, h=1000, scheme=None, init=None):
            pg = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme)
            pg.errs, pg.reqs = [], []
            if init:
                pg.add_init_script(init)
            pg.on("request", lambda r: (pg.reqs.append(r.url), all_reqs.append(r.url)))
            watch(pg, pg.errs)
            pg.goto(base + path)
            return pg

        # landing
        pg = page("", 1280, 900)
        pg.wait_for_timeout(800)
        check(not pg.errs, f"landing: no console errors {pg.errs}")
        for a in pg.query_selector_all("a.card"):
            href = a.get_attribute("href")
            check((SITE / href / "index.html").exists() or (SITE / href).exists(), f"landing link {href} resolves")
        check([a.get_attribute("href") for a in pg.query_selector_all("a.card")] == ["play/", "draw/"], "landing: the two demos")
        for a in pg.query_selector_all("footer p a"):
            check((SITE / a.get_attribute("href") / "index.html").exists(), f"older demo {a.get_attribute('href')} resolves")

        # play: first map, one rule switched on
        done = "!running && !!shown && shown.done"
        pg = page("play/", scheme="light")
        pg.wait_for_function("window.__ready === true && !!shown && shown.done && !running", timeout=120000)
        check(any(u.endswith("/data/play/us.json") for u in pg.reqs) and not pg.errs, f"play: loads clean {pg.errs}")
        if THUMBS:
            pg.add_style_tag(content="#mapSay, .zoom, #bar { visibility: hidden !important; }")
            thumbnail(pg.locator("#map").screenshot(), "play")
        pg.click('#chips [data-rule="city"]')  # counties and state lines are on from the start
        pg.wait_for_function("location.hash.includes('city:')")
        pg.wait_for_function(done, timeout=120000)
        check(not pg.errs, f"play: a rule redraws the map {pg.errs}")

        # fair-lines: PA solve
        pg = page("fair-lines/#PA")
        pg.wait_for_selector("#btnGen:not([disabled])", timeout=60000)
        pg.wait_for_timeout(1500)
        check(not pg.errs, f"fair-lines: loads clean {pg.errs}")
        ended = solve(pg)
        txt = pg.text_content("#logList")
        check(ended and not pg.errs, f"fair-lines: PA solve ends without errors {pg.errs}")
        check(pg.inner_text("#stateTitle") == "Pennsylvania" and len(txt) > 50, "fair-lines: PA solve produced a log: " + txt.replace("\n", " | ")[:200])
        if SHOTS:
            pg.screenshot(path=str(ROOT / "docs/img/fair-lines-state.png"))
        # borderless view renders (loads national.json)
        pg2 = page("fair-lines/")
        pg2.wait_for_timeout(3000)
        pg2.click("#natViewMos")
        pg2.wait_for_timeout(6000)
        check(not pg2.errs, f"fair-lines: national view loads national.json clean {pg2.errs}")
        if SHOTS:
            pg2.screenshot(path=str(ROOT / "docs/img/fair-lines-borderless.png"))

        # draw: seed + Finish
        pg = page("draw/")
        pg.wait_for_function("window.__ready === true", timeout=120000)
        spot = """([fx, fy]) => { const P = S.prep; let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
          for (let i=0;i<P.n;i++){x0=Math.min(x0,P.x[i]);x1=Math.max(x1,P.x[i]);y0=Math.min(y0,P.y[i]);y1=Math.max(y1,P.y[i]);}
          const tx=x0+fx*(x1-x0), ty=y0+fy*(y1-y0); let best=-1,bd=1e18;
          for (let i=0;i<P.n;i++){ if (S.labels[i]>=0) continue; const d=(P.x[i]-tx)**2+(P.y[i]-ty)**2; if(d<bd){bd=d;best=i;} }
          const r=document.getElementById('ov').getBoundingClientRect(), V=S.V;
          return {x:r.left+V.ux[best]/V.dpr, y:r.top+V.uy[best]/V.dpr}; }"""
        for fx, fy in [(0.12, 0.45), (0.3, 0.7), (0.3, 0.3)]:
            s = pg.evaluate(spot, [fx, fy])
            pg.mouse.click(s["x"], s["y"])
            pg.keyboard.press("Enter")
        used = pg.evaluate("new Set(Array.from(S.labels).filter(l => l >= 0)).size")
        check(used == 3, f"draw: 3 districts accepted (got {used})")
        if SHOTS:
            pg.screenshot(path=str(ROOT / "docs/img/draw-click-to-grow.png"))
        pg.click("#finish")
        pg.wait_for_function("S.sol && S.sol.stage === 'done' && !S.running", timeout=180000)
        r = pg.evaluate("({k: S.k, n: new Set(Array.from(S.sol.labels)).size, neg: Array.from(S.sol.labels).filter(l => l < 0).length})")
        check(r["n"] == r["k"] and r["neg"] == 0, f"draw: Finish completes all {r['k']} districts {r}")
        check(not pg.errs, f"draw: no console errors through Finish {pg.errs}")
        if THUMBS:
            light = page("draw/", scheme="light")
            light.wait_for_function("window.__ready === true", timeout=120000)
            light.click("#quick")
            light.wait_for_function("S.sol && S.sol.stage === 'done' && !S.running", timeout=180000)
            light.uncheck("#trails")  # map only
            light.wait_for_timeout(500)
            thumbnail(light.locator("#map").screenshot(), "draw")
            light.close()
            pg.bring_to_front()
        if SHOTS:
            pg.screenshot(path=str(ROOT / "docs/img/draw-finish-my-map.png"), full_page=True)
            # Improve needs a complete map: a copy of the official one
            pg.evaluate("S.labels.set(S.officialLabels); S.colors = greedyColors(S.labels, S.colors.fill(-1)); setView('mine', true); refreshAll()")
            pg.click("#improve")
            pg.wait_for_function("S.sol && S.sol.mode === 'improve' && !S.running", timeout=180000)
            pg.screenshot(path=str(ROOT / "docs/img/draw-improve-scorecard.png"), full_page=True)
            pg = page("draw/")
            pg.wait_for_function("window.__ready === true", timeout=120000)
            pg.click("#quick")
            pg.wait_for_function("S.sol && S.sol.stage === 'done' && !S.running", timeout=180000)
            pg.screenshot(path=str(ROOT / "docs/img/draw-overview.png"))
        # draw ?state= fetch path (data lives under fair-lines/)
        pg3 = page("draw/?state=OH")
        pg3.wait_for_function("window.__ready === true", timeout=120000)
        check(pg3.evaluate("S.prep.n") > 1000 and not pg3.errs, f"draw: ?state=OH fetches ../data/OH.json {pg3.errs}")
        check(any(u.endswith("/data/layers/OH.json") for u in pg3.reqs), "draw: ?state=OH fetched ../data/layers/OH.json")
        pg4 = page("draw/?region=PA")
        pg4.wait_for_function("window.__ready === true", timeout=120000)
        check(any(u.endswith("/data/regions/PA.json") for u in pg4.reqs) and not pg4.errs, f"draw: ?region=PA fetches ../data/regions/PA.json {pg4.errs}")

        # regions
        pg = page("regions/")
        pg.wait_for_function("window.__ready === true", timeout=60000)
        check(any(u.endswith("/data/borderless.json") for u in pg.reqs) and not pg.errs, f"regions: loads clean {pg.errs}")
        pg.click("#draw")
        pg.wait_for_function("S.map !== null && S.run === 0", timeout=60000)
        check(pg.evaluate("G.pieces") == 50 and not pg.errs, f"regions: one press draws 50 states in one piece {pg.errs}")
        if SHOTS:
            pg.screenshot(path=str(ROOT / "docs/img/regions.png"))
        check(any(u.endswith("/data/us_districts.json") for u in pg.reqs), "regions: district lines come from ../data/us_districts.json")
        for button, view in (("showSolver", "solver"), ("showNone", "none")):
            pg.click("#" + button)
            check(pg.evaluate("S.view") == view and not pg.errs, f"regions: view {view} {pg.errs}")
        # state
        pg = page("state/")
        pg.wait_for_function("window.__ready === true", timeout=60000)
        pg.wait_for_timeout(300)
        if SHOTS:
            pg.screenshot(path=str(ROOT / "docs/img/state.png"))
        check(any(u.endswith("/data/maps/PA.json") for u in pg.reqs) and not pg.errs, f"state: loads clean {pg.errs}")
        pg.click("#b-mix")
        pg.click("#go")
        pg.wait_for_function("S.job", timeout=60000)
        pg.wait_for_function("!S.job", timeout=60000)
        check(any(u.endswith("/fair-lines/index.html") for u in pg.reqs) and not pg.errs, f"state: STAPLE runs live {pg.errs}")
        if SHOTS:
            # embed/manifest.json names these three pictures; the landing picture comes last
            for name in ("state", "regions", "draw-overview"):
                shutil.copyfile(ROOT / f"docs/img/{name}.png", SITE / f"img/{name}.png")
            pg = page("", 1280, 900)
            pg.wait_for_timeout(800)
            pg.screenshot(path=str(ROOT / "docs/img/landing.png"), full_page=True)

        # every request stayed under the mount point (no leading-slash URL, no escape from site/)
        # (a stray request would have been a 404 above; this makes the failure message explicit)
        check(all(u.startswith(base) or not u.startswith(origin) for u in all_reqs), "all same-origin requests are under " + PREFIX)

        # ---- override: REDISTRICTING_DATA_BASE -> second server on another port ----
        init = f"window.REDISTRICTING_DATA_BASE = {dorigin + '/'!r};"
        pg = page("fair-lines/#PA", init=init)
        pg.wait_for_selector("#btnGen:not([disabled])", timeout=60000)
        pg.wait_for_timeout(1500)
        check(not pg.errs, f"override fair-lines: loads clean {pg.errs}")
        check(any(u == dorigin + "/PA.json" for u in pg.reqs) and not any("/data/" in u and u.startswith(origin) for u in pg.reqs),
              "override fair-lines: PA.json came from the second server, none from site/data/")
        ended = solve(pg)
        check(ended and not pg.errs, f"override fair-lines: PA solve with remote data {pg.errs}")
        pg = page("draw/?state=OH", init=init)
        pg.wait_for_function("window.__ready === true", timeout=120000)
        check(pg.evaluate("S.prep.n") > 1000 and not pg.errs, f"override draw: ?state=OH via window global {pg.errs}")
        check(any(u == dorigin + "/OH.json" for u in pg.reqs) and any(u == dorigin + "/layers/OH.json" for u in pg.reqs)
              and not any("/data/" in u and u.startswith(origin) for u in pg.reqs), "override draw: OH.json + layers/OH.json from the second server")
        pg = page("draw/?state=OH&data-base=" + dorigin + "/")
        pg.wait_for_function("window.__ready === true", timeout=120000)
        check(not any(u.startswith(dorigin) for u in pg.reqs) and not pg.errs, f"draw: a ?data-base= link has no effect {pg.errs}")

        # ---- iframe recipes (embed/README.md): (a) same-origin copy of site/, (b) cross-origin host + data from another origin ----
        port = origin.rsplit(":", 1)[1]
        for label, host, setting in (("(a) same-origin", origin, None), ("(b) cross-origin host + data from another origin", f"http://localhost:{port}", init)):
            url = host + "/host.html"
            pg = b.new_page(viewport={"width": 1100, "height": 900})
            errs, reqs = [], []
            watch(pg, errs)
            pg.on("request", lambda r: reqs.append(r.url))
            if setting:  # the line that recipe (b) puts into the toy pages
                pg.add_init_script(setting)
            html = "".join(iframe(toy, f"{origin}{PREFIX}{toy}/{rest}") for toy, rest in (("play", ""), ("fair-lines", "#PA"), ("draw", "?state=OH"), ("regions", ""), ("state", "")))
            pg.route(url, lambda route: route.fulfill(body="<!doctype html><title>host</title>" + html, content_type="text/html"))
            pg.goto(url)
            fl, dr = None, None
            for _ in range(100):
                fl = next((f for f in pg.frames if "/fair-lines/" in f.url), None)
                dr = next((f for f in pg.frames if "/draw/" in f.url), None)
                if fl and dr:
                    break
                pg.wait_for_timeout(100)
            assert fl and dr, [f.url for f in pg.frames]
            fl.wait_for_selector("#btnGen:not([disabled])", timeout=60000)
            dr.wait_for_function("window.__ready === true", timeout=120000)
            ended = solve(fl)
            pg.wait_for_timeout(1500)
            check(ended and not errs and dr.evaluate("S.prep.n") > 1000, f"iframe {label}: all load, PA solves in the sandbox {errs}")
            data = [u for u in reqs if u.endswith(("/PA.json", "/OH.json"))]
            check(data and all(u.startswith(dorigin if setting else origin) for u in data), f"iframe {label}: the map data comes from the right server")
            pg.close()

        b.close()
    srv.shutdown()
    dsrv.shutdown()
    print("FAILED" if fails else "ALL OK")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
