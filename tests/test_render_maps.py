"""Maps: touching districts get different colours, the palette stays neutral, and real PNG files are written."""
import colorsys
from types import SimpleNamespace

import numpy as np
import pytest
import shapely

pytest.importorskip("matplotlib")

from matplotlib.image import imread  # noqa: E402

from redistricting.data import Units, state_by_abbr  # noqa: E402
from redistricting.plan import plan_from_units  # noqa: E402
from redistricting.render import PALETTE, district_colors, render_grid, render_plan  # noqa: E402


def _hsv(colour):
    return colorsys.rgb_to_hsv(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))


def _rgb(colour):
    return np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)])


def test_palette_has_no_party_colours():
    """No red and no blue with visible saturation, in any entry, so no pair can read as red against blue."""
    assert len(set(PALETTE)) == len(PALETTE) >= 6
    for c in PALETTE:
        hue, sat, val = _hsv(c)
        degrees = hue * 360
        red, blue = degrees <= 20 or degrees >= 340, 200 <= degrees <= 260
        assert not ((red or blue) and sat > 0.25), c
        assert val > 0.8  # light enough for the dark labels


def _mosaic(k, seed):
    """k districts, each a union of Voronoi cells of random points."""
    rng = np.random.default_rng(seed)
    xy = rng.uniform(0, 100, (k * 25, 2))
    box = shapely.box(0, 0, 100, 100)
    cells = np.array(shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(xy), extend_to=box, ordered=True)))
    cells = shapely.intersection(cells, box)
    near = np.argmin(((xy[:, None] - rng.uniform(0, 100, (k, 2))[None]) ** 2).sum(axis=2), axis=1)
    return [shapely.union_all(cells[near == d]) for d in range(k) if (near == d).any()]


@pytest.mark.parametrize("k", [2, 9, 38, 52])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_touching_districts_get_different_colours(k, seed):
    districts = _mosaic(k, seed)
    col = district_colors(districts)
    assert len(col) == len(districts) and col.min() >= 0 and col.max() < len(PALETTE)
    touching = 0
    for i in range(len(districts)):
        for j in range(i):
            if districts[i].distance(districts[j]) < 1e-9:
                touching += 1
                assert col[i] != col[j]
    assert touching >= len(districts) - 1


def test_separate_districts_may_share_the_first_colour():
    assert district_colors([shapely.box(0, 0, 1, 1), shapely.box(5, 5, 6, 6)]).tolist() == [0, 0]


def _plan(k, abbr="KS", n=250):
    rng = np.random.default_rng(1)
    units = Units(np.array([f"20001{i:07d}" for i in range(n)]), np.array(["20001"] * n), rng.integers(500, 1500, n),
                  rng.uniform(-99.9, -98.1, n), rng.uniform(38.1, 39.4, n), "synthetic")
    return plan_from_units(state_by_abbr(abbr), units, k)


def _share(image, colour):
    """Share of the pixels that have the colour, to within rounding."""
    px = np.rint(image[..., :3] * 255)
    return float((np.abs(px - _rgb(colour)).max(axis=2) <= 1).mean())


def test_render_plan_writes_a_map_in_the_district_colours(tmp_path):
    plan = _plan(5)
    path = tmp_path / "map.png"
    render_plan(plan, path, dpi=80)
    assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    image = imread(path)
    assert min(image.shape[:2]) > 200
    cols = district_colors(plan.districts)
    area = {}
    for c, g in zip(cols, plan.districts):
        area[PALETTE[c]] = area.get(PALETTE[c], 0) + g.area
    shares = {c: _share(image, c) for c in PALETTE}
    assert all(shares[c] < 0.001 for c in PALETTE if c not in area)  # grey also occurs in smoothed text
    # painted area is proportional to district area (labels and borders cover a little)
    painted = sum(shares.values())
    for c, a in area.items():
        assert shares[c] / painted == pytest.approx(a / sum(area.values()), abs=0.03)


def test_district_inside_another_stays_visible(tmp_path):
    outer = shapely.union_all([shapely.box(0, 0, 9, 3), shapely.box(0, 6, 9, 9), shapely.box(0, 2, 3, 7),
                               shapely.box(6, 2, 9, 7)])
    inner = shapely.box(3, 3, 6, 6)
    stats = SimpleNamespace(max_abs_deviation_pct=0.0, mean_polsby_popper=0.5, mean_reock=0.5, counties_split=0)
    for districts in ([inner, outer], [outer, inner]):  # whichever is drawn last
        plan = SimpleNamespace(k=2, districts=districts, stats=stats, state=SimpleNamespace(name="X", abbr="X"),
                               units=SimpleNamespace(vintage="v"), mesh=SimpleNamespace(domain=shapely.box(0, 0, 9, 9)))
        render_plan(plan, tmp_path / "m.png", dpi=80)
        image = imread(tmp_path / "m.png")
        cols = district_colors(districts)
        got = [_share(image, PALETTE[c]) for c in cols]
        want = districts[0].area / districts[1].area
        assert got[0] / got[1] == pytest.approx(want, rel=0.15)


@pytest.mark.parametrize("n", [1, 3, 12])
def test_render_grid_writes_one_picture_for_any_number_of_plans(tmp_path, n):
    path = tmp_path / "all.png"
    render_grid([_plan(2)] * n, path, dpi=50)
    image = imread(path)
    assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    rows = -(-n // 10)
    assert image.shape[:2] == (int(rows * 2.2 * 50), 10 * 2 * 50)
    assert _share(image, PALETTE[0]) > 0.005 * n / rows
