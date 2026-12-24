"""One mesh cell per district (research/mesh_size/cells.py), on a made-up state: a grid of square units."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from research.mesh_size import cells  # noqa: E402
from research.mesh_size.common import State  # noqa: E402

SIDE = 40


def grid(k=12, steep=0.0, counties=1, wobble=0.0):
    """SIDE x SIDE units of 1 square km. People per unit grow by exp(steep) from the west to the east edge.
    ``wobble`` moves the centres by up to that many km, because on a perfect grid whole rows are equally far away."""
    x, y = (a.ravel() for a in np.meshgrid(np.arange(SIDE), np.arange(SIDE), indexing="ij"))
    at = np.arange(SIDE * SIDE).reshape(SIDE, SIDE)
    edges = np.vstack([np.column_stack([at[:-1].ravel(), at[1:].ravel()]), np.column_stack([at[:, :-1].ravel(), at[:, 1:].ravel()])])
    wide = -(-SIDE // counties)
    shake = wobble * np.random.default_rng(0).uniform(-1, 1, (len(x), 2))
    outer = sum((a == e).astype(float) for a in (x, y) for e in (0, SIDE - 1))
    return State(abbr="ZZ", n=len(x), k=k, pop=np.round(100 * np.exp(steep * x / SIDE)).astype(np.int64),
                 xy_km=np.column_stack([x, y]) + shake, county=(x // wide) * counties + y // wide, county_fips=[],
                 edges=edges, border_km=np.ones(len(edges)), water_links=np.zeros((0, 2), np.int64), water_km=np.zeros(0),
                 area_km2=np.ones(len(x)), outer_km=outer)


def equal_size(state):
    """The size that gives every cell the same people, from the known density."""
    return np.sqrt(state.pop.sum() / state.k / state.pop)


def spread(state, labels):
    people = np.bincount(labels, weights=state.pop, minlength=state.k)
    return np.std(people / people.mean())


def split(state, labels):
    return sum(len(np.unique(labels[state.county == c])) > 1 for c in np.unique(state.county))


def test_every_unit_gets_one_district_and_a_seed_gives_one_map():
    s = grid()
    a, again, other = cells.start(s, 0), cells.start(s, 0), cells.start(s, 1)
    assert a.shape == (s.n,) and a.dtype == np.int64
    assert np.array_equal(np.unique(a), np.arange(s.k))
    assert np.array_equal(a, again)
    assert not np.array_equal(a, other)


@pytest.mark.parametrize("metric", ["km", "size"])
def test_balanced_cells_have_equal_people(metric):
    s = grid(steep=3.0, wobble=0.3)
    for seed in range(3):
        people = np.bincount(cells.start(s, seed, equal_size(s), metric=metric), weights=s.pop, minlength=s.k)
        assert np.abs(people / people.mean() - 1).max() < 0.02  # one unit is up to 2% of a district


@pytest.mark.parametrize("option", [{"metric": "km", "weight": "h-4"}, {"metric": "size", "weight": "people"}])
def test_the_size_function_brings_people_closer_to_equal_without_balancing(option):
    s = grid(k=12, steep=4.0)
    h, seeds = equal_size(s), range(4)
    plain = np.mean([spread(s, cells.start(s, q, h, balance=False, metric="km", weight="people")) for q in seeds])
    sized = np.mean([spread(s, cells.start(s, q, h, balance=False, **option)) for q in seeds])
    assert sized < 0.75 * plain


def test_a_price_on_county_lines_keeps_more_counties_whole():
    s = grid(k=8, counties=8)
    free = np.mean([split(s, cells.start(s, q, county_cost=0.0)) for q in range(4)])
    dear = np.mean([split(s, cells.start(s, q, county_cost=0.5)) for q in range(4)])
    assert dear < 0.7 * free


def test_direction_makes_steps_over_a_county_line_longer_and_steps_along_it_shorter():
    s = grid(counties=2)
    h = np.full(s.n, 10.0)
    plain, turned = cells.edge_lengths(s, h), cells.edge_lengths(s, h, stretch=0.6)
    a, b = 19 * SIDE + 5, 20 * SIDE + 5  # both sides of the line between the west and the east counties
    assert plain[a, b] == pytest.approx(1, abs=1e-3)
    assert turned[a, b] > 1.1
    assert turned[a, a + 1] < 0.95
    # the two change by the same factor, so a cell keeps its area
    assert turned[a, b] * turned[a, a + 1] == pytest.approx(1, abs=0.02)


def test_size_metric_measures_in_units_of_h():
    s = grid()
    h = np.where(s.xy_km[:, 0] < 20, 5.0, 10.0)
    g = cells.edge_lengths(s, h, metric="size")
    west, east = g[1, 2], g[30 * SIDE + 1, 30 * SIDE + 2]
    assert west == pytest.approx(2 * east)


def test_cells_do_not_jump_over_water():
    s = grid(k=2)
    x = s.xy_km[:, 0]
    keep = ~((x[s.edges[:, 0]] == 19) & (x[s.edges[:, 1]] == 20) & (s.edges[:, 0] % SIDE > 0))  # one bridge in the south
    s.edges, s.border_km = s.edges[keep], s.border_km[keep]
    lab = cells.start(s, 0, balance=True)
    assert len(np.unique(lab[x < 20])) == 1 and len(np.unique(lab[x >= 20])) == 1


def test_two_centres_never_share_a_spot():
    assert cells._distinct(np.array([[3, 4], [3, 5], [4, 3]])).tolist() == [3, 5, 4]


def test_wrong_arguments_are_refused():
    s = grid()
    for bad in (np.ones(3), np.zeros(s.n), np.full(s.n, np.nan)):
        with pytest.raises(ValueError, match="h must be"):
            cells.start(s, 0, bad)
    with pytest.raises(ValueError, match="unknown metric"):
        cells.start(s, 0, metric="miles")
    with pytest.raises(ValueError, match="unknown weight"):
        cells.start(s, 0, weight="votes")
