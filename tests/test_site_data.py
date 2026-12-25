"""Checks of the data files that the site ships in site/data.

Every number is recomputed here from the shipped files and compared with a
source outside this repository or with a second shipped file.  Nothing here
imports the solver, and no browser is needed.
"""
import base64
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
ELECTIONS = ("pres2016", "pres2020", "pres2024")

# State: (FIPS code, 2020 Census population, number of block groups, House seats).
#
# Population and block groups were summed on 2026-12-23 from the Census Bureau
# file "Centers of Population by Census Block Group, 2020":
#   https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG.txt
#   sha256 e4a7ebbf07a8a8d846cea9d2daeb600dea50b1ec2d7703909e40d45c013cd63a
# Seats are the 2020 apportionment (Census Bureau, "Apportionment Population and
# Number of Representatives by State: 2020 Census", table 1).
# The District of Columbia (fips 11, 689,545 people) has no voting House seat.
OFFICIAL = {
    "AL": ("01", 5_024_279, 3_925, 7),
    "AK": ("02", 733_391, 504, 1),
    "AZ": ("04", 7_151_502, 4_773, 9),
    "AR": ("05", 3_011_524, 2_294, 4),
    "CA": ("06", 39_538_223, 25_607, 52),
    "CO": ("08", 5_773_714, 4_058, 8),
    "CT": ("09", 3_605_944, 2_716, 5),
    "DE": ("10", 989_948, 706, 1),
    "FL": ("12", 21_538_187, 13_388, 28),
    "GA": ("13", 10_711_908, 7_446, 14),
    "HI": ("15", 1_455_271, 1_083, 2),
    "ID": ("16", 1_839_106, 1_284, 2),
    "IL": ("17", 12_812_508, 9_898, 17),
    "IN": ("18", 6_785_528, 5_290, 9),
    "IA": ("19", 3_190_369, 2_703, 4),
    "KS": ("20", 2_937_880, 2_461, 4),
    "KY": ("21", 4_505_836, 3_581, 6),
    "LA": ("22", 4_657_757, 4_294, 6),
    "ME": ("23", 1_362_359, 1_184, 2),
    "MD": ("24", 6_177_224, 4_079, 8),
    "MA": ("25", 7_029_917, 5_116, 9),
    "MI": ("26", 10_077_331, 8_386, 13),
    "MN": ("27", 5_706_494, 4_706, 8),
    "MS": ("28", 2_961_279, 2_445, 4),
    "MO": ("29", 6_154_913, 5_031, 8),
    "MT": ("30", 1_084_225, 900, 2),
    "NE": ("31", 1_961_504, 1_648, 3),
    "NV": ("32", 3_104_614, 1_963, 4),
    "NH": ("33", 1_377_529, 997, 2),
    "NJ": ("34", 9_288_994, 6_599, 12),
    "NM": ("35", 2_117_522, 1_614, 3),
    "NY": ("36", 20_201_249, 16_070, 26),
    "NC": ("37", 10_439_388, 7_111, 14),
    "ND": ("38", 779_094, 632, 1),
    "OH": ("39", 11_799_448, 9_472, 15),
    "OK": ("40", 3_959_353, 3_374, 5),
    "OR": ("41", 4_237_256, 2_970, 6),
    "PA": ("42", 13_002_700, 10_173, 17),
    "RI": ("44", 1_097_379, 792, 2),
    "SC": ("45", 5_118_425, 3_408, 7),
    "SD": ("46", 886_667, 694, 1),
    "TN": ("47", 6_910_840, 4_562, 9),
    "TX": ("48", 29_145_505, 18_638, 38),
    "UT": ("49", 3_271_616, 2_020, 4),
    "VT": ("50", 643_077, 552, 1),
    "VA": ("51", 8_631_393, 5_963, 11),
    "WA": ("53", 7_705_281, 5_311, 10),
    "WV": ("54", 1_793_716, 1_639, 2),
    "WI": ("55", 5_893_718, 4_692, 8),
    "WY": ("56", 576_851, 457, 1),
}
DC_POPULATION = 689_545
US_POPULATION = 331_449_281  # 50 states and the District of Columbia
STATES = sorted(OFFICIAL)
REGIONS = {
    "CA": ["CA", "OR", "NV", "AZ"],
    "PA": ["PA", "NJ", "DE", "MD", "WV"],
    "TX": ["TX", "OK", "LA", "AR", "NM"],
}


@lru_cache(maxsize=None)
def load(name):
    return json.loads((DATA / f"{name}.json").read_text())


@lru_cache(maxsize=None)
def method_table():
    """The per-state results table of docs/METHOD.md: {state: row cells}."""
    text = (ROOT / "docs" / "METHOD.md").read_text()
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 9 and cells[0] in OFFICIAL:
            rows[cells[0]] = cells
    return rows


def pairs(flat):
    return np.asarray(flat, dtype=np.int64).reshape(-1, 2)


def components(n, edges):
    """Component id of every node of an undirected graph."""
    graph = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n))
    return connected_components(graph, directed=False)


def pieces(labels, edges, k):
    """Number of connected pieces of each label."""
    labels = np.asarray(labels)
    _, comp = components(len(labels), edges[labels[edges[:, 0]] == labels[edges[:, 1]]])
    found = np.unique(np.stack([labels, comp], axis=1), axis=0)
    return np.bincount(found[:, 0], minlength=k)


def max_deviation_pct(labels, pop, k):
    pop = np.asarray(pop, dtype=np.int64)
    ideal = pop.sum() / k
    return 100 * np.abs(np.bincount(labels, pop, minlength=k) / ideal - 1).max()


def check_graph(edges, n):
    assert edges.min() >= 0 and edges.max() < n
    assert (edges[:, 0] != edges[:, 1]).all(), "self loop"
    assert len(np.unique(np.sort(edges, axis=1), axis=0)) == len(edges), "duplicate edge"
    assert components(n, edges)[0] == 1, "graph is not connected"


# ---------------------------------------------------------------- whole site


def test_the_reference_table_itself_adds_up():
    assert len(OFFICIAL) == 50
    assert sum(seats for *_, seats in OFFICIAL.values()) == 435
    assert sum(pop for _, pop, *_ in OFFICIAL.values()) + DC_POPULATION == US_POPULATION


def test_data_folder_holds_exactly_the_expected_files():
    found = {p.relative_to(DATA).as_posix() for p in DATA.rglob("*") if p.is_file()}
    expected = {f"{s}.json" for s in STATES} | {f"layers/{s}.json" for s in STATES}
    expected |= {f"regions/{s}.json" for s in REGIONS}
    expected |= {f"graphs/{s}.json" for s in STATES} | {f"shapes/{s}.json" for s in STATES}
    expected |= {"us.json", "national.json", "national_borders.json", "national_counties.json", "us_sizefn.json", "cities.json"}
    expected |= {"borderless.json", "borderless_plan.json", "borderless_votes.json"}
    many = [s for s in STATES if OFFICIAL[s][3] > 1]  # the maps of the page site/state/ need two or more districts
    expected |= {f"mesh/{s}.json" for s in many} | {f"maps/{s}.json" for s in many} | {"maps/numbers.json", "us_districts.json"}
    expected |= {f"play/{f}" for f in ("us.json", "shapes.json", "presets.json", "SOURCES.md")}  # the page site/play/
    expected |= {"SOURCES.md"}  # third-party notices of the data
    assert found == expected


def test_no_site_file_is_over_50_mb():
    big = {str(p): p.stat().st_size for p in (ROOT / "site").rglob("*")
           if p.is_file() and p.stat().st_size >= 50 * 1000 * 1000}
    assert big == {}


# ---------------------------------------------------------------- one file per state


@pytest.mark.parametrize("state", STATES)
def test_state_people_match_the_2020_census(state):
    d = load(state)
    fips, population, block_groups, seats = OFFICIAL[state]
    assert (d["abbr"], d["fips"], d["seats"]) == (state, fips, seats)
    assert d["n"] == block_groups
    assert sum(d["pop"]) == population
    assert min(d["pop"]) >= 0


@pytest.mark.parametrize("state", STATES)
def test_state_arrays_and_graph_are_valid(state):
    d = load(state)
    n = d["n"]
    for key in ("x", "y", "pop", "cty", "plan", "current"):
        assert len(d[key]) == n, key
    for election in ELECTIONS:
        for party in ("d", "r", "o"):
            votes = d["elections"][election][party]
            assert len(votes) == n and min(votes) >= 0, (election, party)
    assert np.isfinite(d["x"]).all() and np.isfinite(d["y"]).all()

    edges = pairs(d["edges"])
    check_graph(edges, n)
    known = {tuple(e) for e in np.sort(edges, axis=1).tolist()}
    bridges = np.sort(pairs(d["bridges"]), axis=1).tolist() if d["bridges"] else []
    assert all(tuple(b) in known for b in bridges), "bridge is missing from the edge list"


@pytest.mark.parametrize("state", STATES)
def test_state_counties_are_valid(state):
    d = load(state)
    fips = [c["fips"] for c in d["counties"]]
    assert all(re.fullmatch(d["fips"] + r"\d{3}", f) for f in fips)
    assert len(set(fips)) == len(fips)
    assert all(c["name"].strip() for c in d["counties"])
    assert sorted(set(d["cty"])) == list(range(len(fips))), "every county has a block group"


@pytest.mark.parametrize("state", STATES)
def test_shipped_plan_is_complete_contiguous_and_balanced(state):
    d = load(state)
    k = d["seats"]
    assert sorted(set(d["plan"])) == list(range(k))
    # In one piece on real shared borders and water links. The triangulation in `edges` is not the measure: a quarter
    # of its links are no borders, and it misses real ones.
    g = json.loads((DATA / "graphs" / f"{state}.json").read_text())
    links = np.concatenate([pairs(g["edges"]), pairs(g["water_links"])])
    assert pieces(d["plan"], links, k).tolist() == [1] * k
    # STATUS.md and docs/METHOD.md: the worst deviation in any state is about 0.2%.
    assert max_deviation_pct(d["plan"], d["pop"], k) < 0.205


@pytest.mark.parametrize("state", STATES)
def test_shipped_plan_matches_the_table_in_method_md(state):
    d = load(state)
    _, seats, units, deviation, _, _, split, contiguous, _ = method_table()[state]
    assert (int(seats), int(units.replace(",", "")), contiguous) == (d["seats"], d["n"], "yes")
    assert max_deviation_pct(d["plan"], d["pop"], d["seats"]) == pytest.approx(
        float(deviation), abs=0.00051)
    # A county is split when people in it live in more than one district.
    pop = np.asarray(d["pop"])
    held = np.unique(np.stack([d["cty"], d["plan"]], axis=1)[pop > 0], axis=0)
    assert int((np.bincount(held[:, 0]) > 1).sum()) == int(split)


@pytest.mark.parametrize("state", STATES)
def test_official_districts_are_labelled_completely(state):
    d = load(state)
    k = d["seats"]
    assert sorted(set(d["current"])) == list(range(k))
    ids = d["current_meta"]["district_ids"]
    assert len(ids) == len(set(ids)) == k
    for key in ("label", "source", "as_of"):
        assert d["current_meta"][key]


def test_single_district_states_are_one_whole_district():
    single = [s for s in STATES if OFFICIAL[s][3] == 1]
    assert single == ["AK", "DE", "ND", "SD", "VT", "WY"]
    for state in single:
        d = load(state)
        assert set(d["plan"]) == set(d["current"]) == {0}


def test_hawaii_is_joined_only_through_its_bridges():
    d = load("HI")
    edges = np.sort(pairs(d["edges"]), axis=1)
    bridges = {tuple(b) for b in np.sort(pairs(d["bridges"]), axis=1).tolist()}
    land = np.array([e for e in edges.tolist() if tuple(e) not in bridges])
    count, island = components(d["n"], land)
    assert count == len(bridges) + 1, "bridges form a spanning tree over the pieces of land"
    # The four main counties sit on different islands, so no piece of land mixes them.
    # Kalawao (15005) shares Molokai with a part of Maui County (15009).
    names = [c["fips"] for c in d["counties"]]
    for piece in range(count):
        held = {names[c] for c in np.asarray(d["cty"])[island == piece]}
        assert len(held) == 1 or held == {"15005", "15009"}, held


# ---------------------------------------------------------------- us.json


def test_us_file_agrees_with_the_state_files():
    us = load("us")
    assert sorted(us["states"]) == STATES
    totals = {e: [0, 0] for e in ELECTIONS}
    for state in STATES:
        d, u = load(state), us["states"][state]
        fips, _, _, seats = OFFICIAL[state]
        assert (u["name"], u["fips"], u["seats"]) == (d["name"], fips, seats)
        for election in ELECTIONS:
            dem = np.bincount(d["plan"], d["elections"][election]["d"], minlength=seats)
            rep = np.bincount(d["plan"], d["elections"][election]["r"], minlength=seats)
            row = u["plans"][election]
            assert np.allclose(row["shares"], dem / (dem + rep), atol=6e-4), (state, election)
            won = int((dem > rep).sum()), int((rep > dem).sum())
            assert (row["d"], row["r"]) == won, (state, election)
            totals[election][0] += won[0]
            totals[election][1] += won[1]
    for election in ELECTIONS:
        assert [us["national"][election][p] for p in "dr"] == totals[election]
        assert sum(totals[election]) == 435


# ---------------------------------------------------------------- national.json


@pytest.fixture(scope="module")
def nation():
    """national.json with its binary part decoded as its `layout` list describes."""
    d = load("national")
    raw = base64.b64decode(d["bin"])
    kinds = {"float32": "<f4", "uint16": "<u2", "uint8": "u1"}
    arrays = {e["name"]: np.frombuffer(raw, kinds[e["type"]], e["length"], e["offset"])
              for e in d["layout"]}
    # `adj` is a varint list; each unit's forward neighbours are stored as steps from the last.
    byte = arrays["adj"].astype(np.int64)
    last = byte < 128
    group = np.concatenate([[0], np.cumsum(last)[:-1]])
    place = np.arange(len(byte)) - np.flatnonzero(np.r_[True, last[:-1]])[group]
    steps = np.zeros(int(last.sum()), dtype=np.int64)
    np.add.at(steps, group, (byte & 127) << (7 * place))
    forward = arrays["fwd"].astype(np.int64)
    source = np.repeat(np.arange(d["n"]), forward)
    running = np.cumsum(steps)
    first = np.cumsum(forward) - forward
    before = np.where(first > 0, running[first - 1], 0)
    target = source + running - np.repeat(before, forward)
    return d, arrays, np.stack([source, target], axis=1)


def test_national_graph_and_borderless_plan_are_valid(nation):
    d, arrays, edges = nation
    n = d["n"]
    assert n == sum(row[2] for row in OFFICIAL.values())
    assert len(edges) == d["edges"]
    check_graph(edges, n)
    state = arrays["state"]
    assert int((state[edges[:, 0]] != state[edges[:, 1]]).sum()) == d["cross_edges"]
    plan = arrays["plan"].astype(np.int64)
    assert d["seats"] == [OFFICIAL[s][3] for s in d["states"]] and d["k"] == 435
    assert sorted(set(plan.tolist())) == list(range(435))


def test_national_units_are_the_units_of_the_state_files(nation):
    """Same people, votes, state plan and neighbours, although the order differs."""
    d, arrays, edges = nation
    assert sorted(d["states"]) == STATES
    keys = [f"{e}_{p}" for e in ELECTIONS for p in "dr"]
    first_district = 0
    for i, state in enumerate(d["states"]):
        s = load(state)
        mine = np.flatnonzero(arrays["state"] == i)
        national = [arrays["pop"][mine], arrays["plan"][mine].astype(np.int64) - first_district]
        national += [arrays[k][mine] for k in keys]
        local = [s["pop"], s["plan"]] + [s["elections"][k[:-2]][k[-1]] for k in keys]
        rows = np.concatenate([np.stack(national, 1).astype(np.int64), np.stack(local, 1)])
        _, code = np.unique(rows, axis=0, return_inverse=True)
        code = code.ravel()
        here, there = code[:len(mine)], code[len(mine):]
        assert (np.sort(here) == np.sort(there)).all(), state

        position = np.full(d["n"], -1)
        position[mine] = np.arange(len(mine))
        inside = position[edges]
        inside = np.sort(here[inside[(inside >= 0).all(axis=1)]], axis=1)
        own = np.sort(there[pairs(s["edges"])], axis=1)
        assert inside.shape == own.shape, state
        assert (inside[np.lexsort(inside.T)] == own[np.lexsort(own.T)]).all(), state
        first_district += s["seats"]
    for election in ELECTIONS:
        both = [int(arrays[f"{election}_{p}"].astype(np.int64).sum()) for p in "dr"]
        assert d["vote_totals"][election] == both


def test_national_counties_are_those_of_the_state_files():
    """The column behind "Counties split" on the whole-country panel. recount.py finds the county of each unit in its own way."""
    import recount

    d = load("national_counties")
    raw = base64.b64decode(d["bin"])
    column = {c["name"]: np.frombuffer(raw, c["type"], c["length"], c["offset"]) for c in d["layout"]}
    runs, value, shift = [], 0, 0
    for byte in column["run"].tolist():
        value, shift = value | (byte & 127) << shift, shift + 7
        if byte < 128:
            runs.append(value)
            value = shift = 0
    counties = np.repeat(column["county"].astype(int), runs)
    assert len(counties) == d["n"] and len(set(counties.tolist())) == d["counties"]
    assert (counties == recount.read("US")["county"].astype(int)).all()


# ---------------------------------------------------------------- size map, layers, regions


def test_size_function_covers_every_block_group():
    d = load("us_sizefn")
    assert d["n"] == sum(row[2] for row in OFFICIAL.values())
    assert {s: row["n"] for s, row in d["states"].items()} == {s: OFFICIAL[s][2] for s in STATES}
    for state, row in d["states"].items():
        assert d["hmin"] <= row["lo"] <= row["hi"] <= d["hmax"], state
        assert 0 <= row["inside_pct"] <= 100, state
    head, _, body = d["png"].partition(",")
    assert head == "data:image/png;base64"
    png = base64.b64decode(body)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    size = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    assert size == (d["w"], d["h"])


def check_layers(layers, abbr, n, counties, edges):
    assert (layers["abbr"], layers["n"]) == (abbr, n)
    assert "cz" not in layers and "cz" not in layers["sources"], "commuting zones of unclear licence"
    known = {tuple(e) for e in np.sort(edges, axis=1).tolist()}
    for kind, names in (("river", "rivers"), ("lake", "lakes")):
        crossed = [tuple(e) for e in np.sort(pairs(layers[kind]), axis=1).tolist()]
        assert len(set(crossed)) == len(crossed), kind
        assert set(crossed) <= known, f"{kind} crosses a pair of units that are not neighbours"
        assert bool(layers[names]) == bool(crossed), names


@pytest.mark.parametrize("state", STATES)
def test_layers_refer_to_the_state_graph(state):
    d = load(state)
    check_layers(load(f"layers/{state}"), state, d["n"], len(d["counties"]), pairs(d["edges"]))


@pytest.mark.parametrize("region", sorted(REGIONS))
def test_region_file_is_the_union_of_its_states(region):
    d = load(f"regions/{region}")
    n = d["n"]
    assert d["states"] == REGIONS[region]
    assert d["state_seats"] == [OFFICIAL[s][3] for s in d["states"]]
    assert d["seats"] == sum(d["state_seats"])
    # Neighbours are shared borders; islands hang on the listed links across water.
    edges = np.vstack([pairs(d["edges"]), pairs(d["water_links"])])
    check_graph(edges, n)
    assert len(d["border_km"]) == len(d["edges"]) // 2
    for key in ("x", "y", "pop", "cty", "ustate", "current", "area_km2", "outer_km"):
        assert len(d[key]) == n, key
    assert sorted(set(d["cty"])) == list(range(len(d["counties"])))
    owner = np.asarray(d["ustate"])
    first_district = 0
    for i, state in enumerate(d["states"]):
        s, mine = load(state), owner == i
        assert np.asarray(d["pop"])[mine].tolist() == s["pop"]
        current = np.asarray(d["current"])[mine] - first_district
        assert current.tolist() == s["current"]
        first_district += s["seats"]
    check_layers(d["layers"], d["abbr"], n, len(d["counties"]), edges)


def test_regions_page_table_matches_the_census_and_adds_up():
    """The blocks of "Re-draw the states". The block groups behind them: tests/test_borderless_plan.py."""
    d = load("borderless")
    assert sorted(s[0] for s in d["states"]) == STATES
    for abbr, _, seats, pop, *_ in d["states"]:
        assert (pop, seats) == (OFFICIAL[abbr][1], OFFICIAL[abbr][3])
    assert len(d["pop"]) == d["k"] == 435
    held = np.zeros(50, np.int64)
    for people, flat in zip(d["pop"], d["from"]):
        assert sum(flat[1::2]) == people
        np.add.at(held, flat[::2], flat[1::2])
    assert held.tolist() == [s[3] for s in d["states"]]
    assert sum(d["pop"]) == US_POPULATION - DC_POPULATION
    links = np.concatenate([pairs(d["pair"]), np.array([w[:2] for w in d["water"]])])
    check_graph(links, 435)
