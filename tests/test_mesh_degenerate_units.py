"""Every unit must be a connected node of the population mesh, also when units lie on a line or almost coincide."""
import networkx as nx
import numpy as np
import pytest
import shapely

from redistricting.data import Units, state_by_abbr
from redistricting.mesh import build_population_mesh
from redistricting.plan import plan_from_units

LAND = shapely.box(-200, -200, 200, 200)


def _graph(mesh):
    g = nx.Graph()
    g.add_nodes_from(range(mesh.n))
    g.add_edges_from(mesh.edges.tolist())
    return g


@pytest.mark.parametrize("direction", [(0.0, 1.0), (1.0, 0.0), (3.0, 4.0)])
def test_units_on_a_line_form_a_path_in_line_order(direction):
    t = np.array([5.0, -40.0, 12.0, 0.0, 33.0, -7.0])
    xy = t[:, None] * np.array(direction)
    m = build_population_mesh(xy, np.ones(6), LAND)
    order = np.argsort(t)
    want = {tuple(sorted(p)) for p in zip(order[:-1].tolist(), order[1:].tolist())}
    assert {tuple(e) for e in m.edges.tolist()} == want
    assert len(m.triangles) == 0 and len(m.bridges) == 0


def test_units_on_a_line_across_water_are_bridged_once():
    xy = np.column_stack([np.zeros(6), [0.0, 1.0, 2.0, 50.0, 51.0, 52.0]])
    land = shapely.union(shapely.box(-1, -1, 1, 3), shapely.box(-1, 49, 1, 53))
    m = build_population_mesh(xy, np.ones(6), land)
    assert m.bridges.tolist() == [[2, 3]] and nx.is_connected(_graph(m))


@pytest.mark.parametrize("k", [1, 2])
def test_plan_for_units_on_one_meridian(k):
    n = 6
    units = Units(geoid=np.array([f"20001{i:07d}" for i in range(n)]), county=np.array(["20001"] * n),
                  pop=np.full(n, 100), lon=np.full(n, -98.0), lat=np.array([38.0, 39.5, 38.5, 39.0, 40.0, 40.5]),
                  vintage="synthetic")
    plan = plan_from_units(state_by_abbr("KS"), units, k)
    assert plan.stats.all_contiguous and plan.stats.max_abs_deviation_pct == pytest.approx(0)
    assert sum(g.area for g in plan.districts) == pytest.approx(plan.mesh.domain.area, rel=1e-9)


def _cloud(n=200, seed=5):
    return np.random.default_rng(seed).uniform(-100, 100, (n, 2))


def test_nudged_twin_landing_on_a_third_unit_stays_connected():
    # The two units at the origin are nudged 1 m apart, one of them onto the unit that is already 1 m away.
    xy = np.vstack([_cloud(), [[0, 0], [0, 0], [1e-3, 0]]])
    m = build_population_mesh(xy, np.ones(len(xy)), LAND)
    assert nx.is_connected(_graph(m))


def test_units_within_rounding_of_each_other_stay_connected():
    # Twins 1e-12 km apart on the border of a 1 m rounding cell, so that the nudge does not see them as twins.
    xy = _cloud()
    xy[:20, 0] = (np.floor(xy[:20, 0] / 1e-3) + 0.5) * 1e-3
    twins = np.vstack([xy, xy[:20] + [1e-12, 0]])
    twins[:20, 0] -= 1e-12
    m = build_population_mesh(twins, np.ones(len(twins)), LAND)
    g = _graph(m)
    assert nx.is_connected(g)
    assert len({tuple(e) for e in m.edges.tolist()}) == len(m.edges) and (m.edges[:, 0] < m.edges[:, 1]).all()
