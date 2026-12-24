"""scripts/sync_from_research.py must not start a real sync when an option is mistyped."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REAL = Path(__file__).resolve().parents[1]
META = '<meta charset="utf-8">'


@pytest.fixture
def trees(tmp_path):
    """A small complete source folder and a repository copy whose one managed page is out of date."""
    src, repo = tmp_path / "upstream", tmp_path / "repo"
    for name, text in {
        "research/redistricting_toy/page.html": META + '/*ENGINE*/ fetch("data/us_sizefn.json") fetch(`data/${abbr}.json`) '
                                                       'fetch("data/national.json") fetch("data/us.json")',
        "research/redistricting_toy/engine/engine.js": "engine",
        "research/redistricting_toy/data/PA.json": "1",
        "research/redistricting_draw/draw.html": META + "fetch('regions/' + q) fetch('../redistricting_toy/data/' + q) "
                                                 "fetch('layers/' + q)",
        "redistricting/cli.py": "1",
    }.items():
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_text(text)
    (repo / "scripts").mkdir(parents=True)
    (repo / "site/draw").mkdir(parents=True)
    (repo / "site/draw/index.html").write_text("old page")
    shutil.copy(REAL / "scripts/sync_from_research.py", repo / "scripts")
    return src, repo


@pytest.mark.parametrize("option", ["--dryrun", "--dry_run", "--dry-run=true", "--help"])
@pytest.mark.parametrize("option_first", [True, False])
def test_unknown_option_is_refused_and_nothing_is_written(trees, option, option_first):
    src, repo = trees
    args = [option, str(src)] if option_first else [str(src), option]
    r = subprocess.run([sys.executable, str(repo / "scripts/sync_from_research.py"), *args], capture_output=True, text=True)
    assert r.returncode != 0
    assert f"unknown option {option}" in r.stderr and "usage:" in r.stderr
    assert sorted(str(p.relative_to(repo)) for p in repo.rglob("*") if p.is_file()) == [
        "scripts/sync_from_research.py", "site/draw/index.html"]
    assert (repo / "site/draw/index.html").read_text() == "old page"
