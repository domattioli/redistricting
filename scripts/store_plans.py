#!/usr/bin/env python3
"""Put a set of state plans on the site, and bring every number that depends on them up to date.

    python scripts/store_plans.py --solve            # solve the 44 states with more than one seat and store the plans;
                                                     # same as python -m redistricting --all --graph borders --n-init 8
    python scripts/store_plans.py --from FOLDER      # store FOLDER/<ST>.json: a list of district numbers 0..k-1 in the
                                                     # unit order of site/data/<ST>.json, or {"plan": [...]}
    python scripts/store_plans.py                    # measure the stored plans again and rewrite the numbers only
    python scripts/store_plans.py --check            # stop with an error if a stored number is out of date

A plan is refused unless every district is one piece on real shared borders and water links (redistricting/borders.py),
every district has people, and the largest difference from equal population is at most --max-deviation percent.

Written: `plan` in site/data/<ST>.json, `plans` and `national` in site/data/us.json, `plan` in site/data/national.json,
and the results table in docs/METHOD.md. Districts are numbered from north to south in bands, west to east in a band.
Votes are read only to count the finished plans in us.json. No plan is chosen or changed by them.
"""
import argparse
import base64
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redistricting.borders import load_graph, load_shapes, pieces, polsby_popper  # noqa: E402
from redistricting.data import STATES, load_state_outline, load_units  # noqa: E402
from redistricting.metrics import plan_stats, district_stats  # noqa: E402
from redistricting.plan import _number_districts, generate_plan  # noqa: E402

DATA = ROOT / "site" / "data"
METHOD = ROOT / "docs" / "METHOD.md"
ELECTIONS = ("pres2016", "pres2020", "pres2024")
HEAD = ("| State | Seats | Block groups | Max \\|dev\\| % | Mean Polsby-Popper | Mean Reock | Counties split | Contiguous | "
        "District borders km |\n|---|--:|--:|--:|--:|--:|--:|:-:|--:|\n")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data, check):
    """Write compact JSON when it differs; returns the file name if it does."""
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    if data == read(path):
        return None
    if not check:
        path.write_text(text, encoding="utf-8")
    return path.name


def numbered(plan, d):
    """The same districts with the site's numbering."""
    plan, k, pop = np.asarray(plan, np.int64), d["seats"], np.asarray(d["pop"], float)
    if len(plan) != d["n"] or plan.min() < 0 or plan.max() >= k:
        raise SystemExit(f"{d['abbr']}: expected {d['n']} district numbers from 0 to {k - 1}")
    people = np.bincount(plan, weights=pop, minlength=k)
    if people.min() <= 0:
        raise SystemExit(f"{d['abbr']}: a district has no people")
    centre = [np.bincount(plan, weights=pop * np.asarray(d[c], float), minlength=k) / people for c in "xy"]
    return _number_districts(plan, np.column_stack(centre))[0]


def reock(st, labels, k):
    """Mean Reock score on the map as drawn (cells around the unit centres, cut at the state outline)."""
    from redistricting.mesh import LAEA, _dedupe, outline_polygon, unit_cells
    import shapely
    u = load_units(st)
    proj = LAEA.for_lonlat(u.lon, u.lat)
    domain = proj.project_geom(outline_polygon(load_state_outline(st)))
    cells = unit_cells(_dedupe(np.column_stack(proj.forward(u.lon, u.lat))), domain)
    districts = [shapely.make_valid(shapely.union_all(cells[labels == j])) for j in range(k)]
    adj = load_graph(st.abbr).adjacency()
    ds = district_stats(labels, u.pop, u.county, adj, districts)
    return plan_stats(labels, u.pop, u.county, adj, ds)


def measure(st, d, limit):
    """Row of the results table; refuses a plan that breaks a rule."""
    k, plan, pop = d["seats"], np.asarray(d["plan"]), np.asarray(d["pop"], float)
    g = load_graph(st.abbr)
    whole = pieces(plan, g.links, k)
    if (whole != 1).any():
        raise SystemExit(f"{st.abbr}: {int((whole != 1).sum())} of {k} districts are not in one piece on real borders")
    people = np.bincount(plan, weights=pop, minlength=k)
    deviation = 100 * np.abs(people / people.mean() - 1).max()
    if deviation > limit:
        raise SystemExit(f"{st.abbr}: {deviation:.3f}% from equal population, more than {limit}%")
    held = np.unique(np.column_stack([d["cty"], plan])[pop > 0], axis=0)
    split = int((np.bincount(held[:, 0]) > 1).sum())
    score = polsby_popper(plan, g, *load_shapes(st.abbr), k)[0].mean()
    ends = plan[g.edges]
    km = g.border_km[ends[:, 0] != ends[:, 1]].sum()
    return dict(st=st.abbr, k=k, n=d["n"], deviation=deviation, pp=score, reock=reock(st, plan, k).mean_reock, split=split, km=km)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--starts", type=int, default=8, help="starts per state for --solve (default 8)")
    ap.add_argument("--from", dest="folder", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--max-deviation", type=float, default=0.15, help="percent (default 0.15)")
    a = ap.parse_args()
    changed, rows, states = [], [], {}
    us = read(DATA / "us.json")
    for st in STATES:
        d = states[st.abbr] = read(DATA / f"{st.abbr}.json")
        plan = d["plan"]
        if a.solve and d["seats"] > 1:
            plan = generate_plan(st, graph="borders", n_init=a.starts).labels
        elif a.folder and d["seats"] > 1:
            plan = read(a.folder / f"{st.abbr}.json")
            plan = plan["plan"] if isinstance(plan, dict) else plan
        d["plan"] = numbered(plan, d).tolist()
        rows.append(measure(st, d, a.max_deviation))
        r = rows[-1]
        print(f"{r['st']}: {r['k']:2d} districts, {r['deviation']:.3f}% off, Polsby-Popper {r['pp']:.3f}, "
              f"{r['split']} counties split, {r['km']:,.0f} km of district borders", flush=True)
        for e in ELECTIONS:
            dem, rep = (np.bincount(d["plan"], weights=d["elections"][e][p], minlength=d["seats"]) for p in "dr")
            us["states"][st.abbr]["plans"][e] = {"shares": np.round(dem / (dem + rep), 4).tolist(),
                                                 "d": int((dem > rep).sum()), "r": int((rep > dem).sum())}
    for e in ELECTIONS:
        for p in "dr":
            us["national"][e][p] = sum(us["states"][s]["plans"][e][p] for s in us["states"])
    for abbr, d in states.items():
        changed.append(write(DATA / f"{abbr}.json", d, a.check))
    changed.append(write(DATA / "us.json", us, a.check))

    # national.json: the districts of the states one after the other, in its own unit order
    nation, borders = read(DATA / "national.json"), read(DATA / "national_borders.json")
    raw, part = bytearray(base64.b64decode(nation["bin"])), {e["name"]: e for e in nation["layout"]}
    unit = next(e for e in borders["layout"] if e["name"] == "unit")
    unit = np.frombuffer(base64.b64decode(borders["bin"]), "<u2", unit["length"], unit["offset"])
    home = np.frombuffer(bytes(raw), "u1", part["state"]["length"], part["state"]["offset"])
    label, first = np.zeros(nation["n"], "<u2"), 0
    for i, abbr in enumerate(nation["states"]):
        label[home == i] = first + np.asarray(states[abbr]["plan"])[unit[home == i]]
        first += states[abbr]["seats"]
    where = part["plan"]
    raw[where["offset"]:where["offset"] + where["bytes"]] = label.tobytes()
    nation["bin"] = base64.b64encode(bytes(raw)).decode()
    changed.append(write(DATA / "national.json", nation, a.check))

    table = HEAD + "".join(
        f"| {r['st']} | {r['k']} | {r['n']:,} | {r['deviation']:.3f} | {r['pp']:.3f} | {r['reock']:.3f} | {r['split']} | yes | "
        f"{r['km']:,.0f} |\n" for r in rows)
    many = [r for r in rows if r["k"] > 1]
    worst = max(rows, key=lambda r: r["deviation"])
    summary = (f"Largest difference from equal population: {worst['deviation']:.2f}% ({worst['st']}). Mean Polsby-Popper of the "
               f"{len(many)} states with more than one district: {np.mean([r['pp'] for r in many]):.2f}. "
               f"Split counties in total: {sum(r['split'] for r in rows)}. "
               f"District borders in total: {sum(r['km'] for r in rows):,.0f} km.\n")
    text = METHOD.read_text(encoding="utf-8")
    new = re.sub(r"\| State \| Seats \|.*?\n(?=\n)", lambda m: table, text, count=1, flags=re.S)
    new = re.sub(r"Largest difference from equal population: .*\n", lambda m: summary, new, count=1)
    if new != text:
        changed.append(METHOD.name)
        if not a.check:
            METHOD.write_text(new, encoding="utf-8")
    changed = [c for c in changed if c]
    print(summary + ("Out of date: " if a.check else "Changed: ") + (", ".join(changed) or "nothing"))
    return 1 if a.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
