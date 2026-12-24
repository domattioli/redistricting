"""Regression tests: Reock divides by the area of the true smallest enclosing circle."""
import numpy as np
import pytest
import shapely
from scipy import sparse
from shapely import affinity

from redistricting.metrics import district_stats


def _reock(shape):
    ds = district_stats(np.array([0]), np.array([1]), np.array(["c"]), sparse.csr_matrix((1, 1)), [shape])
    return ds[0].reock


def _regular_polygon(sides, radius=1.0):
    a = 2 * np.pi * np.arange(sides) / sides
    return shapely.Polygon(radius * np.column_stack([np.cos(a), np.sin(a)]))


def test_reock_of_a_disk_is_one_and_not_more():
    n = 2048
    exact = n / (2 * np.pi) * np.sin(2 * np.pi / n)  # area of the n-gon over that of its circle
    assert _reock(_regular_polygon(n, radius=7.0)) == pytest.approx(exact, rel=1e-9)
    assert exact < 1


@pytest.mark.parametrize("shape,exact", [
    (shapely.box(0, 0, 1, 1), 2 / np.pi),
    (shapely.box(0, 0, 3, 4), 12 / (np.pi * 2.5 ** 2)),
    (shapely.box(0, 0, 100, 1), 100 / (np.pi * (100 ** 2 + 1) / 4)),
    (_regular_polygon(3), 3 * np.sqrt(3) / (4 * np.pi)),
    (_regular_polygon(6), 3 * np.sqrt(3) / (2 * np.pi)),
    # two unit squares, two apart: the circle spans the 4 by 1 box around both
    (shapely.MultiPolygon([shapely.box(0, 0, 1, 1), shapely.box(3, 0, 4, 1)]), 2 / (np.pi * 17 / 4)),
], ids=["square", "3 by 4", "100 by 1", "triangle", "hexagon", "two squares"])
def test_reock_closed_forms(shape, exact):
    assert _reock(shape) == pytest.approx(exact, rel=1e-9)
    moved = affinity.translate(affinity.rotate(affinity.scale(shape, 40, 40), 33), 500, -200)
    assert _reock(moved) == pytest.approx(exact, rel=1e-9)
