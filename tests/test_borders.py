"""Real shared borders: how they are found, and the graph files that the site ships."""
import json
from pathlib import Path

import numpy as np
import pytest
import shapely
from scipy.sparse.csgraph import connected_components

from redistricting.borders import load_graph, load_national, load_shapes, outline_shapes, pieces, shared_borders
from redistricting.data import STATES

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
ALL = [s.abbr for s in STATES]


def outlines(*rings):
    return np.array([shapely.multilinestrings([r]) for r in rings], dtype=object)


def box(x0, y0, x1, y1, *extra):
    """A closed ring; ``extra`` corners go on its right side."""
    return [(x0, y0), (x1, y0), *extra, (x1, y1), (x0, y1), (x0, y0)]


def test_a_common_side_is_a_border_and_a_common_corner_is_not():
    side = shared_borders(outlines(box(0, 0, 1, 1), box(1, 0, 2, 1), box(2, 1, 3, 2)))
    assert side[0].tolist() == [[0, 1]]  # 1 and 2 meet in the corner (2, 1) only
    assert side[1][0] == pytest.approx(111.195, abs=1e-3)  # one degree of latitude


def test_a_border_with_different_points_on_both_sides_is_found():
    # The left square has an extra point halfway up its right side, so no segment is the same on both sides.
    pairs, km = shared_borders(outlines(box(0, 0, 1, 1, (1, 0.5)), box(1, 0, 2, 1)))
    assert pairs.tolist() == [[0, 1]] and km[0] == pytest.approx(111.195, abs=1e-3)


def test_neighbours_across_a_gap_are_not_neighbours():
    assert len(shared_borders(outlines(box(0, 0, 1, 1), box(1.0001, 0, 2, 1)))[0]) == 0


def test_pieces_counts_every_district():
    links = [[0, 1], [1, 2], [3, 4]]
    assert pieces([0, 0, 0, 1, 1], links).tolist() == [1, 1]
    assert pieces([0, 1, 0, 1, 1], links).tolist() == [2, 2]
    assert pieces([0, 0, 0, 1, 1], links, k=3).tolist() == [1, 1, 0]


def check(g, spare=0):
    links = g.links
    assert (links[:, 0] < links[:, 1]).all() and links.min() >= 0 and links.max() < g.n
    assert len(np.unique(links, axis=0)) == len(links), "a pair is listed twice"
    assert len(g.border_km) == len(g.edges) and len(g.water_link_km) == len(g.water_links)
    assert g.border_km.min() >= 0
    # The water links are as few as possible: one less than the number of parts on land.
    parts = connected_components(g.adjacency(water=False), directed=False)[0]
    assert len(g.water_links) == parts - 1 + spare
    assert connected_components(g.adjacency(), directed=False)[0] == 1


@pytest.mark.parametrize("state", ALL)
def test_state_graph_is_valid_and_in_one_piece(state):
    g = load_graph(state)
    assert g.n == json.loads((DATA / f"{state}.json").read_text())["n"]
    check(g)


@pytest.fixture(scope="module")
def nation():
    return load_national()


def test_national_graph_is_valid_and_in_one_piece(nation):
    assert nation.n == sum(json.loads((DATA / f"{s}.json").read_text())["n"] for s in ALL)
    # Five parts of a state also touch the neighbour state, so their water link closes a loop. The link stays:
    # a state plan that is in one piece in its state must be in one piece on the national graph too.
    check(nation, spare=5)


def test_national_graph_holds_exactly_the_state_graphs_and_borders_across_state_lines(nation):
    import base64
    d = json.loads((DATA / "national_borders.json").read_text())
    n = json.loads((DATA / "national.json").read_text())
    where = {e["name"]: e for e in n["layout"]}["state"]
    state = np.frombuffer(base64.b64decode(n["bin"]), "u1", where["length"], where["offset"])
    where = {e["name"]: e for e in d["layout"]}["unit"]
    unit = np.frombuffer(base64.b64decode(d["bin"]), "<u2", where["length"], where["offset"]).astype(int)
    for i, abbr in enumerate(n["states"]):
        g, mine = load_graph(abbr), state == i
        assert sorted(unit[mine].tolist()) == list(range(g.n))
        for here, there, length in ((nation.edges, g.edges, True), (nation.water_links, g.water_links, False)):
            inside = mine[here].all(axis=1)
            a, b = np.sort(unit[here[inside]], axis=1), there
            oa, ob = np.lexsort(a.T), np.lexsort(b.T)
            assert np.array_equal(a[oa], b[ob]), abbr
            if length:
                assert np.abs(nation.border_km[inside][oa] - g.border_km[ob]).max() < 0.0056, abbr
    across = state[nation.edges[:, 0]] != state[nation.edges[:, 1]]
    assert int(across.sum()) == d["cross_edges"] > 5000


# ---------------------------------------------------------------- area and outer border


def test_area_and_perimeter_of_a_box_with_a_hole():
    land = box(0, 0, 1, 1)[::-1]  # shapefile rings run clockwise around land ...
    hole = box(0.25, 0.25, 0.75, 0.75)  # ... and counter-clockwise around a hole
    whole = shapely.multilinestrings([land])
    area, perimeter = outline_shapes(np.array([whole, shapely.multilinestrings([land, hole])], dtype=object))
    degree = 111.195
    assert area[0] == pytest.approx(degree ** 2, rel=1e-3) and area[1] == pytest.approx(0.75 * degree ** 2, rel=1e-3)
    assert perimeter[0] == pytest.approx(4 * degree, rel=1e-3) and perimeter[1] == pytest.approx(6 * degree, rel=1e-3)


# Land plus inland water in km2: the columns ALAND and AWATER of the same Census file, summed per state on 2026-12-24.
# (Only states where the drawn border does not generalise away much of the coast.)
AREA = {"CO": 269_605, "NV": 286_377, "PA": 117_375, "WY": 253_326}


@pytest.mark.parametrize("state", ALL)
def test_shapes_file_is_valid(state):
    d, g = json.loads((DATA / f"{state}.json").read_text()), load_graph(state)
    area, outer = load_shapes(state)
    assert len(area) == len(outer) == d["n"]
    assert area.min() >= 0 and outer.min() >= 0
    # Only a unit without a polygon has no area, and it then has no border either.
    empty = set(json.loads((DATA / "graphs" / f"{state}.json").read_text())["no_polygon"])
    assert set(np.flatnonzero(area == 0).tolist()) == empty
    assert outer[sorted(empty)].sum() == 0 and not empty & set(g.edges.ravel().tolist())
    if state in AREA:
        assert area.sum() == pytest.approx(AREA[state], rel=3e-3)
    # No shape is rounder than a circle.
    perimeter = outer + np.bincount(g.edges.ravel(), weights=np.repeat(g.border_km, 2), minlength=d["n"])
    solid = area > 0.01
    assert (4 * np.pi * area[solid] / perimeter[solid] ** 2).max() < 1.001
