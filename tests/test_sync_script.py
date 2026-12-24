"""Tests for scripts/sync_from_research.py against a small fake SegmentAnyMesh checkout.

Every test copies the script into a temporary repository and runs it there as a separate process, so the real site/,
redistricting/ and docs/ are never written. Needs git; no network and no browser.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REAL = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_from_research", REAL / "scripts/sync_from_research.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
MIB = 1024 * 1024
META = '<meta charset="utf-8">'
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}

FAIR_PAGE = f"""<!doctype html><html><head>{META}<title>fair</title></head><body><script>
/*ENGINE*/
async function boot(abbr) {{
  await fetch("data/us_sizefn.json"); await fetch(`data/${{abbr}}.json`);
  await fetch("data/national.json"); await fetch("data/us.json");
}}
{chr(10).join(old for old, _ in script.FAIR_LINES_SAFE)}
</script></body></html>
"""
ENGINE = 'const Engine = { version: 7, html: "<script>x</script>" };\n'
DRAW_PAGE = f"""<!doctype html><html><head>{META}<title>draw</title></head><body><script>
fetch('regions/' + q + '.json'); fetch('../redistricting_toy/data/' + q + '.json'); fetch('layers/' + q + '.json');
{chr(10).join(old for old, _ in script.DRAW_SAFE)}
</script></body></html>
"""
REGIONS_PAGE = f"<!doctype html><html><head>{META}<title>regions</title></head><body>caf\u00e9</body></html>\n"


def write(root: Path, files: dict):
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode())


def git(src: Path, *args) -> str:
    r = subprocess.run(["git", "-C", str(src), *args], env=GIT_ENV, capture_output=True, text=True, check=True)
    return r.stdout.strip()


def snapshot(root: Path) -> dict:
    """Relative path -> (sha256, mtime) of every file, leaving out git's own bookkeeping."""
    return {str(p.relative_to(root)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts}


def contents(root: Path) -> dict:
    return {name: digest for name, (digest, _) in snapshot(root).items()}


@pytest.fixture
def upstream(tmp_path):
    """A minimal SegmentAnyMesh checkout with one commit."""
    src = tmp_path / "SegmentAnyMesh"
    toy, draw = "research/redistricting_toy", "research/redistricting_draw"
    write(src, {
        f"{toy}/page.html": FAIR_PAGE,
        f"{toy}/engine/engine.js": ENGINE,
        f"{toy}/data/PA.json": '{"abbr":"PA"}',
        f"{toy}/data/us.json": '{"states":{}}',
        f"{toy}/data/notes.txt": "not JSON, not copied",
        f"{draw}/draw.html": DRAW_PAGE,
        f"{draw}/layers/PA.json": '{"layer":1}',
        f"{draw}/regions/PA.json": '{"region":1}',
        "research/redistricting_regions/regions.html": REGIONS_PAGE,
        "redistricting/__init__.py": "VERSION = 1\n",
        "redistricting/cli.py": "print('cli')\n",
        "tests/test_redistricting.py": "def test_ok():\n    pass\n",
        "docs/REDISTRICTING.md": "# Method\n",
        "unrelated/secret.txt": "must not be copied\n",
    })
    git(src, "init", "-q")
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "one")
    return src


@pytest.fixture
def repo(tmp_path):
    """A repository with the real script, some stale managed files and some files the sync does not manage."""
    root = tmp_path / "redistricting-copy"
    write(root, {
        "site/data/ZZ.json": "stale", "site/data/layers/ZZ.json": "stale", "site/data/regions/ZZ.json": "stale",
        "redistricting/old_module.py": "stale", "site/draw/index.html": "old page",
        "site/index.html": "landing", "site/skin.css": "css", "README.md": "readme",
        "tests/test_other.py": "other", "docs/OTHER.md": "other", "scripts/other.py": "other",
    })
    shutil.copy(REAL / "scripts/sync_from_research.py", root / "scripts/sync_from_research.py")
    return root


UNMANAGED = ("site/index.html", "site/skin.css", "README.md", "tests/test_other.py", "docs/OTHER.md",
             "scripts/other.py", "scripts/sync_from_research.py")
SYNCED = {"site/fair-lines/index.html", "site/draw/index.html", "site/regions/index.html",
          "site/data/PA.json", "site/data/us.json", "site/data/layers/PA.json", "site/data/regions/PA.json",
          "redistricting/__init__.py", "redistricting/cli.py", "tests/test_redistricting.py", "docs/METHOD.md",
          "site/SYNC.json"}


def sync(repo: Path, *args):
    return subprocess.run([sys.executable, str(repo / "scripts/sync_from_research.py"), *map(str, args)],
                          env=GIT_ENV, capture_output=True, text=True, cwd=repo.parent)


def counts(out: str) -> dict:
    return {k: int(v) for k, v in re.findall(r"^(added|changed|removed|unchanged): (\d+)$", out, re.M)}


def replace_in(path: Path, old: str, new: str):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


# ------------------------------------------------------------------ a normal run

def test_result_is_the_managed_files_plus_the_untouched_rest(repo, upstream):
    before = contents(repo)
    r = sync(repo, upstream)
    assert r.returncode == 0, r.stderr
    after = contents(repo)
    assert set(after) == SYNCED | set(UNMANAGED)  # the five stale files are gone, notes.txt and secret.txt never arrive
    assert all(after[f] == before[f] for f in UNMANAGED)
    assert counts(r.stdout) == {"added": 11, "changed": 1, "removed": 4, "unchanged": 0}


def test_copied_files_are_verbatim(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    for src, dst in {"research/redistricting_toy/data/PA.json": "site/data/PA.json",
                     "research/redistricting_draw/layers/PA.json": "site/data/layers/PA.json",
                     "research/redistricting_draw/regions/PA.json": "site/data/regions/PA.json",
                     "redistricting/cli.py": "redistricting/cli.py",
                     "tests/test_redistricting.py": "tests/test_redistricting.py",
                     "docs/REDISTRICTING.md": "docs/METHOD.md"}.items():
        assert (repo / dst).read_bytes() == (upstream / src).read_bytes(), dst


def test_second_run_changes_nothing(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    first = snapshot(repo)
    r = sync(repo, upstream)
    assert r.returncode == 0
    assert counts(r.stdout) == {"added": 0, "changed": 0, "removed": 0, "unchanged": len(SYNCED)}
    assert snapshot(repo) == first  # same bytes and same modification times: nothing was rewritten


def test_dry_run_writes_nothing_and_predicts_the_real_run(repo, upstream):
    before = snapshot(repo)
    dry = sync(repo, upstream, "--dry-run")
    assert dry.returncode == 0 and dry.stdout.startswith("[dry run]")
    assert snapshot(repo) == before
    real = sync(repo, upstream)
    assert dry.stdout.replace("[dry run] ", "") == real.stdout


def test_source_checkout_is_only_read(repo, upstream):
    before, head = snapshot(upstream), git(upstream, "rev-parse", "HEAD")
    assert sync(repo, upstream).returncode == 0
    assert snapshot(upstream) == before
    assert git(upstream, "rev-parse", "HEAD") == head and git(upstream, "status", "--porcelain") == ""


def test_upstream_edit_and_deletion_are_mirrored(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    (upstream / "research/redistricting_toy/data/PA.json").write_text('{"abbr":"PA","n":2}')
    (upstream / "research/redistricting_draw/layers/PA.json").rename(upstream / "research/redistricting_draw/layers/OH.json")
    r = sync(repo, upstream)
    assert counts(r.stdout) == {"added": 1, "changed": 2, "removed": 1, "unchanged": len(SYNCED) - 3}  # changed: PA, SYNC
    assert (repo / "site/data/PA.json").read_text() == '{"abbr":"PA","n":2}'
    assert [p.name for p in (repo / "site/data/layers").iterdir()] == ["OH.json"]


def test_optional_regions_page_and_layers_may_be_absent(repo, upstream):
    shutil.rmtree(upstream / "research/redistricting_regions")
    shutil.rmtree(upstream / "research/redistricting_draw/layers")
    r = sync(repo, upstream)
    assert r.returncode == 0 and "regions.html not present" in r.stdout
    assert not (repo / "site/regions/index.html").exists()
    assert (repo / "site/data/layers/ZZ.json").read_text() == "stale"  # left alone, not emptied


# ------------------------------------------------------------------ rewritten pages

def test_fair_lines_page_is_inlined_and_routed_through_the_data_base(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    html = (repo / "site/fair-lines/index.html").read_text()
    assert "/*ENGINE*/" not in html and "version: 7" in html
    assert html.count("</script") == 2  # the data-base script and the page script; the engine's own one is escaped
    fetched = re.findall(r"fetch\(([^)]*)\)", html)
    assert fetched == ['__RD_DATA_BASE + "us_sizefn.json"', "`${__RD_DATA_BASE}${abbr}.json`",
                       '__RD_DATA_BASE + "national.json"', '__RD_DATA_BASE + "us.json"']
    assert html.index("var __RD_DATA_BASE") < html.index("fetch(")


def test_draw_page_reads_the_one_shared_data_folder(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    html = (repo / "site/draw/index.html").read_text()
    assert re.findall(r"fetch\((.*?) \+ q", html) == ["__RD_DATA_BASE + 'regions/'", "__RD_DATA_BASE",
                                                      "__RD_DATA_BASE + 'layers/'"]
    assert html.index("var __RD_DATA_BASE") < html.index("fetch(")


def test_pages_escape_data_text_and_never_read_the_data_base_from_the_url(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    fair, draw = ((repo / f"site/{n}/index.html").read_text() for n in ("fair-lines", "draw"))
    for html in (fair, draw):
        assert "const esc = " in html and 'get("data-base")' not in html
        assert 'window.REDISTRICTING_DATA_BASE||"../data/"' in html
    assert "esc(cty0.name)" in fair and "esc(cty.name)" in fair and "esc(S.us.states[S.data.abbr].name)" in fair
    assert "esc(S.ctyName[s.c])" in draw and "esc(el.label)" in draw and "esc(data.elections[k].label)" in draw
    assert "qs.get('state')" not in draw and "q = code('state'), qr = code('region')" in draw


@pytest.mark.parametrize("page, old", [("redistricting_toy/page.html", o) for o, _ in script.FAIR_LINES_SAFE]
                         + [("redistricting_draw/draw.html", o) for o, _ in script.DRAW_SAFE])
def test_a_changed_line_that_needs_escaping_aborts(repo, upstream, page, old):
    replace_in(upstream / "research" / page, old, "/* gone */")
    r = sync(repo, upstream)
    assert r.returncode != 0 and "update sync script" in r.stderr
    assert not (repo / "site/SYNC.json").exists()


def test_regions_page_only_gains_an_icon(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    icon = '<link rel="icon" href="data:,">'
    assert (repo / "site/regions/index.html").read_text().replace(icon, "", 1) == REGIONS_PAGE


def _unroute(html: str, routes) -> str:
    for upstream_text, routed in routes:
        assert html.count(routed) == 1, routed
        html = html.replace(routed, upstream_text)
    return html


def test_shipped_pages_are_reproduced_byte_for_byte(repo, upstream):
    """Undo the documented rewriting of the pages shipped in this repository, sync the result, and get them back."""
    shipped = {n: (REAL / f"site/{n}/index.html").read_bytes().decode() for n in ("fair-lines", "draw", "regions")}
    config = re.search(re.escape(META) + r'(<link rel="icon"[^>]*><script>/\* data base:.*?</script>)',
                       shipped["fair-lines"], re.S).group(1)
    fair = _unroute(shipped["fair-lines"].replace(config, "", 1), [
        ('fetch("data/us_sizefn.json")', 'fetch(__RD_DATA_BASE + "us_sizefn.json")'),
        ("fetch(`data/${abbr}.json`)", "fetch(`${__RD_DATA_BASE}${abbr}.json`)"),
        ('fetch("data/national.json")', 'fetch(__RD_DATA_BASE + "national.json")'),
        ('fetch("data/us.json")', 'fetch(__RD_DATA_BASE + "us.json")'), *script.FAIR_LINES_SAFE])
    draw = _unroute(shipped["draw"].replace(config, "", 1), [
        ("fetch('regions/' + ", "fetch(__RD_DATA_BASE + 'regions/' + "),
        ("fetch('layers/' + ", "fetch(__RD_DATA_BASE + 'layers/' + "),
        ("fetch('../redistricting_toy/data/' + ", "fetch(__RD_DATA_BASE + "), *script.DRAW_SAFE])
    regions = shipped["regions"].replace('<link rel="icon" href="data:,">', "", 1)
    i = fair.rindex("<script>") + len("<script>")  # any piece of the page script can play the engine
    research = upstream / "research"
    write(research, {"redistricting_toy/page.html": fair[:i] + "/*ENGINE*/" + fair[i + 5000:],
                     "redistricting_toy/engine/engine.js": fair[i:i + 5000].replace("<\\/script", "</script"),
                     "redistricting_draw/draw.html": draw, "redistricting_regions/regions.html": regions})
    r = sync(repo, upstream)
    assert r.returncode == 0, r.stderr
    for name, html in shipped.items():
        assert (repo / f"site/{name}/index.html").read_bytes() == html.encode(), name


# ------------------------------------------------------------------ refusing bad input

@pytest.mark.parametrize("old", ['fetch("data/us_sizefn.json")', "fetch(`data/${abbr}.json`)",
                                 'fetch("data/national.json")', 'fetch("data/us.json")'])
@pytest.mark.parametrize("how", ["renamed", "duplicated"])
def test_changed_fair_lines_fetch_aborts_before_any_write(repo, upstream, old, how):
    new = old.replace("fetch(", "load(") if how == "renamed" else old + "; " + old
    replace_in(upstream / "research/redistricting_toy/page.html", old, new)
    before = snapshot(repo)
    r = sync(repo, upstream)
    assert r.returncode != 0 and "update sync script" in r.stderr
    assert snapshot(repo) == before


@pytest.mark.parametrize("old", ["fetch('regions/' + ", "fetch('../redistricting_toy/data/' + ", "fetch('layers/' + "])
def test_changed_draw_fetch_aborts_and_leaves_the_draw_page(repo, upstream, old):
    replace_in(upstream / "research/redistricting_draw/draw.html", old, old.replace("fetch(", "load("))
    r = sync(repo, upstream)
    assert r.returncode != 0 and "update sync script" in r.stderr
    assert (repo / "site/draw/index.html").read_text() == "old page"
    assert not (repo / "site/SYNC.json").exists()  # the new source commit is not claimed


@pytest.mark.parametrize("missing", ["research/redistricting_toy/page.html", "research/redistricting_toy/engine/engine.js",
                                     "research/redistricting_draw/draw.html"])
def test_missing_page_source_is_named_and_nothing_is_written(repo, upstream, missing):
    (upstream / missing).unlink()
    before = snapshot(repo)
    r = sync(repo, upstream)
    assert r.returncode != 0 and str(upstream / missing) in r.stderr
    assert snapshot(repo) == before


@pytest.mark.parametrize("args", [(), ("a", "b")])
def test_wrong_number_of_sources_prints_usage(repo, args):
    before = snapshot(repo)
    r = sync(repo, *args)
    assert r.returncode != 0 and "usage:" in r.stderr
    assert snapshot(repo) == before


def test_size_limit_is_fifty_mebibytes(repo, upstream):
    big = upstream / "research/redistricting_toy/data/big.json"
    with big.open("wb") as f:
        f.truncate(50 * MIB)
    assert sync(repo, upstream).returncode == 0
    assert (repo / "site/data/big.json").stat().st_size == 50 * MIB
    big.rename(big.with_name("bigger.json"))
    with big.with_name("bigger.json").open("r+b") as f:
        f.truncate(50 * MIB + 1)
    r = sync(repo, upstream)
    assert r.returncode != 0 and "bigger.json" in r.stderr and "50 MB" in r.stderr
    assert not (repo / "site/data/bigger.json").exists()


# ------------------------------------------------------------------ SYNC.json

def test_sync_json_records_the_source_commit_and_no_time(repo, upstream):
    assert sync(repo, upstream).returncode == 0
    meta = json.loads((repo / "site/SYNC.json").read_text())
    assert meta == {"source_repo": "SegmentAnyMesh", "commit": git(upstream, "rev-parse", "HEAD"),
                    "source_paths_dirty": False}


@pytest.mark.parametrize("path, dirty", [
    ("redistricting/cli.py", True), ("research/redistricting_toy/data/OH.json", True),
    ("research/redistricting_draw/draw.html", True), ("research/redistricting_regions/regions.html", True),
    ("tests/test_redistricting.py", True), ("docs/REDISTRICTING.md", True),
    ("unrelated/secret.txt", False), ("unrelated/new.txt", False)])
def test_sync_json_flags_uncommitted_changes_only_in_synced_paths(repo, upstream, path, dirty):
    with (upstream / path).open("a") as f:
        f.write("\n")
    r = sync(repo, upstream)
    assert json.loads((repo / "site/SYNC.json").read_text())["source_paths_dirty"] is dirty
    assert ("(dirty source paths)" in r.stdout) is dirty
