"""State table, population reader, TopoJSON decoder and hash-pinned downloads (local server, no outside network)."""
import hashlib
import heapq
import http.client
import http.server
import io
import json
import math
import tarfile
import threading
import urllib.error
from pathlib import Path

import numpy as np
import pytest
import shapely

from redistricting import data
from redistricting.data import STATES, _fetch, _read_cenpop, decode_topojson, load_units, seats, state_by_abbr

SITE = Path(__file__).resolve().parents[1] / "site" / "data"
HEADER = "STATEFP,COUNTYFP,TRACTCE,BLKGRPCE,POPULATION,LATITUDE,LONGITUDE\n"


# ------------------------------------------------------------------ state table


def test_2020_seats_follow_from_the_2020_populations():
    """Huntington-Hill apportionment recomputed from the block-group populations that ship with the site."""
    pop = {s.abbr: sum(json.loads((SITE / f"{s.abbr}.json").read_text())["pop"]) for s in STATES}
    won = {a: 1 for a in pop}
    heap = [(-p / math.sqrt(2), a) for a, p in pop.items()]
    heapq.heapify(heap)
    for _ in range(435 - 50):
        _, a = heapq.heappop(heap)
        won[a] += 1
        heapq.heappush(heap, (-pop[a] / math.sqrt(won[a] * (won[a] + 1)), a))
    assert won == {s.abbr: seats(s) for s in STATES}


def test_known_seat_changes_between_the_two_censuses():
    change = {s.abbr: seats(s, 2020) - seats(s, 2010) for s in STATES if seats(s, 2020) != seats(s, 2010)}
    assert change == {"TX": 2, "CO": 1, "FL": 1, "MT": 1, "NC": 1, "OR": 1,
                      "CA": -1, "IL": -1, "MI": -1, "NY": -1, "OH": -1, "PA": -1, "WV": -1}


def test_state_codes_and_names_match_the_site_files():
    assert len({s.fips for s in STATES}) == len({s.abbr for s in STATES}) == len({s.name for s in STATES}) == 50
    for s in STATES:
        d = json.loads((SITE / f"{s.abbr}.json").read_text())
        assert (s.abbr, s.fips, s.name, s.seats_2020) == (d["abbr"], d["fips"], d["name"], d["seats"])


@pytest.mark.parametrize("key,abbr", [("PA", "PA"), ("pa", "PA"), (" pa ", "PA"), ("42", "PA"), ("1", "AL"), ("06", "CA"),
                                      ("Pennsylvania", "PA"), ("NEW HAMPSHIRE", "NH"), ("west virginia", "WV")])
def test_state_lookup(key, abbr):
    assert state_by_abbr(key).abbr == abbr


@pytest.mark.parametrize("key", ["", "ZZ", "03", "99", "Pennsylvani", "new"])
def test_unknown_state_is_named_in_the_error(key):
    with pytest.raises(KeyError, match="unknown state"):
        state_by_abbr(key)


def test_seats_only_for_tabulated_years():
    assert seats("tx") == seats(state_by_abbr("TX")) == 38 and seats("48", 2010) == 36
    with pytest.raises(ValueError, match="2010 and 2020"):
        seats("TX", 2000)


# ------------------------------------------------------------------ population file


def test_reader_restores_leading_zeros_and_keeps_file_order():
    txt = HEADER + "1,1,20100,2,5,32.5,-86.4\n01,003,000100,1,7,+30.5,-087.9\n1,1,20100,1,0,32.4,-86.5\n"
    u = _read_cenpop(txt, "01", "v")
    assert u.geoid.tolist() == ["010010201002", "010030001001", "010010201001"]
    assert all(len(g) == 12 and g.startswith(c) for g, c in zip(u.geoid, u.county))
    assert u.county.tolist() == ["01001", "01003", "01001"]
    assert u.pop.tolist() == [5, 7, 0] and u.pop.dtype == np.int64  # a unit without people is kept
    assert u.lat.tolist() == [32.5, 30.5, 32.4] and u.lon.tolist() == [-86.4, -87.9, -86.5]
    assert len(u) == 3 and u.vintage == "v"


def test_reader_finds_columns_by_name_and_skips_blank_lines():
    txt = (" longitude ,Population,EXTRA,blkgrpce,TRACTCE,countyfp,STATEFP,latitude\n"
           "-75.5,12,x,3,040100,001,10,39.1\n\n-75.6,13,y,4,040100,005,10,39.2\n")
    u = _read_cenpop(txt, "10", "v")
    assert u.geoid.tolist() == ["100010401003", "100050401004"] and u.pop.tolist() == [12, 13]
    assert u.lat.tolist() == [39.1, 39.2] and u.lon.tolist() == [-75.5, -75.6]


@pytest.mark.parametrize("gone", ["STATEFP", "TRACTCE", "POPULATION", "LONGITUDE"])
def test_reader_names_the_missing_column(gone):
    cols = HEADER.strip().split(",")
    i = cols.index(gone)
    row = ["10", "001", "040100", "1", "5", "39.1", "-75.5"]
    txt = ",".join(c for c in cols if c != gone) + "\n" + ",".join(v for j, v in enumerate(row) if j != i) + "\n"
    with pytest.raises(ValueError, match=gone):
        _read_cenpop(txt, "10", "v")


def test_reader_rejects_a_state_that_is_not_in_the_file():
    with pytest.raises(ValueError, match="FIPS 44"):
        _read_cenpop(HEADER + "10,001,040100,1,5,39.1,-75.5\n", "44", "v")


@pytest.mark.parametrize("name,vintage", [("CenPop2020_Mean_BG10.txt", "CenPop2020"), ("CenPop2010.txt", "CenPop2010"),
                                          ("my_units.csv", "my_units")])
def test_load_units_reads_a_local_file_with_byte_order_mark(tmp_path, name, vintage):
    f = tmp_path / name
    f.write_bytes(b"\xef\xbb\xbf" + (HEADER + "10,001,040100,1,5,+39.1,-075.5\r\n72,001,956300,1,9,+18.1,-066.7\r\n").encode())
    for path in (f, str(f)):
        u = load_units("Delaware", path)
        assert u.vintage == vintage and u.geoid.tolist() == ["100010401001"] and u.pop.tolist() == [5]


def test_load_units_rejects_other_years():
    with pytest.raises(ValueError, match="2010 and 2020"):
        load_units("DE", year=2000)


def test_repository_copy_is_checked_and_cached(tmp_path, monkeypatch):
    blob = (HEADER + "10,001,040100,1,5,39.1,-75.5\n").encode()
    src = tmp_path / "repo.txt"
    src.write_bytes(blob)
    monkeypatch.setenv("REDISTRICTING_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(data, "_TEXT_CACHE", {})
    monkeypatch.setattr(data, "CENPOP2020_REPO_PATH", src)
    monkeypatch.setattr(data, "CENPOP2020_SHA256", hashlib.sha256(blob).hexdigest())
    assert load_units("DE").vintage == "CenPop2020"
    copies = [p for p in (tmp_path / "cache").iterdir()]
    assert [p.read_bytes() for p in copies] == [blob]
    # a damaged cache entry is replaced, a damaged source is refused
    copies[0].write_bytes(b"damaged")
    monkeypatch.setattr(data, "_TEXT_CACHE", {})
    assert load_units("DE").pop.tolist() == [5] and copies[0].read_bytes() == blob
    copies[0].unlink()
    src.write_bytes(blob + b"x")
    with pytest.raises(RuntimeError, match="sha256 mismatch"):
        load_units("DE")
    assert list((tmp_path / "cache").iterdir()) == []


# ------------------------------------------------------------------ pinned downloads


class Server:
    def __init__(self, body):
        self.body, self.status, self.truncate, self.paths = body, 200, False, []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.paths.append(self.path)
                self.send_response(outer.status)
                self.send_header("Content-Length", str(len(outer.body) + (10 if outer.truncate else 0)))
                self.end_headers()
                self.wfile.write(outer.body)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, args=(0.02,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/file"


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    srv = Server(b"pinned bytes")
    yield srv
    srv.httpd.shutdown()
    srv.httpd.server_close()


@pytest.mark.parametrize("algo", ["sha256", "sha512"])
def test_fetch_stores_the_file_once(server, tmp_path, algo):
    dest = tmp_path / "f.bin"
    digest = hashlib.new(algo, server.body).hexdigest()
    assert _fetch(server.url, dest, algo, digest) == dest and dest.read_bytes() == server.body
    server.status = 500
    assert _fetch(server.url, dest, algo, digest) == dest  # served from the cache
    assert server.paths == ["/file"] and [p.name for p in tmp_path.iterdir()] == ["f.bin"]


def test_fetch_refuses_other_bytes(server, tmp_path):
    dest = tmp_path / "f.bin"
    with pytest.raises(RuntimeError, match="sha256 mismatch"):
        _fetch(server.url, dest, "sha256", hashlib.sha256(b"something else").hexdigest())
    assert list(tmp_path.iterdir()) == []


def test_fetch_replaces_a_damaged_cache_entry(server, tmp_path):
    dest = tmp_path / "f.bin"
    dest.write_bytes(server.body[:5])  # e.g. a copy that was cut off
    _fetch(server.url, dest, "sha256", hashlib.sha256(server.body).hexdigest())
    assert dest.read_bytes() == server.body and len(server.paths) == 1


@pytest.mark.parametrize("fault,error", [("cut off", http.client.IncompleteRead), ("http 503", urllib.error.HTTPError)])
def test_failed_download_leaves_nothing_behind(server, tmp_path, fault, error):
    digest = hashlib.sha256(server.body).hexdigest()
    server.truncate, server.status = fault == "cut off", 503 if fault == "http 503" else 200
    dest = tmp_path / "f.bin"
    with pytest.raises(error):
        _fetch(server.url, dest, "sha256", digest)
    assert list(tmp_path.iterdir()) == []


def test_interrupted_write_is_not_taken_for_the_file(server, tmp_path, monkeypatch):
    digest = hashlib.sha256(server.body).hexdigest()
    dest = tmp_path / "f.bin"
    real = Path.write_bytes

    def disk_full(self, blob):
        real(self, blob[:4])
        raise OSError("No space left on device")

    with monkeypatch.context() as m:
        m.setattr(Path, "write_bytes", disk_full)
        with pytest.raises(OSError, match="No space"):
            _fetch(server.url, dest, "sha256", digest)
    assert not dest.exists()
    assert _fetch(server.url, dest, "sha256", digest).read_bytes() == server.body


# ------------------------------------------------------------------ outlines


def _topology(quantized):
    """Two unit squares that share one arc, one of them with a triangular hole; plus a two-part shape and a point."""
    arcs = [[[1, 0], [1, 1]],                          # 0: shared side, upwards
            [[1, 1], [0, 1], [0, 0], [1, 0]],          # 1: rest of the left square
            [[1, 0], [2, 0], [2, 1], [1, 1]],          # 2: rest of the right square
            [[0.2, 0.2], [0.4, 0.2], [0.2, 0.4], [0.2, 0.2]],  # 3: hole
            [[5, 5], [6, 5], [6, 6], [5, 5]]]          # 4: an island
    topo = {"type": "Topology", "arcs": arcs, "objects": {"states": {"type": "GeometryCollection", "geometries": [
        {"type": "Polygon", "id": "01", "arcs": [[0, 1], [3]]},
        {"type": "MultiPolygon", "id": "02", "arcs": [[[2, ~0]], [[4]]]},
        {"type": "Point", "id": "03", "coordinates": [0, 0]},
    ]}}}
    if quantized:
        scale, shift = np.array([0.1, 0.2]), np.array([-7.0, 3.0])
        topo["transform"] = {"scale": scale.tolist(), "translate": shift.tolist()}
        steps = [np.rint((np.array(a) - shift) / scale).astype(int) for a in arcs]
        topo["arcs"] = [np.vstack([s[:1], np.diff(s, axis=0)]).tolist() for s in steps]
    return topo


@pytest.mark.parametrize("quantized", [False, True])
def test_topojson_shared_arcs_holes_and_parts(quantized):
    out = decode_topojson(_topology(quantized), "states")
    assert set(out) == {"01", "02"}  # the point is not an outline
    left, = [shapely.Polygon(p[0], p[1:]) for p in out["01"]]
    right, island = [shapely.Polygon(p[0], p[1:]) for p in out["02"]]
    assert all(r[0] == pytest.approx(r[-1]) for polys in out.values() for p in polys for r in p)
    steps = [np.hypot(*np.diff(np.array(r), axis=0).T) for polys in out.values() for p in polys for r in p]
    assert min(d.min() for d in steps) > 0.1  # the joint between two arcs is not repeated
    assert left.area == pytest.approx(1 - 0.02) and len(left.interiors) == 1
    assert right.area == pytest.approx(1) and island.area == pytest.approx(0.5)
    assert left.bounds == pytest.approx((0, 0, 1, 1)) and right.bounds == pytest.approx((1, 0, 2, 1))
    assert left.intersection(right).length == pytest.approx(1)  # neighbours share the arc exactly


def test_state_outline_comes_from_the_pinned_archive(server, tmp_path, monkeypatch):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        blob = json.dumps(_topology(True)).encode()
        info = tarfile.TarInfo("package/states-10m.json")
        info.size = len(blob)
        tf.addfile(info, io.BytesIO(blob))
    server.body = buf.getvalue()
    monkeypatch.setenv("REDISTRICTING_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(data, "_OUTLINES", None)
    monkeypatch.setattr(data, "US_ATLAS_URL", server.url)
    monkeypatch.setattr(data, "US_ATLAS_SHA512", hashlib.sha512(server.body).hexdigest())
    assert len(data.load_state_outline("Alabama")) == 1  # FIPS 01
    assert len(data.load_state_outline("AK")) == 2  # FIPS 02
    assert len(server.paths) == 1  # decoded once
    monkeypatch.setattr(data, "_OUTLINES", None)
    monkeypatch.setattr(data, "US_ATLAS_SHA512", hashlib.sha512(b"other").hexdigest())
    with pytest.raises(RuntimeError, match="sha512 mismatch"):
        data.load_state_outline("AL")
