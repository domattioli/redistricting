"""Browser checks of the page site/play/ (the whole-US playground, docs/PLAYGROUND.md)."""
import re
import json
import shutil
import subprocess

import pytest

from test_site_pages import DESKTOP, PHONE, ROOT, SITE, chromium, site_url, visit  # noqa: F401 (fixtures)

# Fifty districts and no rule but round shapes: quick, and every rule still has work to do.
FEW = "#k=50&w=compact:50&s=0&a=bisect&n=0"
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
    assert "Pick a state" in page.inner_text("#goal")
    assert "Tap a state" in page.inner_text("#change")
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
            ("compact", "state"), ("social", "sci"), ("flow", "flow")]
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
    on = "Array.from(document.querySelectorAll('#chips [aria-pressed=\"true\"]')).map(b => b.dataset.rule + ' ' + b.querySelector('i').textContent)"
    assert page.evaluate(on) == ["compact On"]
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert page.evaluate(on) == ["county On", "compact On"]
    page.click("#more > summary")
    assert page.locator("#algos small").count() == 7
    for method in ["power", "short", "counties", "straight", "mesh", "anneal", "bisect"]:
        page.check(f'#algos input[value="{method}"]')
        settle(page)
        checked(page, 50)


def test_every_rule_is_compared_with_the_real_map(play):
    page = play()
    for rule in ("state", "county", "city", "water", "ridge", "compact"):
        assert "real map" in page.inner_text(f'#chips [data-rule="{rule}"] .figure')
        assert page.locator(f'#chips [data-rule="{rule}"] .meter').count() == 1
    assert not page.evaluate("document.querySelector('#chips [data-rule=\"county\"] .meter').classList.contains('worse')")
    page.click("#versus > summary")
    page.wait_for_function("document.querySelectorAll('#vsBody tr').length === 8")
    assert "Smoothness" in page.inner_text("#vsBody")


def test_switching_a_rule_changes_the_map_and_undo_brings_it_back(play):
    page = play(FEW)
    before, first = labels(page), checked(page, 50)
    page.click('#chips [data-rule="county"]')
    settle(page)
    assert checked(page, 50)["counties_split"] < first["counties_split"]
    assert "county:100" in page.evaluate("location.hash")
    assert page.inner_text("#change").startswith("Keep counties whole on. ")
    assert "counties cut " in page.inner_text("#change")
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
    page.click("#more > summary")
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
    page.evaluate("change(() => { S.k = 1000; })")
    page.wait_for_function("running && !shown.done && shown.k === 1000", timeout=60_000)
    page.wait_for_timeout(700)  # sooner, a press counts as the second half of a double press
    page.click("#go")
    settle(page)
    checked(page, 1000)
    assert "stopped" in page.inner_text("#change")


def test_the_real_map_is_shown_until_the_next_press(play):
    page = play()
    page.click("#hold")
    assert page.evaluate("holding")
    assert page.get_attribute("#hold", "aria-pressed") == "true"
    assert "435 districts" in page.inner_text("#mapSay")
    page.click("#hold")
    assert not page.evaluate("holding")


def test_a_town_opens_its_state_and_the_way_back_keeps_the_settings(play):
    page = play()
    page.fill("#find", "Dayton, OH")
    settle(page)
    stats = checked(page, 15)
    assert stats["states_crossed"] == 0
    assert "in=OH" in page.evaluate("location.hash")
    assert page.inner_text("#goal").startswith("Ohio: 15 districts")
    assert "Dayton, OH is " in page.inner_text("#findOut")
    assert not page.is_visible("#pick"), "a typed town does not push the rules down"
    page.click("#back")
    settle(page)
    assert "county:100" in page.evaluate("location.hash"), "the settings from before the visit come back"
    checked(page, 435)


def test_rivers_do_something_and_the_price_is_said(play):
    page = play()
    page.select_option("#area", "NC")
    settle(page)
    assert "Follow major rivers" in page.inner_text("#change")
    share = "100 * shares(shown.labels).water"
    before = page.evaluate(share)
    page.click('#chips [data-rule="water"]')
    settle(page)
    assert page.evaluate(share) > before + 5
    said = page.inner_text("#change")
    assert said.startswith("Follow major rivers on. Better: river length used as border ")
    assert "(was " in page.inner_text('#chips [data-rule="water"] .figure')
    assert "major rivers, lakes and bays" in page.inner_text("#lens")
    assert "the border before your change" in page.inner_text("#lens")
    page.click("#lens button")
    assert "rivers and lakes" not in page.inner_text("#lens")


def test_a_state_with_one_seat_says_so(play):
    page = play()
    page.select_option("#area", "WY")
    settle(page)
    checked(page, 2)
    assert "one House seat" in page.inner_text("#goalSub")
    assert page.problems == []


def test_a_tap_opens_the_state_and_the_next_tap_gives_the_facts(play):
    page = play(**PHONE)

    def tap():
        at = page.evaluate("""() => { const u = US.places.indexOf('Wichita'), i = US.place.indexOf(u);
            const b = U.box, p = toScreen((b[4*i] + b[4*i+2]) / 2, (b[4*i+1] + b[4*i+3]) / 2), r = canvas.getBoundingClientRect();
            return [p[0] + r.left, p[1] + r.top]; }""")
        page.touchscreen.tap(*at)

    tap()
    page.wait_for_function("S.area === 'KS'")
    settle(page)
    checked(page, 4)
    assert not page.is_visible("#pick")
    tap()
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
    page.click("#votes > summary")
    page.wait_for_function("document.querySelectorAll('#vTable tbody tr').length === 435")
    said = page.inner_text("#vOut")
    # On today's lines the counts are the official results.
    assert "Today’s map, same votes: Democrats 226, Republicans 312." in said
    assert "Today’s map, same votes: Democrats 260, Republicans 175." in said
    assert page.locator("#vOut .race").count() == 4


def test_the_map_can_show_who_would_win(play):
    page = play()
    page.click("#lead")
    assert "Votes for Congress, 2026" in page.inner_text("#lens")
    assert page.is_visible("#vOut")
    page.click("#lens button")
    assert "Votes for president, 2024" in page.inner_text("#lens")
    page.click("#lead")
    assert "Colors only tell neighbors apart" in page.inner_text("#lens")


def test_new_states_change_electors_and_senate(play):
    page = play()
    page.click("[data-states=own]")
    page.wait_for_function("document.querySelector('#goal').textContent.includes('states of your own')")
    page.wait_for_function("!document.querySelector('#toStates').disabled")
    page.click("#lead")
    page.wait_for_function("document.querySelectorAll('#vOut .race').length === 2")
    said = page.inner_text("#vOut")
    d, r = map(int, re.search(r"Democrats (\d+), Republicans (\d+) electors", said).groups())
    assert d + r == 538
    d, r = map(int, re.search(r"Democrats (\d+), Republicans (\d+) senators", said).groups())
    assert d + r == 100


def test_today_is_called_a_rebuild_and_sources_are_linked(play):
    page = play()
    page.click("#more > summary")
    assert "not the exact official map" in page.inner_text("#todayNote")
    page.click("#sources summary")
    href = page.get_attribute("#sourcesLink", "href")
    assert href.endswith("data/play/SOURCES.md")
    assert page.request.get(page.url.split("play/")[0] + "data/play/SOURCES.md").ok


@pytest.mark.parametrize("rule", ["county", "city"])
def test_a_change_does_not_move_the_page_and_the_map_stays_in_view(play, rule):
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
    # On a phone the map stays in view above the rules, so nobody has to scroll to see what a rule did.
    box = page.evaluate("(r => [r.top, r.bottom])(document.getElementById('stage').getBoundingClientRect())")
    assert box[0] >= 0 and box[1] <= page.viewport_size["height"]
    assert not page.is_visible("#seeMap")


def test_a_picture_can_be_saved(play):
    page = play()
    with page.expect_download() as got:
        page.click("#save")
    assert got.value.suggested_filename == "my-us-map.png"


def test_the_page_passes_no_judgement(play):
    page = play()
    assert "There is no best map." in page.inner_text("body")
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
    page.click("#more > summary")
    page.locator("#k").focus()
    page.keyboard.press("ArrowLeft")
    assert page.inner_text("#kOut") == "434"
    held[0].continue_()
    page.wait_for_function("window.__ready === true && !running && !!shown && shown.done", timeout=90_000)
    checked(page, 434)


def test_the_town_stays_right_after_a_new_map(play):
    page = play()
    page.fill("#find", "Dayton, OH")
    settle(page)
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


def test_equal_land_is_not_compared_with_the_real_map(play):
    page = play()
    assert page.is_visible("#ends")
    page.click("#more > summary")
    page.click('[data-size="1"]')
    settle(page)
    assert not page.is_visible("#ends")
    assert "nothing to compare" in page.inner_text("#board")
    assert "real map" not in page.inner_text('#chips [data-rule="county"] .figure')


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
    order = "Array.from(document.querySelectorAll('#chips button')).map(b => b.dataset.rule)"
    place = "document.querySelector('#chips [data-rule=\"water\"]').getBoundingClientRect().top"
    page.locator('#chips [data-rule="water"]').scroll_into_view_if_needed()
    before, top = page.evaluate(order), page.evaluate(place)
    page.click('#chips [data-rule="water"]')
    settle(page)
    assert page.evaluate(order) == before
    assert abs(page.evaluate(place) - top) <= 2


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


def test_the_sea_link_and_a_cut_town_are_said(play):
    page = play(FEW)
    assert "Alaska and Hawaii touch no other state" in page.text_content("#notes")
    page = play()
    page.fill("#find", "Chicago, IL")
    page.wait_for_function("document.getElementById('findOut').textContent.includes('is cut into')")
    page.fill("#find", "Washington, DC")
    page.press("#find", "Enter")
    assert "no voting House seat" in page.inner_text("#findOut")


def test_every_script_is_fetched_by_the_version_of_the_page(play):
    page = play()
    scripts = [u.split("/play/")[1] for u in page.urls if u.split("?")[0].endswith(".js")]
    assert {u.split("?")[0] for u in scripts} == {"engine.js", "view.js", "worker.js", "domi.js"}
    assert len({u.partition("?")[2] for u in scripts}) == 1 and all("?v=" in u for u in scripts), scripts


OWN = "ownKey(S.own) === ownNow && " + DONE


def own_settled(page):
    page.wait_for_function(OWN, timeout=90_000)


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_states_of_your_own_and_districts_inside_them(play, size):
    page = play(**size)
    page.click("[data-states=own]")
    own_settled(page)
    checked(page, 50)
    assert "50 states of your own" in page.inner_text("#goal")
    assert "million people" in page.inner_text("#even")
    names, towns = page.evaluate("[US.states.map(s => s[1]), US.states.map(s => s[3])]")
    assert "Chicago" in towns and len(set(names)) == 50
    chicago = names[towns.index("Chicago")]
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]
    states = labels(page)
    page.click("#ownDraw")
    own_settled(page)
    stats = checked(page, 435)
    assert stats["states_crossed"] == 0 and stats["state_dev"] < 0.021
    # No district lies in two of the new states.
    where = {}
    for district, state in zip(labels(page), states):
        assert where.setdefault(district, state) == state
    # One of the new states alone, and back to all of them.
    page.select_option("#area", label=chicago)
    settle(page)
    assert page.inner_text("#goal").startswith(chicago + ": 17 districts")
    assert "Around Chicago" in page.inner_text("#goalSub")
    assert page.is_disabled("#hold") and not page.is_visible("#whose")
    assert "no real map" in page.inner_text("#board")
    page.click("#back")
    settle(page)
    assert "435 districts in 50 states of your own" in page.inner_text("#goal")
    page.click("[data-states=today]")
    own_settled(page)
    assert page.evaluate("US.states[0][1]") == "Alabama"
    assert not page.is_disabled("#hold")
    assert page.problems == []


def test_every_start_for_own_states_works_and_undo_goes_back(play):
    page = play()
    page.click("[data-states=own]")
    own_settled(page)
    seen = {}
    for way in ["capital", "ties", "even", "city"]:
        if way != page.evaluate("S.own.way"):
            page.select_option("#ownWay", way)
        own_settled(page)
        seen[way] = labels(page)
        checked(page, 50)
    assert len({str(v) for v in seen.values()}) == 4
    page.click("#undo")
    own_settled(page)
    assert labels(page) == seen["even"]
    page.evaluate("$('ownN').value = 12; $('ownN').dispatchEvent(new Event('change'))")
    own_settled(page)
    checked(page, 12)
    page.click("#go")
    own_settled(page)
    assert page.evaluate("S.own.seed") == 1
    assert page.problems == []


def test_a_link_opens_own_states_and_one_of_them(play):
    page = play("#k=573&w=state:100,county:100,compact:50&s=0&a=anneal&n=0&own=ties:50:0")
    own_settled(page)
    checked(page, 573)
    one = page.evaluate("[US.states[2][0], US.states[2][1]]")
    page = play(f"#k=9&w=county:100,compact:50&s=0&a=anneal&n=0&own=ties:50:0&in={one[0]}")
    own_settled(page)
    assert page.evaluate("S.area") == one[0]
    assert page.inner_text("#goal").startswith(one[1] + ": 9 districts")
    checked(page, 9)
    # Nonsense in the address falls back to today's states.
    page = play("#k=435&own=moon:50:0&only=1&in=77")
    assert page.evaluate("[S.own, S.only, S.area]") == [None, False, ""]
    assert page.problems == []


def test_the_three_sizes_of_the_house(play):
    page = play()
    assert page.evaluate("Array.from($('house').children, b => +b.dataset.house)") == [435, 573, 1178]
    page.click("[data-house='573']")
    settle(page)
    assert checked(page, 573)["states_crossed"] == 0
    # Wyoming sets the size of a district, so it has one; California's share grows with the House.
    seats = page.evaluate("Object.fromEntries(US.states.map((s, i) => [s[0], seatsIn(i, S.k)]))")
    assert seats["WY"] == 1 and sum(seats.values()) == 573 and seats["CA"] > 60
    page.select_option("#area", "CA")
    settle(page)
    checked(page, seats["CA"])
    page.click("#back")
    settle(page)
    page.click("[data-states=none]")
    settle(page)
    assert checked(page, 573)["states_crossed"] > 0
    assert page.problems == []


def test_the_view_of_what_the_solver_sees_follows_the_settings(play):
    page = play()
    assert page.inner_text("#sizes") == "Show what the solver sees"
    page.click("#sizes")
    assert "How wide one district must be" in page.inner_text("#lens")
    assert page.get_attribute("#sizes", "aria-pressed") == "true"
    middle = "(a => a[Math.floor(a.length / 2)])(Array.from(sizesNow().width).filter(w => w > 0).sort((a, b) => a - b))"
    wide = page.evaluate(middle)
    page.click("[data-house='1178']")
    settle(page)
    assert page.evaluate(middle) < 0.8 * wide
    assert "How wide" in page.inner_text("#lens")
    picture = "document.getElementById('map').toDataURL()"
    page.select_option("#area", "PA")
    settle(page)
    page.click("[data-layer=cost]")
    page.wait_for_timeout(500)
    before = page.evaluate(picture)
    page.click(".chip[data-rule=water]")
    settle(page)
    page.wait_for_timeout(500)
    assert page.evaluate(picture) != before
    page.click("[data-layer=people]")
    assert "How wide" in page.inner_text("#lens")
    page.click("#sizes")
    assert "How wide" not in page.inner_text("#lens")
    for rule in page.evaluate("Object.keys(S.w)"):
        page.click(f".chip[data-rule={rule}]")
        settle(page)
    page.click("#sizes")
    page.click("[data-layer=cost]")
    assert "No rule makes one border cheaper" in page.inner_text("#lens")
    assert page.problems == []


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_every_layer_of_the_solver_view_shows_its_own_thing(play, size):
    page = play("#k=17&w=state:100,county:100,compact:50&s=0&a=anneal&n=0&in=PA", **size)
    page.click("#sizes")
    picture = "document.getElementById('map').toDataURL()"
    words = {"people": "How wide one district must be", "water": "mountain ridges", "lines": "metros that fit in one district", "ties": "Commuting across county lines", "cost": "borders your rules make cheap", "result": "Which of your rules each border keeps"}
    seen = set()
    for layer, text in words.items():
        page.click(f"[data-layer={layer}]")
        page.wait_for_timeout(400)
        assert text in page.inner_text("#lens"), layer
        assert page.get_attribute(f"[data-layer={layer}]", "aria-pressed") == "true"
        seen.add(page.evaluate(picture))
    assert len(seen) == len(words), "no two layers look the same"
    # A rule that is off says so, and the words change when it is switched on.
    page.click("[data-layer=water]")
    assert "Rivers: rule off" in page.inner_text("#lens")
    page.click(".chip[data-rule=water]")
    settle(page)
    assert "Rivers: rule on" in page.inner_text("#lens")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#sizes")
    assert not page.is_visible("#layers")
    assert page.problems == []


def test_a_tapped_border_says_which_rules_it_keeps(play):
    page = play("#k=17&w=state:100,county:100,compact:50&s=0&a=anneal&n=0&in=PA")
    page.click("#sizes")
    page.click("[data-layer=result]")
    # The figures of the legend and of the card, counted a second time from the outlines.
    spot = page.evaluate("""() => {
      const L = shown.labels, sums = new Map();
      for (const s of U.segs) if (s[3] >= 0 && L[s[2]] >= 0 && L[s[3]] >= 0 && L[s[2]] !== L[s[3]]) {
        const key = [Math.min(L[s[2]], L[s[3]]), Math.max(L[s[2]], L[s[3]])].join(), o = sums.get(key) || { all: 0, county: 0, segs: [] };
        o.all += s[4]; if (US.county[s[2]] !== US.county[s[3]]) o.county += s[4]; o.segs.push(s); sums.set(key, o);
      }
      const [key, o] = Array.from(sums).sort((a, b) => b[1].all - a[1].all)[0], s = o.segs.sort((a, b) => b[4] - a[4])[0];
      const [x, y] = toScreen((U.px[s[0]] + U.px[s[1]]) / 2, (U.py[s[0]] + U.py[s[1]]) / 2);
      return { key, x, y, county: Math.round(100 * o.county / o.all) };
    }""")
    page.locator("#map").click(position={"x": spot["x"], "y": spot["y"]})
    a, b = (int(i) + 1 for i in spot["key"].split(","))
    card = page.inner_text("#edge")
    assert f"Border between districts {a} and {b}" in card
    assert f"{spot['county']}% county line" in card and "Your rules asked for" in card
    assert "Those rules are off" in card or "It also lies on" not in card
    # Without the county rule the same kind of line is no longer a reason.
    page.click(".chip[data-rule=county]")
    settle(page)
    assert not page.is_visible("#edge"), "a new map has other borders"
    assert "county line" not in page.inner_text("#lens")
    assert "people had to come out equal" in page.inner_text("#lens")
    page.click("#sizes")
    assert page.problems == []


def test_the_river_figure_is_a_share_of_the_river_length(play):
    page = play("#k=17&w=county:100,compact:50&s=0&a=anneal&n=0&in=IL")
    page.click(".chip[data-rule=water]")
    settle(page)
    text = page.inner_text(".chip[data-rule=water] .figure")
    assert "of river length is a border (was" in text
    now, was = page.evaluate("[shares(shown.labels).water, shares(ghost).water]")
    assert now > 0.45 and now > 1.5 * was


@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_domi_greets_shows_around_and_explains_what_is_used(play, size):
    page = play(**size)
    assert "New here?" in page.inner_text("#domiSay")
    page.click("#domiSay >> text=Show me around")
    steps = page.evaluate("DomI.tour")
    for i, where in enumerate(steps):
        assert f"{i + 1} of {len(steps)}" in page.inner_text("#domiSay")
        assert page.locator(where).evaluate("e => e.classList.contains('domi-here')")
        page.wait_for_timeout(700)
        spot, bubble = page.locator(where).bounding_box(), page.locator("#domiSay").bounding_box()
        assert spot["y"] < bubble["y"] or spot["x"] + spot["width"] <= bubble["x"], where
        page.click("#domiSay button >> nth=0")
    assert not page.is_visible("#domiSay") and page.locator(".domi-here").count() == 0
    # Closed, it stays closed, also on the next visit.
    page.click(".chip[data-rule=ridge]")
    settle(page)
    assert not page.is_visible("#domiSay")
    page.reload()
    page.wait_for_function("window.__ready && " + DONE)
    assert not page.is_visible("#domiSay")
    # Open, it speaks about the control that was used, with the figure of the finished map.
    page.click("#domiFace")
    page.click("#domiSay >> text=Is this map fair?")
    assert "cannot tell" in page.inner_text("#domiSay")
    page.locator(".chip[data-rule=water]").evaluate("e => e.click()")
    settle(page)
    page.wait_for_timeout(300)
    said = page.inner_text("#domiSay")
    figure = page.inner_text(".chip[data-rule=water] .figure strong")
    assert "Follow major rivers" in said and figure in said
    page.keyboard.press("Escape")
    assert not page.is_visible("#domiSay")
    assert page.problems == []


def test_domi_knows_every_control(play):
    page = play()
    missing = page.evaluate("""() => Array.from(document.querySelectorAll('main button, main select, main input, main summary'))
        .filter(e => !e.closest('.zoom, #pick, #sources, #more > summary') && !['back', 'reset', 'seeMap'].includes(e.id))
        .filter(e => e.closest('.chip') ? !DomI.rules.includes(e.closest('.chip').dataset.rule) : !DomI.topics.some(t => e.closest(t)))
        .map(e => e.id || e.textContent)""")
    assert missing == []
    assert page.evaluate("DomI.topics.concat(DomI.tour).filter(t => !document.querySelector(t))") == []


def test_the_map_on_screen_becomes_states_and_a_tap_opens_one(play):
    rules = "#k=50&w=city:100,water:100,ridge:100,social:100&s=0&a=anneal&n=0"
    page = play(rules)
    drawn = labels(page)
    page.click("#toStates")
    own_settled(page)
    assert labels(page) == drawn, "the pieces must stay as they were drawn"
    assert "50 states of your own" in page.inner_text("#goal")
    names = page.evaluate("US.states.map(s => s[1])")
    assert len(set(names)) == 50 and not any(n.startswith("State ") for n in names)
    link = page.evaluate("location.hash")
    # A tap on the map opens the new state under the finger.
    page.evaluate("$('goalBar').scrollIntoView()")
    x, y = page.evaluate("(() => { const p = paint.at[0], q = toScreen(p[0], p[1]), r = canvas.getBoundingClientRect(); return [r.left + q[0], r.top + q[1]]; })()")
    page.mouse.click(x, y)
    settle(page)
    assert page.evaluate("S.area") == "1"
    assert page.inner_text("#goal").startswith(names[0] + ":")
    assert "Made of parts of" in page.inner_text("#goalSub")
    page.click("#back")
    settle(page)
    page.click("#ownDraw")
    settle(page)
    assert checked(page, 435)["states_crossed"] == 0
    # The rules that made the states can be changed, and the link makes the same states elsewhere.
    page.click("#ownEdit")
    own_settled(page)
    assert page.evaluate("location.hash").startswith(rules) and labels(page) == drawn
    again = play(link)
    own_settled(again)
    assert labels(again) == drawn and again.evaluate("US.states.map(s => s[1])") == names
    assert page.problems == [] and again.problems == []


def test_states_can_only_be_made_from_a_map_of_the_whole_country(play):
    page = play()
    assert not page.is_visible("#toStates")  # 435 pieces are districts, not states
    page.evaluate("change(() => { S.k = 40; })")
    settle(page)
    assert page.is_visible("#toStates")
    page.select_option("#area", "OH")
    settle(page)
    assert not page.is_visible("#toStates")
