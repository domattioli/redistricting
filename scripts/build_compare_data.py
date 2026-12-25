#!/usr/bin/env python3
"""Data of the page site/compare/: python scripts/build_compare_data.py [ST ...]

Five maps for every state with two or more districts, measured the same way. The computed maps all get eight tries
(seeds 0 to 7, as many as the stored solver map had), and the try with the lowest cost under the map's own goal is kept.

  official  the map in use, on whole block groups
  solver    the map stored in site/data/<ST>.json: short borders and few split counties
  short     the same search with no price on a split county
  county    the same search with six times the price
  quick     one cut by METIS, then people made equal; no search

No votes, parties or race are read.
"""
import base64
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from research.mesh_size import baselines, common  # noqa: E402

OUT = ROOT / "site" / "data" / "compare"
TRIES = 8
PRICE = {"short": 0, "county": 6}


def same_numbers(labels, wanted, state):
    """``labels`` with the district numbers that keep the most people in the district they have in ``wanted``."""
    both = np.zeros((state.k, state.k))
    np.add.at(both, (labels, wanted), state.pop)
    old, new = linear_sum_assignment(-both)
    return new[np.argsort(old)][labels]


def to_middle(state, labels):
    """Mean distance in km, straight line, from a person to the middle of the people of their district."""
    w = state.pop.astype(float)
    people = np.bincount(labels, w, state.k)
    middle = np.column_stack([np.bincount(labels, w * state.xy_km[:, i], state.k) / people for i in (0, 1)])
    return float(np.average(np.linalg.norm(state.xy_km - middle[labels], axis=1), weights=w))


def good(state, labels):
    s = common.score(state, labels)
    return s["all_whole"] and s["worst_deviation_pct"] <= 100 * common.TOL + 1e-9


def maps(state, plan):
    starts = [common.finish(state, baselines.metis_start(state, s), s) for s in range(TRIES)]
    jobs = [(name, {"kind": "polish", "labels": np.asarray(m).tolist(), "seed": s, "county": PRICE[name]})
            for name in PRICE for s, m in enumerate(starts)]
    found = common.engine(state, [job for _, job in jobs])
    km = found[0]["county_km"]

    def cost(labels, price):
        s = common.score(state, labels)
        return s["border_km"] + price * km * (s["counties_split"] + s["county_extra_parts"] / 2)

    out = {"solver": np.asarray(plan)}
    for name in PRICE:
        mine = [f["labels"] for (n, _), f in zip(jobs, found) if n == name and good(state, f["labels"])]
        out[name] = min(mine, key=lambda m: cost(m, PRICE[name]))
    out["quick"] = min((m for m in starts if good(state, m)), key=lambda m: cost(m, 1))
    return out


def build(abbr):
    state = common.load(abbr)
    raw = json.loads((ROOT / "site" / "data" / f"{abbr}.json").read_text(encoding="utf-8"))
    official = common.check_labels(state, raw["current"])
    numbers, labels = {}, {}
    for name, m in {"official": official, **maps(state, raw["plan"])}.items():
        m = same_numbers(np.asarray(m), official, state)
        s = common.score(state, m)
        numbers[name] = [round(s["border_km"], 1), s["counties_split"],
                         round(100 * float(state.pop[m != official].sum() / state.pop.sum()), 1), round(to_middle(state, m), 1)]
        labels[name] = base64.b64encode(m.astype("u1").tobytes()).decode()
    OUT.mkdir(exist_ok=True)
    (OUT / f"{abbr}.json").write_text(json.dumps({"v": 1, "k": state.k, "maps": labels}, separators=(",", ":")), encoding="utf-8")
    return abbr, numbers


def main():
    files = sorted((ROOT / "site" / "data").glob("[A-Z][A-Z].json"), key=lambda p: -p.stat().st_size)
    states = sys.argv[1:] or [p.stem for p in files if json.loads(p.read_text(encoding="utf-8"))["seats"] > 1]
    with ProcessPoolExecutor(3) as pool:
        found = {}
        for abbr, numbers in pool.map(build, states):
            found[abbr] = numbers
            print(abbr, numbers, flush=True)
    if not sys.argv[1:]:
        (OUT / "numbers.json").write_text(json.dumps(
            {"v": 1, "columns": ["border_km", "counties_split", "moved_pct", "to_middle_km"], "states": dict(sorted(found.items()))},
            separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
