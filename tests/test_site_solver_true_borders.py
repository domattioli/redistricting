"""The browser solver, checked with tests/recount.py: whole districts on the real borders, equal people, no empty district.

The engine inside site/fair-lines/index.html runs here in a real browser, on the same three files per state that the page
loads. recount.py shares no code with it.
"""
import functools
import http.server
import json
import os
import threading
from pathlib import Path

import pytest

from recount import read, recount

SITE = Path(__file__).resolve().parents[1] / "site"
STATES = sorted(f.stem for f in (SITE / "data" / "graphs").glob("??.json"))
SEATS = {st: json.loads((SITE / "data" / f"{st}.json").read_text())["seats"] for st in STATES}
MULTI = [st for st in STATES if SEATS[st] > 1]
LARGE = {"CA", "FL", "NY", "TX"}                      # several seconds per solve


@pytest.fixture(scope="module")
def engine():
    """A blank page that holds only the engine of the fair-lines page."""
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
        page = browser.new_page()
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/data/graphs/WY.json")   # any small file of the same host
        source = (SITE / "fair-lines" / "index.html").read_text().split('<script id="engineSrc">')[1].split("</script>")[0]
        page.add_script_tag(content=source)
        page.evaluate("""() => { window.prepared = {}; window.open_state = async (st) => {
            if (window.prepared.st === st) return window.prepared;
            const get = async (p) => (await fetch('/data/' + p + st + '.json')).json();
            const [data, graph, shapes] = await Promise.all([get(''), get('graphs/'), get('shapes/')]);
            return (window.prepared = { st, data, prep: DistrictEngine.prepare(data, graph, shapes) }); };
          window.finish = (steps) => { let r, last; while (!(r = steps.next()).done) last = r.value; return last; };
          window.starts = (data, k, rng) => { const c = []; for (let j = 0; j < k; j++) { const u = Math.floor(rng() * data.n); c.push(data.x[u], data.y[u]); } return c; }; }""")
        yield page
        browser.close()
    server.shutdown()


SOLVE = """async ([st, k, seed]) => { const s = await open_state(st), rng = DistrictEngine.makeRng(seed);
  const m = finish(DistrictEngine.run(s.prep, k, { initialCenters: starts(s.data, k, rng), rng }));
  return { labels: Array.from(m.labels), gap: m.stats.maxAbsDevPct, split: m.stats.countiesSplit, km: m.stats.cutKm,
           shape: m.stats.compactness, pieces: Array.from(m.stats.piecesPerDistrict) }; }"""


def check(state, k, found, gap):
    real = recount(state, found["labels"], country=read(state), k=k)
    assert real["all_in_one_piece"], (state, real["pieces"])
    assert not real["empty"] and not real["missed_units"]
    assert real["worst_deviation_pct"] <= gap
    # The solver's own numbers are the recounted ones.
    assert found["pieces"] == list(real["pieces"])
    assert found["gap"] == pytest.approx(real["worst_deviation_pct"], abs=1e-6)
    assert found["split"] == real["counties_split"]
    assert found["km"] == pytest.approx(real["border_cut_km"], abs=0.01)
    if "mean_polsby_popper" in real:
        assert found["shape"] == pytest.approx(real["mean_polsby_popper"], abs=1e-6)
    return real


@pytest.mark.parametrize("state", MULTI)
def test_solved_maps_are_whole_and_equal(engine, state):
    for seed in [1] if state in LARGE else [1, 2, 3]:
        check(state, SEATS[state], engine.evaluate(SOLVE, [state, SEATS[state], seed]), 0.2)


@pytest.mark.parametrize("state, seats", [("NV", 7), ("UT", 9), ("RI", 11), ("HI", 5), ("WY", 6), ("ME", 13)])
def test_other_numbers_of_seats_are_whole_too(engine, state, seats):
    for seed in (1, 2, 3):
        check(state, seats, engine.evaluate(SOLVE, [state, seats, seed]), 1)


def test_solved_maps_split_fewer_counties_than_the_official_maps(engine):
    """Counties count in the solver. Before the last pass Pennsylvania had 33 to 38 split counties, the official map 14."""
    ours = official = 0
    for state in ("PA", "OH", "IL", "NC", "WI", "GA"):
        ours += engine.evaluate(SOLVE, [state, SEATS[state], 1])["split"]
        official += recount(state, read(state)["raw"]["current"], country=read(state))["counties_split"]
    assert ours < official


def test_a_map_for_moved_centres_is_whole(engine):
    """Centres in one corner: the assignment leaves loose pieces, the repair must join them all."""
    for state, k in (("PA", 17), ("MD", 8), ("MA", 9), ("HI", 2)):
        for seed in (1, 2, 3, 4):
            found = engine.evaluate("""async ([st, k, seed]) => { const s = await open_state(st), rng = DistrictEngine.makeRng(seed);
              const m = DistrictEngine.rebalance(s.prep, k, starts(s.data, k, rng));
              return { labels: Array.from(m.labels), pieces: Array.from(m.stats.piecesPerDistrict) }; }""", [state, k, seed])
            real = recount(state, found["labels"], country=read(state), k=k)
            assert real["all_in_one_piece"], (state, seed, real["pieces"])
            assert found["pieces"] == list(real["pieces"])


def test_centres_on_top_of_each_other_leave_no_empty_district(engine):
    """Nevada with these starting centres used to end with a district without people."""
    found = engine.evaluate("""async () => { const s = await open_state('NV'), x = s.data.x, y = s.data.y;
      const m = finish(DistrictEngine.run(s.prep, 4, { initialCenters: [x[0], y[0], x[0], y[0], x[0], y[0], x[0], y[0]], minSeparationKm: 0, tidyRounds: 0, maxIter: 1 }));
      return Array.from(m.labels); }""")
    real = recount("NV", found, country=read("NV"), k=4)
    assert not real["empty"] and real["all_in_one_piece"]


def test_one_unit_alone_does_not_stop_the_repair(engine):
    """A unit without any neighbour stays alone; the other loose pieces are still joined."""
    labels = engine.evaluate("""() => { const n = 7, prep = DistrictEngine.prepare({ n, x: [0,1,2,3,4,5,9], y: [0,0,0,0,0,0,9], pop: [5,5,2,5,5,5,1] },
        { n, edges: [0,1, 1,2, 2,3, 3,4, 4,5], border_km: [1,1,1,1,1], water_links: [] });
      return Array.from(DistrictEngine.repair(prep, [0,0,1,0,1,1,0], 2)); }""")
    assert labels == [0, 0, 0, 0, 1, 1, 0]
