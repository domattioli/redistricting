"""The 435 borderless districts behind "Re-draw the states", counted again from the block groups.

tests/recount.py does the counting. It shares no code with the builders in scripts/ or with the page.
"""
import base64
import functools
import json
from pathlib import Path

import numpy as np

from recount import _national_columns, components, read, recount

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
VOTES = ("pres2016", "pres2020", "pres2024")
# 2020 Census, apportionment and regions. The South includes the District of Columbia (689,545 people).
REGIONS = {"Northeast": 57_609_148, "Midwest": 68_985_454, "South": 126_266_107 - 689_545, "West": 78_588_572}
DIVISIONS = {"New England": "CT ME MA NH RI VT", "Middle Atlantic": "NJ NY PA", "East North Central": "IL IN MI OH WI",
             "West North Central": "IA KS MN MO NE ND SD", "South Atlantic": "DE FL GA MD NC SC VA WV",
             "East South Central": "AL KY MS TN", "West South Central": "AR LA OK TX",
             "Mountain": "AZ CO ID MT NV NM UT WY", "Pacific": "AK CA HI OR WA"}


@functools.lru_cache(maxsize=None)
def country():
    return read("US")


@functools.lru_cache(maxsize=None)
def stored(name):
    return json.loads((DATA / name).read_text())


@functools.lru_cache(maxsize=None)
def plan():
    """One district per block group, unpacked here on purpose instead of with the builder's own code."""
    numbers, value, place = [], 0, 1
    for byte in base64.b64decode(stored("borderless_plan.json")["runs"]):
        value += (byte % 128) * place
        place *= 128
        if byte < 128:
            numbers.append(value)
            value, place = 0, 1
    return np.concatenate([np.full(length, label) for length, label in zip(numbers[::2], numbers[1::2])])


@functools.lru_cache(maxsize=None)
def counted():
    return recount("US", plan(), k=435, country=country())


def test_every_borderless_district_is_one_piece_with_equal_people():
    r, facts = counted(), stored("borderless_plan.json")["facts"]
    assert r["missed_units"] == 0 and r["empty"] == [] and not r["pieces_unknown"]
    assert set(r["pieces"]) == {1}, r["loose_pieces"][:5]
    people = np.array(r["people"])
    assert people.sum() == facts["people"] == 330_759_736
    lower = people[:432]
    gap = 100 * np.abs(lower / lower.mean() - 1).max()
    assert gap <= 0.12
    assert abs(gap - facts["lower48_largest_gap_pct"]) < 0.001
    assert r["counties_split"] == facts["counties_split"]
    assert people[432:].tolist() == facts["own_people"]["AK"] + facts["own_people"]["HI"]
    states = np.array(country()["states"])[country()["state"]]
    assert set(states[plan() == 432]) == {"AK"} and set(states[plan() >= 433]) == {"HI"}
    assert not np.isin(states[plan() < 432], ["AK", "HI"]).any()


def test_page_blocks_carry_the_same_people_as_the_block_groups():
    d, us, labels = stored("borderless.json"), country(), plan()
    assert d["build"] == stored("borderless_votes.json")["build"]
    assert d["pop"] == counted()["people"]
    order = [us["states"].index(s[0]) for s in d["states"]]
    table = np.zeros((435, 50), np.int64)
    np.add.at(table, (labels, us["state"]), us["pop"])
    shown = np.zeros((435, 50), np.int64)
    for district, flat in enumerate(d["from"]):
        for state, people in zip(flat[::2], flat[1::2]):
            shown[district, order[state]] = people
    assert np.array_equal(shown, table)
    assert [s[3] for s in d["states"]] == table.sum(axis=0)[order].tolist()
    assert sum(s[2] for s in d["states"]) == 435
    in_counties = np.zeros(435, np.int64)
    for _, _, flat in d["counties"]:
        np.add.at(in_counties, flat[::2], flat[1::2])
    assert in_counties.tolist() == d["pop"]
    county = np.unique(us["county"], return_inverse=True)[1]
    people = np.bincount(county, weights=us["pop"]).astype(np.int64)
    shown = {(state, name): sum(flat[1::2]) for state, name, flat in d["counties"]}
    assert len(shown) == len(d["counties"]), "no two counties of a state share a name"
    assert sorted(shown.values()) == sorted(people[people > 0].tolist())


def test_page_blocks_touch_where_their_block_groups_touch():
    d, us, labels = stored("borderless.json"), country(), plan()
    a, b = labels[us["borders"]].T
    far = a != b
    key = np.minimum(a, b)[far] * 435 + np.maximum(a, b)[far]
    pairs, place = np.unique(key, return_inverse=True)
    km = np.bincount(place, weights=us["border_km"][far])
    shown = np.array(d["pair"]).reshape(-1, 2)
    assert np.array_equal(np.sort(shown[:, 0] * 435 + shown[:, 1]), pairs), "same neighbours, no more and no fewer"
    assert np.abs(np.array(d["km"])[np.argsort(shown[:, 0] * 435 + shown[:, 1])] - km).max() < 0.2
    ends = labels[us["water"]]
    for x, y, _ in d["water"]:
        assert ((ends == [x, y]).all(axis=1) | (ends == [y, x]).all(axis=1)).any(), "each water link is a listed one"
        assert min(x, y) * 435 + max(x, y) not in pairs


def test_official_regions_are_the_ones_of_the_census():
    states = stored("borderless.json")["states"]
    assert {s[0]: s[5] for s in states} == {st: name for name, members in DIVISIONS.items() for st in members.split()}
    people = {}
    for s in states:
        people[s[4]] = people.get(s[4], 0) + s[3]
    assert people == REGIONS


def test_votes_add_up_to_the_state_files_and_stay_out_of_the_map_file():
    votes, d = stored("borderless_votes.json"), stored("borderless.json")
    for year in VOTES:
        for party in "dr":
            shown = votes["today"][year][party]
            assert abs(sum(votes["districts"][year][party]) - sum(shown)) <= 435
            for state, value in zip(d["states"], shown):
                assert abs(value - sum(read_state_file(state[0])["elections"][year][party])) <= 1
    text = (DATA / "borderless.json").read_text()
    assert "pres20" not in text and "Republican" not in text and "Democratic" not in text


@functools.lru_cache(maxsize=None)
def read_state_file(state):
    return json.loads((DATA / f"{state}.json").read_text())


def test_new_files_stay_small():
    sizes = {n: (DATA / n).stat().st_size for n in ("borderless.json", "borderless_plan.json", "borderless_votes.json")}
    assert sizes["borderless.json"] < 400_000 and sizes["borderless_plan.json"] < 100_000 and sizes["borderless_votes.json"] < 40_000


def test_every_visible_part_across_water_has_its_dots():
    """114 districts hold land that only a listed water link joins. The page draws the links a visitor can see."""
    us, links = country(), stored("borderless.json")["links"]
    borders, water = us["borders"], np.unique(np.sort(us["water"], axis=1), axis=0)
    root = components(len(plan()), borders[plan()[borders[:, 0]] == plan()[borders[:, 1]]])
    inner = water[plan()[water[:, 0]] == plan()[water[:, 1]]]
    first = np.unique(root)
    assert links["n"] == len(inner) and links["districts"] == (np.bincount(plan()[first]) > 1).sum()

    national = stored("national.json")
    columns, f = _national_columns(national), national["frame"]
    px = np.column_stack([columns["x"] / f["km_per_px"] + f["tx"], f["ty"] - columns["y"] / f["km_per_px"]])
    ends = {}  # parts that a drawn line starts or ends in
    for district, x, y, u, v in links["lines"]:
        pair = [i for i in inner if plan()[i[0]] == district
                and any(np.abs(px[i[[a, 1 - a]]] - [[x, y], [u, v]]).max() < 0.051 for a in (0, 1))]
        assert pair, "every line is one of the listed links"
        for i in pair:
            ends.setdefault(district, set()).update(root[i].tolist())
    people, land = np.bincount(root, us["pop"]), np.bincount(root, us["area_km2"])
    for district in range(435):
        parts = first[plan()[first] == district]
        for part in parts[parts != parts[np.argmax(people[parts])]]:
            if people[part] >= 50_000 and part != parts[np.argmax(land[parts])]:
                assert part in ends[district], (district, part)
