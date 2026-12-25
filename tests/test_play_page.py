"""Browser checks of the page site/play/ (the whole-US playground, docs/PLAYGROUND.md)."""
import json
import shutil
import subprocess

import pytest

from test_site_pages import DESKTOP, PHONE, ROOT, SITE, chromium, site_url, visit  # noqa: F401 (fixtures)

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
    checked(page, 50)
    assert "how close?" in page.inner_text("#goal")
    assert 0 <= int(page.inner_text("#score")) <= 100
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
            ("commute", "cz"), ("social", "sci"), ("flow", "flow")]
    offered = page.eval_on_selector_all("#chips button", "all => all.map(b => b.dataset.rule)")
    assert offered == [rule for rule, field in need if field in fields]


def test_friendships_and_commuting_ties_are_separate_controls(play):
    page = play()
    assert "not all social ties" in page.inner_text('#chips [data-rule="social"]')
    assert "who works where" in page.inner_text('#chips [data-rule="flow"]')
    maps = [labels(page)]
    for rule in ("social", "flow"):
        page.click(f'#chips [data-rule="{rule}"]')
        settle(page)
        fragment = page.evaluate("location.hash")
        assert f"{rule}:100" in fragment
        checked(page, 50)
        maps.append(labels(page))
        again = play(fragment)
        assert labels(again) == maps[-1]
        assert again.get_attribute(f'#chips [data-rule="{rule}"]', "aria-pressed") == "true"
        page.click(f'#chips [data-rule="{rule}"]')
        settle(page)
    assert maps[0] != maps[1] != maps[2]


def test_what_is_on_is_said_and_every_method_draws(play):
    page = play()
    assert page.inner_text("#onLine") == "On: round shapes"
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert page.inner_text("#onLine") == "On: Counties, round shapes"
    assert page.locator("#algos small").count() == 7
    for method in ["power", "short", "counties", "straight", "mesh", "anneal", "bisect"]:
        page.check(f'#algos input[value="{method}"]')
        settle(page)
        checked(page, 50)


def test_the_map_is_compared_with_today(play):
    page = play()
    page.click("#versus summary")
    page.wait_for_function("document.querySelectorAll('#vsBody tr').length === 6")
    assert "435" in page.inner_text("#vsBody")


def test_switching_a_rule_changes_the_map_and_undo_brings_it_back(play):
    page = play()
    before, first = labels(page), checked(page, 50)
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert checked(page, 50)["counties_split"] < first["counties_split"]
    assert "county:100" in page.evaluate("location.hash")
    page.click("#undo")
    page.wait_for_function("!location.hash.includes('county:')")
    settle(page)
    assert labels(page) == before
    page.go_forward()
    page.wait_for_function("location.hash.includes('county:')")
    assert page.get_attribute('#chips [data-rule="county"]', "aria-pressed") == "true"


def test_a_shared_link_restores_the_same_map(play):
    page = play()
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
    page = play()
    page.evaluate("change(() => { S.k = 1000; S.ch = 'free'; })")
    page.wait_for_function("running && !shown.done && shown.k === 1000", timeout=60_000)
    page.click("#go")
    settle(page)
    checked(page, 1000)
    assert "stopped" in page.inner_text("#notes")


def test_today_is_shown_only_while_the_button_is_held(play):
    page = play()
    box = page.locator("#hold").bounding_box()
    page.mouse.move(box["x"] + 10, box["y"] + 10)
    page.mouse.down()
    assert page.evaluate("holding")
    assert "435 districts" in page.inner_text("#mapSay")
    page.mouse.up()
    assert not page.evaluate("holding")


def test_find_a_town_then_draw_only_its_state(play):
    page = play()
    page.fill("#find", "Dayton, OH")
    page.wait_for_function("!document.getElementById('pick').hidden")
    assert "is in piece" in page.inner_text("#findOut")
    assert "people" in page.inner_text("#pFacts")
    page.select_option("#area", "OH")
    settle(page)
    stats = checked(page, 15)
    assert stats["states_crossed"] == 0
    assert "in=OH" in page.evaluate("location.hash")
    page.click("#reset")
    settle(page)
    checked(page, 50)


def test_a_tap_on_a_piece_gives_its_facts(play):
    page = play(**PHONE)
    at = page.evaluate("""() => { const u = US.places.indexOf('Wichita'), i = US.place.indexOf(u);
        const b = U.box, p = toScreen((b[4*i] + b[4*i+2]) / 2, (b[4*i+1] + b[4*i+3]) / 2), r = canvas.getBoundingClientRect();
        return [p[0] + r.left, p[1] + r.top]; }""")
    page.touchscreen.tap(*at)
    page.wait_for_function("!document.getElementById('pick').hidden")
    assert page.inner_text("#pName").startswith("Piece ")
    assert "Kansas" in page.inner_text("#pFacts")


def test_votes_are_opt_in(play):
    page = play()
    assert not page.is_visible("#vOut")
    page.click("#votes summary")
    page.wait_for_function("document.querySelectorAll('#vTable tbody tr').length === 50")
    assert "Democrat ahead in" in page.inner_text("#vOut")
    assert "435 districts" in page.inner_text("#vToday")


def test_daily_puzzle_and_best_score(play):
    page = play()
    page.select_option("#ch", "daily")
    settle(page)
    assert page.inner_text("#goal").startswith("Daily ")
    best = page.inner_text("#best")
    assert best.startswith("your best ")
    again = play(page.evaluate("location.hash"))
    assert again.inner_text("#score") == page.inner_text("#score")


def test_today_is_called_a_rebuild_and_sources_are_linked(play):
    page = play()
    assert "not the exact official map" in page.inner_text("#todayNote")
    page.click("#sources summary")
    href = page.get_attribute("#sourcesLink", "href")
    assert href.endswith("data/play/SOURCES.md")
    assert page.request.get(page.url.split("play/")[0] + "data/play/SOURCES.md").ok


def test_the_map_comes_back_into_view_after_a_change(play):
    page = play(**PHONE)
    page.locator("#reset").scroll_into_view_if_needed()
    page.click('#chips [data-rule="county"]')
    settle(page)
    page.wait_for_function("document.getElementById('stage').getBoundingClientRect().top >= 0")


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
    page.click('[data-k="435"]')
    assert page.get_attribute('[data-k="435"]', "aria-pressed") == "true"
    held[0].continue_()
    page.wait_for_function("window.__ready === true && !running && !!shown && shown.done", timeout=90_000)
    checked(page, 435)


def test_the_town_stays_right_after_a_new_map(play):
    page = play()
    page.fill("#find", "Dayton, OH")
    page.click('[data-k="435"]')
    settle(page)
    piece = page.evaluate("shown.labels[names().find(n => n.label === 'Dayton, OH').unit] + 1")
    assert page.inner_text("#findOut") == f"Dayton, OH is in piece {piece}."
    assert page.inner_text("#pName") == f"Piece {piece}"


def test_a_strength_slider_keeps_the_keyboard(play):
    page = play()
    page.click('#chips [data-rule="county"]')
    settle(page)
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
        page.focus("#hold")
        page.keyboard.down(" ")
        text = page.inner_text("#mapSay")
        page.keyboard.up(" ")
        return text

    people = held()
    page.click('[data-size="1"]')
    settle(page)
    assert held() != people


def test_your_best_counts_only_maps_you_made(play):
    page = play()
    assert page.inner_text("#best") == "score 0\u2013100"
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert page.inner_text("#best") == "your best " + page.inner_text("#score")


@pytest.mark.parametrize("challenge, rule", [("county", "county"), ("home", "city"), ("home", "state")])
def test_the_score_rises_when_a_rule_named_in_the_goal_is_switched_on(play, challenge, rule):
    page = play()
    if challenge != "county":
        page.select_option("#ch", challenge)
        settle(page)
    before = int(page.inner_text("#score"))
    assert 0 < before < 100
    page.click(f'#chips [data-rule="{rule}"]')
    settle(page)
    assert int(page.inner_text("#score")) >= before + 10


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
    if challenge != "county":
        page.select_option("#ch", challenge)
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
    page.click('#chips [data-rule="county"]')
    settle(page)
    best50 = page.inner_text("#best")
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
    assert "(435 only)" in page.inner_text("#ch")
    assert not page.is_visible("#kHint")
    page.select_option("#ch", "stay")
    settle(page)
    scored(page)
    assert "435 pieces only" in page.inner_text("#kHint")
    assert page.inner_text('[data-k="50"]') == "50 states (no score)"
    page.click('[data-k="50"]')
    settle(page)
    assert page.inner_text("#score") == "\u2013"
    assert "needs 435" in page.inner_text("#goalSub")


def test_land_is_said_to_have_no_score_in_a_game(play):
    page = play()
    assert "no score" not in page.inner_text('[data-k="435"]')
    assert "Free play" in page.inner_text("#sizeHint")


def test_todays_map_source_is_named(play):
    page = play()
    page.click("#sources summary")
    words = "US Census Bureau TIGER 2026, 120th Congress districts, block groups by centre point"
    assert words in page.inner_text("#sources")
    assert words in page.inner_text("#todayNote")
