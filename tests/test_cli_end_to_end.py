"""The command line from arguments to files, offline: a tiny --cenpop file and stubbed state outlines."""
import csv
import json
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from redistricting import cli, data
from redistricting.cli import main

ROOT = Path(__file__).resolve().parents[1]
BOXES = {"20": (-101.0, 38.0, -98.0, 40.0), "31": (-101.0, 40.0, -98.0, 42.0), "10": (-76.0, 38.5, -75.0, 39.8)}
SIZES = {"20": 240, "31": 200, "10": 60}


def _ring(w, s, e, n):
    return [(w, s), (e, s), (e, n), (w, n), (w, s)]


@pytest.fixture
def cenpop(tmp_path, monkeypatch):
    """A national-style file for Kansas, Nebraska and Delaware; any attempt to download fails the test."""
    rng = np.random.default_rng(7)
    lines = ["STATEFP,COUNTYFP,TRACTCE,BLKGRPCE,POPULATION,LATITUDE,LONGITUDE"]
    for fips, (w, s, e, n) in BOXES.items():
        for i in range(SIZES[fips]):
            x, y = rng.uniform(w + 0.05, e - 0.05), rng.uniform(s + 0.05, n - 0.05)
            county = 1 + 2 * int((x - w) // 1.0)
            lines.append(f"{fips},{county:03d},{i:06d},1,{rng.integers(300, 3000)},{y:+.6f},{x:+011.6f}")
    path = tmp_path / "CenPop2020_Mean_BG.txt"
    path.write_text("\ufeff" + "\r\n".join(lines) + "\r\n")

    def no_network(*args, **kwargs):
        raise AssertionError("the run tried to download something")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    monkeypatch.setenv("REDISTRICTING_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(data, "_TEXT_CACHE", {})
    monkeypatch.setattr(data, "_OUTLINES", {f: [[_ring(*b)]] for f, b in BOXES.items()})
    return path


def _rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def test_two_states_with_every_output(cenpop, tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["--state", "KS", "nebraska", "--cenpop", str(cenpop), "--out", str(out), "--fort14"]) == 0
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()) == sorted(
        [f"{a}/{f}" for a in ("KS", "NE") for f in ("assignment.csv", "districts.geojson", "stats.json", "map.png",
                                                    f"{a}_population.14")] + ["summary.csv", "all_states.png"])
    source = {r[0] + r[1] + r[2] + r[3]: int(r[4]) for r in csv.reader(cenpop.read_text("utf-8-sig").splitlines()[1:])}
    summary = {r["state"]: r for r in _rows(out / "summary.csv")}
    assert list(summary) == ["KS", "NE"]
    printed = capsys.readouterr().out.splitlines()
    assert [line[:3] for line in printed] == ["KS:", "NE:"]
    for abbr, fips, k in (("KS", "20", 4), ("NE", "31", 3)):  # seats after the 2020 Census
        rows = _rows(out / abbr / "assignment.csv")
        assert {r["GEOID"]: int(r["population"]) for r in rows} == {g: p for g, p in source.items() if g[:2] == fips}
        pops = Counter()
        for r in rows:
            pops[r["district"]] += int(r["population"])
        assert set(pops) == {str(d + 1) for d in range(k)}
        ideal = sum(pops.values()) / k
        worst = max(abs(p / ideal - 1) for p in pops.values()) * 100
        assert float(summary[abbr]["max_abs_deviation_pct"]) == pytest.approx(worst, abs=1e-9)
        assert (summary[abbr]["districts"], summary[abbr]["units"]) == (str(k), str(SIZES[fips]))
        assert summary[abbr]["all_contiguous"] == "True"
        assert json.loads((out / abbr / "stats.json").read_text())["population_vintage"] == "CenPop2020"


def test_options_reach_the_solver(cenpop, tmp_path):
    out = tmp_path / "out"
    base = ["--state", "20", "--cenpop", str(cenpop), "--no-render", "--out"]
    assert main(base + [str(out / "a"), "--districts", "7", "--seed", "3", "--init", "random"]) == 0
    s = json.loads((out / "a" / "KS" / "stats.json").read_text())
    assert (s["districts"], s["seed"], s["init"]) == (7, 3, "random") and len(s["districts_detail"]) == 7
    assert not list(out.rglob("*.png")) and not list(out.rglob("*.14"))


def test_every_option_is_passed_on(monkeypatch, tmp_path):
    seen = {}

    def record(state, **kwargs):
        seen.update(kwargs, state=state.abbr)
        raise RuntimeError("stop here")

    monkeypatch.setattr(cli, "generate_plan", record)
    with pytest.raises(RuntimeError, match="stop here"):
        main(["--state", "oh", "--out", str(tmp_path), "--cenpop", "f.txt", "--pop-year", "2010", "--seats-year", "2010",
              "--districts", "33", "--tolerance", "0.02", "--county-weight", "0.9", "--n-init", "4", "--seed", "8",
              "--init", "random", "--graph", "triangulation"])
    assert seen == {"state": "OH", "k": 33, "cenpop_path": "f.txt", "pop_year": 2010, "seats_year": 2010, "tol": 0.02,
                    "county_weight": 0.9, "n_init": 4, "seed": 8, "init": "random", "graph": "triangulation"}


def test_seats_year_changes_the_number_of_districts(cenpop, tmp_path, monkeypatch):
    # Units and outline of Kansas under Montana's code: 1 seat after 2010, 2 seats after 2020.
    text = cenpop.read_text("utf-8-sig").splitlines()
    montana = tmp_path / "mt.csv"
    montana.write_text("\n".join([text[0]] + ["30" + r[2:] for r in text[1:] if r.startswith("20,")]) + "\n")
    monkeypatch.setitem(data._OUTLINES, "30", data._OUTLINES["20"])
    for year, k in (("2010", 1), ("2020", 2)):
        assert main(["--state", "MT", "--cenpop", str(montana), "--no-render", "--seats-year", year,
                     "--out", str(tmp_path / year)]) == 0
        assert json.loads((tmp_path / year / "MT" / "stats.json").read_text())["districts"] == k


def test_two_runs_write_identical_plans(cenpop, tmp_path):
    for d in ("a", "b"):
        assert main(["--state", "KS", "--cenpop", str(cenpop), "--no-render", "--out", str(tmp_path / d)]) == 0
    for name in ("assignment.csv", "districts.geojson"):
        assert (tmp_path / "a" / "KS" / name).read_bytes() == (tmp_path / "b" / "KS" / name).read_bytes()


@pytest.mark.parametrize("args,word", [
    ([], "--state"),
    (["--state"], "--state"),
    (["--state", "KS", "--all"], "not allowed with"),
    (["--state", "KS", "--pop-year", "2000"], "--pop-year"),
    (["--state", "KS", "--seats-year", "2005"], "--seats-year"),
    (["--state", "KS", "--districts", "four"], "--districts"),
    (["--state", "KS", "--init", "best"], "--init"),
    (["--state", "KS", "--colour", "red"], "--colour"),
])
def test_wrong_arguments_stop_with_a_usage_message(args, word, capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stop:
        main(args)
    assert stop.value.code == 2
    err = capsys.readouterr().err
    assert "usage: redistricting" in err and word in err
    assert list(tmp_path.iterdir()) == []


def test_unusable_input_is_named(cenpop, tmp_path):
    base = ["--cenpop", str(cenpop), "--no-render", "--out", str(tmp_path / "out")]
    with pytest.raises(KeyError, match="Atlantis"):
        main(["--state", "Atlantis", *base])
    with pytest.raises(ValueError, match="FIPS 56"):  # Wyoming is not in the file
        main(["--state", "WY", *base])
    with pytest.raises(ValueError, match="k=500"):
        main(["--state", "KS", "--districts", "500", *base])
    with pytest.raises(FileNotFoundError):
        main(["--state", "KS", "--cenpop", str(tmp_path / "nope.txt"), "--no-render", "--out", str(tmp_path / "out")])


def test_module_entry_point():
    run = lambda *a: subprocess.run([sys.executable, "-m", "redistricting", *a], cwd=ROOT, capture_output=True, text=True)  # noqa: E731
    ok = run("--help")
    assert ok.returncode == 0 and "--cenpop" in ok.stdout
    bad = run()
    assert bad.returncode == 2 and "usage:" in bad.stderr and "Traceback" not in bad.stderr
