"""Every stored plan is in one piece on real shared borders and the listed water links.

docs/METHOD.md, "What contiguous means here", states the rule. The triangulation in the state files (`edges`) is not
used here: only about three quarters of its links are real borders, so it cannot prove that a district is in one piece.
"""
import base64
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from redistricting.borders import load_graph, load_national, load_shapes, pieces, polsby_popper
from redistricting.data import STATES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
SEATS = {s.abbr: s.seats_2020 for s in STATES}


@lru_cache(maxsize=None)
def state(abbr):
    return json.loads((DATA / f"{abbr}.json").read_text())


@pytest.mark.parametrize("abbr", SEATS)
def test_state_plan_is_in_one_piece_on_real_borders(abbr):
    found = pieces(state(abbr)["plan"], load_graph(abbr).links, SEATS[abbr])
    assert found.tolist() == [1] * SEATS[abbr]


def test_the_check_notices_a_detached_block_group():
    """Give one inner block group of a stored plan to another district: the check must see two pieces."""
    g = load_graph("PA")
    plan = np.array(state("PA")["plan"])
    near = g.adjacency()
    inner = next(u for u in range(g.n) if near[u].indices.size and (plan[near[u].indices] == plan[u]).all())
    plan[inner] = (plan[inner] + 1) % 17
    assert pieces(plan, g.links, 17).max() == 2


def test_national_plan_is_in_one_piece_on_real_borders():
    nation = json.loads((DATA / "national.json").read_text())
    where = next(e for e in nation["layout"] if e["name"] == "plan")
    plan = np.frombuffer(base64.b64decode(nation["bin"]), "<u2", where["length"], where["offset"])
    assert pieces(plan, load_national().links, 435).tolist() == [1] * 435


@pytest.mark.parametrize("abbr", SEATS)
def test_compactness_and_border_length_in_method_md(abbr):
    row = re.search(rf"^\| {abbr} \|.*$", (ROOT / "docs" / "METHOD.md").read_text(), re.M).group().strip("| ").split("|")
    plan, g, k = np.array(state(abbr)["plan"]), load_graph(abbr), SEATS[abbr]
    assert polsby_popper(plan, g, *load_shapes(abbr), k)[0].mean() == pytest.approx(float(row[4]), abs=5.1e-4)
    cut = plan[g.edges[:, 0]] != plan[g.edges[:, 1]]
    assert g.border_km[cut].sum() == pytest.approx(float(row[8].replace(",", "")), abs=0.51)


def test_method_md_quotes_the_totals_of_the_stored_plans():
    """The comparison table and the text are written by hand; the table per state is written by scripts/store_plans.py."""
    text = (ROOT / "docs" / "METHOD.md").read_text()
    rows = [line.strip("| ").split("|") for line in re.findall(r"^\| [A-Z]{2} \| \d.*$", text, re.M)]
    assert len(rows) == 50
    split = sum(int(row[6]) for row in rows)
    km = float(re.search(r"District borders in total: ([\d,]+) km", text)[1].replace(",", ""))
    assert km == pytest.approx(sum(float(row[8].replace(",", "")) for row in rows), abs=25)
    assert re.search(r"^\| Split counties \| 866 \| (\d+) \|", text, re.M)[1] == str(split)
    assert re.search(r"^\| District borders \| 93,999 km \| ([\d,]+) km \|", text, re.M)[1] == f"{km:,.0f}"
    assert f"counties in total instead of {split}," in text
