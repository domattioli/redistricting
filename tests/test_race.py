"""Race measurement (added 2026-12-11): table layout, district counts, and that it never changes the sampled maps."""
import numpy as np

from redistricting_addons import race
from redistricting_addons.ensemble import grid_graph, run


def test_p3_layout():
    assert len(race.P3) == 63  # 6 single races + 57 combinations; headers have no tuple
    assert race.P3[3] == ("white",) and race.P3[4] == ("black",) and race.P3[11] == ("white", "black")
    assert race.P3[71] == race.RACES and race.P3[64] == ("white", "black", "aian", "asian", "nhpi")


def test_district_stats():
    r = {"vap": np.array([10., 10, 10, 10]), "black": np.array([9., 8, 0, 1]), "hisp": np.array([0., 1, 6, 6]),
         "minority": np.array([9., 9, 6, 7])}
    s = race.district_stats(r, [0, 0, 1, 1], 2)
    assert s["mm_black"] == 1 and s["mm_hisp"] == 1 and s["mm_minority"] == 2
    assert np.allclose(s["black"], [0.05, 0.85])


def test_measuring_does_not_change_maps():
    g = grid_graph(6, 6)
    a = run(g, 3, 60, 10, 5, 0.1, 1.0, 3, chains=2, log=None)
    g2 = grid_graph(6, 6)
    rng = np.random.default_rng(0)
    vap = np.full(36, 10.0)
    g2.race = {"vap": vap, "black": rng.integers(0, 10, 36).astype(float), "hisp": np.zeros(36), "minority": vap * 0.6}
    b = run(g2, 3, 60, 10, 5, 0.1, 1.0, 3, chains=2, log=None)
    assert a["cut_edges"] == b["cut_edges"] and "race" in b and "race" not in a
    assert b["race"]["minority"]["majority_districts_histogram"] == {"3": b["samples"]}
