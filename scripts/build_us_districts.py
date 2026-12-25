#!/usr/bin/env python3
"""Build site/data/us_districts.json: district lines and numbers for the page site/regions/ ("The whole US").

    python scripts/build_us_districts.py --sources FOLDER          # write the file
    python scripts/build_us_districts.py --sources FOLDER --check  # build again, compare with the stored file

Three sets of 435 districts, counted the same way:

  official    the House districts of the 120th Congress (``current`` in site/data/<ST>.json)
  solver      the map of the State solver for every state (``plan`` in the same files)
  borderless  the 435 districts of site/data/borderless_plan.json, drawn without state lines; its lines are in borderless.json

FOLDER holds cb_2020_us_bg_500k.zip, as for scripts/build_regions_data.py. No votes, parties or race are read.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import build_borderless_plan as plan_file  # noqa: E402
import build_regions_data as pages  # noqa: E402
from redistricting import borders  # noqa: E402

OUT = ROOT / "site" / "data" / "us_districts.json"


def state_plans(units, key):
    """One district number 0..434 per block group, state after state."""
    out, first = np.zeros(len(units["pop"]), int), 0
    for i, abbr in enumerate(units["states"]):
        doc = json.loads((ROOT / "site" / "data" / f"{abbr}.json").read_text())
        here = np.flatnonzero(units["state"] == i)
        labels = np.array(doc[key] if doc["seats"] > 1 else [0] * doc["n"])
        out[here] = first + labels[units["unit"][here]]
        first += doc["seats"]
    return out


def numbers(units, g, plan):
    k = int(plan.max()) + 1
    people = np.bincount(plan, units["pop"], k)
    a, b = g.edges.T
    far = plan[a] != plan[b]
    lived = units["pop"] > 0
    _, county = np.unique(units["county"], return_inverse=True)
    held = np.unique(np.column_stack([county[lived], plan[lived]]), axis=0)
    both = np.unique(np.column_stack([plan[lived], units["state"][lived]]), axis=0)
    return {"districts": k, "most_people": int(people.max()), "least_people": int(people.min()),
            "border_km": round(float(g.border_km[far].sum())),
            "counties_split": int((np.bincount(held[:, 0]) > 1).sum()),
            "over_state_lines": int((np.bincount(both[:, 0], minlength=k) > 1).sum())}


def build(folder):
    pages.source(folder, "cb_2020_us_bg_500k.zip")
    units, g = plan_file.read_units(), borders.load_national()
    stored = json.loads(plan_file.OUT.read_text())
    plans = {"official": state_plans(units, "current"), "solver": state_plans(units, "plan"),
             "borderless": plan_file.unpack(stored)}
    record = {"v": 1, "about": "Three sets of 435 House districts for site/regions/", "grid": pages.GRID,
              "numbers": {name: numbers(units, g, plan) for name, plan in plans.items()}, "lines": {}}
    for name in ("official", "solver"):
        # Lines between two districts of one state. State lines are drawn from borderless.json.
        home = {}
        for d, s in zip(plans[name].tolist(), units["state"].tolist()):
            home[d] = s
        district = pages.outlines_of(units, plans[name], folder)[0]
        inside = [line[2] for line in district if line[1] >= 0 and home[line[0]] == home[line[1]]]
        record["lines"][name] = {"n": len(inside), "pts": pages.pack_lines(inside)}
    return json.dumps(record, separators=(",", ":")) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sources", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = build(args.sources)
    if args.check:
        same = OUT.read_text() == text
        print("same as stored:", same)
        return 0 if same else 1
    OUT.write_text(text)
    print(f"{OUT.name}: {OUT.stat().st_size / 1e3:.0f} KB", json.dumps(json.loads(text)["numbers"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
