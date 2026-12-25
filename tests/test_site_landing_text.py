"""The landing page must not promise more than the pages behind it deliver."""
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_landing_page_does_not_present_the_slider_as_the_fewest_moves():
    # fair-lines says so itself: the slider is not an optimal, fewest-moves path.
    assert "This is not the fewest possible moves." in (SITE / "fair-lines" / "index.html").read_text()
    landing = (SITE / "index.html").read_text().lower()
    assert "people must move" not in landing
    assert "least-change" not in landing


def test_visible_text_of_the_pages_does_not_call_a_map_fair():
    """The owner's wish: the pages play with maps and do not judge them. (The folder name fair-lines/ stays: links use it.)"""
    import re
    for name in ("index.html", "fair-lines/index.html", "draw/index.html", "regions/index.html", "mesh/index.html", "compare/index.html"):
        html = (SITE / name).read_text(encoding="utf-8")
        body = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
        words = re.sub(r'(?:href|src|id)="[^"]*"', " ", body)
        assert not re.findall(r"(?i)\b(?:un)?fair(?:er|est|ness|ly)?\b|gerrymander\w*", words), name
        assert not re.findall(r"(?i)\b(?:new|the|first|a) fair (?:map|plan)|Fair Lines", html), name
