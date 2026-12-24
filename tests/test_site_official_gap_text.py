"""The gap that the slider help text names for official districts must cover every state in the data."""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def official_gap(state):
    people = [0] * state["seats"]
    for district, count in zip(state["current"], state["pop"]):
        people[district] += count
    equal = sum(people) / len(people)
    return max(abs(p / equal - 1) for p in people) * 100


def test_stated_gap_of_official_districts_covers_every_state():
    text = (SITE / "fair-lines" / "index.html").read_text()
    stated = re.search(r"Official districts [^.]*?about (\d+)% (?:of|from) equal", text)
    assert stated, "the help text no longer names a gap; change this test with it"
    states = [json.loads(f.read_text()) for f in sorted((SITE / "data").glob("[A-Z][A-Z].json"))]
    gaps = {s["abbr"]: official_gap(s) for s in states if s["seats"] > 1}
    assert len(gaps) == 44
    assert round(max(gaps.values())) == int(stated.group(1)), max(gaps, key=gaps.get)
