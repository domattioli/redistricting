"""Audit metrics against closed forms and small plans worked out by hand."""
import json

import networkx as nx
import numpy as np
import pytest
import shapely
from scipy import sparse
from shapely import affinity

from redistricting.metrics import district_stats, plan_stats


def _csr(graph):
    return sparse.csr_matrix(nx.to_scipy_sparse_array(graph, nodelist=range(len(graph)), format="csr", dtype=float))


def _shape_stats(shape):
    return district_stats(np.array([0]), np.array([1]), np.array(["c"]), sparse.csr_matrix((1, 1)), [shape])[0]


def _disk(radius, sides=4096, x=0.0, y=0.0):
    a = 2 * np.pi * np.arange(sides) / sides
    return shapely.Polygon(np.column_stack([x + radius * np.cos(a), y + radius * np.sin(a)]))


def _annulus(outer, inner):
    return _disk(outer).difference(_disk(inner))


# name -> (shape, area, Polsby-Popper, Reock), all from textbook formulas
SHAPES = {
    "disk": (_disk(3.0), 9 * np.pi, 1.0, 1.0),
    "square": (shapely.box(0, 0, 2, 2), 4.0, np.pi / 4, 2 / np.pi),
    "rectangle 3 by 4": (shapely.box(0, 0, 3, 4), 12.0, 12 * np.pi / 49, 12 / (6.25 * np.pi)),
    "strip 100 by 1": (shapely.box(0, 0, 100, 1), 100.0, 100 * np.pi / 101 ** 2, 400 / (np.pi * 10001)),
    "right triangle 3-4-5": (shapely.Polygon([(0, 0), (4, 0), (0, 3)]), 6.0, 24 * np.pi / 144, 6 / (6.25 * np.pi)),
    # pi (R^2 - r^2) over (2 pi (R + r))^2 / 4 pi is (R - r) / (R + r): the hole's shore counts as perimeter
    "annulus": (_annulus(5.0, 3.0), 16 * np.pi, 2 / 8, 16 / 25),
    # n equal disks have n times the area and n times the perimeter of one
    "three disks": (shapely.MultiPolygon([_disk(1, x=0), _disk(1, x=4), _disk(1, x=8)]), 3 * np.pi, 1 / 3, 3 / 25),
    "two squares": (shapely.MultiPolygon([shapely.box(0, 0, 1, 1), shapely.box(3, 0, 4, 1)]), 2.0, np.pi / 8,
                    8 / (17 * np.pi)),
}


@pytest.mark.parametrize("name", SHAPES)
def test_compactness_of_known_shapes(name):
    shape, area, polsby_popper, reock = SHAPES[name]
    s = _shape_stats(shape)
    assert s.area_km2 == pytest.approx(area, rel=1e-5)
    assert s.polsby_popper == pytest.approx(polsby_popper, rel=1e-5)
    assert s.polsby_popper <= 1 + 1e-12  # isoperimetric inequality
    assert s.reock == pytest.approx(reock, rel=0.01)


@pytest.mark.parametrize("name", SHAPES)
def test_compactness_ignores_size_position_and_direction(name):
    shape = SHAPES[name][0]
    s = _shape_stats(shape)
    for scale, angle in ((250.0, 0), (0.01, 17), (3.0, 90), (1.0, 211)):
        moved = affinity.translate(affinity.rotate(affinity.scale(shape, scale, scale), angle), 700, -350)
        t = _shape_stats(moved)
        assert t.polsby_popper == pytest.approx(s.polsby_popper, rel=1e-6)
        assert t.reock == pytest.approx(s.reock, rel=1e-6)
        assert t.area_km2 == pytest.approx(s.area_km2 * scale ** 2, rel=1e-6)


def test_stretching_a_rectangle_lowers_both_scores():
    stats = [_shape_stats(shapely.box(0, 0, a, 1)) for a in (1, 2, 4, 8, 16)]
    for wide, long in zip(stats, stats[1:]):
        assert long.polsby_popper < wide.polsby_popper and long.reock < wide.reock


def test_empty_shape_scores_zero():
    s = _shape_stats(shapely.Polygon())
    assert (s.area_km2, s.polsby_popper, s.reock) == (0.0, 0.0, 0.0)


# ---------------------------------------------------------------- a plan worked out by hand
#
#   units   0 1 2      people  10 20 30      county  a a b      district  0 0 1
#           3 4 5              40 50  0              a c b                0 1 0
#
# District 0 holds 70 people, district 1 holds 80. Unit 5 has no people, sits in
# district 0 and touches it nowhere, so district 0 is in two pieces.
GRID = nx.relabel_nodes(nx.grid_2d_graph(3, 2), lambda p: p[1] * 3 + p[0])
LABELS = np.array([0, 0, 1, 0, 1, 0])
POP = np.array([10, 20, 30, 40, 50, 0])
COUNTY = np.array(["a", "a", "b", "a", "c", "b"])
SQUARE = shapely.box(0, 0, 1, 1)


def _hand_plan(labels=LABELS, pop=POP, county=COUNTY, graph=GRID, shapes=(SQUARE, SQUARE)):
    ds = district_stats(labels, pop, county, _csr(graph), list(shapes))
    return ds, plan_stats(labels, pop, county, _csr(graph), ds)


def test_districts_of_the_hand_made_plan():
    (first, second), _ = _hand_plan()
    assert (first.district, second.district) == (1, 2)  # numbered from one
    assert (first.population, second.population) == (70, 80)
    assert first.deviation_pct == pytest.approx(-100 * 5 / 75)
    assert second.deviation_pct == pytest.approx(100 * 5 / 75)
    assert first.pieces == 2  # units 0, 1, 3 and, on its own, unit 5
    assert second.pieces == 2  # units 2 and 4 meet only at a corner
    assert first.counties == 1  # county b reaches it only through an empty unit
    assert second.counties == 2


def test_totals_of_the_hand_made_plan():
    _, s = _hand_plan()
    assert (s.k, s.total_population, s.ideal_population) == (2, 150, 75.0)
    assert s.max_abs_deviation_pct == pytest.approx(100 * 5 / 75)
    assert s.deviation_range_pct == pytest.approx(100 * 10 / 75)
    # of the 7 grid edges, 1-2, 1-4, 2-5, 3-4 and 4-5 join different districts
    assert s.cut_edge_fraction == pytest.approx(5 / 7)
    assert (s.counties_split, s.county_splits_excess) == (0, 0)  # the empty unit splits no county
    assert not s.all_contiguous


def test_county_splits_count_populated_units_only():
    pop = np.array([10, 20, 30, 40, 50, 1])  # one person in unit 5 now splits county b
    _, s = _hand_plan(pop=pop)
    assert (s.counties_split, s.county_splits_excess) == (1, 1)
    # one county for the whole state, three districts: one county split, two times over
    _, s = _hand_plan(labels=np.array([0, 1, 2, 0, 1, 2]), pop=pop, county=np.array(["a"] * 6), shapes=[SQUARE] * 3)
    assert (s.counties_split, s.county_splits_excess) == (1, 2)
    assert s.all_contiguous


def test_deviation_range_is_not_twice_the_worst_deviation():
    # 100, 100 and 130 people: -100/11 %, -100/11 % and +200/11 % of the ideal 110
    _, s = _hand_plan(labels=np.array([0, 1, 2]), pop=np.array([100, 100, 130]), county=np.array(["a", "b", "c"]),
                      graph=nx.path_graph(3), shapes=[SQUARE] * 3)
    assert s.max_abs_deviation_pct == pytest.approx(200 / 11)
    assert s.deviation_range_pct == pytest.approx(300 / 11)


def test_compactness_means_and_minimum():
    ds, s = _hand_plan(shapes=[shapely.box(0, 0, 1, 1), shapely.box(0, 0, 9, 1)])
    square, strip = np.pi / 4, 36 * np.pi / 400
    assert s.mean_polsby_popper == pytest.approx((square + strip) / 2)
    assert s.min_polsby_popper == pytest.approx(strip)
    assert s.mean_reock == pytest.approx((ds[0].reock + ds[1].reock) / 2)


def test_single_district_has_no_cut_and_no_deviation():
    ds, s = _hand_plan(labels=np.zeros(6, int), shapes=[SQUARE])
    assert (s.cut_edge_fraction, s.max_abs_deviation_pct, s.deviation_range_pct) == (0.0, 0.0, 0.0)
    assert s.all_contiguous and ds[0].pieces == 1 and ds[0].counties == 3


def test_district_without_units_is_not_contiguous():
    ds, s = _hand_plan(labels=np.zeros(6, int), shapes=[SQUARE, SQUARE])
    assert ds[1].population == 0 and ds[1].pieces == 0
    assert ds[1].deviation_pct == -100.0
    assert not s.all_contiguous


def test_pieces_agree_with_networkx_on_random_labels():
    graph = nx.relabel_nodes(nx.grid_2d_graph(12, 9), lambda p: p[1] * 12 + p[0])
    for seed in range(10):
        labels = np.random.default_rng(seed).integers(0, 5, 108)
        ds, s = _hand_plan(labels=labels, pop=np.ones(108, int), county=np.zeros(108, int), graph=graph,
                           shapes=[SQUARE] * 5)
        assert [d.pieces for d in ds] == [
            nx.number_connected_components(graph.subgraph(np.flatnonzero(labels == i).tolist())) for i in range(5)]
        cut = sum(labels[a] != labels[b] for a, b in graph.edges)
        assert s.cut_edge_fraction == pytest.approx(cut / graph.number_of_edges())


def test_plan_stats_can_be_written_as_json():
    _, s = _hand_plan()
    d = json.loads(json.dumps(s.as_dict()))
    assert d["k"] == 2 and d["total_population"] == 150 and d["all_contiguous"] is False
