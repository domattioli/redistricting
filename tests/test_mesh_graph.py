"""Population mesh graph: invariants checked with networkx and shapely, and a rebuild of real states from site/data."""
import json
from pathlib import Path

import networkx as nx
import numpy as np
import pytest
import shapely
from scipy.spatial import Delaunay, cKDTree

from redistricting.mesh import LAEA, build_population_mesh, is_connected, outline_polygon

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
SNAP = 1.5  # km, the default tolerance around the outline
# Islands (HI, AK, RI, WA), lakes (MI) and one landlocked rectangle (WY).
STATES = ["HI", "AK", "RI", "WA", "MI", "WY"]


def _pairs(a):
    return {tuple(sorted(e)) for e in np.reshape(a, (-1, 2)).tolist()}


def _archipelago(seed):
    """Random units on four separate land masses, with a few units standing in the water."""
    rng = np.random.default_rng(seed)
    land = shapely.union_all([shapely.box(0, 0, 40, 30), shapely.box(55, 5, 80, 25), shapely.box(10, 45, 25, 60),
                              shapely.Point(70, 50).buffer(9)])
    xy = rng.uniform([-2, -2], [82, 62], (900, 2))
    ashore = shapely.contains_xy(land, xy)
    ashore[rng.choice(len(xy), 8, replace=False)] = True  # units off the simplified shoreline
    xy = xy[ashore]
    return xy, rng.integers(0, 3000, len(xy)), land


CASES = [f"synthetic-{i}" for i in range(4)] + STATES


@pytest.fixture(scope="module")
def built():
    out = {}

    def get(name):
        if name not in out:
            if name.startswith("synthetic"):
                xy, pop, dom = _archipelago(int(name[-1]))
            else:
                d = json.loads((DATA / f"{name}.json").read_text())
                xy, pop, dom = np.column_stack([d["x"], d["y"]]), np.array(d["pop"]), outline_polygon(d["outline"])
            out[name] = (xy, dom, build_population_mesh(xy, pop, dom))
        return out[name]

    return get


def _graph(n, edges):
    g = nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from(np.asarray(edges).tolist())
    return g


@pytest.mark.parametrize("name", CASES)
def test_edges_are_simple_and_graph_is_connected(built, name):
    xy, _, m = built(name)
    assert m.n == len(xy)
    e = m.edges
    assert e.min() >= 0 and e.max() < m.n
    assert (e[:, 0] < e[:, 1]).all()  # no self loop, one orientation
    assert len(_pairs(e)) == len(e)  # no duplicate
    a = m.adjacency()
    assert (a != a.T).nnz == 0 and a.diagonal().sum() == 0
    assert a.nnz == 2 * len(e) and set(np.unique(a.data)) == {1.0}
    assert nx.is_connected(_graph(m.n, e)) and is_connected(a)


@pytest.mark.parametrize("name", CASES)
def test_edges_stay_on_land_except_bridges(built, name):
    _, dom, m = built(name)
    bridges = _pairs(m.bridges)
    assert bridges <= _pairs(m.edges)
    is_bridge = np.array([tuple(e) in bridges for e in m.edges.tolist()])
    # Farthest distance from the outline over 41 points of every edge.
    t = np.linspace(0, 1, 41)[:, None, None]
    pts = m.xy[m.edges[:, 0]] * (1 - t) + m.xy[m.edges[:, 1]] * t
    shapely.prepare(dom)
    far = shapely.distance(dom, shapely.points(pts)).max(axis=0)
    assert far[~is_bridge].max() <= SNAP + 1e-9
    # A bridge leaves the zone: the sampling and the 16-segment buffer arcs can hide at most a few metres of that.
    assert (far[is_bridge] > SNAP - 0.05).all()


@pytest.mark.parametrize("name", CASES)
def test_no_edge_was_dropped_without_reason(built, name):
    _, dom, m = built(name)
    tri = Delaunay(m.xy).simplices
    delaunay = _pairs(tri[:, [0, 1]]) | _pairs(tri[:, [1, 2]]) | _pairs(tri[:, [0, 2]])
    assert _pairs(m.edges) <= delaunay
    dropped = np.array(sorted(delaunay - _pairs(m.edges)))
    if len(dropped) == 0:
        return
    segs = shapely.linestrings(m.xy[dropped])
    assert not shapely.within(segs, shapely.buffer(dom, SNAP - 0.02)).any()


@pytest.mark.parametrize("name", CASES)
def test_bridges_are_a_minimum_spanning_set_over_all_unit_pairs(built, name):
    """Independent of Delaunay: the closest pair of units between every two land components, then networkx's MST."""
    _, _, m = built(name)
    bridges = _pairs(m.bridges)
    land = _graph(m.n, [e for e in m.edges.tolist() if tuple(e) not in bridges])
    comps = [np.array(sorted(c)) for c in nx.connected_components(land)]
    assert len(m.bridges) == len(comps) - 1
    if len(comps) == 1:
        return
    trees = [cKDTree(m.xy[c]) for c in comps]
    links = nx.Graph()
    for i in range(len(comps)):
        for j in range(i):
            small, big = (i, j) if len(comps[i]) < len(comps[j]) else (j, i)
            links.add_edge(i, j, weight=trees[big].query(m.xy[comps[small]])[0].min())
    best = nx.minimum_spanning_tree(links).size(weight="weight")
    got = np.linalg.norm(m.xy[m.bridges[:, 0]] - m.xy[m.bridges[:, 1]], axis=1).sum()
    assert got == pytest.approx(best, rel=1e-9)
    # every bridge is needed: without it the graph falls apart
    g = _graph(m.n, m.edges)
    assert bridges <= {tuple(sorted(e)) for e in nx.bridges(g)}


@pytest.mark.parametrize("name", CASES)
def test_triangles_have_all_edges_and_face_up(built, name):
    _, _, m = built(name)
    t = m.triangles
    edges = _pairs(m.edges)
    assert len(t)
    assert (_pairs(t[:, [0, 1]]) | _pairs(t[:, [1, 2]]) | _pairs(t[:, [0, 2]])) <= edges
    a, b, c = m.xy[t[:, 0]], m.xy[t[:, 1]], m.xy[t[:, 2]]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    assert (area > 0).all()  # counter-clockwise, as ADCIRC requires


@pytest.mark.parametrize("name", STATES)
def test_rebuild_matches_shipped_graph(built, name):
    """site/data stores positions rounded to 10 m, which may flip a few nearly square Delaunay diagonals."""
    d = json.loads((DATA / f"{name}.json").read_text())
    _, _, m = built(name)
    shipped, ours = _pairs(d["edges"]), _pairs(m.edges)
    assert _pairs(m.bridges) == _pairs(d["bridges"])
    assert len(shipped ^ ours) <= 0.01 * len(shipped)


def test_alaska_outline_across_the_antimeridian_gives_the_shipped_graph(built):
    """From longitudes in [-180, 180], as in the source files, back to the same map."""
    d = json.loads((DATA / "AK.json").read_text())
    centre = LAEA(-152.758982, 62.580939)  # middle of the 2020 block-group centroids
    wrap = lambda lon: (lon + 180) % 360 - 180  # noqa: E731
    lon, lat = centre.inverse(d["x"], d["y"])
    rings = [[np.column_stack(centre.inverse(*np.transpose(r))) for r in poly] for poly in d["outline"]]
    lonlat = [[[(wrap(x), y) for x, y in r] for r in poly] for poly in rings]
    lons = np.array([x for poly in lonlat for r in poly for x, _ in r])
    assert lons.min() < -179 and lons.max() > 172  # the Aleutians lie on both sides

    proj = LAEA.for_lonlat(wrap(lon), lat)
    assert (proj.lon0, proj.lat0) == pytest.approx((centre.lon0, centre.lat0), abs=1e-3)
    dom = proj.project_geom(outline_polygon(lonlat))
    w, s, e, n = dom.bounds
    assert e - w < 4000 and n - s < 2500  # no part is thrown to the far side of the globe
    xy = np.column_stack(proj.forward(wrap(lon), lat))
    m = build_population_mesh(xy, np.array(d["pop"]), dom)
    assert _pairs(m.bridges) == _pairs(d["bridges"])
    assert len(_pairs(m.edges) ^ _pairs(d["edges"])) <= 0.01 * len(d["edges"]) / 2


def test_coincident_units_all_stay_in_the_graph():
    xy, pop, land = _archipelago(9)
    twins = np.vstack([xy, xy[:5], xy[:5], xy[:2]])  # up to four units at one place
    m = build_population_mesh(twins, np.ones(len(twins)), land)
    assert m.n == len(twins) and nx.is_connected(_graph(m.n, m.edges))
    assert len(np.unique(m.xy, axis=0)) == len(twins)
    shift = np.linalg.norm(m.xy - twins, axis=1)
    assert shift.max() <= 1.001e-3  # one metre at most
    assert (shift[5:len(xy)] == 0).all()  # units without a twin do not move


@pytest.mark.parametrize("n", [1, 2])
def test_one_or_two_units(n):
    m = build_population_mesh(np.array([[0.0, 0.0], [100.0, 0.0]])[:n], np.ones(n), shapely.box(-1, -1, 101, 1))
    assert m.edges.tolist() == [[0, 1]][: n - 1] and is_connected(m.adjacency())


def test_snap_distance_decides_whether_a_channel_is_crossed():
    west = np.column_stack([np.repeat([0.0, 1.0, 2.0], 5), np.tile(np.arange(5.0), 3)])
    xy = np.vstack([west, west + [4.0, 0.3]])
    land = shapely.union(shapely.box(-0.5, -0.5, 2.4, 5), shapely.box(3.6, -0.5, 6.5, 5))  # 1.2 km of water
    crossing = lambda m: int(((m.xy[m.edges[:, 0], 0] < 3) != (m.xy[m.edges[:, 1], 0] < 3)).sum())  # noqa: E731
    narrow = build_population_mesh(xy, np.ones(len(xy)), land, snap_km=0.5)
    wide = build_population_mesh(xy, np.ones(len(xy)), land, snap_km=0.7)
    assert crossing(narrow) == 1 and len(narrow.bridges) == 1
    assert crossing(wide) > 1 and len(wide.bridges) == 0
