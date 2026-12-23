"""load_units keeps the last file's text in memory; it must notice when that file changes."""
import os
from pathlib import Path

import pytest

from redistricting import data

HEADER = "STATEFP,COUNTYFP,TRACTCE,BLKGRPCE,POPULATION,LATITUDE,LONGITUDE\n"


def _write(path, pop):
    path.write_text(HEADER + f"10,001,040100,1,{pop},+39.1,-075.5\n")


@pytest.fixture(autouse=True)
def _empty_cache(monkeypatch):
    monkeypatch.setattr(data, "_TEXT_CACHE", {})


def test_rewritten_file_is_read_again(tmp_path):
    f = tmp_path / "pop.csv"
    _write(f, 5)
    assert data.load_units("DE", f).pop.tolist() == [5]
    _write(f, 1234)
    assert data.load_units("DE", f).pop.tolist() == [1234]


def test_rewritten_file_of_equal_size_is_read_again(tmp_path):
    f = tmp_path / "pop.csv"
    _write(f, 111)
    os.utime(f, (1, 1))
    assert data.load_units("DE", f).pop.tolist() == [111]
    _write(f, 222)
    os.utime(f, (2, 2))
    assert data.load_units("DE", f).pop.tolist() == [222]


def test_same_relative_name_in_another_directory_is_another_file(tmp_path, monkeypatch):
    for name, pop in (("a", 111), ("b", 222)):
        (tmp_path / name).mkdir()
        _write(tmp_path / name / "pop.csv", pop)
        os.utime(tmp_path / name / "pop.csv", (1, 1))
        monkeypatch.chdir(tmp_path / name)
        assert data.load_units("DE", "pop.csv").pop.tolist() == [pop]


def test_unchanged_file_is_read_once(tmp_path, monkeypatch):
    f = tmp_path / "pop.csv"
    _write(f, 5)
    reads = []
    real = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: reads.append(self) or real(self))
    data.load_units("DE", f)
    data.load_units("DE", f)
    assert reads == [f]
