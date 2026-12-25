"""Check the stored solver maps, the loader and the numbers that ``docs/STAPLE.md`` quotes."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from mapstaple.data import load, solver_maps_from_runs  # noqa: E402

STORED = sorted(p.name[:2] for p in (REPO / "data" / "staple").glob("*.solver.json"))
RESULTS = json.loads((REPO / "docs" / "staple" / "summary.json").read_text(encoding="utf-8"))
DOC = re.sub(r"\s+", " ", (REPO / "docs" / "STAPLE.md").read_text(encoding="utf-8")).replace("**", "")


def site(st):
    return json.loads((REPO / "site" / "data" / f"{st}.json").read_text(encoding="utf-8"))


# --- stored solver maps --------------------------------------------------------------------------------------------

def test_every_state_with_two_or_more_districts_has_solver_maps():
    states = [json.loads(p.read_text(encoding="utf-8")) for p in (REPO / "site" / "data").glob("??.json")]
    assert STORED == sorted(d["abbr"] for d in states if (d.get("seats") or 0) > 1)


# These maps were drawn on the triangulation of block-group centres (`edges`), and this test counts on that list.
# On real borders 168 of the 264 maps have a district in more than one piece: see docs/STAPLE.md.
@pytest.mark.parametrize("st", STORED)
def test_stored_solver_maps_are_whole_balanced_and_connected_on_the_triangulation(st):
    d = site(st)
    n, k, pop = d["n"], d["seats"], np.asarray(d["pop"], float)
    a, b = np.asarray(d["edges"]).reshape(-1, 2).T
    maps = json.loads((REPO / "data" / "staple" / f"{st}.solver.json").read_text(encoding="utf-8"))["maps"]
    assert len(maps) == 6
    for name, lab in maps.items():
        lab = np.asarray(lab)
        assert len(lab) == n, name
        assert set(lab.tolist()) == set(range(k)), name
        people = np.bincount(lab, pop, k)
        assert np.abs(people / people.mean() - 1).max() < 0.005, name
        same = lab[a] == lab[b]
        graph = coo_matrix((np.ones(same.sum()), (a[same], b[same])), (n, n))
        assert connected_components(graph, directed=False)[0] == k, name


# --- loader --------------------------------------------------------------------------------------------------------

@pytest.fixture
def tiny(tmp_path):
    """A made-up state with 4 units and 2 districts, laid out as the loader expects."""
    root = tmp_path / "site" / "data"

    def put(name, obj):
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj), encoding="utf-8")

    put("ZZ.json", {"n": 4, "seats": 2, "pop": [1, 2, 3, 4], "x": [0, 1, 0, 1], "y": [0, 0, 1, 1], "outline": [],
                    "current": [0, 1, 0, 1], "current_meta": {"label": "2025 map"}})
    put("ensembles/maps/ZZ.census.json", {"typical": [0, 0, 1, 1], "final": [[1, 1, 0, 0], [0, 1, 1, 1]]})
    put("sci/districts/ZZ.zcta.census.json", {"labels": [0, 0, 0, 1], "cut_edges": 5, "cut_cap": 5})
    put("graphs/ZZ.json", {"edges": [[0, 1], [2, 3]], "water_links": [[1, 3]]})
    solver = tmp_path / "ZZ.solver.json"
    solver.write_text(json.dumps({"maps": {"compact seed 1": [1, 0, 1, 0]}}), encoding="utf-8")
    return lambda: load("ZZ", tmp_path, solver), put


def test_load_reads_every_kind_of_map_and_keeps_the_enacted_map_out(tiny):
    S = tiny[0]()
    assert [(r.name, r.family) for r in S.raters] == [
        ("plain ReCom typical", "plain ReCom"), ("plain ReCom final 1", "plain ReCom"),
        ("plain ReCom final 2", "plain ReCom"), ("social ties (ZIP)", "social ties"),
        ("compact seed 1", "mesh solver")]
    assert S.official_label == "2025 map" and S.official.tolist() == [0, 1, 0, 1]
    assert not any(np.array_equal(r.labels, S.official) for r in S.raters)
    assert S.edges.tolist() == [[0, 1], [2, 3], [1, 3]]


def test_load_drops_a_social_ties_map_over_its_own_cap(tiny):
    read, put = tiny
    put("sci/districts/ZZ.zcta.census.json", {"labels": [0, 0, 0, 1], "cut_edges": 6, "cut_cap": 5})
    assert "social ties" not in {r.family for r in read().raters}


def test_load_drops_a_map_with_the_wrong_number_of_units(tiny):
    read, put = tiny
    put("sci/districts/ZZ.zcta.census.json", {"labels": [0, 0, 1], "cut_edges": 1, "cut_cap": 5})
    assert "social ties" not in {r.family for r in read().raters}


def test_solver_maps_follow_the_site_order_and_refuse_gaps(tmp_path):
    rows = [["01", "001", "000100", "1"], ["02", "001", "000100", "1"], ["01", "001", "000100", "2"]]
    run = tmp_path / "assignment.csv"
    run.write_text("GEOID,district\n010010001002,1\n010010001001,2\n", encoding="utf-8")
    assert solver_maps_from_runs("AL", "01", rows, {"a": run}) == {"a": [1, 0]}
    run.write_text("GEOID,district\n010010001002,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="1 units missing"):
        solver_maps_from_runs("AL", "01", rows, {"a": run})


# --- numbers quoted in the document --------------------------------------------------------------------------------

def quoted(pattern):
    m = re.search(pattern, DOC)
    assert m, f"docs/STAPLE.md no longer has a sentence like: {pattern}"
    return [float(g) for g in m.groups()]


def test_document_quotes_the_stored_core_sizes():
    F, core = RESULTS["featured"], RESULTS["national"]["core_vote"]
    got = quoted(r"\(PA (\d+)%, NC (\d+)%, TX (\d+)%, WI (\d+)%\)")
    assert got == pytest.approx([100 * F[s]["core_pop_vote"] for s in ("PA", "NC", "TX", "WI")], abs=0.51)
    got = quoted(r"states the median is (\d+)% \(from (\d+)% in IL to (\d+)% in HI\)")
    assert got == pytest.approx([100 * np.median(list(core.values())), 100 * core["IL"], 100 * core["HI"]], abs=0.51)
    assert min(core, key=core.get) == "IL" and max(core, key=core.get) == "HI"


def test_document_quotes_the_stored_scores_of_the_enacted_maps():
    F = RESULTS["featured"]
    for st, pattern in {"NC": r"North Carolina's 2025 map \((0\.\d+)\)", "TX": r"Texas's 2025 map \((0\.\d+)\)",
                        "PA": r"Pennsylvania's court map \((0\.\d+)\)",
                        "WI": r"Wisconsin's court-selected map \((0\.\d+)\)"}.items():
        assert quoted(pattern) == pytest.approx([F[st]["enacted"]["support"]], abs=0.0051), st
    assert F["NC"]["enacted_support_rank"] == F["TX"]["enacted_support_rank"] == 0


def test_document_quotes_the_stored_share_of_states_where_the_enacted_map_is_lowest():
    below = 0
    for scores in RESULTS["national"]["support"].values():
        methods = [v for m, v in scores.items() if m != "enacted" and v is not None]
        below += scores["enacted"] < min(methods)
    assert quoted(r"in (\d+) of (\d+) states it is below every") == [below, len(RESULTS["national"]["support"])]


def test_document_quotes_the_stored_log_likelihoods():
    cal = [f["calibration"] for f in RESULTS["featured"].values()]
    vote, raw = [c["vote_ll"] for c in cal], [c["staple_ll"][0] for c in cal]
    got = quoted(r"\(vote (-[\d.]+) to (-[\d.]+) vs STAPLE (-[\d.]+) to (-[\d.]+)")
    assert got == pytest.approx([max(vote), min(vote), max(raw), min(raw)], abs=0.0051)
    assert all(v > r for v, r in zip(vote, raw))
