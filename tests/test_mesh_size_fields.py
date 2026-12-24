"""The size function of the mesh study (research/mesh_size/fields.py)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.mesh_size.fields import (INPUTS, LINES, density, element_count, limit_gradation, lines, links,  # noqa: E402
                                        size_field, unit_size)

SIDE = 30


def squares(pop, k=4, side_km=2.0):
    """A square country of SIDE x SIDE square block groups."""
    at = np.arange(SIDE * SIDE).reshape(SIDE, SIDE)
    y, x = np.divmod(at.ravel(), SIDE)
    edges = np.vstack([np.column_stack([at[:, :-1].ravel(), at[:, 1:].ravel()]),
                       np.column_stack([at[:-1].ravel(), at[1:].ravel()])])
    return SimpleNamespace(k=k, pop=np.broadcast_to(np.asarray(pop, float), at.size).copy(), xy_km=side_km * np.column_stack([x, y]),
                           edges=edges, border_km=np.full(len(edges), side_km), water_links=np.zeros((0, 2), int),
                           water_km=np.zeros(0), area_km2=np.full(at.size, side_km ** 2), county=(x >= 15).astype(int),
                           outer_km=side_km * sum((c == e).astype(float) for c in (x, y) for e in (0, SIDE - 1)), inputs={})


@pytest.fixture
def city():
    s = squares(100.0)
    s.pop += 9000 * np.exp(-np.sum((s.xy_km - 30.0) ** 2, axis=1) / 50)
    return s


def test_equal_density_gives_equal_sizes_and_the_asked_number_of_elements():
    s = squares(100.0)
    assert size_field(s) == pytest.approx(np.sqrt(60 * 60 / 4), rel=1e-6)
    assert size_field(s, per_district=25) == pytest.approx(np.sqrt(60 * 60 / 100), rel=1e-6)


def test_without_limits_every_element_holds_the_same_people(city):
    h = size_field(city, smooth=0, per_district=10, g=None, units=0)
    people = city.pop / city.area_km2 * h ** 2
    assert people == pytest.approx(city.pop.sum() / 40, rel=1e-6)
    assert h.max() / h.min() == pytest.approx(np.sqrt(city.pop.max() / city.pop.min()), rel=1e-6)


@pytest.mark.parametrize("length", [3.0, 12.0])
def test_smoothing_keeps_the_people_and_spreads_them_by_the_length_asked_for(length):
    s = squares(0.0)
    s.pop[SIDE * (SIDE // 2) + SIDE // 2] = 1000.0
    rho = density(s, length / 3)
    assert np.sum(rho * s.area_km2) == pytest.approx(1000.0)
    x = s.xy_km[:, 0]
    mean = np.sum(rho * s.area_km2 * x) / 1000
    assert np.sqrt(np.sum(rho * s.area_km2 * (x - mean) ** 2) / 1000) == pytest.approx(length / 3, rel=0.02)


def test_gradation_is_kept_and_nothing_is_cut_more_than_needed(city):
    pairs, km = links(city)
    wish = size_field(city, per_district=10, g=None, units=0)
    assert (np.abs(np.diff(wish[pairs], axis=1)[:, 0]) / km).max() > 0.5
    h = limit_gradation(city, wish, 0.2)
    assert (np.abs(np.diff(h[pairs], axis=1)[:, 0]) / km).max() <= 0.2 + 1e-9
    assert (h <= wish + 1e-9).all()
    # every cut value is held down by a neighbour, so no larger field keeps the limit
    reach = np.full(len(h), np.inf)
    np.minimum.at(reach, pairs.ravel(), h[pairs[:, ::-1].ravel()] + 0.2 * np.repeat(km, 2))
    assert np.minimum(reach, wish) == pytest.approx(h)


def test_an_element_is_never_smaller_than_its_block_group(city):
    city.area_km2[100] = 400.0
    h = size_field(city, per_district=100)
    assert (h >= unit_size(city)).all()
    assert element_count(city, h) == pytest.approx(400, rel=1e-3)
    assert np.array_equal(size_field(city, per_district=1e6), unit_size(city))


def test_population_can_be_switched_off_and_unknown_inputs_are_refused(city):
    even = size_field(city, {"population": 0}, per_district=10, units=0)
    assert even == pytest.approx(np.sqrt(90), rel=1e-6)
    with pytest.raises(ValueError, match="race"):
        size_field(city, {"population": 1, "race": 1})


def test_no_element_holds_more_people_than_allowed(city):
    free = size_field(city, {}, per_district=10, g=None, units=0)
    capped = size_field(city, {}, per_district=10, g=None, units=0, most_people=0.15)
    rho = density(city, 0.5 * size_field(city, per_district=10, g=None, units=0))
    quota = city.pop.sum() / city.k
    assert (rho * free ** 2).max() > 0.3 * quota
    assert (rho * capped ** 2).max() < 0.18 * quota
    assert element_count(city, capped) == pytest.approx(40, rel=1e-6)
    x, y = city.xy_km.T
    assert capped[(x > 50) & (y > 50)].min() > free.max()  # smaller in the city, so larger in the country


def with_layers(s):
    x, y = s.xy_km.T
    i, j = s.edges.T
    s.inputs = {"edge_" + n: (x[i] < 20) != (x[j] < 20) for n in LINES}
    s.inputs |= {"cz": (y >= 30).astype(int), "state_line_km": x}
    return s


def test_lines_are_found_between_the_right_block_groups():
    s = with_layers(squares(100.0))
    x, y = s.xy_km.T
    for name, side in (("county", x >= 30), ("cz", y >= 30), ("road", x >= 20)):
        assert np.array_equal(lines(s, name), side[s.edges[:, 0]] != side[s.edges[:, 1]])
    with pytest.raises(ValueError, match="votes"):
        lines(s, "votes")


@pytest.mark.parametrize("name", [n for n in INPUTS if n != "population"])
def test_every_other_input_asks_for_small_elements_in_its_own_place_and_can_be_off(city, name):
    s = with_layers(city)
    x, y = s.xy_km.T
    from_city = np.hypot(x - 30, y - 30)
    near = {"gradient": np.abs(from_city - 9) < 3, "outline": s.outer_km > 0, "state_line": x == 0,
            "narrow": (x == 0) & (y == 0), "county": np.abs(x - 29) <= 1, "cz": np.abs(y - 29) <= 1}
    near = near.get(name, np.abs(x - 19) <= 1)
    far = {"gradient": from_city > 25, "narrow": from_city < 3, "county": x < 10, "cz": y < 10}
    far = far.get(name, np.abs(x - 30) < 3 if name in ("outline", "state_line") else x > 40)
    if name == "outline":
        far = far & (np.abs(y - 30) < 3)
    options = dict(per_district=10, g=None, units=0)
    plain = size_field(s, {}, **options)
    assert np.array_equal(size_field(s, {name: 0}, **options), plain)
    h = size_field(s, {name: 1}, **options)
    assert h[near].mean() < 0.9 * h[far].mean()
    assert element_count(s, h) == pytest.approx(40, rel=1e-6)
    half = size_field(s, {name: 0.5}, **options)
    assert h[near].mean() / h[far].mean() < half[near].mean() / half[far].mean() < 1
