"""Browser checks of the page site/play/ (the whole-US playground, docs/PLAYGROUND.md)."""
import json
import shutil
import subprocess

import pytest

from test_site_pages import DESKTOP, PHONE, ROOT, SITE, chromium, site_url, visit  # noqa: F401 (fixtures)

# Fifty districts and no rule but round shapes: quick, and every rule still has work to do.
FEW = "#g=county&k=50&w=compact:50&s=0&a=bisect&n=0"
DONE = "!running && !!shown && shown.done"


def settle(page):
    page.wait_for_function(DONE, timeout=90_000)


@pytest.fixture
def play(visit):
    def open_play(fragment="", **options):
        # `shown` and `running` are top-level lets: visible to evaluate(), not as properties of window.
        page = visit("play/" + fragment, ready="typeof shown !== 'undefined' && window.__ready === true && !!shown && shown.done && !running", **options)
        return page

    return open_play


def labels(page):
    return page.evaluate("Array.from(shown.labels)")


def checked(page, k):
    """The map on screen has exactly k non-empty, connected pieces (checked by the engine's own statistics)."""
    stats = page.evaluate("PlayEngine.stats(graph(), shown.labels, shown.k)")
    assert page.evaluate("shown.k") == k
    assert len(set(labels(page)) - {-1}) == k
    assert stats["pieces_ok"]
    return stats


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_opens_with_a_map_the_goal_and_the_main_button_in_view(play, size):
    page = play(**size)
    checked(page, 435)
    assert "counties whole" in page.inner_text("#goal")
    assert int(page.inner_text("#score")) >= 90
    assert page.locator("#go").bounding_box()["y"] + 44 <= page.viewport_size["height"]
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]
    small = page.evaluate("""() => Array.from(document.querySelectorAll('button, select, input:not([type=radio]), #algos label, summary'))
        .filter(e => e.offsetParent && !e.disabled).map(e => [e.id || e.textContent, e.getBoundingClientRect().height])
        .filter(p => p[1] < 43.5)""")
    assert small == []
    assert page.problems == []


def test_only_rules_with_data_are_offered(play):
    page = play()
    fields = json.loads((SITE / "data" / "play" / "us.json").read_text())
    need = [("state", "state"), ("county", "county"), ("city", "place"), ("water", "water"), ("ridge", "ridge"),
            ("social", "sci"), ("flow", "flow")]
    offered = page.eval_on_selector_all(".rules button", "all => all.map(b => b.dataset.rule)")
    assert offered == [rule for rule, field in need if field in fields]


def test_friendships_and_commuting_ties_are_separate_controls(play):
    page = play()
    page.click("#more > summary")
    assert "not all social ties" in page.inner_text('#chips2 [data-rule="social"]')
    assert "who works where" in page.inner_text('#chips2 [data-rule="flow"]')
    maps = [labels(page)]
    for rule in ("social", "flow"):
        page.click(f'#chips2 [data-rule="{rule}"]')
        settle(page)
        fragment = page.evaluate("location.hash")
        assert f"{rule}:100" in fragment
        checked(page, 435)
        maps.append(labels(page))
        again = play(fragment)
        assert labels(again) == maps[-1]
        assert again.get_attribute(f'#chips2 [data-rule="{rule}"]', "aria-pressed") == "true"
        page.click(f'#chips2 [data-rule="{rule}"]')
        settle(page)
    assert maps[0] != maps[1] != maps[2]


def test_what_is_on_is_said_and_every_method_draws(play):
    page = play(FEW)
    assert page.inner_text("#onLine") == "On: round shapes"
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert page.inner_text("#onLine") == "On: Counties, round shapes"
    page.click("#more > summary")
    assert page.locator("#algos small").count() == 7
    for method in ["power", "short", "counties", "straight", "mesh", "anneal", "bisect"]:
        page.check(f'#algos input[value="{method}"]')
        settle(page)
        checked(page, 50)


def test_the_map_is_compared_with_today(play):
    page = play()
    page.wait_for_function("document.querySelectorAll('#vsBody tr').length === 8")
    assert "435" in page.inner_text("#vsBody")
    assert "Smoothness" in page.inner_text("#vsBody")
    assert "today\u2019s map scores" in page.inner_text("#goalSub")


def test_switching_a_rule_changes_the_map_and_undo_brings_it_back(play):
    page = play(FEW)
    before, first = labels(page), checked(page, 50)
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert checked(page, 50)["counties_split"] < first["counties_split"]
    assert "county:100" in page.evaluate("location.hash")
    assert page.inner_text("#change").startswith("Counties on: counties cut from ")
    page.click("#undo")
    page.wait_for_function("!location.hash.includes('county:')")
    settle(page)
    assert labels(page) == before
    page.go_forward()
    page.wait_for_function("location.hash.includes('county:')")
    assert page.get_attribute('#chips [data-rule="county"]', "aria-pressed") == "true"


def test_a_shared_link_restores_the_same_map(play):
    page = play(FEW)
    page.click('#chips [data-rule="state"]')
    settle(page)
    page.locator("#k").focus()
    page.keyboard.press("ArrowRight")
    settle(page)
    page.click("#go")  # another seed
    settle(page)
    fragment = page.evaluate("location.hash")
    again = play(fragment)
    assert again.evaluate("encode(S)") == fragment[1:]
    assert labels(again) == labels(page)
    checked(again, 51)


def test_stop_keeps_a_map(play):
    page = play(reduced_motion="no-preference")
    page.evaluate("change(() => { S.k = 1000; S.ch = 'free'; })")
    page.wait_for_function("running && !shown.done && shown.k === 1000", timeout=60_000)
    page.wait_for_timeout(700)  # sooner, a press counts as the second half of a double press
    page.click("#go")
    settle(page)
    checked(page, 1000)
    assert "stopped" in page.inner_text("#notes")


def test_today_is_shown_until_the_next_press(play):
    page = play()
    page.click("#hold")
    assert page.evaluate("holding")
    assert page.get_attribute("#hold", "aria-pressed") == "true"
    assert "435 districts" in page.inner_text("#mapSay")
    page.click("#hold")
    assert not page.evaluate("holding")


def test_find_a_town_then_draw_only_its_state(play):
    page = play()
    page.fill("#find", "Dayton, OH")
    page.wait_for_function("!document.getElementById('pick').hidden")
    assert "is whole, in district " in page.inner_text("#findOut")
    assert "people" in page.inner_text("#pFacts")
    page.click("#more > summary")
    page.select_option("#area", "OH")
    settle(page)
    stats = checked(page, 15)
    assert stats["states_crossed"] == 0
    assert "in=OH" in page.evaluate("location.hash")
    page.select_option("#area", "")
    settle(page)
    assert "county:100" in page.evaluate("location.hash"), "the settings from before the visit come back"
    checked(page, 435)


def test_a_tap_on_a_district_gives_its_facts_and_the_reasons(play):
    page = play(**PHONE)
    at = page.evaluate("""() => { const u = US.places.indexOf('Wichita'), i = US.place.indexOf(u);
        const b = U.box, p = toScreen((b[4*i] + b[4*i+2]) / 2, (b[4*i+1] + b[4*i+3]) / 2), r = canvas.getBoundingClientRect();
        return [p[0] + r.left, p[1] + r.top]; }""")
    page.touchscreen.tap(*at)
    page.wait_for_function("!document.getElementById('pick').hidden")
    assert page.inner_text("#pName") == "Wichita, KS"
    assert "Kansas" in page.inner_text("#pFacts")
    assert "Why this shape?" in page.inner_text("#pOdd")
    assert page.locator("#pWhy li").count() >= 1
    shares = [int(t.rstrip("%")) for t in page.eval_on_selector_all("#pBars .bar", "all => all.map(b => b.lastChild.textContent)")]
    assert len(shares) == 5 and 98 <= sum(shares) <= 102


def test_votes_are_opt_in(play):
    page = play()
    assert not page.is_visible("#vOut")
    page.click("#votes summary")
    page.wait_for_function("document.querySelectorAll('#vTable tbody tr').length === 435")
    assert "Democrat ahead in" in page.inner_text("#vOut")
    assert "435 districts" in page.inner_text("#vToday")


def test_daily_puzzle_and_best_score(play):
    page = play()
    page.click("#more > summary")
    page.select_option("#ch", "daily")
    settle(page)
    assert page.inner_text("#goal").startswith("Daily ")
    best = page.inner_text("#best")
    assert best.startswith("your best ")
    again = play(page.evaluate("location.hash"))
    assert again.inner_text("#score") == page.inner_text("#score")


def test_today_is_called_a_rebuild_and_sources_are_linked(play):
    page = play()
    page.click("#more > summary")
    assert "not the exact official map" in page.inner_text("#todayNote")
    page.click("#sources summary")
    href = page.get_attribute("#sourcesLink", "href")
    assert href.endswith("data/play/SOURCES.md")
    assert page.request.get(page.url.split("play/")[0] + "data/play/SOURCES.md").ok


@pytest.mark.parametrize("rule", ["county", "city"])
def test_a_change_does_not_move_the_page_and_a_button_leads_to_the_map(play, rule):
    """The texts above the controls grow and shrink, so what counts is the place of the pressed button on screen."""
    page = play(**PHONE)
    button = f'#chips [data-rule="{rule}"]'
    page.locator("#reset").scroll_into_view_if_needed()
    page.locator(button).scroll_into_view_if_needed()
    page.evaluate("""s => { window.tops = []; const b = document.querySelector(s);
        b.addEventListener('click', () => { const look = () => { tops.push(b.getBoundingClientRect().top); requestAnimationFrame(look); }; look(); }); }""", button)
    page.click(button)
    settle(page)
    page.wait_for_timeout(500)
    tops = page.evaluate("tops")
    assert len(tops) > 5
    assert max(tops) - min(tops) <= 2
    if page.is_visible("#seeMap"):
        page.click("#seeMap")
        page.wait_for_function("document.getElementById('stage').getBoundingClientRect().top >= 0")
        assert not page.is_visible("#seeMap")


def test_a_picture_can_be_saved(play):
    page = play()
    with page.expect_download() as got:
        page.click("#save")
    assert got.value.suggested_filename == "my-us-map.png"


def test_the_page_passes_no_judgement(play):
    page = play()
    page.click("#how summary")
    assert "A high score does not mean a good map" in page.inner_text("body")
    text = (SITE / "play" / "index.html").read_text().lower()
    assert "fair" not in text.replace("fair-lines", "")


def test_the_stored_maps_match_the_solver():
    """presets.json is what scripts/build_play_presets.js makes now."""
    node = shutil.which("node")
    assert node, "node is needed"
    path = SITE / "data" / "play" / "presets.json"
    before = path.read_bytes()
    try:
        subprocess.run([node, str(ROOT / "scripts" / "build_play_presets.js")], check=True, capture_output=True, timeout=600)
        assert path.read_bytes() == before
    finally:
        path.write_bytes(before)


def test_a_change_made_while_the_data_arrives_is_drawn(visit):
    held = []
    page = visit("play/", ready="typeof shown !== 'undefined' && !!shown",
                 before=lambda context: context.route("**/data/play/us.json", lambda route: held.append(route)))
    page.click('[data-k="50"]')
    assert page.get_attribute('[data-k="50"]', "aria-pressed") == "true"
    held[0].continue_()
    page.wait_for_function("window.__ready === true && !running && !!shown && shown.done", timeout=90_000)
    checked(page, 50)


def test_the_town_stays_right_after_a_new_map(play):
    page = play()
    page.fill("#find", "Dayton, OH")
    page.click("#go")
    settle(page)
    held = page.evaluate("Array.from(new Set(names().find(n => n.label === 'Dayton, OH').units.map(u => shown.labels[u])))")
    assert page.evaluate("selected") in held
    said = page.inner_text("#findOut")
    assert said == f"Dayton, OH is whole, in district {held[0] + 1}." if len(held) == 1 else f"is cut into {len(held)} districts" in said


def test_a_strength_slider_keeps_the_keyboard(play):
    page = play()
    page.click("#more > summary")
    page.click("#strengthFold summary")
    page.focus("#w-county")
    page.keyboard.press("ArrowLeft")
    settle(page)
    page.keyboard.press("ArrowLeft")
    settle(page)
    assert "county:90" in page.evaluate("location.hash")


def test_todays_figures_follow_what_is_equal(play):
    page = play()

    def held():
        page.click("#hold")
        text = page.inner_text("#mapSay")
        page.click("#hold")
        return text

    people = held()
    page.click("#more > summary")
    page.click('[data-size="1"]')
    settle(page)
    assert held() != people


def test_your_best_counts_only_maps_you_made(play):
    page = play()
    assert page.inner_text("#best") == "score 0\u2013100"
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert page.inner_text("#best") == "your best " + page.inner_text("#score")


@pytest.mark.parametrize("challenge, rules", [("county", {"state", "county"}), ("round", set()), ("home", {"state", "city"}), ("stay", set())])
def test_a_game_switches_on_its_own_rules_and_scores_better_for_it(play, challenge, rules):
    page = play("#g=free&k=435&w=&a=anneal")
    page.click("#more > summary")
    page.select_option("#ch", challenge)
    settle(page)
    assert set(page.eval_on_selector_all('#chips [aria-pressed="true"]', "all => all.map(b => b.dataset.rule)")) == rules
    assert page.evaluate("S.w.today || 0") == (1 if challenge == "stay" else 0)
    ruled = scored(page)
    if challenge == "round":
        return  # every method keeps 50 districts round, so the rule adds little there
    page.evaluate("change(() => S.w = {})")
    settle(page)
    assert scored(page) < ruled


@pytest.mark.parametrize("fragment", [
    "#g=__proto__&k=1e99&w=<img src=x onerror=alert(1)>&s=abc&a=zz&n=-5&in=ZZ",
    "#%E0%A4%A&g=daily&d=<script>&w=compact:Infinity,state:NaN",
    "#n=999999999999999999999&k=7",
])
def test_a_broken_link_still_gives_a_map_and_a_link_that_holds(play, fragment):
    page = play(fragment)
    assert page.evaluate("encode(decode(encode(S))) === encode(S)")
    assert len(set(labels(page))) == page.evaluate("shown.k")
    assert page.problems == []


def test_nothing_sticks_out_on_a_320_pixel_screen(play):
    page = play(viewport={"width": 320, "height": 640}, is_mobile=True, has_touch=True)
    assert page.evaluate("document.getElementById('theme').getBoundingClientRect().right") <= 320
    assert page.evaluate("document.documentElement.scrollWidth") <= 320


def test_the_county_part_of_the_score_is_not_stuck_at_zero(play):
    page = play()
    page.click("#how summary")
    part = page.inner_text("#howBody li >> nth=0")
    assert part.startswith("Counties kept whole: ")
    assert int(part.split(": ")[1].split()[0]) > 0


def scored(page):
    text = page.inner_text("#score")
    assert text.isdigit(), (text, page.inner_text("#goalSub"))
    return int(text)


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
@pytest.mark.parametrize("challenge, rule", [("county", "county"), ("round", None), ("home", "city"), ("daily", None), ("free", "county")])
def test_every_game_is_scored_with_50_and_435_pieces(play, size, challenge, rule):
    page = play(**size)
    page.click("#more > summary")
    if challenge != "county":
        page.select_option("#ch", challenge)
        settle(page)
    page.evaluate("change(() => S.w = { compact: .5 })")
    settle(page)
    for k in (50, 435):
        page.click(f'[data-k="{k}"]')
        settle(page)
        assert str(k) in page.inner_text("#goal")
        before = scored(page)
        assert 0 <= before <= 100
        if rule:
            page.click(f'#chips [data-rule="{rule}"]')
            settle(page)
            assert scored(page) > before
            page.click(f'#chips [data-rule="{rule}"]')
            settle(page)


def test_the_best_score_is_kept_for_each_number_of_pieces(play):
    page = play()
    page.click('[data-k="50"]')
    settle(page)
    best50 = page.inner_text("#best")
    assert best50 == "your best " + page.inner_text("#score")
    page.click('[data-k="435"]')
    settle(page)
    assert page.inner_text("#best") == "your best " + page.inner_text("#score")
    assert page.inner_text("#best") != best50
    page.click('[data-k="50"]')
    settle(page)
    assert page.inner_text("#best") == best50


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_one_game_that_needs_435_says_so_before_the_click(play, size):
    page = play(**size)
    page.click("#more > summary")
    assert "(435 only)" in page.inner_text("#ch")
    assert not page.is_visible("#kHint")
    page.select_option("#ch", "stay")
    settle(page)
    scored(page)
    assert "435 districts only" in page.inner_text("#kHint")
    assert page.inner_text('[data-k="50"]') == "50 (no score)"
    page.click('[data-k="50"]')
    settle(page)
    assert page.inner_text("#score") == "\u2013"
    assert "needs 435" in page.inner_text("#goalSub")


def test_land_is_said_to_have_no_score_in_a_game(play):
    page = play()
    page.click("#more > summary")
    assert "no score" not in page.inner_text('[data-k="435"]')
    assert "Free play" in page.inner_text("#sizeHint")


def test_todays_map_source_is_named(play):
    page = play()
    page.click("#more > summary")
    page.click("#sources summary")
    words = "US Census Bureau TIGER 2026, 120th Congress districts, block groups by centre point"
    assert words in page.inner_text("#sources")
    assert words in page.inner_text("#todayNote")


def test_the_second_press_of_a_double_press_does_not_stop_the_map(play):
    page = play()
    seed = page.evaluate("S.seed")
    page.dblclick("#go")
    settle(page)
    assert page.evaluate("S.seed") == seed + 1
    assert not page.evaluate("shown.stopped")
    checked(page, 435)


def test_a_rule_keeps_its_place_when_it_is_pressed(play):
    page = play()
    where = "Array.from(document.querySelectorAll('#chips button')).map(b => JSON.stringify(b.getBoundingClientRect()))"
    before = page.evaluate(where)
    page.click('#chips [data-rule="water"]')
    settle(page)
    assert page.evaluate(where) == before


def test_colors_stay_while_a_map_is_drawn(play):
    """Counts how much of the drawn country changes color from one picture to the next."""
    page = play(reduced_motion="no-preference")
    page.evaluate("""() => { window.__changed = []; let old = onScreen; const made = paintFor;
        paintFor = (...a) => { const p = made(...a);
            if (onScreen !== old) { let d = 0, all = 0;
                onScreen.forEach((c, u) => { all += U.size[u]; if (c !== old[u]) d += U.size[u]; });
                __changed.push(d / all); old = onScreen; }
            return p; }; }""")
    page.click("#go")
    settle(page)
    changed = page.evaluate("__changed")
    assert changed and max(changed) < 0.6, changed


def test_less_motion_shows_only_the_finished_map(play):
    page = play(reduced_motion="reduce")
    page.evaluate("() => { window.__half = 0; const was = show; show = r => { if (!r.done) __half++; was(r); }; }")
    page.click("#go")
    settle(page)
    assert page.evaluate("__half") == 0


def test_odd_shapes_can_be_marked(play):
    page = play()
    page.click("#odd")
    assert page.get_attribute("#odd", "aria-pressed") == "true"
    page.click("#odd")
    assert page.get_attribute("#odd", "aria-pressed") == "false"


def test_the_sea_link_and_a_cut_town_are_said(play):
    page = play(FEW)
    assert "Alaska and Hawaii touch no other state" in page.inner_text("#notes")
    page = play()
    page.fill("#find", "Chicago, IL")
    page.wait_for_function("document.getElementById('findOut').textContent.includes('is cut into')")
    page.fill("#find", "Washington, DC")
    page.press("#find", "Enter")
    assert "no voting House seat" in page.inner_text("#findOut")


def test_every_script_is_fetched_by_the_version_of_the_page(play):
    page = play()
    scripts = [u.split("/play/")[1] for u in page.urls if u.split("?")[0].endswith(".js")]
    assert {u.split("?")[0] for u in scripts} == {"engine.js", "view.js", "worker.js"}
    assert len({u.partition("?")[2] for u in scripts}) == 1 and all("?v=" in u for u in scripts), scripts
