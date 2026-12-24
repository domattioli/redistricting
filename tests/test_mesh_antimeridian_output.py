"""District polygons near the antimeridian are written with longitudes in [-180, 180] (RFC 7946, section 3.1.9)."""
import json

import numpy as np
import pytest
import shapely

from redistricting.data import Units, state_by_abbr
from redistricting.mesh import LAEA
from redistricting.plan import plan_from_units


def _box(w, e, s=51.0, n=53.0, step=0.25):
    """A lon/lat rectangle with enough vertices that its projected edges follow the parallels."""
    return [tuple(p) for p in shapely.get_coordinates(shapely.segmentize(shapely.box(w, s, e, n), step))]


# Like us-atlas Alaska: the outline is cut at the antimeridian and uses longitudes on both sides of it.
WEST, EAST = _box(178.0, 180.0), _box(-180.0, -176.0)


def _plan(k):
    rng = np.random.default_rng(4)
    n = 160
    lon = rng.uniform(178.05, 183.95, n)
    lon = np.where(lon > 180, lon - 360, lon)
    units = Units(geoid=np.array([f"02016{i:07d}" for i in range(n)]), county=np.array(["02016"] * n),
                  pop=rng.integers(500, 1500, n), lon=lon, lat=rng.uniform(51.05, 52.95, n), vintage="synthetic")
    return plan_from_units(state_by_abbr("AK"), units, k, [[WEST], [EAST]])


@pytest.mark.parametrize("k", [1, 4])
def test_geojson_longitudes_in_range_and_units_inside_their_district(k, tmp_path):
    plan = _plan(k)
    feats = json.loads((plan.write(tmp_path) / "districts.geojson").read_text())["features"]
    geoms = [shapely.geometry.shape(f["geometry"]) for f in feats]
    bounds = np.array([g.bounds for g in geoms])
    assert bounds[:, 0].min() >= -180 and bounds[:, 2].max() <= 180
    assert all(g.is_valid and g.geom_type in ("Polygon", "MultiPolygon") for g in geoms)
    # every unit's own input coordinates fall in the polygon of its district, on both sides of the line
    u = plan.units
    assert (u.lon > 0).any() and (u.lon < 0).any()
    hit = [geoms[d].buffer(1e-6).contains(shapely.Point(x, y)) for d, x, y in zip(plan.labels, u.lon, u.lat)]
    assert all(hit)
    # nothing is lost or doubled: together the districts are the 2 x 2 and 4 x 2 degree outline boxes
    assert sum(g.area for g in geoms) == pytest.approx(12.0, rel=1e-6)


def test_piece_ending_on_the_antimeridian_leaves_no_sliver_across_it():
    proj = LAEA(-178.0, 52.0)
    for ring, west, east in [(WEST, 178.0, 180.0), (EAST, -180.0, -176.0)]:
        back = proj.unproject_geom(proj.project_geom(shapely.Polygon(ring)))
        assert back.area == pytest.approx(shapely.Polygon(ring).area, rel=1e-9)
        assert back.bounds == pytest.approx((west, 51.0, east, 53.0), abs=1e-9)


def test_geometry_away_from_the_antimeridian_is_returned_as_is():
    proj = LAEA(-77.0, 40.0)
    hole = shapely.Polygon(shapely.box(-78, 39, -76, 41).exterior, [shapely.box(-77.5, 39.5, -76.5, 40.5).exterior])
    back = proj.unproject_geom(proj.project_geom(hole))
    assert back.geom_type == "Polygon" and back.equals_exact(hole, 1e-9)
