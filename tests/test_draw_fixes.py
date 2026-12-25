"""Draw page: a map survives a reload and travels in a link, and a phone shows the map first with Accept in reach."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_site_pages import PHONE, chromium, site_url, visit  # noqa: E402, F401

LABELS = "Array.from(S.labels)"
DRAW = "for (const u of [%s]) { onPoint(u, 'new'); accept(); }"


def reload(page):
    page.reload()
    page.wait_for_function("window.__ready === true")


def test_a_drawn_map_is_back_after_a_reload_and_can_be_started_over(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate(DRAW % "5000, 200")
    drawn = page.evaluate(LABELS)
    reload(page)
    assert page.evaluate(LABELS) == drawn and page.inner_text("#msg") == "Your map from before is back."
    page.click("#next")
    assert page.inner_text("#dcount").lower() == "0 of 15"
    reload(page)
    assert page.inner_text("#dcount").lower() == "0 of 15" and page.inner_text("#msg") == ""
    assert page.problems == []


def test_a_link_opens_the_plan_and_keeps_the_saved_map(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate(DRAW % "5000, 200")
    drawn, link = page.evaluate(LABELS), page.evaluate("shareLink()")
    assert "state=OH#m=" in link and len(link) < 4000
    page.click("#reset")
    page.evaluate(DRAW % "3000")
    own = page.evaluate(LABELS)
    page.goto(link)
    page.wait_for_function("window.__ready === true && $('msg').textContent.startsWith('This is the plan')")
    assert page.evaluate(LABELS) == drawn
    page.click("#undo")
    assert page.evaluate(LABELS) == own
    assert page.problems == []


def test_a_broken_link_is_said_to_be_broken(visit):  # noqa: F811
    page = visit("draw/?state=OH#m=AAAA")
    assert "could not be read" in page.inner_text("#msg")


def test_save_picture_downloads_a_png(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    with page.expect_download() as got:
        page.click("#savepic")
    assert got.value.suggested_filename == "districts-OH.png"


def test_a_phone_shows_the_map_first_and_accept_on_screen(visit):  # noqa: F811
    page = visit("draw/?state=PA", **PHONE)
    stage = page.locator("#stage").bounding_box()
    assert stage["y"] < 420
    assert not page.is_visible("#cmode") and not page.is_visible("#popw") and not page.is_visible("#polish") and not page.is_visible("#log")
    assert page.inner_text("#why") == "Accept one district first."
    page.evaluate("onPoint(3000, 'new'); scrollTo(0, 0)")
    for button in ("#accept", "#cancel"):
        box = page.locator(button).bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= 844
    page.click("#more summary")
    assert page.is_visible("#cmode")
    assert page.problems == []


def test_the_page_names_its_sources_and_the_vote_row(visit):  # noqa: F811
    page = visit("draw/?state=PA")
    text = page.text_content("#sources")
    assert "CC BY-SA 4.0" in text and "public domain" in text and "rpivo/gerrymandering-map (MIT)" in text and "Carter v. Chapman" in text
    page.evaluate("S.labels.set(S.officialLabels); refreshAll()")
    assert "Districts won by presidential vote" in page.inner_text("#score")
    assert "fair" not in page.inner_text("body").lower().split()


def test_clearing_a_linked_plan_keeps_your_saved_map(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate(DRAW % "5000, 200")
    link = page.evaluate("shareLink()")
    page.click("#reset")
    page.evaluate(DRAW % "3000")
    own = page.evaluate(LABELS)
    page.goto(link)
    page.wait_for_function("window.__ready === true && S.linked !== null")
    page.click("#reset")
    page.evaluate("refreshAll()")
    reload(page)
    assert page.evaluate(LABELS) == own
    assert page.problems == []


def test_the_view_you_chose_is_the_view_after_a_reload(visit):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate("S.sol = {labels: S.officialLabels, colors: S.officialColors, mode: 'finish', stage: 'done'};"
                  "S.stats.sol = statsFor(S.sol.labels, S.k); $('v-sol').disabled = false; setView('sol'); refreshAll()")
    reload(page)
    assert page.evaluate("S.view") == "sol"
    page.click("#v-mine")
    reload(page)
    assert page.evaluate("S.view") == "mine"
    assert page.problems == []


@pytest.mark.parametrize("width, height", [(390, 844), (360, 640), (844, 390)])
def test_the_accept_bar_leaves_most_of_the_screen_to_the_map(visit, width, height):  # noqa: F811
    page = visit("draw/?state=PA", **{**PHONE, "viewport": {"width": width, "height": height}})
    page.evaluate("onPoint(3000, 'new'); scrollTo(0, 0)")
    assert page.locator(".propcard").bounding_box()["height"] <= max(112, 0.3 * height) + 1
    for button in ("#accept", "#cancel"):
        box = page.locator(button).bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= height
    assert page.problems == []


@pytest.mark.parametrize("payload", ["#m=%3Cimg%20src%3Dx%3E", "#m=!!!", "#m=s8nMTVcoLkq2"])
def test_a_garbage_link_keeps_the_saved_map(visit, payload):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate(DRAW % "5000")
    own = page.evaluate(LABELS)
    page.goto("about:blank")
    page.goto(page.urls[0] + payload)
    page.wait_for_function("window.__ready === true")
    assert page.evaluate(LABELS) == own and "could not be read" in page.inner_text("#msg")
    assert page.problems == []


@pytest.mark.parametrize("junk", ["{", "null", "5", '{"mine": null}', '{"mine": "1:zzzzzz"}'])
def test_a_damaged_saved_map_does_not_break_the_page(visit, junk):  # noqa: F811
    page = visit("draw/?state=OH")
    page.evaluate("v => localStorage.setItem('draw-map:OH', v)", junk)
    reload(page)
    assert page.evaluate("usedSlots().size") == 0 and page.inner_text("#msg") == ""
    assert page.problems == []
