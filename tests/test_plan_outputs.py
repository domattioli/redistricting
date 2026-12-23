"""plan_from_units and the files it writes, recounted from the files themselves with independent formulas."""
import csv
import json
from collections import Counter, defaultdict
from types import SimpleNamespace

import networkx as nx
import numpy as np
import pytest
import shapely

from redistricting.data import Units, state_by_abbr
from redistricting.mesh import LAEA, build_population_mesh, outline_polygon
from redistricting.plan import Plan, _number_districts, plan_from_units

R = 6371.0088
W, S, E, N = -101.0, 38.0, -98.0, 40.0
LAKE = [(-99.6, 38.8), (-99.2, 38.8), (-99.2, 39.3), (-99.6, 39.3), (-99.6, 38.8)]
ISLAND = [(-97.6, 38.5), (-97.2, 38.5), (-97.2, 38.9), (-97.6, 38.9), (-97.6, 38.5)]


def _ring(w, s, e, n):
    return [tuple(p) for p in shapely.get_coordinates(shapely.segmentize(shapely.box(w, s, e, n), 0.2))]


OUTLINE = [[_ring(W, S, E, N), LAKE], [ISLAND]]


def _units(seed=0, n=700):
    rng = np.random.default_rng(seed)
    land = outline_polygon(OUTLINE)
    lon, lat = rng.uniform(W, -97.2, n), rng.uniform(S, N, n)
    ok = shapely.contains_xy(land, lon, lat)
    lon, lat = lon[ok].round(6), lat[ok].round(6)
    pop = rng.integers(0, 2500, len(lon))
    pop[:5] = 0
    county = np.array([f"20{2 * int((x - W) // 0.6) + 10 * int((y - S) // 0.5) + 1:03d}" for x, y in zip(lon, lat)])
    geoid = np.array([f"{c}{i:07d}" for i, c in enumerate(county)])
    return Units(geoid=geoid, county=county, pop=pop, lon=lon, lat=lat, vintage="synthetic")


@pytest.fixture(scope="module", params=[1, 6], ids=["k=1", "k=6"])
def written(request, tmp_path_factory):
    plan = plan_from_units(state_by_abbr("KS"), _units(), request.param, OUTLINE)
    out = plan.write(tmp_path_factory.mktemp("plan"))
    plan.write_fort14(out / "mesh.14")
    with open(out / "assignment.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    return SimpleNamespace(plan=plan, out=out, rows=rows, geo=json.loads((out / "districts.geojson").read_text()),
                           stats=json.loads((out / "stats.json").read_text()), k=request.param)


def _spherical_area(geom):
    """Area in km2 of a lon/lat polygon with straight edges, through the cylindrical equal-area map."""
    dense = shapely.segmentize(geom, 0.02)
    return shapely.transform(dense, lambda p: np.column_stack([R * np.radians(p[:, 0]), R * np.sin(np.radians(p[:, 1]))])).area


def test_assignment_lists_every_unit_once_in_input_order(written):
    u = _units()
    assert [r["GEOID"] for r in written.rows] == u.geoid.tolist()
    assert [int(r["population"]) for r in written.rows] == u.pop.tolist()
    assert {int(r["district"]) for r in written.rows} == set(range(1, written.k + 1))


def test_populations_and_deviation_agree_between_the_three_files(written):
    pop = Counter()
    for r in written.rows:
        pop[int(r["district"])] += int(r["population"])
    detail = {d["district"]: d for d in written.stats["districts_detail"]}
    props = {f["properties"]["district"]: f["properties"] for f in written.geo["features"]}
    assert detail == props and [f["properties"]["district"] for f in written.geo["features"]] == sorted(pop)
    assert {d: v["population"] for d, v in detail.items()} == dict(pop)
    total = sum(pop.values())
    ideal = total / written.k
    s = written.stats["plan"]
    assert s["k"] == written.k == written.stats["districts"] and s["total_population"] == total == _units().pop.sum()
    assert s["ideal_population"] == pytest.approx(ideal)
    dev = {d: 100 * (p - ideal) / ideal for d, p in pop.items()}
    assert {d: v["deviation_pct"] for d, v in detail.items()} == pytest.approx(dev, abs=1e-9)
    assert s["max_abs_deviation_pct"] == pytest.approx(max(map(abs, dev.values())), abs=1e-9)
    assert s["max_abs_deviation_pct"] < 1.0
    assert written.stats["units"] == len(written.rows)


def test_county_splits_agree_with_a_recount(written):
    districts = defaultdict(set)  # county -> districts that hold some of its people
    for r in written.rows:
        if int(r["population"]):
            districts[r["GEOID"][:5]].add(int(r["district"]))
    s = written.stats["plan"]
    assert s["counties_split"] == sum(len(d) > 1 for d in districts.values())
    assert s["county_splits_excess"] == sum(len(d) - 1 for d in districts.values())
    for d in written.stats["districts_detail"]:
        assert d["counties"] == sum(d["district"] in v for v in districts.values())


def test_every_district_is_one_piece_of_the_mesh(written):
    lab = np.array([int(r["district"]) for r in written.rows])
    g = nx.Graph(written.plan.mesh.edges.tolist())
    for d in range(1, written.k + 1):
        assert nx.is_connected(g.subgraph(np.flatnonzero(lab == d).tolist()))
    assert written.stats["plan"]["all_contiguous"] is True
    e = written.plan.mesh.edges
    assert written.stats["plan"]["cut_edge_fraction"] == pytest.approx(np.mean(lab[e[:, 0]] != lab[e[:, 1]]))


def test_polygons_are_valid_and_tile_the_state(written):
    assert written.geo["type"] == "FeatureCollection" and len(written.geo["features"]) == written.k
    polys = [shapely.geometry.shape(f["geometry"]) for f in written.geo["features"]]
    assert all(p.is_valid and p.geom_type in ("Polygon", "MultiPolygon") for p in polys)
    land = outline_polygon(OUTLINE)
    assert shapely.union_all(polys).symmetric_difference(land).area <= 2e-3 * land.area
    for i in range(written.k):
        for j in range(i):
            assert polys[i].intersection(polys[j]).area <= 1e-9
    # every unit stands in the polygon of its own district
    u = _units()
    assert all(polys[int(r["district"]) - 1].distance(shapely.Point(x, y)) < 1e-6
               for r, x, y in zip(written.rows, u.lon, u.lat))


def test_areas_and_compactness_agree_with_the_polygons(written):
    lon0, lat0 = written.plan.proj.lon0, written.plan.proj.lat0
    for f in written.geo["features"]:
        g, p = shapely.geometry.shape(f["geometry"]), f["properties"]
        assert p["area_km2"] == pytest.approx(_spherical_area(g), rel=2e-3)
        flat = LAEA(lon0, lat0).project_geom(g)
        assert p["polsby_popper"] == pytest.approx(4 * np.pi * flat.area / flat.length ** 2, rel=1e-6)
        hull = shapely.get_coordinates(flat.convex_hull)
        radius = np.sqrt(flat.area / (np.pi * p["reock"]))  # radius of the enclosing circle that the score implies
        far = np.linalg.norm(hull[:, None] - hull[None], axis=2).max()
        assert 0.99 * far / 2 <= radius <= 1.01 * far / np.sqrt(3)  # Jung's theorem, 1% for a many-sided "circle"
    pp = [f["properties"]["polsby_popper"] for f in written.geo["features"]]
    s = written.stats["plan"]
    assert (s["mean_polsby_popper"], s["min_polsby_popper"]) == pytest.approx((np.mean(pp), min(pp)))
    assert s["mean_reock"] == pytest.approx(np.mean([f["properties"]["reock"] for f in written.geo["features"]]))


def test_metadata_says_how_the_plan_was_made(written):
    want = {"state": "KS", "districts": written.k, "population_vintage": "synthetic", "seed": 20, "init": "rcb"}
    assert want.items() <= written.geo["metadata"].items() and want.items() <= written.stats.items()


def _read_fort14(path):
    lines = path.read_text().splitlines()
    ne, nn = map(int, lines[1].split())
    nodes = np.array([line.split() for line in lines[2:2 + nn]], float)
    elems = np.array([line.split() for line in lines[2 + nn:2 + nn + ne]], int).reshape(ne, -1)
    return lines[0], nodes, elems, lines[2 + nn + ne:]


def test_fort14_is_a_readable_mesh(written):
    title, nodes, elems, rest = _read_fort14(written.out / "mesh.14")
    u = _units()
    assert "KS" in title
    assert nodes[:, 0].tolist() == list(range(1, len(u) + 1)) and elems[:, 0].tolist() == list(range(1, len(elems) + 1))
    np.testing.assert_allclose(nodes[:, 1:3], np.column_stack([u.lon, u.lat]), atol=2e-6)
    assert nodes[:, 3].tolist() == u.pop.tolist()
    assert (elems[:, 1] == 3).all() and len(elems) == len(written.plan.mesh.triangles) > 0
    tri = elems[:, 2:] - 1
    edges = {tuple(e) for e in written.plan.mesh.edges.tolist()}
    assert all(tuple(sorted(p)) in edges for t in tri.tolist() for p in ((t[0], t[1]), (t[1], t[2]), (t[0], t[2])))
    a, b, c = (nodes[tri[:, i], 1:3] for i in range(3))
    assert ((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0] > 0).all()  # counter-clockwise
    assert rest == ["0"] * 4  # no open and no land boundary segments


def test_fort14_triangles_do_not_wrap_around_the_globe_at_the_antimeridian(tmp_path):
    rng = np.random.default_rng(2)
    lon = rng.uniform(177, 183, 120)
    lon = np.where(lon > 180, lon - 360, lon)
    units = Units(np.array([f"02016{i:07d}" for i in range(120)]), np.array(["02016"] * 120), np.full(120, 10), lon,
                  rng.uniform(51, 53, 120), "synthetic")
    plan = plan_from_units(state_by_abbr("AK"), units, 1)
    plan.write_fort14(tmp_path / "ak.14")
    _, nodes, elems, _ = _read_fort14(tmp_path / "ak.14")
    assert np.ptp(nodes[elems[:, 2:] - 1, 1], axis=1).max() < 6
    np.testing.assert_allclose((nodes[:, 1] - lon + 180) % 360 - 180, 0, atol=2e-6)


# ------------------------------------------------------------------ one district, numbering, determinism


def test_one_district_holds_everything():
    u = _units()
    plan = plan_from_units(state_by_abbr("KS"), u, 1, OUTLINE)
    assert plan.labels.tolist() == [0] * len(u)
    s = plan.stats
    assert (s.k, s.max_abs_deviation_pct, s.counties_split, s.cut_edge_fraction) == (1, 0.0, 0, 0.0)
    assert s.all_contiguous and plan.districts[0].area == pytest.approx(plan.mesh.domain.area, rel=1e-9)


@pytest.mark.parametrize("k", [0, -1, 10_000])
def test_impossible_district_counts_are_refused(k):
    with pytest.raises(ValueError, match="k="):
        plan_from_units(state_by_abbr("KS"), _units(), k, OUTLINE)


def test_same_input_gives_the_same_files_and_the_default_seed(tmp_path):
    a = plan_from_units(state_by_abbr("KS"), _units(), 5, OUTLINE)
    b = plan_from_units(state_by_abbr("KS"), _units(), 5, OUTLINE)
    fa, fb = a.write(tmp_path / "a"), b.write(tmp_path / "b")
    for name in ("assignment.csv", "districts.geojson"):
        assert (fa / name).read_bytes() == (fb / name).read_bytes()
    assert a.seed == b.seed == 20  # the state's FIPS code


def _same_partition(a, b):
    return len(set(zip(a.tolist(), b.tolist()))) == len(set(a.tolist())) == len(set(b.tolist()))


@pytest.mark.parametrize("k", [1, 2, 3, 7, 12, 52])
def test_numbering_is_a_relabelling_that_ignores_the_solver_order(k):
    rng = np.random.default_rng(k)
    centers = rng.uniform([0, 0], [900, 600], (k, 2))
    labels = np.r_[np.arange(k), rng.integers(0, k, 300)]
    new, moved = _number_districts(labels, centers)
    assert _same_partition(labels, new) and set(new.tolist()) == set(range(k))
    np.testing.assert_array_equal(moved[new], centers[labels])  # centres travel with their district
    shuffle = rng.permutation(k)  # the solver returns the same districts in another order
    again, moved2 = _number_districts(np.argsort(shuffle)[labels], centers[shuffle])
    np.testing.assert_array_equal(again, new)
    np.testing.assert_array_equal(moved2, moved)
    # north to south in bands, west to east within a band
    height = np.ptp(centers[:, 1]) / max(1, round(np.sqrt(k)))
    y, x = moved[:, 1], moved[:, 0]
    assert (y[1:] - y[:-1] <= height * (1 + 1e-9)).all()  # a later district is never a whole band farther north
    east = x[1:] < x[:-1]  # the row restarts in the west only when it steps south to the next band
    assert (y[1:][east] < y[:-1][east]).all()


def test_numbers_run_from_the_north_west_to_the_south_east():
    gx, gy = np.meshgrid([10.0, 20.0, 30.0], [30.0, 20.0, 10.0])
    centers = np.column_stack([gx.ravel(), gy.ravel()])  # reading order
    order = np.random.default_rng(0).permutation(9)
    new, _ = _number_districts(np.arange(9), centers[order])
    np.testing.assert_array_equal(new, order)


def test_plan_labels_are_the_result_of_the_numbering():
    u = _units()
    plan = plan_from_units(state_by_abbr("KS"), u, 6, OUTLINE)
    assert isinstance(plan, Plan) and plan.labels is plan.result.labels
    w = u.pop.astype(float)
    for d in range(6):
        sel = plan.labels == d
        np.testing.assert_allclose(plan.result.centers[d], np.average(plan.mesh.xy[sel], axis=0, weights=w[sel]), rtol=1e-9)
    renumbered, _ = _number_districts(plan.labels, plan.result.centers)
    np.testing.assert_array_equal(renumbered, plan.labels)


def test_without_an_outline_the_hull_of_the_units_is_the_state():
    u = _units(n=120)
    plan = plan_from_units(state_by_abbr("KS"), u, 3)
    hull = shapely.convex_hull(shapely.multipoints(plan.mesh.xy))
    assert plan.mesh.domain.covers(hull) and plan.mesh.domain.area < 1.1 * hull.area
    assert len(plan.mesh.bridges) == 0 and plan.stats.all_contiguous
    m = build_population_mesh(plan.mesh.xy, u.pop, plan.mesh.domain)
    np.testing.assert_array_equal(m.edges, plan.mesh.edges)
