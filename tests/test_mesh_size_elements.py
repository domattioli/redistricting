"""Mesh elements made of whole block groups (research/mesh_size/elements.py): what every element mesh must keep."""
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("pymetis")
from research.mesh_size.common import load, score  # noqa: E402
from research.mesh_size.elements import adapt, build_elements, element_graph, loads, quality, start  # noqa: E402


def grid(width=24, height=16, k=4):
    """A made-up state: square units of 1 km, four counties, a strait after column 11 with one water link."""
    n = width * height
    x, y = np.arange(n) % width, np.arange(n) // width
    right = np.column_stack([np.arange(n), np.arange(n) + 1])[(x < width - 1) & (x != 11)]
    up = np.column_stack([np.arange(n), np.arange(n) + width])[y < height - 1]
    edges = np.vstack([right, up])
    inner = np.bincount(edges.ravel(), minlength=n)
    pop = np.random.default_rng(3).integers(50, 150, n) * np.where(x < 6, 6, 1)
    return SimpleNamespace(
        abbr="XX", n=n, k=k, pop=pop, xy_km=np.column_stack([x, y]).astype(float), county=(x // 12) * 2 + y // 8,
        edges=edges, border_km=np.ones(len(edges)), water_links=np.array([[11, 12]]), water_km=np.ones(1),
        area_km2=np.ones(n), outer_km=(4 - inner).astype(float))


def pieces_by_walk(state, element):
    """Number of connected pieces of every element, counted by a plain walk over borders and water links."""
    near = [[] for _ in range(state.n)]
    for a, b in np.vstack([state.edges, state.water_links]).tolist():
        near[a].append(b)
        near[b].append(a)
    seen, count = np.zeros(state.n, bool), np.zeros(element.max() + 1, int)
    for u in range(state.n):
        if seen[u]:
            continue
        count[element[u]] += 1
        seen[u], todo = True, [u]
        while todo:
            for v in near[todo.pop()]:
                if not seen[v] and element[v] == element[u]:
                    seen[v] = True
                    todo.append(v)
    return count


@pytest.fixture(scope="module")
def louisiana():
    return load("LA")


@pytest.mark.parametrize("county_lines", [True, False])
@pytest.mark.parametrize("rule", ["people", "uniform", "size"])
def test_every_unit_is_in_one_connected_element(louisiana, rule, county_lines):
    s = louisiana
    h = 2 + 0.05 * np.abs(s.xy_km[:, 0])  # any size field will do
    load_ = loads(s, h, rule, per_district=40)
    element = build_elements(s, load_, seed=1, county_lines=county_lines)
    assert element.shape == (s.n,)
    assert np.array_equal(np.unique(element), np.arange(element.max() + 1))
    assert (pieces_by_walk(s, element) == 1).all()
    counties = len(np.unique(np.column_stack([element, s.county]), axis=0))
    if county_lines:
        assert counties == element.max() + 1
    else:
        assert counties > element.max() + 1


def test_size_follows_the_size_field():
    s = grid()
    h = np.where(s.xy_km[:, 0] < 12, 2.0, 4.0)
    element = build_elements(s, loads(s, h), seed=0)
    units = np.bincount(element)
    left = np.unique(element[s.xy_km[:, 0] < 12])
    right = np.unique(element[s.xy_km[:, 0] >= 12])
    assert np.median(units[left]) == pytest.approx(4, abs=1)  # h = 2 km: 4 square km
    assert np.median(units[right]) == pytest.approx(16, abs=3)  # h = 4 km: 16 square km


def test_elements_have_the_wanted_number_size_and_shape(louisiana):
    s = louisiana
    load_ = loads(s, rule="people", per_district=30)
    q = quality(s, build_elements(s, load_, county_lines=False), load_)
    assert load_.sum() == pytest.approx(30 * s.k)
    assert abs(q["elements"] / q["wanted"] - 1) < 0.1
    assert 0.85 < q["load_p10"] <= q["load_median"] <= q["load_p90"] < 1.2
    by_number = np.arange(s.n) * q["elements"] // s.n  # the units in the order of their numbers: not compact
    assert q["polsby_popper"] > 1.3 * quality(s, by_number, load_)["polsby_popper"]


def test_a_county_below_the_limit_is_one_element(louisiana):
    s = louisiana
    element = build_elements(s, loads(s, rule="people", per_district=60), whole_county=0.2)
    people = np.bincount(s.county, weights=s.pop) / s.target
    parts = np.array([len(np.unique(element[s.county == c])) for c in range(len(people))])
    # Some counties are in two pieces that hang together only through another county: then one element is not possible.
    own_pieces = pieces_by_walk(s, s.county)
    assert np.array_equal(parts[people < 0.2], own_pieces[people < 0.2])
    assert (own_pieces == 1).sum() > 55
    assert (parts[people > 0.2] > 1).all()


def test_units_larger_than_an_element_stay_alone(louisiana):
    s = louisiana
    load_ = loads(s, rule="uniform", per_district=120)
    big = load_ >= 1
    element = build_elements(s, load_, county_lines=False)
    assert big.sum() > 100
    assert np.bincount(element)[element[big]].mean() < 1.5  # only small rests join them
    assert element.max() + 1 == pytest.approx(big.sum() + load_[~big].sum(), rel=0.05)


def test_small_rests_are_joined(louisiana):
    s = louisiana
    load_ = loads(s, rule="people", per_district=60)
    element = build_elements(s, load_, seed=4)
    small = np.bincount(element, weights=load_)[element] < 0.35
    pairs = np.vstack([s.edges, s.water_links])
    pairs = pairs[(s.county[pairs[:, 0]] == s.county[pairs[:, 1]]) & (element[pairs[:, 0]] != element[pairs[:, 1]])]
    assert small.any()  # a small county is a small element
    assert not small[pairs].any()  # but no small element has a neighbour in its county


def test_water_links_count_as_neighbours():
    s = grid()
    assert build_elements(s, loads(s, 60.0), county_lines=False).max() == 0
    s.water_links = np.zeros((0, 2), int)
    assert build_elements(s, loads(s, 60.0), county_lines=False).max() == 1


def test_the_element_graph_keeps_people_and_borders():
    s = grid()
    element = build_elements(s, loads(s, 3.0), county_lines=False)
    people, km = element_graph(s, element)
    cut = element[s.edges[:, 0]] != element[s.edges[:, 1]]
    assert people.sum() == s.pop.sum()
    assert km.sum() / 2 == pytest.approx(s.border_km[cut].sum(), abs=1e-3)


@pytest.mark.parametrize("options", [dict(rule="none"), dict(rule="people", per_district=30),
                                     dict(rule="size", per_district=30, county_lines=False),
                                     dict(rule="people", per_district=20, finer=(4, 0)),
                                     dict(rule="people", per_district=20, method="power")])
def test_start_gives_every_district_near_equal_people(louisiana, options):
    s = louisiana
    h = np.maximum(3.0, np.sqrt(s.area_km2)) if options["rule"] == "size" else None
    labels = start(s, 2, h, **options)
    assert np.array_equal(labels, start(s, 2, h, **options))  # the seed fixes the result
    assert np.array_equal(np.unique(labels), np.arange(s.k))
    assert score(s, labels)["worst_deviation_pct"] < 25
    assert not np.array_equal(labels, start(s, 3, h, **options))


def test_districts_do_not_cut_elements(louisiana):
    s = louisiana
    element = build_elements(s, loads(s, rule="people", per_district=30), seed=5)
    labels = start(s, 5, rule="people", per_district=30)
    assert len(np.unique(np.column_stack([element, labels]), axis=0)) == element.max() + 1


def test_adapted_elements_are_fine_at_the_borders_only():
    s = grid()
    labels = (s.xy_km[:, 0] >= 6).astype(int) + 2 * (s.xy_km[:, 1] >= 8)
    element = adapt(s, labels, np.arange(s.n), hops=1)
    alone = np.bincount(element)[element] == 1
    ends = labels[s.edges]
    at_border = np.unique(s.edges[ends[:, 0] != ends[:, 1]])
    assert alone[at_border].all()
    assert len(np.unique(element[~alone])) < 12
    assert len(np.unique(np.column_stack([element, labels]), axis=0)) == element.max() + 1


def test_wrong_options_are_refused():
    s = grid()
    with pytest.raises(ValueError, match="unknown rule"):
        start(s, rule="votes", per_district=3)
    with pytest.raises(ValueError, match="per_district"):
        loads(s, rule="people")
    with pytest.raises(ValueError, match="county_lines"):
        build_elements(s, loads(s, 3.0), county_lines=False, whole_county=0.5)
    with pytest.raises(ValueError, match="too few"):
        start(s, h=60.0, county_lines=False)
