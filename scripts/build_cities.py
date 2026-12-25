#!/usr/bin/env python3
"""City names for the drawing page, placed in the same coordinates as the maps.

    python scripts/build_cities.py            # writes site/data/cities.json
    python scripts/build_cities.py --check    # compares with the stored file, writes nothing

Sources, both from the U.S. Census Bureau (works of the U.S. government, public domain), pinned by sha256:
  sub-est2023.csv                 population estimates of incorporated places, 1 July 2023 (Vintage 2023)
  2023_Gaz_place_national.zip     a point inside each place (2023 Gazetteer)

The first version of this list, and the choice of the 40 largest places per state, come from the portfolio site
domattioli.github.io (scripts/cities/build_cities.py). The Census Bureau estimates only incorporated places, so Hawaii
has one entry (Honolulu) and unincorporated towns are missing everywhere.

Output: states[ST] and regions[ST] = [[x, y, name, people], ...], largest first. x and y are in km in the frame of
site/data/<ST>.json and site/data/regions/<ST>.json; the build stops if a frame does not match those files.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redistricting.data import cache_dir, load_units  # noqa: E402
from redistricting.mesh import LAEA  # noqa: E402

DATA = ROOT / "site" / "data"
OUT = DATA / "cities.json"
PER_STATE = 40
EARTH_KM = 6371.0088
CENSUS = "https://www2.census.gov/"
SOURCES = {
    "sub-est2023.csv": (CENSUS + "programs-surveys/popest/datasets/2020-2023/cities/totals/sub-est2023.csv",
                        "493161c5f342e587b10fcbfbfca6768f8b828c80ff9ac2283ef16225ccd653e9"),
    "2023_Gaz_place_national.zip": (CENSUS + "geo/docs/maps-data/data/gazetteer/2023_Gazetteer/2023_Gaz_place_national.zip",
                                    "3c8b23c0dcdb15c0ebd16fee7373e032466e6b585650aa219bc1bee5ac8bd58f"),
}
# Everyday names of places whose official name is that of a merged city and county.
SHORT = {"Augusta-Richmond County": "Augusta", "Macon-Bibb County": "Macon", "Athens-Clarke County": "Athens",
         "Louisville/Jefferson County": "Louisville", "Lexington-Fayette": "Lexington", "Nashville-Davidson": "Nashville",
         "Urban Honolulu": "Honolulu", "Butte-Silver Bow": "Butte", "Anaconda-Deer Lodge County": "Anaconda",
         "Boise City": "Boise"}


def fetch(name):
    """The bytes of one pinned source file, downloaded once."""
    url, sha = SOURCES[name]
    path = cache_dir() / name
    if not path.exists():
        with urllib.request.urlopen(url, timeout=120) as reply:
            path.write_bytes(reply.read())
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != sha:
        raise SystemExit(f"{path}: not the pinned file ({url}); delete it and run again")
    return blob


def clean(name):
    name = re.sub(r" \(balance\)$", "", name)
    name = re.sub(r" (?:city and borough|metro township|city|town|CDP|village|borough|municipality|(?:metro|metropolitan|consolidated|unified) government|urban county)$",
                  "", name)
    return SHORT.get(name, name)


def places():
    """state -> [(lon, lat, name, people)], the largest PER_STATE incorporated places."""
    rows = csv.DictReader(io.StringIO(fetch("sub-est2023.csv").decode("latin-1")))
    people = {r["STATE"] + r["PLACE"]: int(r["POPESTIMATE2023"]) for r in rows if r["SUMLEV"] == "162"}
    with zipfile.ZipFile(io.BytesIO(fetch("2023_Gaz_place_national.zip"))) as z:
        text = z.read(z.namelist()[0]).decode("utf-8-sig")
    out = {}
    for row in csv.DictReader(io.StringIO(text), delimiter="\t"):
        row = {k.strip(): v.strip() for k, v in row.items()}
        if people.get(row["GEOID"], 0) > 0:
            out.setdefault(row["USPS"], []).append(
                (float(row["INTPTLONG"]), float(row["INTPTLAT"]), clean(row["NAME"]), people[row["GEOID"]]))
    return {st: sorted(v, key=lambda c: (-c[3], c[2]))[:PER_STATE] for st, v in out.items()}


def albers(lon, lat):
    """The plane of the national map (d3.geoAlbersUsa, lower 48 states), in km, up to a shift."""
    p1, p2 = np.radians([29.5, 45.5])
    n = (np.sin(p1) + np.sin(p2)) / 2
    r = np.sqrt(np.cos(p1) ** 2 + 2 * n * np.sin(p1) - 2 * n * np.sin(np.radians(lat))) / n
    a = n * np.radians(np.asarray(lon) + 96)
    return EARTH_KM * r * np.sin(a), -EARTH_KM * r * np.cos(a)


def place(cities, project, units, stored, what):
    """Cities in the frame of a stored map; `project` is checked on the block groups of that map."""
    x, y = project(np.concatenate([u.lon for u in units]), np.concatenate([u.lat for u in units]))
    dx, dy = np.asarray(stored["x"]) - x, np.asarray(stored["y"]) - y
    if what in ("CA+", "PA+", "TX+"):                   # the national frame is known up to a shift
        sx, sy = np.median(dx), np.median(dy)
    else:
        sx = sy = 0.0
    off = max(np.abs(dx - sx).max(), np.abs(dy - sy).max())
    if off > 0.011:
        raise SystemExit(f"{what}: the projection misses the stored block groups by up to {off:.3f} km")
    cx, cy = project(np.array([c[0] for c in cities]), np.array([c[1] for c in cities]))
    return [[round(float(a + sx), 1), round(float(b + sy), 1), c[2], c[3]] for a, b, c in zip(cx, cy, cities)]


def build():
    found, states, regions = places(), {}, {}
    for path in sorted(DATA.glob("[A-Z][A-Z].json")):
        st = path.stem
        units = load_units(st)
        states[st] = place(found[st], LAEA.for_lonlat(units.lon, units.lat).forward, [units],
                           json.loads(path.read_text()), st)
    for path in sorted((DATA / "regions").glob("*.json")):
        stored = json.loads(path.read_text())
        cities = sorted((c for s in stored["states"] for c in found[s]), key=lambda c: (-c[3], c[2]))
        regions[path.stem] = place(cities, albers, [load_units(s) for s in stored["states"]], stored, stored["abbr"])
    return {"v": 1, "source": "U.S. Census Bureau (public domain): population estimates 2023 of incorporated places "
                              "(sub-est2023.csv) and 2023 Gazetteer; the 40 largest places of each state",
            "states": states, "regions": regions}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the stored file, write nothing")
    text = json.dumps(build(), separators=(",", ":"), ensure_ascii=False) + "\n"
    if ap.parse_args().check:
        if OUT.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{OUT}: differs from a fresh build")
        print("the stored file equals a fresh build")
    else:
        OUT.write_text(text, encoding="utf-8")
        print(f"{OUT}: {len(text.encode()) / 1000:.0f} kB")


if __name__ == "__main__":
    main()
