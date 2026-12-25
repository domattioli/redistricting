"""Draw your own districts (site/draw/): the engine on the page's own map, and the page used by mouse, finger and keys.

Every finished map is read off the page and counted again by tests/recount.py, which shares no code with the page: a
district is in one piece only on shared borders plus the listed links across water.

The checks of clicking, carving and finishing come from the portfolio site domattioli.github.io
(test/redistricting-draw.test.ts), where they caught faults in its copy of this page.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from press_solve import WAYS, is_broken, press  # noqa: E402
from recount import read, recount  # noqa: E402
from redistricting.borders import load_national, pieces  # noqa: E402
from scripts.build_region_borders import DATA, column, rebuild  # noqa: E402
from test_site_pages import PHONE, SITE, chromium, site_url, state_data, visit  # noqa: E402, F401

HTML = (SITE / "draw" / "index.html").read_text(encoding="utf-8")
DONE = "() => !S.running"


def solve(page, button="#quick"):
    """Press a solver button at full speed, wait for the end and return the labels of the finished map."""
    page.evaluate("$('solver-speed').value = 4")
    page.click(button)
    page.wait_for_function(DONE, timeout=120_000)
    return page.evaluate("S.sol && Array.from(S.sol.labels)")


def score(page, measure):
    """The three cells of one row of the scorecard: your map, solver, official."""
    row = page.locator("#score tbody tr", has=page.locator("td:first-child", has_text=measure))
    return [t.strip() for t in row.locator("td").all_inner_texts()[1:]]


def card(page):
    """The list of districts beside the map: title, people, gap in %, split counties and Polsby-Popper of every district."""
    rows = page.evaluate("""() => Array.from(document.querySelectorAll('#dlist .row'), r => [r.querySelector('.sw').textContent,
      ...r.querySelector('.l1').textContent.replace('✕', '').trim().split(/\\s+/), r.querySelector('.l2').innerText, getComputedStyle(r.querySelector('.sw')).backgroundColor])""")
    number = {int(r[0]): (int(r[1].replace(",", "")), float(r[2].replace("−", "-").rstrip("%")), int(re.search(r"(\d+) split count", r[3])[1]), re.search(r"PP (\d\.\d\d|–)", r[3])[1]) for r in rows}
    return page.text_content("#dname") + " " + page.text_content("#dcount"), number, {int(r[0]): r[4] for r in rows}


def counted(state, labels):
    """The same numbers from the recount."""
    r, d, labels = recount(state, labels), read(state), np.array(labels)
    live = (labels >= 0) & (d["pop"] > 0)
    touched = {(str(c), int(j)) for c, j in zip(d["county"][live], labels[live])}
    parts = {}
    for c, _ in touched:
        parts[c] = parts.get(c, 0) + 1
    return {j + 1: (r["people"][j], pytest.approx(r["deviation_pct"][j], abs=0.0051), sum(parts[c] > 1 for c, i in touched if i == j), f"{r['polsby_popper'][j]:.2f}")
            for j in range(r["districts"]) if r["units_per_district"][j]}


def spot(page, unit):
    """Where a block group is on the screen."""
    return page.evaluate("""u => { const V = S.V, r = $('ov').getBoundingClientRect();
      return [r.left + (V.ux[u] + .5) / V.pw * r.width, r.top + (V.uy[u] + .5) / V.ph * r.height]; }""", unit)


# ---------------------------------------------------------------- the engine


@pytest.fixture(scope="module")
def engine(chromium, site_url):  # noqa: F811
    page = chromium.new_page()
    page.goto(site_url + "draw/")
    page.wait_for_function("window.__ready === true")
    page.evaluate("""() => { window.G = (labels, root, more) => DX.grow(S.prep, labels, { root, waypoints: [], negatives: [], quota: S.ideal, countyMode: 'whole', tol: .005, ...more });
      window.empty = () => new Int32Array(S.prep.n).fill(-1);
      window.parts = units => { const inP = new Set(units); return DX.components(S.prep, u => inP.has(u)).count; }; }""")
    yield page
    page.close()


@pytest.mark.parametrize("mode", ["whole", "stop", "ignore"])
def test_a_click_proposes_one_piece_near_the_quota(engine, mode):
    found = engine.evaluate("""mode => { const out = []; for (let u = 0; u < S.prep.n; u += 97) {
      const p = G(empty(), u, { countyMode: mode }); out.push([u, parts(p.units), p.pop / S.ideal]); } return out; }""", mode)
    assert len(found) > 100
    assert [f for f in found if f[1] != 1 or f[2] >= 1.05] == []


def test_a_click_never_takes_several_times_the_quota(engine):
    found = engine.evaluate("""() => { let s = 5; const next = () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296, out = [];
      for (let map = 0; map < 6; map++) { const labels = empty();
        for (let d = 0; d < S.k; d++) { const free = [...labels.keys()].filter(u => labels[u] < 0); if (!free.length) break;
          const p = G(labels, free[Math.floor(next() * free.length)]); out.push([parts(p.units), p.pop / S.ideal]); for (const u of p.units) labels[u] = d; } }
      return out; }""")
    assert len(found) > 60
    assert [f for f in found if f[0] != 1 or f[1] >= 1.05] == []


def test_the_last_click_takes_everything_that_is_left(engine):
    """Otherwise a few block groups stay without a district although all districts are drawn."""
    left = engine.evaluate("""() => { const out = [], people = new Float64Array(S.k); S.officialLabels.forEach((d, u) => people[d] += S.prep.w[u]);
      for (let d = 0; d < S.k; d++) for (let t = 0; t < 4 && people[d] <= 1.005 * S.ideal; t++) {
      const l = Int32Array.from(S.officialLabels, x => x === d ? -1 : x), free = [...l.keys()].filter(u => l[u] < 0);
      if (parts(free) !== 1) continue;   // one official district of PA has a loose block group: not one leftover
      const p = G(l, free[Math.floor(free.length * (t + .5) / 4)]); for (const u of p.units) l[u] = d; out.push(l.filter(x => x < 0).length); }
      return out; }""")
    assert len(left) > 50 and max(left) == 0


def test_a_carved_block_group_stays_out(engine):
    tried, back = engine.evaluate("""() => { const p = G(empty(), 0); let tried = 0, back = 0;
      for (let i = 1; i < p.units.length && tried < 40; i += 17) { tried++; if (G(empty(), 0, { negatives: [p.units[i]] }).units.includes(p.units[i])) back++; }
      return [tried, back]; }""")
    assert tried > 20 and back == 0


FINISH = """labels => { const g = DX.finishGen(S.prep, S.data, Int32Array.from(labels), S.k, { budgetMs: 1e6, countyWeight: .5, tol: .005, nudgeFrac: .1 });
  let r; try { while (!(r = g.next()).done); } catch (e) { return e.message; } return Array.from(r.value.labels); }"""


def test_finish_says_so_when_almost_nobody_is_left(engine):
    n, k = engine.evaluate("[S.prep.n, S.k]")
    labels = [u % (k - 2) for u in range(n)]
    labels[0] = -1
    assert re.search(r"already hold almost everyone: [\d,]+ people are left for 2 more", engine.evaluate(FINISH, labels))


def test_finish_draws_every_remaining_district_and_keeps_yours(engine):
    started = engine.evaluate("""() => { const l = empty(); for (let d = 0; d < 3; d++) for (const u of G(l, l.indexOf(-1)).units) l[u] = d; return Array.from(l); }""")
    finished = engine.evaluate(FINISH, started)
    r = recount("PA", finished)
    assert r["all_in_one_piece"] and not r["missed_units"] and not r["empty"]
    assert r["worst_deviation_pct"] <= 0.5
    pop, was, now = np.array(state_data("PA")["pop"]), np.array(started), np.array(finished)
    assert pop[(was >= 0) & (was != now)].sum() <= 0.1 * pop[was >= 0].sum(), "people of the drawn districts moved beyond the budget"


def test_a_county_with_an_undrawn_part_counts_as_split(engine):
    """The proposal says so before Accept; the list of districts must say the same after it."""
    cuts, proposed = engine.evaluate("""() => { const l = empty(), p = G(l, 3000); for (const u of p.units) l[u] = 0;
      return [DX.planStats(S.prep, S.data, l, S.k, S.el).countyCuts[0], p.splits.length]; }""")
    assert cuts == proposed == 1


def test_neighbouring_districts_do_not_look_alike(engine):
    near = """(labels, colors) => { let m = 360; const P = S.prep; for (let i = 0; i < P.nedges; i++) { const a = labels[P.er[i]], b = labels[P.ec[i]];
      if (a !== b) m = Math.min(m, Math.abs(hueOf(colors[a]) - hueOf(colors[b])), 360 - Math.abs(hueOf(colors[a]) - hueOf(colors[b]))); } return m; }"""
    assert engine.evaluate(f"({near})(S.officialLabels, S.officialColors)") >= 25
    # colours that are already there are kept, unless two neighbours clash
    kept = engine.evaluate("assignDistrictColors([new Set([1]), new Set([0, 2]), new Set([1])], [4, 9, 4], [1, 1, 1])")
    clash = engine.evaluate("assignDistrictColors([new Set([1]), new Set([0])], [4, 4], [1, 1])")
    assert kept == [4, 9, 4] and clash[0] == 4 and clash[1] != 4


# ---------------------------------------------------------------- finished maps, counted again


@pytest.mark.parametrize("state", ["PA", "OH", "MD", "HI", "CA+", "TX+", "PA+"])
def test_a_solver_map_is_whole_on_real_borders_and_scored_right(visit, state):  # noqa: F811
    page = visit(WAYS["draw"][0](state))
    r = recount(state, solve(page))
    assert r["pieces"] == [1] * r["districts"]
    assert r["worst_deviation_pct"] <= 0.5 and not r["missed_units"]
    assert score(page, "All contiguous")[1] == "yes"
    assert score(page, "Worst population deviation")[1] == f"{r['worst_deviation_pct']:.2f}%"
    assert score(page, "Counties split")[1] == str(r["counties_split"])
    assert float(score(page, "Compactness")[1]) == pytest.approx(r["mean_polsby_popper"], abs=6e-4)
    official = recount(state, page.evaluate("Array.from(S.officialLabels)"))
    assert score(page, "Worst population deviation")[2].startswith(f"{official['worst_deviation_pct']:.2f}%")
    assert score(page, "Counties split")[2] == str(official["counties_split"])
    # The search for short borders and few split counties must do its work: without it PA splits 34 counties, OH 41.
    if state in ("PA", "OH"):
        assert r["mean_polsby_popper"] > official["mean_polsby_popper"] and r["counties_split"] <= official["counties_split"]
    assert page.problems == []


def test_improve_joins_every_loose_piece(visit):  # noqa: F811
    """A complete map with more than 200 loose block groups: the repair must not stop before the last one."""
    page = visit("draw/?state=PA")
    page.evaluate("""() => { for (let u = 0; u < S.prep.n; u++) S.labels[u] = u % 15 ? S.officialLabels[u] : (S.officialLabels[u] + 1 + u % 11) % S.k; refreshAll(); }""")
    assert sum(recount("PA", page.evaluate("Array.from(S.labels)"))["pieces"]) > 400
    r = recount("PA", solve(page, "#improve"))
    assert r["pieces"] == [1] * 17 and not r["missed_units"]


@pytest.mark.parametrize("state", ["AK", "MI", "NC"])
def test_every_solve_button_gives_a_whole_map(visit, state):  # noqa: F811
    """A short run of press_solve.py, which presses the buttons in all states."""
    path, ready, ways = WAYS["draw"]
    page = visit(path(state))
    results = {name: press(page, state, way, seed) for seed, (name, way) in enumerate(ways.items())}
    assert [name for name, r in results.items() if r and is_broken(r)] == []
    assert sum(r is not None for r in results.values()) >= 3
    assert page.problems == []


def test_a_solver_map_of_several_states_is_whole_on_real_borders(visit):  # noqa: F811
    page = visit("draw/?region=PA")
    region = json.loads((DATA / "regions" / "PA.json").read_text())
    links = np.array(region["edges"] + region["water_links"]).reshape(-1, 2)
    labels = np.array(solve(page))
    assert pieces(labels, links, region["seats"]).tolist() == [1] * region["seats"]
    people = np.bincount(labels, region["pop"])
    assert abs(people / people.mean() - 1).max() <= 0.005
    assert page.problems == []


def test_a_river_penalty_keeps_districts_from_crossing(visit):  # noqa: F811
    page = visit("draw/?state=OH")

    def links():
        solve(page)
        return page.evaluate("DX.crossings(S.prep, S.sol.labels, S.k).geo.edges")
    free = links()
    page.evaluate("$('lam-geo').value = 6; $('lam-geo').dispatchEvent(new Event('input')); $('lam-geo').dispatchEvent(new Event('change'))")
    page.wait_for_function("S.pprep !== S.prep")
    assert links() < 0.6 * free
    assert recount("OH", page.evaluate("Array.from(S.sol.labels)"))["all_in_one_piece"]


def test_a_broken_map_of_yours_is_called_broken(visit):  # noqa: F811
    page = visit("draw/?state=NM")
    # Three complete districts; one block group of the first lies in the middle of another.
    page.evaluate("""() => { const P = S.prep, order = [...Array(P.n).keys()].sort((a, b) => P.x[a] - P.x[b]);
      order.forEach((u, i) => S.labels[u] = Math.min(2, Math.floor(3 * i / P.n))); S.labels[order[Math.floor(P.n * .85)]] = 0; S.colors = [0, 1, 2]; refreshAll(); }""")
    r = recount("NM", page.evaluate("Array.from(S.labels)"))
    assert r["pieces"][0] > 1
    assert score(page, "All contiguous")[0] == "no"
    assert f"{r['pieces'][0]} pieces" in page.inner_text("#dlist")


@pytest.mark.parametrize("state", ["OH", "NE"])
def test_nothing_is_said_about_pieces_of_the_official_map(visit, state):  # noqa: F811
    """It is rebuilt from whole block groups, so a loose piece says nothing about the real district (OH has some, NE none)."""
    page = visit(f"draw/?state={state}")
    page.evaluate("S.labels.set(S.officialLabels); refreshAll()")
    assert recount(state, page.evaluate("Array.from(S.officialLabels)"))["all_in_one_piece"] == (state == "NE")
    assert score(page, "All contiguous")[2] == "– not measurable at this scale"


def test_the_panels_speak_of_the_map_on_screen(visit):  # noqa: F811
    """After "Draw me a map" the panel beside a full map once said 15 districts left, 0 of 15."""
    page = visit("draw/?state=OH")
    solver = solve(page)
    colour = """j => { const V = S.V, px = $('map').getContext('2d').getImageData(0, 0, V.pw, V.ph).data, n = {};      // the most frequent one: lines have other colours
      V.pix.forEach((u, p) => { if (u >= 0 && S.sol.labels[u] === j) { const c = `rgb(${px[4 * p]}, ${px[4 * p + 1]}, ${px[4 * p + 2]})`; n[c] = (n[c] || 0) + 1; } });
      return Object.keys(n).sort((a, b) => n[b] - n[a])[0]; }"""
    title, rows, seen = card(page)
    assert title == "Solver's districts 15" and rows == counted("OH", solver) and len(rows) == 15
    assert seen[4] == page.evaluate(colour, 3)
    assert page.inner_text("#noprop") == "This is the solver's map. Click or tap it to draw your own."
    assert not page.locator("#dlist button").count() and not page.is_visible("#dbig") and not page.is_visible("#dpips")
    assert page.inner_text("#cx-county") == f"{page.evaluate('S.stats.sol.cross.county.districts')} cross"

    page.click("#v-off")
    title, rows, seen = card(page)
    assert title == "Official districts 15" and rows == counted("OH", page.evaluate("Array.from(S.officialLabels)"))
    assert page.inner_text("#noprop") == "This is the official map. Click or tap it to draw your own."
    # rounded to whole block groups: its gaps are not judged and its pieces not counted
    assert not page.locator("#dlist .bad, #dlist .ok, #dlist button").count() and "pieces" not in page.inner_text("#dlist")
    assert page.inner_text("#dlist").startswith("People rounded to whole block groups.")

    page.click("#v-mine")
    assert card(page)[:2] == ("Your districts 0 of 15", {})
    assert page.inner_text("#noprop") == "Nothing proposed yet. 15 districts left; 11,799,448 people unassigned."
    page.evaluate("for (const u of [5000, 200]) { onPoint(u, 'new'); accept(); }")
    title, rows, _ = card(page)
    assert title == "Your districts 2 of 15" and rows == counted("OH", page.evaluate("Array.from(S.labels)")) and page.locator("#dlist button").count() == 2
    # Undo to the first solver map, and Redo
    page.click("#undo")
    page.click("#undo")
    assert card(page)[:2] == ("Your districts 0 of 15", {}) and page.is_enabled("#v-sol")
    page.click("#v-sol")
    assert card(page)[1] == counted("OH", solver)
    page.click("#redo")
    assert card(page)[0] == "Your districts 1 of 15"
    # with districts of your own the solver's map names the way back to them
    solve(page, "#finish")
    assert page.inner_text("#noprop") == "This is the solver's map. \"Your map\" shows yours."


def test_the_panels_follow_the_map_during_a_run_and_after_stop(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate("$('solver-speed').value = 0")
    page.click("#quick")
    page.wait_for_function("S.sol && S.sol.stage.startsWith('lloyd')")
    assert page.inner_text("#noprop").strip() == "The solver is drawing its map."
    assert card(page)[:2] == ("Solver's districts 15", {}) and page.inner_text("#dlist") == "Numbers come when the solver is done."
    page.click("#stop")
    page.wait_for_function(DONE)
    assert card(page)[0] == "Your districts 0 of 15" and page.inner_text("#noprop").startswith("Nothing proposed yet. 15 districts left")
    solver = solve(page)
    page.evaluate("$('solver-speed').value = 0")
    page.click("#randseed")
    page.wait_for_function("S.running && S.sol && S.sol.stage.startsWith('lloyd')")
    page.click("#stop")
    page.wait_for_function(DONE)
    assert card(page)[:2] == ("Solver's districts 15", counted("OH", solver))


@pytest.mark.parametrize("state", ["PA+", "WY"])
def test_the_panels_follow_the_map_in_a_region_and_in_a_one_seat_state(visit, state):  # noqa: F811
    page = visit(WAYS["draw"][0](state), **PHONE)
    seats = page.evaluate("S.k")
    solver = solve(page)
    assert card(page)[:2] == (f"Solver's districts {seats}", counted(state, solver))
    page.click("#v-off")
    assert card(page)[:2] == (f"Official districts {seats}", counted(state, page.evaluate("Array.from(S.officialLabels)")))
    assert page.locator("#dlist").bounding_box()["height"] <= 844 * 0.6 + 1      # 40 rows do not push the scorecard away
    if state == "PA+":      # the numbers of the map run on over the states, so the list names the district too
        d = json.loads((SITE / "data" / "regions" / "PA.json").read_text())
        first = [min(c for c, s in zip(d["current"], d["ustate"]) if s == i) for i in range(len(d["states"]))]
        names = page.evaluate("Array.from(document.querySelectorAll('#dlist .l2'), e => e.firstElementChild.textContent)")
        # Their gap to an equal share of the whole region is mostly a difference between states.
        assert page.inner_text("#dlist").startswith("Each state has its own equal share. People rounded to whole block groups.")
        assert "each state has its own equal share; rounded to whole block groups" in score(page, "Worst population deviation")[2]
        assert names == [next(f"{d['states'][s]} {j - first[s] + 1}" for c, s in zip(d["current"], d["ustate"]) if c == j) for j in range(seats)]
    assert page.problems == []


def test_a_map_that_leaves_people_out_is_not_scored(visit):  # noqa: F811
    """Counties as a hard stop: three districts, but half of New Mexico has none. It once got a full scorecard with green marks."""
    page = visit("draw/?state=NM")
    page.select_option("#cmode", "stop")
    page.evaluate("for (let d = 0; d < S.k; d++) { onPoint(S.labels.indexOf(-1), 'new'); accept(); }")
    left = page.evaluate("[S.stats.mine.unassignedPop, S.stats.mine.unassignedUnits]")
    assert left[0] > 100_000 and page.inner_text("#dbig") == "All 3 drawn"
    sentence = f"{left[0]:,} people in {left[1]:,} block groups are without a district."
    assert not page.is_visible("#score") and sentence in page.inner_text("#scorenote")
    solve(page, "#improve")
    assert score(page, "Districts drawn")[:2] == ["–", "all 3"] and score(page, "All contiguous")[0] == "–"
    assert sentence in page.inner_text("#scorenote")


def test_the_official_population_gap_is_not_judged(visit):  # noqa: F811
    """It comes from rounding the real districts to whole block groups: 3.1% in New York."""
    page = visit("draw/?state=NY")
    solve(page)
    row = page.locator("#score tbody tr", has_text="Worst population deviation").locator("td")
    assert row.nth(3).inner_text().endswith("rounded to whole block groups")
    assert ["best" in (row.nth(i).get_attribute("class") or "") for i in range(1, 4)] == [False] * 3
    assert "population gap looks larger than it is, a few more counties may look split, and pieces cannot be judged" in page.text_content("#method")
    assert "2024 enacted plan" in page.inner_text("#scorenote") and "2024-02-28" in page.inner_text("#scorenote")


def test_the_last_proposal_is_measured_against_an_equal_share(visit):  # noqa: F811
    """It takes what is left, which can be far from a district. The panel once said +0.00%."""
    page = visit("draw/?state=NM")
    page.evaluate("""() => { const w = S.prep.w, few = d => { let s = 0; for (let u = 0; u < S.prep.n; u++) if (S.officialLabels[u] === d && s < S.ideal / 3) { S.labels[u] = d; s += w[u]; } };
      few(0); few(1); S.colors = [0, 1, -1]; refreshAll(); onPoint(S.labels.indexOf(-1), 'new'); }""")
    gap = page.evaluate("(S.prop.res.pop / S.ideal - 1) * 100")
    assert gap > 20
    assert f"+{gap:.2f}% from an equal share" in page.inner_text("#propinfo")
    assert page.locator("#propbar i").get_attribute("class") == "bad"


def test_one_seat_has_no_efficiency_gap(visit):  # noqa: F811
    page = visit("draw/?state=AK")
    solve(page)
    assert score(page, "Efficiency gap")[1:] == ["–", "–"]


# ---------------------------------------------------------------- using the page


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_county_lines_have_the_colour_of_their_label(visit, scheme):  # noqa: F811
    page = visit("draw/?state=OH", color_scheme=scheme)
    page.check("#ov-county")
    label, line = page.evaluate("""() => { const V = S.V, px = $('map').getContext('2d').getImageData(0, 0, V.pw, V.ph).data, c = S.data.cty;
      for (let p = V.pw * (V.ph >> 1); ; p++) { const a = V.pix[p], b = V.pix[p + 1]; if (a >= 0 && b >= 0 && c[a] !== c[b])
        return [getComputedStyle(document.querySelector('#ly-county .sw2')).borderTopColor, `rgb(${px[4 * p]}, ${px[4 * p + 1]}, ${px[4 * p + 2]})`]; } }""")
    assert line == label


def test_space_works_on_a_control_while_the_mouse_rests_on_the_map(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.focus("#ov-county")
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")
    box = page.locator("#stage").bounding_box()
    page.mouse.move(box["x"] + 200, box["y"] + 200)
    page.keyboard.press("Space")
    assert page.is_checked("#ov-county")


def test_the_tolerance_stays_during_a_run(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.click("#quick")
    page.wait_for_function("S.sol")
    assert page.is_disabled("#tol") and page.is_disabled("#budget")
    page.click("#stop")
    page.wait_for_function(DONE)
    assert page.is_enabled("#tol") and page.is_enabled("#budget")


def test_undo_brings_the_solver_map_back_after_accept(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    first = solve(page)
    page.click("#v-mine")
    page.evaluate("onPoint(5000, 'new')")
    page.click("#accept")
    assert page.inner_text("#msg").endswith("The solver map is closed; Undo brings it back.")
    assert page.is_disabled("#v-sol") and page.inner_text("#v-sol") == "Solver from your map"
    page.click("#undo")
    assert page.evaluate("Array.from(S.sol.labels)") == first and page.is_enabled("#v-sol")
    assert page.inner_text("#v-sol") == "Solved from random seeds" and score(page, "Districts drawn")[1] == "all 15"
    page.click("#redo")
    assert page.inner_text("#dcount").lower() == "1 of 15" and page.is_disabled("#redo")


def test_stop_brings_back_the_earlier_map(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate("for (const u of [5000, 200]) { onPoint(u, 'new'); accept(); }")
    first = solve(page, "#finish")
    drawn = "[Array.from(S.labels), S.colors, S.undo.length, S.redo.length, $('undo').disabled]"
    before = page.evaluate(drawn)
    page.evaluate("$('solver-speed').value = 0")
    page.click("#randseed")
    page.wait_for_function("S.running && S.sol && S.sol.stage.startsWith('lloyd')")
    assert re.search(r"round \d+, \d+ s", page.inner_text("#progress"))
    assert page.is_visible("#stop")
    page.click("#stop")
    page.wait_for_function(DONE)
    assert page.inner_text("#msg") == "Stopped. The earlier solver map is back."
    assert page.evaluate("Array.from(S.sol.labels)") == first
    assert page.evaluate(drawn) == before
    assert card(page)[:2] == ("Solver's districts 15", counted("OH", first))     # the solver map is on screen again
    page.click("#v-mine")
    assert card(page)[:2] == ("Your districts 2 of 15", counted("OH", before[0]))
    page.click("#undo")
    assert page.inner_text("#dcount").lower() == "1 of 15"
    page.click("#redo")
    assert page.evaluate(drawn) == before
    assert page.evaluate("Array.from(S.sol.labels)") == first
    assert not page.is_visible("#stop")
    assert score(page, "Districts drawn")[1] == "all 15"


SOLVE = """slow => { const real = performance.now.bind(performance); let t = 0;
  if (slow) performance.now = () => t += 45;       // every look at the clock finds the time slice used up, as on a very slow device
  try { const run = DX.polishGen(S.pprep, S.data, new Int32Array(S.prep.n).fill(-1), S.k, Object.assign(solverOpts(), { randomSeed: 1182021248 }));
    let r; do r = run.next(); while (!r.done); return Array.from(r.value.labels); } finally { performance.now = real; } }"""


@pytest.mark.parametrize("state", ["CA", "TX", "PA", "NY", "AL", "CO", "GA", "HI", "MD", "MI", "NC", "OH", "WA"])
def test_a_slow_device_gets_the_same_map(visit, state):  # noqa: F811
    """The solver stops after a number of steps, not after a time. A time limit once left a gap of 0.8% in California when
    the processor was slowed down. This start is a hard one there: the centres stop with a gap of 38%."""
    page = visit(f"draw/?state={state}")
    slow = page.evaluate(SOLVE, True)
    r = recount(state, slow)
    assert r["all_in_one_piece"] and not r["missed_units"] and r["worst_deviation_pct"] <= 0.5
    if state in ("CA", "PA", "HI"):
        assert page.evaluate(SOLVE, False) == slow


def test_stop_works_at_once_in_the_largest_state(visit):  # noqa: F811
    page = visit("draw/?state=CA")
    page.click("#quick")
    for stage in ("lloyd", "tidy"):
        page.wait_for_function("s => S.sol && S.sol.stage.startsWith(s)", arg=stage, timeout=120_000)
        if stage == "lloyd":
            assert page.inner_text("#msg") == "Moving the centres…"
    assert re.search(r"round \d+ of \d+, \d+ s", page.inner_text("#progress"))
    waited = page.evaluate("""async () => { const t = performance.now(); $('stop').click(); while (S.running) await new Promise(r => setTimeout(r, 5)); return performance.now() - t; }""")
    assert waited < 1500
    assert page.inner_text("#msg") == "Stopped. Your map is as it was." and page.inner_text("#progress") == ""
    assert page.evaluate("S.sol") is None and page.is_enabled("#quick")


def test_no_message_about_a_map_that_is_gone(visit):  # noqa: F811
    page = visit("draw/?state=RI")
    page.evaluate("S.labels.set(S.officialLabels); S.colors = S.colors.map((_, j) => j); refreshAll(); say('about this map')")
    assert page.inner_text("#dlist").count("1 split county") == 2
    page.click("[data-rm='1']")
    assert page.inner_text("#msg") == "District 2 removed." and page.inner_text("#dcount").lower() == "1 of 2"
    page.click("#undo")
    assert page.inner_text("#msg") == "Undone." and page.inner_text("#dcount").lower() == "2 of 2"
    page.click("#reset")
    assert page.inner_text("#msg") == "All cleared. Undo brings your map back."


def test_people_left_out_are_counted_after_the_last_district(visit):  # noqa: F811
    """The last district fills one free area; another one, too large to call small, stays free."""
    page = visit("draw/?state=OH")
    left = page.evaluate("""() => { const P = S.prep, far = d => [...P.er].every((a, i) => S.officialLabels[a] !== 0 && S.officialLabels[P.ec[i]] !== 0 || S.officialLabels[a] !== d && S.officialLabels[P.ec[i]] !== d);
      const other = Array.from({ length: S.k - 1 }, (_, j) => j + 1).find(far), mine = [...P.w.keys()].filter(u => S.officialLabels[u] === other);
      let out = 0, keep = mine[0]; S.labels.set(S.officialLabels); for (const u of mine) if (u !== keep) { S.labels[u] = -1; out += P.w[u]; }
      let root = -1; for (let u = 0; u < P.n; u++) if (S.labels[u] === 0) { S.labels[u] = -1; root = u; }
      S.colors = S.colors.map((_, j) => j % 8); refreshAll(); onPoint(root, 'new'); accept(); return [out, S.labels.filter(l => l < 0).length]; }""")
    assert page.inner_text("#dbig") == "All 15 drawn"
    assert f"{left[0]:,} people" in page.inner_text("#msg") and '"Improve" adds ' in page.inner_text("#msg")
    assert page.inner_text("#remain") == f"{left[0]:,} people in {left[1]:,} block groups are without a district."


def test_the_keyboard_keeps_its_place_and_escape_stops_the_solver(visit):  # noqa: F811
    page = visit("draw/?state=PA")
    focus = "document.activeElement.id"
    page.focus("#quick")
    page.keyboard.press("Enter")
    page.wait_for_function("S.sol && S.sol.stage.startsWith('lloyd')")
    assert page.evaluate(focus) == "stop"       # not lost with the button that is switched off
    page.keyboard.press("Escape")
    page.wait_for_function("!S.running", timeout=3000)
    assert page.inner_text("#msg") == "Stopped. Your map is as it was." and page.evaluate(focus) == "quick"
    page.keyboard.press("Enter")
    page.wait_for_function(DONE)
    assert page.evaluate(focus) == "quick"


def test_a_map_with_unequal_districts_is_called_not_balanced(visit):  # noqa: F811
    """Fifteen districts drawn by hand, the last one far too small, and no movement allowed."""
    page = visit("draw/?state=OH")
    page.evaluate("""() => { const P = S.prep; for (let u = 0; u < P.n; u++) S.labels[u] = S.officialLabels[u];
      const small = S.officialLabels[0]; for (let u = 0, left = 200; u < P.n && left; u++) if (S.labels[u] === small && u % 2) { S.labels[u] = (small + 1) % S.k; left--; } refreshAll(); }""")
    page.evaluate("$('budget').value = 0; $('budget').dispatchEvent(new Event('input'))")
    r = recount("OH", solve(page, "#improve"))
    assert r["worst_deviation_pct"] > 1 and r["all_in_one_piece"]
    assert page.inner_text("#msg") == f"Not balanced: a district is {r['worst_deviation_pct']:.1f}% off an equal share. The movement budget is used up."
    mine, solver, official = score(page, "Worst population deviation")
    assert mine.endswith("not balanced") and solver.endswith("not balanced") and "balanced" not in official
    # One click on the next step is enough.
    assert page.inner_text("#next") == "Try again with 30%"
    r = recount("OH", solve(page, "#next"))
    assert r["worst_deviation_pct"] <= 0.5 and r["all_in_one_piece"]
    assert page.inner_text("#budgetv") == "30%" and page.inner_text("#s-sol") == "Improved my map"
    assert not page.is_visible("#next") and page.evaluate("document.activeElement.id") == "improve"


def test_a_map_the_largest_budget_cannot_balance_offers_a_new_start(visit):  # noqa: F811
    """Almost everybody in one district: the page names the step that does balance it, and that step works."""
    page = visit("draw/?state=OH")
    page.evaluate("""() => { const P = S.prep, seen = new Set(); for (let u = 0; u < P.n; u++) { const d = S.officialLabels[u]; S.labels[u] = seen.has(d) ? 0 : d; seen.add(d); }
      $('budget').value = 30; $('budget').dispatchEvent(new Event('input')); refreshAll(); }""")
    solve(page, "#improve")
    assert page.inner_text("#msg").startswith("Not balanced") and page.inner_text("#next") == "Solve from my seeds"
    r = recount("OH", solve(page, "#next"))
    assert r["worst_deviation_pct"] <= 0.5 and r["all_in_one_piece"] and not page.is_visible("#next")


def test_a_district_drawn_with_the_keyboard_alone(visit):  # noqa: F811
    page = visit("draw/?state=PA")
    page.focus("#ov")
    page.keyboard.press("ArrowRight")                    # the cross appears in the middle of the map
    page.keyboard.press("Shift+ArrowRight")
    assert "people" in page.inner_text("#hover")
    page.keyboard.press("Enter")
    assert page.is_visible("#prop")
    page.keyboard.press("Enter")
    assert page.inner_text("#dcount").lower() == "1 of 17"
    page.keyboard.press("Control+z")
    assert page.inner_text("#dcount").lower() == "0 of 17"


class Finger:
    """Real touch input, so the browser itself decides between scrolling the page and moving the map."""

    def __init__(self, page):
        self.page, self.cdp = page, page.context.new_cdp_session(page)

    def send(self, kind, *points):
        self.cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(points)]})
        self.page.wait_for_timeout(16)

    def drag(self, *paths):
        """Each path is (from, to) of one finger."""
        self.send("touchStart", paths[0][0])
        if len(paths) > 1:
            self.send("touchStart", *[p[0] for p in paths])
        for step in range(1, 11):
            self.send("touchMove", *[tuple(a + (b - a) * step / 10 for a, b in zip(*p)) for p in paths])
        self.send("touchEnd")
        self.page.wait_for_timeout(400)


def test_fingers_scroll_the_page_tap_the_map_and_pinch(visit):  # noqa: F811
    page = visit("draw/?state=OH", **PHONE)
    finger = Finger(page)
    page.evaluate("$('stage').scrollIntoView({ block: 'center' })")
    x, y = page.evaluate("(() => { const r = $('stage').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    before = page.evaluate("scrollY")
    finger.drag(((x, y + 60), (x, y - 90)))
    assert page.evaluate("scrollY") > before + 50, "a swipe over the map must scroll the page"
    assert not page.evaluate("!!S.prop"), "a swipe must not start a district"
    page.evaluate("$('stage').scrollIntoView({ block: 'center' })")
    finger.drag(((x - 30, y), (x - 90, y)), ((x + 30, y), (x + 90, y)))
    zoom = page.evaluate("S.vt.z")
    assert zoom > 1.5 and not page.evaluate("!!S.prop"), "a pinch zooms and draws nothing"
    shift, before = page.evaluate("S.vt.vy"), page.evaluate("scrollY")
    finger.drag(((x, y + 60), (x, y - 40)))
    assert page.evaluate("S.vt.vy") < shift - 50 and page.evaluate("scrollY") == before, "zoomed in, a swipe moves the map"
    page.touchscreen.tap(x, y)
    assert page.evaluate("!!S.prop")
    assert page.problems == []


def test_on_a_phone_accept_is_right_under_the_map(visit):  # noqa: F811
    page = visit("draw/?state=PA", **PHONE)
    page.evaluate("$('stage').scrollIntoView({ block: 'start' })")
    page.touchscreen.tap(*spot(page, 3000))
    box, stage = page.locator("#accept").bounding_box(), page.locator("#stage").bounding_box()
    assert 0 < box["y"] - (stage["y"] + stage["height"]) < 200      # only the short message and the proposal lie between
    assert box["y"] < 844 - box["height"]
    page.tap("#accept")
    assert page.inner_text("#dcount").lower() == "1 of 17"


def test_on_a_phone_stop_is_on_the_screen_while_solving(visit):  # noqa: F811
    page = visit("draw/?state=TX", **PHONE)
    page.tap("#quick")
    page.wait_for_function("S.sol && S.sol.stage.startsWith('tidy')", timeout=120_000)
    assert page.inner_text("#v-sol") == "Solved from random seeds"
    box, stage = page.locator("#stop").bounding_box(), page.locator("#stage").bounding_box()
    assert stage["y"] >= 0 and box["y"] + box["height"] <= 844
    page.tap("#stop")
    page.wait_for_function(DONE)


def test_each_number_stands_in_its_own_district(visit):  # noqa: F811
    """With the trails shown too: the centres move on, and the borders move after them."""
    page = visit("draw/?state=PA")
    solve(page, "#quick")
    away = page.evaluate("""() => { const V = S.V, away = [], put = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText = function (s, x, y) { const near = [];
        for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) { const u = V.pix[(Math.round(y) + dy) * V.pw + Math.round(x) + dx]; if (u >= 0) near.push(S.sol.labels[u]); }
        away.push([s, near.includes(+s - 1)]); };
      try { drawOverlay(); } finally { CanvasRenderingContext2D.prototype.fillText = put; } return away; }""")
    assert page.is_checked("#trails")
    assert [s for s, _ in away] == [str(j + 1) for j in range(17)] and all(ok for _, ok in away)


def test_the_map_fits_on_a_phone_held_sideways(visit):  # noqa: F811
    page = visit("draw/?state=PA", **{**PHONE, "viewport": {"width": 844, "height": 390}})
    assert page.locator("#stage").bounding_box()["height"] <= 330


def test_every_control_is_large_enough_for_a_finger(visit):  # noqa: F811
    page = visit("draw/?state=PA", **PHONE)
    small = page.evaluate("""() => [...document.querySelectorAll('button, select, summary, label.chk, input[type=range]')].filter(e => e.offsetParent)
      .map(e => [e.id || e.textContent.trim(), Math.round(e.getBoundingClientRect().height)]).filter(x => x[1] < 36)""")
    assert small == []


def test_leaving_a_drawn_map_is_asked_in_the_page(visit):  # noqa: F811
    """The recommended frame (embed/README.md) blocks confirm(), which would make the choice do nothing."""
    page = visit("draw/?state=OH")
    page.mouse.click(*spot(page, 100))
    page.keyboard.press("Enter")
    page.select_option("#statepick", "state=DE")
    assert "will be lost" in page.inner_text("#leave")
    page.click("#leave-stay")
    assert page.input_value("#statepick") == "state=OH" and not page.is_visible("#leave")
    assert page.inner_text("#dcount").lower() == "1 of 15"
    page.select_option("#statepick", "region=PA")
    page.click("#leave-go")
    page.wait_for_url("**/draw/?region=PA")
    page.wait_for_function("window.__ready === true")
    assert page.input_value("#statepick") == "region=PA"
    assert not re.search(r"\b(confirm|alert|prompt)\((?!\))", HTML)


@pytest.mark.parametrize("lost", ["OH.json", "graphs/OH.json", "shapes/OH.json"])
def test_a_map_that_does_not_arrive_is_reported(visit, lost):  # noqa: F811
    page = visit("draw/?state=OH", before=lambda c: c.route(f"**/data/{lost}", lambda r: r.fulfill(status=503, body="")))
    assert "map of Ohio could not be loaded, so this is Pennsylvania" in page.inner_text("#msg")
    assert page.evaluate("S.data.abbr") == "PA" and page.input_value("#statepick") == "state=PA"


OLD_REGION = {k: v for k, v in json.loads((SITE / "data" / "regions" / "PA.json").read_text()).items() if k not in ("border_km", "area_km2", "outer_km")}


@pytest.mark.parametrize("answer", [{"status": 503, "body": ""}, {"json": OLD_REGION}, {"body": "<html>"}], ids=["503", "old file", "a web page"])
def test_a_region_map_that_is_lost_or_out_of_date_is_reported(visit, answer):  # noqa: F811
    page = visit("draw/?region=PA", before=lambda c: c.route("**/data/regions/PA.json", lambda r: r.fulfill(**answer)))
    assert "map of the region around Pennsylvania could not be loaded, so this is Pennsylvania" in page.inner_text("#msg")
    assert page.evaluate("S.data.abbr") == "PA" and page.is_enabled("#quick")


def test_an_old_file_in_the_browser_is_fetched_again(visit):  # noqa: F811
    asked = []

    def old_first(route):
        asked.append(route.request.url)
        route.fulfill(json=OLD_REGION) if len(asked) == 1 else route.continue_()
    page = visit("draw/?region=PA", before=lambda c: c.route("**/data/regions/PA.json", old_first))
    assert page.evaluate("S.data.abbr") == "PA+" and len(asked) == 2 and page.inner_text("#msg") == ""


def test_a_fault_at_the_start_is_not_silent(visit):  # noqa: F811
    page = visit("draw/?state=OH", ready="document.getElementById('msg').textContent !== 'Loading the map…'",
                 init="Object.defineProperty(window, 'DistrictEngine', { set(e) { e.prepare = () => { throw new Error('made up'); }; Object.defineProperty(window, 'DistrictEngine', { value: e }); }, configurable: true });")
    assert page.inner_text("#msg") == "The map could not be loaded. Reload the page to try again."


def test_a_state_without_a_region_map_opens_alone(visit):  # noqa: F811
    page = visit("draw/?region=OH")
    assert page.inner_text("#msg") == "There is no map of several states around Ohio, so this is Ohio alone."
    assert page.evaluate("S.data.abbr") == "OH" and page.input_value("#statepick") == "state=OH"


def test_city_names_that_do_not_arrive_are_reported(visit):  # noqa: F811
    page = visit("draw/?state=DE", before=lambda c: c.route("**/cities.json", lambda r: r.fulfill(status=503, body="")))
    page.click("#ov-cities")
    page.wait_for_function("$('msg').textContent.includes('city names could not be loaded')")
    assert not page.is_checked("#ov-cities") and page.is_enabled("#quick")


# ---------------------------------------------------------------- document and data


def test_the_document_is_complete_and_has_no_inline_handlers():
    assert re.match(r'<!doctype html>\s*<html lang="en">', HTML, re.I)
    for tag in ("main", "h1"):
        assert len(re.findall(f"<{tag}[ >]", HTML)) == len(re.findall(f"</{tag}>", HTML)) == 1, tag
    assert not re.search(r"<[^<>]+ on[a-z]+=", HTML, re.I)
    assert not re.search(r"\beval\(|new Function\b", HTML)


def test_the_embedded_map_is_the_shipped_pennsylvania():
    page = json.loads(re.search(r'<script id="state-data" type="application/json">(.*?)</script>', HTML, re.S)[1])
    state, graph, shapes = (json.loads((DATA / f"{folder}PA.json").read_text()) for folder in ("", "graphs/", "shapes/"))
    for source, keys in ((state, ("pop", "x", "y", "cty", "counties", "current", "seats", "outline")),
                         (graph, ("edges", "border_km", "water_links")), (shapes, ("area_km2", "outer_km"))):
        for key in keys:
            assert page[key] == source[key], key


@pytest.mark.parametrize("region", ["CA", "PA", "TX"])
def test_region_files_have_the_national_borders(region):
    stored = json.loads((DATA / "regions" / f"{region}.json").read_text())
    states = json.loads((DATA / "national.json").read_text())["states"]
    fresh = rebuild(stored, load_national(), column("national.json", "state"), column("national_borders.json", "unit"), states)
    assert [key for key in stored if stored[key] != fresh[key]] == []


def test_the_page_finds_the_same_river_and_lake_crossings_as_the_data_script(visit):  # noqa: F811
    page = visit("draw/?region=CA")
    layers = json.loads((DATA / "regions" / "CA.json").read_text())["layers"]
    for kind, bit in (("river", 2), ("lake", 4)):
        found = page.evaluate("""bit => { const P = S.prep, out = []; for (let u = 0; u < P.n; u++) for (let e = P.indptr[u]; e < P.indptr[u + 1]; e++)
          if (P.indices[e] > u && P.ecls[e] & bit) out.push([u, P.indices[e]]); return out; }""", bit)
        assert sorted(map(tuple, found)) == sorted(map(tuple, np.array(layers[kind]).reshape(-1, 2).tolist())), kind


def test_cities_lie_in_their_state():
    """In km, in the frame of the map: every city is close to a block group, and big ones to many people."""
    doc = json.loads((DATA / "cities.json").read_text())
    maps = {**{f"{st}": c for st, c in doc["states"].items()}, **{f"regions/{r}": c for r, c in doc["regions"].items()}}
    assert len(doc["states"]) == 50 and sorted(doc["regions"]) == ["CA", "PA", "TX"] and "Census" in doc["source"]
    for name, cities in maps.items():
        d = json.loads((DATA / f"{name}.json").read_text())
        xy, pop = np.column_stack([d["x"], d["y"]]), np.asarray(d["pop"])
        assert cities and [c[3] for c in cities] == sorted((c[3] for c in cities), reverse=True), name
        for x, y, city, people in cities:
            far = np.hypot(*(xy - (x, y)).T)
            assert far.min() < (300 if name == "AK" else 45), f"{city}, {name}"      # Alaska has block groups as large as a state
            assert not re.search(r"[<>&()]| (city|town|CDP|government)$", city) or city in ("Boise City", "Park City"), city
        x, y, city, people = cities[0]
        assert pop[np.hypot(*(xy - (x, y)).T) < 40].sum() > 0.8 * people, f"{city}, {name}"


def test_city_names_appear_on_the_map(visit):  # noqa: F811
    page = visit("draw/?state=CT", init="""(() => { window.written = []; const f = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText = function (t, ...a) { window.written.push(t); return f.call(this, t, ...a); }; })()""")
    assert not [u for u in page.urls if "cities" in u], "the names are fetched only when they are asked for"
    page.check("#ov-cities")
    page.wait_for_function("S.cities")
    assert {"Bridgeport", "Hartford"} <= set(page.evaluate("window.written"))
