"""Press the solve buttons of a page many times, in every state, and count each finished map again with recount.py.

A page may only say that its districts are in one piece when this finds no broken district::

    python tests/press_solve.py draw                          # all states, 4 presses each
    python tests/press_solve.py draw --states CA+,PA+,TX+     # the maps of several states
    python tests/press_solve.py fair --presses 10 --states PA,OH,HI
    python tests/press_solve.py draw --seed 77 --json out.json

The buttons are the real ones. Math.random is replaced by a generator with a known seed, so a bad map can be made
again: every line names the state, the way and the seed. The exit code is 1 when a map has a district that is empty
or in more than one piece on shared borders plus listed water links, or leaves a block group out.

``WAYS`` holds one function per way to get a map: it gets the page, the state and a seed and returns one district
number per block group. A test can use it too::

    from press_solve import WAYS, press
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recount as rc  # noqa: E402

SITE = Path(__file__).resolve().parents[1] / "site"
STATES = sorted(p.stem for p in (SITE / "data").glob("[A-Z][A-Z].json"))
LIMIT = 600_000     # ms for one solve; the largest states take long on a busy machine

SEED = """seed => { let s = seed >>> 0 || 1; Math.random = () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; }"""


# ---------------------------------------------------------------- draw/

def _draw(page, button):
    page.evaluate("document.getElementById('solver-speed').value = 4")
    page.click(button)
    page.wait_for_function("() => !S.running", timeout=LIMIT)
    return page.evaluate("S.sol && S.sol.stage === 'done' ? Array.from(S.sol.labels) : []")


def _own_districts(page, share):
    """Draw districts at random places, as a visitor does with a click and Accept, until this share of them is there."""
    page.click("#reset") if page.is_enabled("#reset") else None
    return page.evaluate("""share => { let tries = 0; const want = Math.max(1, Math.round(share * S.k));
      while (usedSlots().size < want && tries++ < 4 * S.k) {
        const free = []; for (let u = 0; u < S.prep.n; u++) if (S.labels[u] < 0) free.push(u);
        if (!free.length) break;
        onPoint(free[Math.floor(Math.random() * free.length)], 'new'); accept(); }
      return usedSlots().size; }""", share)


def draw_quick(page, state, seed):
    page.click("#reset") if page.is_enabled("#reset") else None
    return _draw(page, "#quick")


def draw_finish(page, state, seed):
    k = page.evaluate("S.k")
    _own_districts(page, 0.4)
    if k == 1:
        return None                 # one seat: nothing is left for the solver
    # Without room for the rest the button only says so; that is no map.
    return _draw(page, "#finish") or None


def draw_seeds(page, state, seed):
    _own_districts(page, 0.6)
    return _draw(page, "#polish")


def draw_improve(page, state, seed):
    k = page.evaluate("S.k")
    return _draw(page, "#improve") if _own_districts(page, 1) == k else None


# ---------------------------------------------------------------- fair-lines/

RECORD = """() => { if (window.scored) return; window.scored = {}; const stats = DistrictEngine.stats;
  DistrictEngine.stats = function (prep, labels, k) { window.scored = { labels: Array.from(labels), k }; return stats.apply(this, arguments); }; }"""


def fair_fresh(page, state, seed):
    page.evaluate(RECORD)
    page.evaluate("seed => { Date.now = () => 1e6 + 7919 * seed; }", seed)      # the page takes its start from the clock
    page.click("#btnGen")
    page.wait_for_selector("#logList li.done", timeout=LIMIT)
    page.wait_for_function("!document.getElementById('btnGen').textContent.includes('Stop')", timeout=LIMIT)
    return page.evaluate("window.scored.labels")


WAYS = {
    "draw": (lambda st: "draw/?region=" + st[:-1] if st.endswith("+") else "draw/?state=" + st, "window.__ready === true",
             {"quick": draw_quick, "finish": draw_finish, "seeds": draw_seeds, "improve": draw_improve}),
    "fair": (lambda st: "fair-lines/#" + st, "document.getElementById('loading').hidden", {"fresh": fair_fresh}),
}


# ---------------------------------------------------------------- pressing and counting

def press(page, state, way, seed, country=None):
    """One press. Returns the recount of the finished map, or None when the page refuses to solve (see draw_finish)."""
    page.evaluate(SEED, seed)
    labels = way(page, state, seed)
    return None if labels is None else rc.recount(state, labels, country=country)


def is_broken(r):
    return bool(r["empty"] or r["missed_units"] or not r["all_in_one_piece"])


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/"


def main(argv=None):
    from playwright.sync_api import sync_playwright
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("page", choices=sorted(WAYS))
    ap.add_argument("--states", default=",".join(STATES), help="state codes with commas between them (default: all)")
    ap.add_argument("--presses", type=int, default=4, help="presses per state, taking the ways of the page in turn (default 4)")
    ap.add_argument("--ways", help="only these ways, with commas between them")
    ap.add_argument("--seed", type=int, default=1, help="seed of the first press; the next ones count on")
    ap.add_argument("--json", help="write all results to this file")
    a = ap.parse_args(argv)
    path, ready, ways = WAYS[a.page]
    names = a.ways.split(",") if a.ways else list(ways)
    server, url = serve()
    usual = "/opt/pw-browsers/chromium"
    results, broken, refused = [], 0, 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("PW_CHROMIUM") or (usual if os.path.exists(usual) else None))
        for state in a.states.split(","):
            page, errors = browser.new_page(viewport={"width": 1280, "height": 900}), []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url + path(state))
            page.wait_for_function(ready, timeout=60_000)
            country, line = rc.read(state), []
            for i in range(a.presses):
                name, seed, t = names[i % len(names)], a.seed + i, time.time()
                r = press(page, state, ways[name], seed, country)
                if r is None:
                    refused += 1
                    line.append(f"{name}:no map")
                    continue
                bad = is_broken(r)
                broken += bad
                results.append({"state": state, "way": name, "seed": seed, "broken": bad, "seconds": round(time.time() - t, 1),
                                "pieces": r["pieces"], "missed_units": r["missed_units"], "worst_deviation_pct": r["worst_deviation_pct"],
                                "counties_split": r["counties_split"], "mean_polsby_popper": r["mean_polsby_popper"], "loose_pieces": r["loose_pieces"]})
                line.append(f"{name}:{r['in_one_piece']}/{r['districts']} {r['worst_deviation_pct']:.2f}%" + (f" BROKEN (seed {seed})" if bad else ""))
            print(state, " ".join(line), *(["ERRORS", errors] if errors else []), flush=True)
            broken += len(errors)
            page.close()
        browser.close()
    server.shutdown()
    if a.json:
        Path(a.json).write_text(json.dumps(results))
    worst = max((r["worst_deviation_pct"] for r in results), default=0)
    print(f"{a.page}: {len(results)} maps, {broken} broken or with page errors, {refused} presses without a map; "
          f"worst population deviation {worst:.2f}%")
    return 1 if broken or not results else 0


if __name__ == "__main__":
    sys.exit(main())
