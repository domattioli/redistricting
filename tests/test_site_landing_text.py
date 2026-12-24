"""The landing page must not promise more than the pages behind it deliver."""
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_landing_page_does_not_present_the_slider_as_the_fewest_moves():
    # fair-lines says so itself: the slider is not an optimal, fewest-moves path.
    assert "This is not the fewest possible moves." in (SITE / "fair-lines" / "index.html").read_text()
    landing = (SITE / "index.html").read_text().lower()
    assert "people must move" not in landing
    assert "least-change" not in landing
