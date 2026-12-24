"""The independent recount (tests/recount.py) gives the known answer on small maps made by hand,
and the numbers printed in docs/METHOD.md on the stored maps.

The hand-made state has eight units in two rows and an island:

    0 1 2 3
    4 5 6 7      8 (island, joined to unit 3 by a water link)

Units 0, 1, 4, 5 are in county A, units 2, 3, 6, 7 and the island are in county B.
"""
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recount as rc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site" / "data"
BORDERS = [(0, 1), (1, 2), (2, 3), (4, 5), (5, 6), (6, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
MESH = BORDERS + [(0, 5), (1, 6), (2, 7), (3, 8)]  # the triangulation also has diagonals
POP = [100, 100, 100, 100, 100, 100, 100, 100, 0]


def write_state(folder, st="ZZ", pop=POP, borders=BORDERS, water=((3, 8),), mesh=MESH, seats=2, fips="99", votes=None):
    n = len(pop)
    votes = votes or {"d": list(range(n)), "r": [7] * n}
    (folder / "graphs").mkdir(exist_ok=True)
    (folder / f"{st}.json").write_text(json.dumps({
        "abbr": st, "n": n, "seats": seats, "pop": list(pop), "x": [i % 4 for i in range(n)], "y": [-(i // 4) for i in range(n)],
        "cty": [0, 0, 1, 1, 0, 0, 1, 1, 1][:n], "counties": [{"fips": fips + "001", "name": "A"}, {"fips": fips + "003", "name": "B"}],
        "edges": [i for e in mesh for i in e], "plan": [0] * n, "elections": {"e": votes}}))
    (folder / "graphs" / f"{st}.json").write_text(json.dumps({
        "abbr": st, "n": n, "edges": [i for e in borders for i in e], "border_km": [float(i + 1) for i in range(len(borders))],
        "water_links": [i for e in water for i in e]}))
    (folder / "shapes").mkdir(exist_ok=True)
    (folder / "shapes" / f"{st}.json").write_text(json.dumps({"abbr": st, "n": n, "area_km2": [2.0] * n, "outer_km": [10.0] * n}))


@pytest.fixture
def zz(tmp_path, monkeypatch):
    monkeypatch.delenv("RECOUNT_GRAPHS", raising=False)
    write_state(tmp_path)
    return lambda labels, **kw: rc.recount("ZZ", labels, data=tmp_path, **kw)


def test_a_good_map(zz):
    r = zz([0, 0, 1, 1, 0, 0, 1, 1, 1])
    assert r["people"] == [400, 400] and r["worst_deviation_pct"] == 0
    assert r["pieces"] == [1, 1] and r["all_in_one_piece"]
    assert r["counties_split"] == 0 and r["empty"] == [] and r["missed_units"] == 0
    # cut: 1-2 (2 km) and 5-6 (5 km) of ten borders; the triangulation adds 1-6 and has fourteen links
    assert r["links_cut_pct"] == pytest.approx(20) and r["border_cut_km"] == pytest.approx(7)
    assert r["mesh_links_cut_pct"] == pytest.approx(100 * 3 / 14)
    # every unit has 2 km2 and 10 km of outer border; 7 km more lie between the two districts
    assert r["polsby_popper"] == pytest.approx([4 * np.pi * 8 / 47 ** 2, 4 * np.pi * 10 / 57 ** 2])
    assert r["mean_polsby_popper"] == pytest.approx(np.mean(r["polsby_popper"]))


def test_an_empty_district_and_missing_shapes_have_no_compactness(zz, tmp_path):
    r = zz([0] * 9)
    assert r["polsby_popper"] == [pytest.approx(4 * np.pi * 18 / 90 ** 2), None]
    assert r["mean_polsby_popper"] == r["polsby_popper"][0]
    assert zz([None] + [1] * 8)["polsby_popper"][1] == pytest.approx(4 * np.pi * 16 / (80 + 1 + 7) ** 2)  # 0-1 and 0-4 are cut
    (tmp_path / "shapes" / "ZZ.json").unlink()
    assert zz([0] * 9)["polsby_popper"] is None and zz([0] * 9)["mean_polsby_popper"] is None


def test_a_diagonal_link_does_not_join_a_district(zz):
    # 0 and 5 touch only at a corner: the triangulation links them, the true borders do not
    r = zz([0, 1, 1, 1, 1, 0, 1, 1, 1])
    assert r["pieces"] == [2, 2]                    # unit 4 is cut off from the rest of district 1 as well
    assert r["in_one_piece"] == 0 and not r["all_in_one_piece"]
    assert [(p["district"], p["first_unit"]) for p in r["loose_pieces"]] == [(0, 5), (1, 4)]


def test_an_island_needs_its_water_link(zz):
    assert zz([0, 0, 1, 1, 0, 0, 1, 1, 1])["pieces"] == [1, 1]
    r = zz([0, 0, 1, 1, 0, 0, 1, 1, 0])             # the island belongs to the district on the other side
    assert r["pieces"] == [2, 1]
    assert r["loose_pieces"] == [{"district": 0, "first_unit": 8, "units": 1, "people": 0}]
    assert r["people"] == [400, 400]


def test_worst_deviation_is_the_largest_miss_either_way(zz):
    r = zz([0, 1, 1, 1, 1, 1, 1, 1, 1])             # 100 and 700 people, equal share 400
    assert r["deviation_pct"] == pytest.approx([-75, 75]) and r["worst_deviation_pct"] == pytest.approx(75)
    r = zz([0, 0, 0, 1, 0, 0, 2, 2, 1], k=4)        # share 200: 500, 100, 200, 0 people
    assert r["worst_deviation_pct"] == pytest.approx(150) and r["worst_district"] == 0


def test_counties_split_only_counts_places_with_people(zz):
    assert zz([0, 0, 0, 1, 0, 0, 1, 1, 1])["split_counties"] == ["B"]
    r = zz([0, 0, 1, 1, 0, 0, 1, 1, 0])             # only the island without people is on the other side
    assert r["counties_split"] == 0
    r = zz([0, 1, 1, 2, 0, 1, 0, 2, 2], k=3)        # A is in 0 and 1; B is in 0, 1 and 2
    assert r["counties_split"] == 2 and r["county_splits_extra"] == 3


def test_empty_districts_and_missed_units_are_reported(zz):
    r = zz([0, 0, None, 0, 0, 0, -1, 0, 1], k=3)
    assert r["empty"] == [2] and r["unpeopled"] == [1]
    assert r["missed_units"] == 2 and r["missed_people"] == 200
    assert r["pieces"] == [2, 1, 0] and not r["all_in_one_piece"]
    assert r["equal_share"] == pytest.approx(800 / 3)   # the missing people still count in the equal share


def test_numbering_from_one(zz):
    a, b = zz([0, 0, 1, 1, 0, 0, 1, 1, 1]), zz([1, 1, 2, 2, 1, 1, 2, 2, 2], first=1)
    assert a["people"] == b["people"] and b["worst_district"] == 1
    with pytest.raises(ValueError, match="out of range"):
        zz([1, 1, 2, 2, 1, 1, 2, 2, 2])
    with pytest.raises(ValueError, match="8 district numbers for 9 units"):
        zz([0] * 8)


def test_components_of_a_long_chain_and_a_shuffled_ring():
    n = 5000
    chain = np.column_stack([np.arange(n - 1), np.arange(1, n)])
    assert not rc.components(n, chain).any()
    order = np.random.default_rng(3).permutation(n)
    ring = np.column_stack([order, np.roll(order, 1)])
    assert not rc.components(n, ring).any()
    assert len(np.unique(rc.components(n, np.delete(ring, [10, 900, 3000], axis=0)))) == 3


def pack(numbers):
    out = bytearray()
    for v in numbers:
        while v > 127:
            out.append(v & 127 | 128)
            v >>= 7
        out.append(v)
    return np.frombuffer(bytes(out), np.uint8)


def write_columns(path, cols, **doc):
    blob, layout = b"", []
    for name, (v, t) in cols.items():
        raw = np.ascontiguousarray(v).astype(t).tobytes()
        layout.append({"name": name, "type": t, "offset": len(blob), "length": len(v), "bytes": len(raw)})
        blob += raw
    path.write_text(json.dumps({**doc, "layout": layout, "bin": base64.b64encode(blob).decode()}))


def test_packed_numbers():
    numbers = [0, 1, 127, 128, 300, 16383, 16384, 5, 238000, 0]
    assert rc._leb128(pack(numbers)).tolist() == numbers and len(rc._leb128(pack([]))) == 0


def write_country(folder, across=((8, 9, 4.0),)):
    """Two states: ZY (four units in a row) and ZZ. national.json lists the units backwards, so unit u of a state
    is national unit 12 - u in ZY and 8 - u in ZZ. By default the last unit of ZY borders the first unit of ZZ."""
    row = [(0, 1), (1, 2), (2, 3)]
    write_state(folder, votes={"d": [0, 1, 2, 3, 3, 5, 6, 7, 8], "r": [7] * 9})   # units 3 and 4 differ only in place
    write_state(folder, "ZY", pop=[50, 50, 50, 50], borders=row, water=(), mesh=row, seats=1, fips="98")
    docs = [json.loads((folder / f"{s}.json").read_text()) for s in ("ZY", "ZZ")]

    def column(get):
        return np.concatenate([np.asarray(get(d)) for d in docs])[::-1]

    state = np.repeat([0, 1], [4, 9])[::-1]
    write_columns(folder / "national.json", {
        "x": (column(lambda d: d["x"]) * 2.0 + 30, "float32"), "y": (column(lambda d: d["y"]) * 2.0, "float32"),
        "pop": (column(lambda d: d["pop"]), "uint16"), "state": (state, "uint8"), "plan": (state, "uint16"),
        "e_d": (column(lambda d: d["elections"]["e"]["d"]), "uint16"), "e_r": (column(lambda d: d["elections"]["e"]["r"]), "uint16"),
    }, states=["ZY", "ZZ"], elections=["e"])
    if across is None:
        return
    links = sorted([(12 - b, 12 - a, i + 1.0) for i, (a, b) in enumerate(row)] + [(8 - b, 8 - a, i + 1.0) for i, (a, b) in enumerate(BORDERS)] + list(across))
    gaps, last = [], None
    for a, b, _ in links:
        gaps.append(b - (last[1] if last and last[0] == a else a))
        last = (a, b)
    write_columns(folder / "national_borders.json", {
        "fwd": (np.bincount([a for a, _, _ in links], minlength=13), "uint8"), "adj": (pack(gaps), "uint8"),
        "km": (pack([round(100 * km) for _, _, km in links]), "uint8"),
        "unit": (np.concatenate([np.arange(4), np.arange(9)])[::-1], "uint16")}, water_links=[0, 5])


def test_the_country_is_counted_in_the_order_of_the_national_file(tmp_path, monkeypatch):
    monkeypatch.delenv("RECOUNT_GRAPHS", raising=False)
    write_country(tmp_path)
    states, first, order = rc.national_order(tmp_path)
    assert states == ["ZY", "ZZ"] and first == [0, 4, 13] and order.tolist() == list(range(12, -1, -1))
    # in state order: ZY = 0 0 0 1, ZZ = 1 1 2 2 / 1 1 2 2 / 2; district 1 crosses the state line
    labels = [0, 0, 0, 1, 1, 1, 2, 2, 1, 1, 2, 2, 2][::-1]
    r = rc.recount("US", labels, k=3, data=tmp_path)
    assert r["people"] == [150, 450, 400] and r["pieces"] == [1, 1, 1] and not r["pieces_unknown"]
    assert r["cross_state_districts"] == 1 and r["split_counties"] == ["B, ZY"]
    assert r["border_cut_km"] == pytest.approx(3 + 2 + 5)   # 2-3 in ZY, 1-2 and 5-6 in ZZ
    # district 1: ZY 3 and ZZ 0, 1, 4, 5; the 4 km of the state line inside it are no outer border of either side
    assert r["polsby_popper"][1] == pytest.approx(4 * np.pi * 10 / (50 - 2 * 4 + 10) ** 2)
    country = rc.read("US", tmp_path)
    share, per = rc.kept_people([0 if u < 3 else 1 for u in range(13)][::-1], country)
    assert share == pytest.approx(95) and per == pytest.approx([75, 100])


def test_the_national_borders_are_compared_with_the_state_files(tmp_path, monkeypatch):
    monkeypatch.delenv("RECOUNT_GRAPHS", raising=False)
    write_country(tmp_path)
    assert rc.check_national_borders(tmp_path) == []
    write_country(tmp_path, across=((8, 9, 4.0), (3, 8, 1.0)))      # one more border inside ZZ than in its own file
    assert rc.check_national_borders(tmp_path) == ["ZZ: borders differ (10 in the state file, 11 in the national file)"]


def test_a_district_across_a_state_line_is_not_judged_without_those_borders(tmp_path, monkeypatch):
    monkeypatch.delenv("RECOUNT_GRAPHS", raising=False)
    write_country(tmp_path, across=None)
    assert rc.recount("US", [0, 0, 0, 1, 1, 1, 2, 2, 1, 1, 2, 2, 2][::-1], k=3, data=tmp_path)["pieces_unknown"]
    assert not rc.recount("US", ([0] * 4 + [1] * 9)[::-1], k=2, data=tmp_path)["pieces_unknown"]


def test_the_command_line(tmp_path):
    write_state(tmp_path)
    (tmp_path / "map.json").write_text(json.dumps({"labels": [0, 1, 1, 1, 1, 0, 1, 1, 1]}))
    call = [sys.executable, str(ROOT / "tests" / "recount.py"), "zz", str(tmp_path / "map.json"), "--data", str(tmp_path), "--graphs", str(tmp_path / "graphs")]
    p = subprocess.run(call, capture_output=True, text=True)
    assert p.returncode == 1 and "districts in one piece       0/2" in p.stdout, p.stderr
    assert json.loads(subprocess.run(call + ["--json"], capture_output=True, text=True).stdout)["pieces"] == [2, 2]


def method_table():
    rows = re.findall(r"^\| ([A-Z]{2}) \| (\d+) \| ([\d,]+) \| ([\d.]+) \|[^|]*\|[^|]*\| (\d+) \|", (ROOT / "docs" / "METHOD.md").read_text(), re.M)
    return {st: (int(seats), int(units.replace(",", "")), float(dev), int(split)) for st, seats, units, dev, split in rows}


def test_the_stored_plans_give_the_numbers_in_the_method_document(tmp_path):
    """People and counties of the stored plans. The triangulation stands in for the borders, which do not matter here."""
    table = method_table()
    assert len(table) == 50
    for st, (seats, units, dev, split) in table.items():
        d = json.loads((SITE / f"{st}.json").read_text())
        (tmp_path / f"{st}.json").write_text(json.dumps({"n": d["n"], "edges": d["edges"], "border_km": [1] * (len(d["edges"]) // 2), "water_links": []}))
        r = rc.recount(st, d["plan"], graphs=tmp_path)
        assert (r["districts"], r["units"], r["counties_split"]) == (seats, units, split), st
        assert r["worst_deviation_pct"] == pytest.approx(dev, abs=5.1e-4), st
        assert not r["missed_units"] and not r["empty"], st
