#!/usr/bin/env python3
"""The county of every block group of the 50 states, in the unit order of site/data/national.json.

    python scripts/build_national_counties.py            # writes site/data/national_counties.json
    python scripts/build_national_counties.py --check    # compares with the stored file, writes nothing

The whole-country panel of the state solver needs it to count split counties. Input is only what the site already
ships: the counties in site/data/<ST>.json (2020 Census county codes, public domain) and the position of every
national unit in its own state file (`unit` in site/data/national_borders.json).

Neighbouring units often share a county, so the column is stored as runs: `run` is the length of each run (LEB128) and
`county` its five-digit county code.
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_national_borders import DATA, leb128  # noqa: E402

OUT = DATA / "national_counties.json"
KINDS = {"float32": "<f4", "uint16": "<u2", "uint8": "u1"}


def columns(doc):
    raw = base64.b64decode(doc["bin"])
    return {c["name"]: np.frombuffer(raw, KINDS[c["type"]], c["length"], c["offset"]) for c in doc["layout"]}


def build():
    nation = json.loads((DATA / "national.json").read_text())
    state = columns(nation)["state"]
    unit = columns(json.loads((DATA / "national_borders.json").read_text()))["unit"].astype(int)
    county = np.empty(nation["n"], np.int64)
    for i, abbr in enumerate(nation["states"]):
        d = json.loads((DATA / f"{abbr}.json").read_text())
        codes = np.array([int(c["fips"]) for c in d["counties"]])
        county[state == i] = codes[np.asarray(d["cty"])[unit[state == i]]]
    start = np.flatnonzero(np.r_[True, county[1:] != county[:-1]])
    layout, blob = [], b""
    for name, kind, values in [("run", "uint8", leb128(np.diff(np.r_[start, len(county)]))),
                               ("county", "uint16", county[start].astype("<u2"))]:
        layout.append({"name": name, "type": kind, "offset": len(blob), "length": len(values), "bytes": values.nbytes})
        blob += values.tobytes()
    return {
        "v": 1, "n": nation["n"], "counties": len(np.unique(county)),
        "source": "2020 Census county codes (public domain) from site/data/<ST>.json, in the unit order of national.json",
        "encoding": "base64 little-endian typed arrays per 'layout'; run = LEB128 number of units in a row with the same county, "
                    "county = its five-digit code as a number",
        "layout": layout, "bin": base64.b64encode(blob).decode(),
    }


def main():
    text = json.dumps(build(), separators=(",", ":"))
    if "--check" in sys.argv[1:]:
        same = text == OUT.read_text()
        print("the stored file equals a fresh build" if same else "the stored file differs from a fresh build")
        return 0 if same else 1
    OUT.write_text(text)
    print(f"wrote {OUT} ({len(text) / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
