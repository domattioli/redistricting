"""The default 2020 population: repository copy first, else the hash-pinned census.gov file (no network here).

A local HTTP server stands in for census.gov and small files stand in for the two pinned ones.
"""
import hashlib
import http.server
import threading

import pytest

from redistricting import data

HEADER = "STATEFP,COUNTYFP,TRACTCE,BLKGRPCE,POPULATION,LATITUDE,LONGITUDE\r\n"
OFFICIAL = ("\ufeff" + HEADER + "10,001,040100,1,2456,+39.1,-075.5\r\n72,001,956300,1,99,+18.1,-066.7\r\n").encode()
REPO_COPY = (HEADER + "10,001,040100,1,1111,+39.1,-075.5\r\n").encode()


class Server:
    """Serves ``body`` at every path and counts requests; ``truncate`` promises more bytes than it sends."""

    def __init__(self):
        self.body, self.status, self.truncate, self.hits = OFFICIAL, 200, False, 0
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.hits += 1
                self.send_response(outer.status)
                self.send_header("Content-Length", str(len(outer.body) + (10 if outer.truncate else 0)))
                self.end_headers()
                self.wfile.write(outer.body)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, args=(0.02,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/CenPop2020_Mean_BG.txt"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def census(monkeypatch, tmp_path):
    srv = Server()
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("REDISTRICTING_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(data, "_TEXT_CACHE", {})
    monkeypatch.setattr(data, "CENPOP2020_REPO_PATH", tmp_path / "research" / "CenPop2020_Mean_BG.txt")
    monkeypatch.setattr(data, "CENPOP2020_SHA256", hashlib.sha256(REPO_COPY).hexdigest())
    monkeypatch.setattr(data, "CENPOP2020_CENSUS_URL", srv.url)
    monkeypatch.setattr(data, "CENPOP2020_CENSUS_SHA256", hashlib.sha256(OFFICIAL).hexdigest())
    yield srv
    srv.close()


def _files(tmp_path):
    cache = tmp_path / "cache"
    return sorted(p.name for p in cache.iterdir()) if cache.exists() else []


def test_missing_repository_copy_falls_back_to_census_download(census):
    u = data.load_units("DE")
    assert u.vintage == "CenPop2020" and u.pop.tolist() == [2456] and u.geoid.tolist() == ["100010401001"]
    assert census.hits == 1


def test_second_run_uses_the_cached_download(census, monkeypatch):
    data.load_units("DE")
    monkeypatch.setattr(data, "_TEXT_CACHE", {})  # a new process
    census.status = 500  # a further request would fail
    assert data.load_units("DE").pop.tolist() == [2456]
    assert census.hits == 1


def test_repository_copy_wins_over_the_download(census):
    data.CENPOP2020_REPO_PATH.parent.mkdir()
    data.CENPOP2020_REPO_PATH.write_bytes(REPO_COPY)
    assert data.load_units("DE").pop.tolist() == [1111]
    assert census.hits == 0


def test_wrong_repository_copy_is_an_error_not_a_silent_download(census):
    data.CENPOP2020_REPO_PATH.parent.mkdir()
    data.CENPOP2020_REPO_PATH.write_bytes(REPO_COPY + b"tampered")
    with pytest.raises(RuntimeError, match="sha256 mismatch"):
        data.load_units("DE")
    assert census.hits == 0


def test_download_with_wrong_hash_is_rejected_and_not_cached(census, tmp_path):
    census.body = OFFICIAL.replace(b"2456", b"2457")
    with pytest.raises(RuntimeError, match="sha256 mismatch"):
        data.load_units("DE")
    assert _files(tmp_path) == []


@pytest.mark.parametrize("fault", ["refused", "http_error", "cut_off"])
def test_offline_error_says_what_to_do(census, tmp_path, monkeypatch, fault):
    if fault == "refused":
        monkeypatch.setattr(data, "CENPOP2020_CENSUS_URL", "http://127.0.0.1:1/CenPop2020_Mean_BG.txt")
    elif fault == "http_error":
        census.status = 503
    else:
        census.truncate = True
    with pytest.raises(FileNotFoundError) as err:
        data.load_units("DE")
    msg = str(err.value)
    assert data.CENPOP2020_CENSUS_URL in msg and "--cenpop" in msg and "network" in msg
    assert str(tmp_path / "cache" / "CenPop2020_Mean_BG_census.txt") in msg  # where to save it by hand
    assert "build_cenpop2020.py" not in msg  # that script is not in this repository
    assert _files(tmp_path) == []


def test_real_pins_name_the_official_file():
    assert data.CENPOP2020_CENSUS_URL.startswith("https://www2.census.gov/")
    assert len(bytes.fromhex(data.CENPOP2020_CENSUS_SHA256)) == 32
    assert data.CENPOP2020_CENSUS_SHA256 != data.CENPOP2020_SHA256
