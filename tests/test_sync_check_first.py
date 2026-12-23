"""scripts/sync_from_research.py refuses bad input before it changes anything.

Runs a copy of the script in a temporary repository against a small fake SegmentAnyMesh checkout; needs git only.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REAL = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
       **{f"GIT_{who}_{k}": v for who in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@example.com"))}}
META = '<meta charset="utf-8">'
UPSTREAM = {
    "research/redistricting_toy/page.html": META + '<script>/*ENGINE*/ fetch("data/us_sizefn.json"); '
                                            'fetch(`data/${abbr}.json`); fetch("data/national.json"); fetch("data/us.json")</script>',
    "research/redistricting_toy/engine/engine.js": "engine",
    "research/redistricting_toy/data/PA.json": "1",
    "research/redistricting_draw/draw.html": META + "<script>fetch('regions/' + q); fetch('../redistricting_toy/data/' + q); "
                                             "fetch('layers/' + q)</script>",
    "research/redistricting_draw/layers/PA.json": "1",
    "research/redistricting_draw/regions/PA.json": "1",
    "research/redistricting_regions/regions.html": META,
    "redistricting/cli.py": "1",
}


def files(root: Path) -> dict:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def synced(tmp_path):
    """(repository after one good sync, its upstream with newer data waiting, a function that syncs again)."""
    src, repo = tmp_path / "upstream", tmp_path / "repo"
    for name, text in UPSTREAM.items():
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_text(text)
    env = {**ENV, "GIT_CEILING_DIRECTORIES": str(tmp_path)}
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "one"]):
        subprocess.run(["git", "-C", str(src), *args], env=env, check=True)
    (repo / "scripts").mkdir(parents=True)
    shutil.copy(REAL / "scripts/sync_from_research.py", repo / "scripts")

    def sync():
        return subprocess.run([sys.executable, str(repo / "scripts/sync_from_research.py"), str(src)], env=env,
                              capture_output=True, text=True)

    first = sync()
    assert first.returncode == 0, first.stderr
    (src / "research/redistricting_toy/data/PA.json").write_text("2")
    return repo, src, sync


def edit(path: Path, old: str, new: str):
    assert old in path.read_text()
    path.write_text(path.read_text().replace(old, new))


def oversize(path: Path):
    with path.open("wb") as f:
        f.truncate(50 * 1024 * 1024 + 1)


BAD = {
    "draw page fetch string changed": (
        lambda s: edit(s / "research/redistricting_draw/draw.html", "fetch('layers/'", "load('layers/'"), "update sync script"),
    "regions page without a charset tag": (
        lambda s: (s / "research/redistricting_regions/regions.html").write_text("<p>"), "update sync script"),
    "one file over the size limit": (
        lambda s: oversize(s / "research/redistricting_draw/layers/PA.json"), "refusing"),
    "data folder missing": (lambda s: shutil.rmtree(s / "research/redistricting_toy/data"), "refusing to empty"),
    "solver package missing": (lambda s: shutil.rmtree(s / "redistricting"), "refusing to empty"),
    "source commit unknown": (lambda s: shutil.rmtree(s / ".git"), "cannot read the git commit"),
}


@pytest.mark.parametrize("name", BAD)
def test_refused_sync_leaves_the_repository_as_it_was(synced, name):
    repo, src, sync = synced
    spoil, message = BAD[name]
    spoil(src)
    before = files(repo)
    r = sync()
    assert r.returncode != 0 and message in r.stderr
    assert files(repo) == before


def test_good_sync_still_goes_through_and_counts_each_file_once(synced):
    repo, src, sync = synced
    r = sync()
    assert r.returncode == 0, r.stderr
    assert (repo / "site/data/PA.json").read_text() == "2"
    assert json.loads((repo / "site/SYNC.json").read_text())["source_paths_dirty"] is True
    assert "added: 0\nchanged: 2\n" in r.stdout and "removed: 0\nunchanged: 6\n" in r.stdout
