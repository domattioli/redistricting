#!/usr/bin/env python3
"""Area and outer border of every block group, so that anyone can work out how compact a district is.

    python scripts/build_unit_shapes.py            # writes site/data/shapes/<ST>.json for the 50 states
    python scripts/build_unit_shapes.py --check    # compares with the stored files, writes nothing

Input: the Census Bureau's 2020 boundary file (redistricting/borders.py downloads it once, 104 MB, pinned sha256).
Output, in the unit order of site/data/<ST>.json:
  area_km2   area of the block group's polygon. Rivers and lakes inside the polygon count; the sea and the Great Lakes do not
  outer_km   length of its border that is not shared with another block group of the state: coast and state line
A unit without a polygon (water only) has 0 and 0.

The perimeter of a district is the sum of outer_km of its units plus the border_km (site/data/graphs/<ST>.json) of the
pairs with one unit inside and one outside. Its Polsby-Popper score is 4 * pi * area / perimeter**2.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redistricting.borders import boundary_file, outline_shapes, read_boundary_file, shared_borders  # noqa: E402
from redistricting.data import STATES, load_units  # noqa: E402

OUT = ROOT / "site" / "data" / "shapes"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the stored files and write nothing")
    check = ap.parse_args().check
    geoid, outlines = read_boundary_file(boundary_file())
    fips = np.array([g[:2] for g in geoid])
    different, total = [], 0
    for st in STATES:
        here = np.flatnonzero(fips == st.fips)
        area, perimeter = outline_shapes(outlines[here])
        pairs, km = shared_borders(outlines[here])
        outer = perimeter - np.bincount(pairs.ravel(), weights=np.repeat(km, 2), minlength=len(here))
        if area.min() <= 0 or outer.min() < -1e-6:
            raise SystemExit(f"{st.abbr}: a polygon has no area, or shares more border than it has")
        units = load_units(st)
        position = {g: i for i, g in enumerate(units.geoid)}
        at = np.array([position[g] for g in geoid[here]])
        a, o = np.zeros(len(units)), np.zeros(len(units))
        a[at], o[at] = area, outer.clip(0)
        text = json.dumps({
            "v": 1, "abbr": st.abbr, "n": len(units),
            "source": "Census 2020 cartographic boundary file cb_2020_us_bg_500k (public domain); lengths and areas on a "
                      "sphere of radius 6371.0088 km",
            "area_km2": np.round(a, 4).tolist(), "outer_km": np.round(o, 3).tolist(),
        }, separators=(",", ":"))
        path, total = OUT / f"{st.abbr}.json", total + len(text)
        if not check:
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        elif not path.exists() or path.read_text() != text:
            different.append(st.abbr)
        print(f"{st.abbr}: {a.sum():,.0f} km2, outer border {o.sum():,.0f} km", flush=True)
    print(f"{total / 1e6:.1f} MB; " + (f"different: {different or 'none'}" if check else f"written to {OUT}"))
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
