"""A defective outline ring must not leave line geometry in the domain or in the district polygons."""
import json

import numpy as np
import pytest
import shapely

from redistricting.data import Units, state_by_abbr
from redistricting.mesh import outline_polygon
from redistricting.plan import plan_from_units

SQUARE = [(-100.0, 40.0), (-99.0, 40.0), (-99.0, 41.0), (-100.0, 41.0), (-100.0, 40.0)]
# Self-intersecting: a zero-width spike sticks out of the east side (Oregon has one of these in us-atlas 3.0.1).
SPIKED = [(-100.0, 40.0), (-99.0, 40.0), (-99.0, 40.5), (-98.5, 40.5), (-99.0, 40.5), (-99.0, 41.0), (-100.0, 41.0),
          (-100.0, 40.0)]
# A second "polygon" that runs out and back along one line (Delaware has one of these).
COLLAPSED = [(-98.8, 40.2), (-98.8, 40.6), (-98.8, 40.2), (-98.8, 40.2)]

OUTLINES = {"spike": [[SPIKED]], "collapsed ring": [[SQUARE], [COLLAPSED]]}
# The same outlines without the defect (the spike's foot stays as a vertex: a projected edge bends there).
CLEAN = {"spike": [[SPIKED[:3] + SPIKED[5:]]], "collapsed ring": [[SQUARE]]}


def _units(n=80, seed=1):
    rng = np.random.default_rng(seed)
    return Units(geoid=np.array([f"20001{i:07d}" for i in range(n)]), county=np.array(["20001"] * n),
                 pop=rng.integers(500, 1500, n), lon=rng.uniform(-99.95, -99.05, n), lat=rng.uniform(40.05, 40.95, n),
                 vintage="synthetic")


@pytest.mark.parametrize("name", OUTLINES)
def test_outline_keeps_only_areas(name):
    raw = shapely.make_valid(shapely.MultiPolygon([shapely.Polygon(p[0]) for p in OUTLINES[name]]))
    assert any(g.length and not g.area for g in shapely.get_parts(raw))  # the defect is really there
    dom = outline_polygon(OUTLINES[name])
    assert dom.geom_type == "MultiPolygon" and dom.is_valid
    assert dom.equals(shapely.Polygon(SQUARE))


@pytest.mark.parametrize("name", OUTLINES)
@pytest.mark.parametrize("k", [1, 3])
def test_districts_are_polygons_and_perimeter_has_no_line(name, k, tmp_path):
    clean = plan_from_units(state_by_abbr("KS"), _units(), k, CLEAN[name])
    plan = plan_from_units(state_by_abbr("KS"), _units(), k, OUTLINES[name])
    out = plan.write(tmp_path)
    feats = json.loads((out / "districts.geojson").read_text())["features"]
    assert {f["geometry"]["type"] for f in feats} <= {"Polygon", "MultiPolygon"}
    assert np.array_equal(plan.labels, clean.labels)
    for got, want in zip(plan.district_stats, clean.district_stats):
        assert got.polsby_popper == pytest.approx(want.polsby_popper, rel=1e-9)
