"""The small checks behind docs/mesh-size/theory.md (research/mesh_size/theory_checks.py)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.mesh_size import theory_checks as tc  # noqa: E402

SIDE = 20


@pytest.fixture
def squares():
    """20 x 20 square units with sides of 1 km. The border between column 9 and column 10 is a county line."""
    at = np.arange(SIDE * SIDE).reshape(SIDE, SIDE)
    y, x = np.divmod(at.ravel(), SIDE)
    edges = np.vstack([np.column_stack([at[:, :-1].ravel(), at[:, 1:].ravel()]),
                       np.column_stack([at[:-1].ravel(), at[1:].ravel()])])
    return SimpleNamespace(abbr="XX", k=4, n=at.size, pop=np.full(at.size, 50.0), xy_km=np.column_stack([x, y]).astype(float),
                           edges=edges, border_km=np.ones(len(edges)), water_links=np.zeros((0, 2), int), water_km=np.zeros(0),
                           area_km2=np.ones(at.size), county=(x >= 10).astype(int), target=5000.0,
                           outer_km=sum((c == e).astype(float) for c in (x, y) for e in (0, SIDE - 1)), inputs={})


def test_the_shortest_cut_follows_the_cheap_line(squares):
    x = squares.xy_km[:, 0] - 9.5
    assert tc.shortest_cut(squares, x, 4)[0] == pytest.approx(20)
    i, j = squares.edges.T
    across = squares.xy_km[i, 0] != squares.xy_km[j, 0]
    squares.border_km[across & (squares.xy_km[i, 0] == 7)] = 0.5
    km, side = tc.shortest_cut(squares, x, 4)
    assert km == pytest.approx(10)
    assert np.array_equal(side, squares.xy_km[:, 0] >= 8)
    inside = squares.xy_km[:, 1] < 6
    assert tc.shortest_cut(squares, x, 4, units=inside)[0] == pytest.approx(3)


def test_whole_elements_can_only_make_the_cut_longer(squares):
    x = squares.xy_km[:, 0] - 9.5
    blocks = (squares.xy_km // 4) @ [1, 5]
    element = np.unique(blocks, return_inverse=True)[1]
    squares.border_km[:] = np.random.default_rng(0).uniform(0.2, 1.8, len(squares.edges))
    free, _ = tc.shortest_cut(squares, x, 5)
    km, side = tc.shortest_cut(squares, x, 5, element)
    assert km > free
    assert all(len(set(side[element == e])) == 1 for e in range(25))


def test_elements_keep_the_asked_number_and_do_not_cross_lines_with_a_toll(squares):
    rng = np.random.default_rng(1)
    line = squares.county[squares.edges[:, 0]] != squares.county[squares.edges[:, 1]]
    element = tc.elements(squares, np.full(squares.n, 5.0), 16, rng, toll=line.astype(float))
    assert len(np.unique(element)) == 16
    county = [len(set(squares.county[element == e])) for e in range(16)]
    assert max(county) == 1


def test_a_strict_cut_keeps_every_unit_of_a_side(squares):
    x = squares.xy_km[:, 0] - 9.5
    whole = np.arange(squares.n)
    assert tc.shortest_cut(squares, x, 4, whole, strict=True)[0] == pytest.approx(20)
    # Columns 4 to 8 form one element. Its middle is not on a side, but its first units are on the fixed one.
    wide = np.where((x > -6) & (x < -1), 0, whole + 1)
    squares.border_km[(squares.xy_km[squares.edges] // 1)[:, :, 0].max(axis=1) == 4] = 0.1
    wide = np.unique(wide, return_inverse=True)[1]
    assert tc.shortest_cut(squares, x, 4, wide)[0] < tc.shortest_cut(squares, x, 4, wide, strict=True)[0]
    both = np.where(squares.xy_km[:, 1] == 3, 0, whole + 1)
    km, side = tc.shortest_cut(squares, x, 4, np.unique(both, return_inverse=True)[1], strict=True)
    assert np.isnan(km) and side is None


def test_the_price_uses_the_elements_of_the_districts(squares, monkeypatch):
    seen = []
    real = tc.build_elements
    monkeypatch.setattr(tc, "build_elements", lambda state, load, seed, county: seen.append(county) or real(state, load, seed, county))
    monkeypatch.setattr(tc, "elements", lambda *a, **k: pytest.fail("the price of seed cells"))
    rows = list(tc.price(squares, sizes=(10,), seeds=2, count=4))
    assert [(r["size"], r["not_crossed"]) for r in rows] == [(s, c) for s in ("people", "even+cap", "even", "people, border lengths ignored") for c in ("-", "county")]
    assert set(seen) == {False, True}
    assert all(r["elements"] == pytest.approx(40, rel=0.1) for r in rows)
    assert all(r["price_strict"] >= 1 for r in rows)


def test_county_lines_do_not_bring_more_elements(squares):
    x, y = squares.xy_km.astype(int).T
    starts = [0, 3, 5, 6, 10, 12, 17]  # columns of uneven width, in two rows: 14 counties
    squares.county = np.searchsorted(starts, x, side="right") + 10 * (y >= 7)
    h = np.full(squares.n, 5.0)  # 16 elements, but rounding up in small counties makes more
    free = tc.build_elements(squares, tc.loads(squares, h), 0, True).max() + 1
    built = tc.district_elements(squares, h, 16, True, range(2))
    assert free > 17
    assert [e.max() + 1 for e in built] == [16, 16]


def test_the_builder_can_be_made_blind_to_border_lengths(squares):
    h = np.full(squares.n, 5.0)
    blind = tc.district_elements(squares, h, 16, False, [0], border_lengths=False)[0]
    squares.border_km = np.random.default_rng(0).uniform(0.1, 1.9, len(squares.edges))
    assert np.array_equal(tc.district_elements(squares, h, 16, False, [0], border_lengths=False)[0], blind)
    seeing = tc.district_elements(squares, h, 16, False, [0])[0]
    i, j = squares.edges.T
    assert squares.border_km[seeing[i] != seeing[j]].sum() < squares.border_km[blind[i] != blind[j]].sum()


HELD_OUT = ["price", "--held-out", "--states", "TX"]


@pytest.mark.parametrize("args, message", [
    (["price", "--states", "WI,TX"], "held out"),
    (["cuts", *HELD_OUT[1:], "--plan-sha", "SHA", "--out", "new.csv"], "only the check price"),
    ([*HELD_OUT[:3], "WI", "--plan-sha", "SHA", "--out", "new.csv"], "not held-out states: WI"),
    ([*HELD_OUT, "--out", "new.csv"], "--plan-sha"),
    ([*HELD_OUT, "--plan-sha", "0" * 64, "--out", "new.csv"], "--plan-sha"),
    ([*HELD_OUT, "--plan-sha", "SHA"], "--out"),
    ([*HELD_OUT, "--plan-sha", "SHA", "--out", "old.csv"], "--out"),
    ([*HELD_OUT, "--plan-sha", "SHA", "--out", "new.csv"], "commit these files"),
])
def test_held_out_states_need_the_reviewed_plan(args, message, monkeypatch, capsys, tmp_path):
    def commit_now(strict):
        raise SystemExit("commit these files") if strict else AssertionError("not strict")

    monkeypatch.chdir(tmp_path)
    Path("plan.md").write_text("plan", encoding="utf-8")
    Path("old.csv").write_text("", encoding="utf-8")
    monkeypatch.setattr(tc, "PLAN", Path("plan.md"))
    monkeypatch.setattr(tc, "commit_now", commit_now)
    monkeypatch.setattr(tc, "heldout_states", lambda: ["TX"])
    monkeypatch.setattr(tc, "load", lambda abbr: pytest.fail("a held-out state was read"))
    with pytest.raises(SystemExit) as stop:
        tc.main([tc.plan_sha() if a == "SHA" else a for a in args])
    assert message in f"{stop.value} {capsys.readouterr().err}"


def test_a_map_of_even_density_stays_as_it_is(squares):
    at, stretch = tc.equal_density_map(squares, np.full(squares.n, 50.0), n=64, steps=10)
    assert np.abs(at - squares.xy_km).max() < 0.05
    assert stretch == pytest.approx(1, abs=0.05)


def test_a_dense_disc_grows_until_its_density_is_even(squares):
    away = np.hypot(*(squares.xy_km - 9.5).T)
    squares.pop = np.where(away < 5, 150.0, 30.0)
    at, _ = tc.equal_density_map(squares, squares.pop, n=192, steps=40)
    middle = at[away < 5].mean(axis=0)
    grown = np.hypot(*(at - middle).T)[away < 5].mean() / away[away < 5].mean()
    assert grown == pytest.approx(np.sqrt(150 / squares.pop.mean()), rel=0.01)
