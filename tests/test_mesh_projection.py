"""Equal-area projection and Voronoi unit cells, checked against closed-form and brute-force values."""
import json
from pathlib import Path

import numpy as np
import pytest
import shapely
from scipy.spatial import cKDTree

from redistricting.mesh import LAEA, R_EARTH_KM, build_population_mesh, outline_polygon, unit_cells

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
CENTRES = [(-98.0, 38.0), (-152.8, 62.6), (-165.3, 23.4), (178.0, 52.0), (0.0, 0.0), (10.0, -45.0)]


def _unit_vectors(lon, lat):
    lon, lat = np.radians(lon), np.radians(lat)
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=-1)


def test_known_value_from_snyder():
    """Snyder (1987), USGS Professional Paper 1395, numerical example for the sphere: R = 3, centre 40 N 100 W."""
    x, y = LAEA(-100.0, 40.0).forward(100.0, -20.0)
    assert np.array([x, y]) * 3 / R_EARTH_KM == pytest.approx([-4.2339303, 4.0257775], abs=1e-7)


@pytest.mark.parametrize("centre", CENTRES)
def test_round_trip_within_60_degrees(centre):
    rng = np.random.default_rng(0)
    lon = centre[0] + rng.uniform(-60, 60, 500)
    lat = np.clip(centre[1] + rng.uniform(-30, 30, 500), -89, 89)
    p = LAEA(*centre)
    back = p.inverse(*p.forward(lon, lat))
    np.testing.assert_allclose(back[0], lon, atol=1e-9)
    np.testing.assert_allclose(back[1], lat, atol=1e-9)
    assert p.forward(*centre) == pytest.approx((0, 0), abs=1e-9)
    assert p.inverse(0.0, 0.0) == pytest.approx(centre, abs=1e-12)


@pytest.mark.parametrize("centre", CENTRES)
def test_distance_from_the_centre_is_the_chord(centre):
    """The defining property of the azimuthal equal-area map: radius equals the straight chord through the globe."""
    rng = np.random.default_rng(1)
    lon, lat = centre[0] + rng.uniform(-80, 80, 300), rng.uniform(-80, 80, 300)
    chord = R_EARTH_KM * np.linalg.norm(_unit_vectors(lon, lat) - _unit_vectors(*centre), axis=1)
    x, y = LAEA(*centre).forward(lon, lat)
    np.testing.assert_allclose(np.hypot(x, y), chord, atol=1e-6)


@pytest.mark.parametrize("centre", CENTRES)
@pytest.mark.parametrize("box", [(-1, -1, 1, 1), (-14, 3, -9, 12), (6, -9, 15, -2)])
def test_area_is_the_spherical_area(centre, box):
    w, s, e, n = np.array(box, float) + np.tile(centre, 2)
    exact = R_EARTH_KM ** 2 * np.radians(e - w) * (np.sin(np.radians(n)) - np.sin(np.radians(s)))
    cell = shapely.segmentize(shapely.box(w, s, e, n), 0.02)
    assert LAEA(*centre).project_geom(cell).area == pytest.approx(exact, rel=1e-6)


def test_antimeridian_neighbours_stay_neighbours():
    lon, lat = np.array([179.9, -179.9, -170.0]), np.array([52.0, 52.0, 55.0])
    p = LAEA.for_lonlat(lon, lat)
    assert (p.lon0 + 180) % 360 - 180 == pytest.approx(-175.05)  # middle of 179.9 E and 170 W, the short way
    x, y = p.forward(lon, lat)
    want = 2 * R_EARTH_KM * np.cos(np.radians(52)) * np.sin(np.radians(0.1))
    assert np.hypot(x[0] - x[1], y[0] - y[1]) == pytest.approx(want, rel=1e-3)
    lo, la = p.inverse(x, y)
    np.testing.assert_allclose((lo - lon + 180) % 360 - 180, 0, atol=1e-9)
    np.testing.assert_allclose(la, lat, atol=1e-9)


def test_centre_is_the_middle_of_the_extent():
    p = LAEA.for_lonlat(np.array([-80.5, -74.7, -75.0]), np.array([39.7, 42.3, 40.0]))
    assert (p.lon0, p.lat0) == pytest.approx((-77.6, 41.0))


def test_geometry_round_trip_keeps_holes():
    p = LAEA(-77.0, 40.0)
    g = shapely.Polygon(shapely.box(-78, 39, -76, 41).exterior, [shapely.box(-77.5, 39.5, -76.5, 40.5).exterior])
    back = p.unproject_geom(p.project_geom(g))
    assert len(back.interiors) == 1 and back.equals_exact(g, 1e-9)


def test_outline_polygon_reads_parts_and_holes():
    sq = lambda x, y, r: [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r), (x - r, y - r)]  # noqa: E731
    g = outline_polygon([[sq(0, 0, 5), sq(0, 0, 1)], [sq(20, 0, 2)]])
    assert g.is_valid and g.area == pytest.approx(100 - 4 + 16) and len(shapely.get_parts(g)) == 2
    assert not g.contains(shapely.Point(0, 0)) and g.contains(shapely.Point(20, 0))


# ------------------------------------------------------------------ Voronoi cells


def _case(name):
    if name == "synthetic":
        rng = np.random.default_rng(3)
        land = shapely.difference(shapely.box(0, 0, 60, 40), shapely.Point(30, 20).buffer(8))  # a lake
        land = shapely.union(land, shapely.box(75, 10, 85, 30))
        xy = rng.uniform([0, 0], [85, 40], (500, 2))
        return xy[shapely.contains_xy(land, xy)], land
    d = json.loads((DATA / f"{name}.json").read_text())
    return np.column_stack([d["x"], d["y"]]), outline_polygon(d["outline"])


@pytest.mark.parametrize("name", ["synthetic", "HI", "RI", "WY"])
def test_cells_tile_the_domain_and_hold_the_nearest_points(name):
    xy, dom = _case(name)
    cells = unit_cells(xy, dom)
    assert len(cells) == len(xy) and all(g is not None for g in cells)  # one per unit, in unit order
    # Cells fill the domain, and their areas add up to it, so they cannot overlap.
    assert shapely.area(cells).sum() == pytest.approx(dom.area, rel=1e-9)
    assert shapely.symmetric_difference(shapely.union_all(cells), dom).area <= 1e-6 * dom.area
    inside = shapely.contains_xy(dom, xy)
    assert inside.mean() > 0.9
    assert (shapely.distance(cells[inside], shapely.points(xy[inside])) <= 1e-9).all()
    # A random point of the domain lies in the cell of its nearest unit.
    rng = np.random.default_rng(0)
    w, s, e, n = dom.bounds
    q = rng.uniform([w, s], [e, n], (20000, 2))
    q = q[shapely.contains_xy(dom, q)][:1500]
    dist, near = cKDTree(xy).query(q, k=2)
    clear = dist[:, 1] - dist[:, 0] > 1e-6
    assert len(q) > 100 and clear.mean() > 0.99
    assert (shapely.distance(cells[near[clear, 0]], shapely.points(q[clear])) <= 1e-9).all()


def test_cells_for_coincident_units_after_the_nudge():
    xy, dom = _case("synthetic")
    twins = np.vstack([xy, xy[:4], xy[:4]])
    m = build_population_mesh(twins, np.ones(len(twins)), dom)
    cells = unit_cells(m.xy, dom)
    assert len(cells) == len(twins) and (shapely.area(cells) > 0).all()
    assert shapely.area(cells).sum() == pytest.approx(dom.area, rel=1e-6)
