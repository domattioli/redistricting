"""An independent recount of a finished district map, straight from the files in site/data/.

The pages and the solver in redistricting/ each have their own scoring code. This file shares no code with
them on purpose: it exists to catch their mistakes. It only needs numpy.

Give it a state code (or US for the whole country) and one district number per unit, in the order of the
units in site/data/<ST>.json (or site/data/national.json).

From Python (tests/ is on the path when pytest runs)::

    from recount import recount
    r = recount("PA", labels)          # k defaults to the seats of the state; districts are numbered from 0
    r["worst_deviation_pct"], r["pieces"], r["counties_split"]

From a shell::

    python tests/recount.py PA map.json              # a JSON list, or an object with "labels" or "plan"
    python tests/recount.py PA --stored plan         # the map stored in the data file ("plan" or "current")
    python tests/recount.py US --stored plan --json

What is counted:

* population: people per district. The equal share is all people of the state divided by the number of
  districts, so people in units without a district count as missing, not as gone. The deviation of a district is
  100 * (people / equal share - 1); the worst deviation is the largest absolute value.
* pieces: connected parts of a district. Two units are connected when they share a border of positive length
  (site/data/graphs/<ST>.json, "edges") or are joined by a listed water link ("water_links").
  1 is the only good answer; 0 means the district is empty.
* counties split: counties whose people live in more than one district. Units without people do not count.
* compactness: the share of neighbour links that are cut (both ends in different districts). "links_cut_pct"
  uses true borders, without water links. "mesh_links_cut_pct" uses the triangulation in the data file, which
  is what "Boundary length (share of neighbour links cut)" meant on the first version of the state page.
  "border_cut_km" is the length of the borders between districts. "polsby_popper" is 4 * pi * area / perimeter^2
  of every district, from the area and outer border of each unit (site/data/shapes/<ST>.json) and the lengths of
  the true borders that are cut; "mean_polsby_popper" is the plain mean. Both are None without those files.
* empty districts: districts without a unit. "unpeopled" lists districts that have units but no people.
* missed: units without a district (null or a negative number).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


# ---------------------------------------------------------------- reading

def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _pairs(flat):
    return np.asarray(flat, dtype=np.int64).reshape(-1, 2)


def graphs_dir(data):
    """The folder with the true borders. RECOUNT_GRAPHS points to another copy, for example of a branch."""
    return Path(os.environ.get("RECOUNT_GRAPHS") or Path(data) / "graphs")


def read_state(st, data=DATA, graphs=None):
    """One state as plain arrays: people, county name per unit, true borders, water links, triangulation.

    A code with a plus, such as PA+, is a map of several states (regions/PA.json); that file holds its own borders.
    """
    region = st.endswith("+")
    d = _load(Path(data) / ("regions/" + st[:-1] + ".json" if region else f"{st}.json"))
    g = d if region else _load(Path(graphs or graphs_dir(data)) / f"{st}.json")
    if g["n"] != d["n"]:
        raise ValueError(f"{st}: the border file has {g['n']} units, the data file {d['n']}")
    shapes = Path(data) / "shapes" / f"{st}.json"
    s = d if region else _load(shapes) if shapes.exists() else {"area_km2": np.full(d["n"], np.nan), "outer_km": np.full(d["n"], np.nan)}
    fips = np.array([c["fips"] for c in d["counties"]])
    names = {c["fips"]: c.get("name", c["fips"]) for c in d["counties"]}
    return {
        "st": st, "seats": d["seats"], "pop": np.asarray(d["pop"], np.int64), "county": fips[np.asarray(d["cty"])],
        "county_names": names, "state": np.zeros(d["n"], np.int64), "states": [st],
        "borders": _pairs(g["edges"]), "border_km": np.asarray(g["border_km"], float),
        "water": _pairs(g["water_links"]), "mesh": _pairs(d["edges"]), "raw": d,
        "area_km2": np.asarray(s["area_km2"], float), "outer_km": np.asarray(s["outer_km"], float),
    }


def _national_columns(nat):
    blob = base64.b64decode(nat["bin"])
    return {c["name"]: np.frombuffer(blob, dtype=c["type"], count=c["length"], offset=c["offset"]) for c in nat["layout"]}


def _match_units(cols, where, state_doc, elections):
    """For each unit of a state file, the position in ``where`` (its national units) that is the same block group.

    The two files list the units in a different order and carry no name for a unit. People and votes tell nearly
    all of them apart; the rest are matched by place, after fitting one map projection to the other.
    """
    def table(pop, get):
        return np.column_stack([pop] + [get(e, p) for e in elections for p in "dr"]).astype(np.int64)

    a = table(state_doc["pop"], lambda e, p: state_doc["elections"][e][p])
    b = table(cols["pop"][where], lambda e, p: cols[f"{e}_{p}"][where])
    _, key = np.unique(np.vstack([a, b]), axis=0, return_inverse=True)
    key = key.ravel()
    ka, kb = key[:len(a)], key[len(a):]
    if not np.array_equal(np.bincount(ka, minlength=key.max() + 1), np.bincount(kb, minlength=key.max() + 1)):
        raise ValueError(f"{state_doc['abbr']}: the units of national.json are not the units of the state file")
    oa, ob = np.argsort(ka, kind="stable"), np.argsort(kb, kind="stable")
    out = np.empty(len(a), np.int64)
    out[oa] = ob
    count = np.bincount(ka, minlength=key.max() + 1)
    tied = count[ka] > 1
    if tied.any():
        x, y = np.asarray(state_doc["x"], float), np.asarray(state_doc["y"], float)
        base = np.column_stack([np.ones(len(x)), x, y, x * x, x * y, y * y])
        to = np.column_stack([cols["x"][where], cols["y"][where]]).astype(float)
        sure = ~tied
        coef, *_ = np.linalg.lstsq(base[sure], to[out[sure]], rcond=None)
        guess = base @ coef
        for v in np.unique(ka[tied]):
            left, right = np.flatnonzero(ka == v), list(np.flatnonzero(kb == v))
            for i in left:
                j = min(right, key=lambda q: float(np.sum((to[q] - guess[i]) ** 2)))
                out[i] = j
                right.remove(j)
    return out


def national_order(data=DATA):
    """(states, first unit of each state, order): order[u] is the national.json unit that is unit u of the state
    files laid end to end in the order of ``states``."""
    nat = _load(Path(data) / "national.json")
    cols = _national_columns(nat)
    order, first = [], [0]
    for s, st in enumerate(nat["states"]):
        where = np.flatnonzero(cols["state"] == s)
        order.append(where[_match_units(cols, where, _load(Path(data) / f"{st}.json"), nat["elections"])])
        first.append(first[-1] + len(where))
    return nat["states"], first, np.concatenate(order)


def _leb128(raw):
    """Numbers packed seven bits at a time, lowest first; the top bit says that more bytes follow."""
    raw = np.asarray(raw, np.int64)
    last = np.flatnonzero(raw < 128)
    start = np.concatenate([[0], last[:-1] + 1]) if len(last) else last
    place = np.arange(len(raw)) - np.repeat(start, last - start + 1)
    return np.add.reduceat((raw & 127) << (7 * place), start) if len(last) else np.zeros(0, np.int64)


def read_national_borders(data=DATA):
    """(pairs, km, water links, unit) of national_borders.json, or None when the file is not there.

    Unit a has fwd[a] neighbours b > a. The gaps are b - a for the first and b - previous b for the next ones.
    ``unit`` is the position of each national unit in its own state file.
    """
    path = Path(data) / "national_borders.json"
    if not path.exists():
        return None
    doc = _load(path)
    c = _national_columns(doc)
    fwd = c["fwd"].astype(np.int64)
    gap, a = _leb128(c["adj"]), np.repeat(np.arange(len(fwd)), fwd)
    if len(gap) != len(a):
        raise ValueError(f"national_borders.json: {len(gap)} neighbours packed, {len(a)} announced")
    run = np.cumsum(gap)
    first = np.concatenate([[0], np.cumsum(fwd)])[a]        # position of the first neighbour of the same unit
    b = a + run - np.where(first > 0, run[first - 1], 0)
    return np.column_stack([a, b]), _leb128(c["km"]) / 100.0, _pairs(doc["water_links"]), c["unit"].astype(np.int64)


def read_country(data=DATA, graphs=None):
    """The whole country in the unit order of national.json, with the borders inside and across states.

    Borders inside a state come from the state files, borders across state lines from national_borders.json.
    Without that file "across" is None, and a district that crosses a state line cannot be judged.
    """
    states, first, order = national_order(data)
    n = first[-1]
    out = {"st": "US", "seats": 0, "pop": np.empty(n, np.int64), "county": np.empty(n, dtype="U5"),
           "county_names": {}, "state": np.empty(n, np.int64), "states": states, "raw": None,
           "area_km2": np.empty(n), "outer_km": np.empty(n)}
    parts = {"borders": [], "border_km": [], "water": [], "mesh": []}
    for s, st in enumerate(states):
        d = read_state(st, data, graphs)
        here = order[first[s]:first[s + 1]]
        out["seats"] += d["seats"]
        out["pop"][here], out["county"][here], out["state"][here] = d["pop"], d["county"], s
        out["area_km2"][here], out["outer_km"][here] = d["area_km2"], d["outer_km"]
        out["county_names"].update({f: f"{c}, {st}" for f, c in d["county_names"].items()})
        for k in ("borders", "water", "mesh"):
            parts[k].append(here[d[k]])
        parts["border_km"].append(d["border_km"])
    out["across"] = None
    packed = read_national_borders(data)
    if packed:
        pairs, km, water, _ = packed
        far = out["state"][pairs[:, 0]] != out["state"][pairs[:, 1]]
        out["across"] = pairs[far]
        parts["borders"].append(pairs[far])
        parts["border_km"].append(km[far])
        parts["water"].append(water)
        for end in (0, 1):                      # a border across a state line is no longer an outer border
            np.subtract.at(out["outer_km"], pairs[far][:, end], km[far])
    out.update({k: np.concatenate(v) for k, v in parts.items()})
    return out


def check_national_borders(data=DATA, graphs=None):
    """Compare national_borders.json with the state files. Returns a list of differences; empty is good."""
    pairs, km, water, unit = read_national_borders(data)
    states, first, order = national_order(data)
    home, found = np.empty(first[-1], np.int64), []
    for s in range(len(states)):
        home[order[first[s]:first[s + 1]]] = s
    inside = home[pairs[:, 0]] == home[pairs[:, 1]]
    if (pairs[:, 0] >= pairs[:, 1]).any() or len(np.unique(pairs, axis=0)) != len(pairs):
        found.append("a border is listed twice or the wrong way round")
    for s, st in enumerate(states):
        here = order[first[s]:first[s + 1]]
        d = read_state(st, data, graphs)
        if not np.array_equal(unit[here], np.arange(len(here))):
            same = d["pop"][unit[here]] == d["pop"]           # units that cannot be told apart may trade places
            found.append(f"{st}: {int(np.sum(unit[here] != np.arange(len(here))))} units point to another unit, {int(np.sum(~same))} with other people")
        for name, mine, theirs, mine_km, their_km in (
                ("borders", d["borders"], pairs[inside & (home[pairs[:, 0]] == s)], d["border_km"], km[inside & (home[pairs[:, 0]] == s)]),
                ("water links", d["water"], water[(home[water] == s).all(axis=1)], None, None)):
            a, b = np.sort(here[mine], axis=1), np.sort(theirs, axis=1)
            oa, ob = np.lexsort(a.T[::-1]), np.lexsort(b.T[::-1])
            if not np.array_equal(a[oa], b[ob]):
                found.append(f"{st}: {name} differ ({len(a)} in the state file, {len(b)} in the national file)")
            elif mine_km is not None and np.abs(mine_km[oa] - their_km[ob]).max(initial=0) > 0.0051:
                found.append(f"{st}: border lengths differ by up to {np.abs(mine_km[oa] - their_km[ob]).max():.3f} km")
    return found


def read(st, data=DATA, graphs=None):
    st = st.upper()
    return read_country(data, graphs) if st == "US" else read_state(st, data, graphs)


# ---------------------------------------------------------------- counting

def components(n, pairs):
    """The smallest unit number of the connected part each unit is in."""
    root = np.arange(n)
    a, b = pairs[:, 0], pairs[:, 1]
    while True:
        ra, rb = root[a], root[b]
        lo, hi = np.minimum(ra, rb), np.maximum(ra, rb)
        if np.array_equal(lo, hi):
            return root
        np.minimum.at(root, hi, lo)
        while True:
            up = root[root]
            if np.array_equal(up, root):
                break
            root = up


def _clean_labels(labels, n, k, first):
    if len(labels) != n:
        raise ValueError(f"{len(labels)} district numbers for {n} units")
    out = np.array([-1 if v is None else int(v) - first for v in np.asarray(labels, dtype=object).tolist()], np.int64)
    if out.max(initial=-1) >= k:
        raise ValueError(f"district number {int(out.max()) + first} is out of range: {k} districts, numbered from {first}")
    out[out < 0] = -1
    return out


def _cut_pct(pairs, lab):
    return None if not len(pairs) else 100.0 * float(np.mean(lab[pairs[:, 0]] != lab[pairs[:, 1]]))


def recount(st, labels, k=None, first=0, data=DATA, graphs=None, country=None):
    """Recount one map. ``first`` is the lowest district number (0 or 1). ``country`` takes the result of an
    earlier read() call, so that many maps can be counted without reading the files again."""
    d = country or read(st, data, graphs)
    k = int(k or d["seats"])
    n, pop = len(d["pop"]), d["pop"]
    lab = _clean_labels(labels, n, k, first)
    has = lab >= 0

    people = np.zeros(k, np.int64)
    np.add.at(people, lab[has], pop[has])
    units = np.bincount(lab[has], minlength=k)
    share = pop.sum() / k
    dev = 100.0 * (people / share - 1.0)

    # pieces on true borders plus listed water links
    links = np.concatenate([d["borders"], d["water"]])
    inside = has[links[:, 0]] & (lab[links[:, 0]] == lab[links[:, 1]])
    root = components(n, links[inside])
    heads = np.flatnonzero((root == np.arange(n)) & has)
    pieces = np.bincount(lab[heads], minlength=k)
    loose = []  # every piece except the one with the most people
    size, folk = np.bincount(root, minlength=n), np.bincount(root, weights=pop, minlength=n)
    for j in np.flatnonzero(pieces > 1):
        mine = sorted((int(h) for h in heads[lab[heads] == j]), key=lambda h: (-folk[h], -size[h], h))
        loose += [{"district": int(j) + first, "first_unit": h, "units": int(size[h]), "people": int(folk[h])} for h in mine[1:]]

    # counties: only units with people count
    live = has & (pop > 0)
    per = np.unique(np.char.add(np.char.add(d["county"][live].astype(str), "|"), lab[live].astype(str)))
    owner, times = np.unique(np.array([p.split("|")[0] for p in per], dtype=str), return_counts=True)
    split = owner[times > 1]

    cut = lab[d["borders"][:, 0]] != lab[d["borders"][:, 1]]
    area = np.bincount(lab[has], weights=d["area_km2"][has], minlength=k)
    around = np.bincount(lab[has], weights=d["outer_km"][has], minlength=k)
    for end in (0, 1):
        side = lab[d["borders"][cut, end]]
        around += np.bincount(side[side >= 0], weights=d["border_km"][cut][side >= 0], minlength=k)
    known = not np.isnan(area).any()
    pp = [4 * np.pi * a / p ** 2 if p > 0 else None for a, p in zip(area.tolist(), around.tolist())] if known else None
    pairs = np.unique(np.column_stack([lab[has], d["state"][has]]), axis=0)
    states_per = np.bincount(pairs[:, 0], minlength=k)
    unknown = d.get("across", ()) is None and bool((states_per > 1).any())
    return {
        "state": d["st"], "districts": k, "first_number": first, "units": n, "total_people": int(pop.sum()),
        "equal_share": float(share),
        "people": people.tolist(), "units_per_district": units.tolist(), "deviation_pct": dev.tolist(),
        "worst_deviation_pct": float(np.abs(dev).max()), "worst_district": int(np.abs(dev).argmax()) + first,
        "pieces": pieces.tolist(), "in_one_piece": int(np.sum(pieces == 1)),
        "all_in_one_piece": bool(np.all(pieces == 1)), "loose_pieces": loose, "pieces_unknown": unknown,
        "counties_split": int(len(split)), "county_splits_extra": int((times - 1).sum()),
        "split_counties": [d["county_names"][f] for f in split],
        "links_cut_pct": _cut_pct(d["borders"], lab), "border_cut_km": float(d["border_km"][cut].sum()),
        "mesh_links_cut_pct": _cut_pct(d["mesh"], lab), "polsby_popper": pp,
        "mean_polsby_popper": float(np.mean([v for v in pp if v is not None])) if pp and any(v is not None for v in pp) else None,
        "cross_state_districts": int(np.sum(states_per > 1)),
        "empty": [int(j) + first for j in np.flatnonzero(units == 0)],
        "unpeopled": [int(j) + first for j in np.flatnonzero((units > 0) & (people == 0))],
        "missed_units": int(np.sum(~has)), "missed_people": int(pop[~has].sum()),
    }


def kept_people(labels, country):
    """For a map that groups the country into new states: people whose new state has the number of their state of
    today (the order of ``states`` in national.json). Returns the share of all people, and the share per state."""
    lab, pop, old = np.asarray(labels, np.int64), country["pop"], country["state"]
    m = len(country["states"])
    total = np.bincount(old, weights=pop, minlength=m)
    kept = np.bincount(old[lab == old], weights=pop[lab == old], minlength=m)
    return 100.0 * float(kept.sum() / total.sum()), (100.0 * kept / total).tolist()


# ---------------------------------------------------------------- command line

def report(r):
    lines = [f"{r['state']}: {r['districts']} districts, {r['units']} units, {r['total_people']:,} people, equal share {r['equal_share']:,.1f}",
             f"worst population deviation   {r['worst_deviation_pct']:.4f}% (district {r['worst_district']})",
             f"districts in one piece       {r['in_one_piece']}/{r['districts']} on true borders plus water links"
             + (" (NOT KNOWN for districts that cross a state line: national_borders.json is missing)" if r["pieces_unknown"] else ""),
             f"counties split               {r['counties_split']} ({r['county_splits_extra']} extra parts)",
             f"neighbour links cut          {r['links_cut_pct']:.3f}% of true borders, {r['border_cut_km']:,.0f} km; {r['mesh_links_cut_pct']:.3f}% of the triangulation",
             "compactness (Polsby-Popper)  " + (f"{r['mean_polsby_popper']:.3f} on average" if r["mean_polsby_popper"] is not None else "not known: no shapes"),
             f"empty districts              {r['empty'] or 'none'}" + (f"; without people: {r['unpeopled']}" if r["unpeopled"] else ""),
             f"units without a district     {r['missed_units']} ({r['missed_people']:,} people)"]
    if r["cross_state_districts"]:
        lines.append(f"districts across state lines {r['cross_state_districts']}")
    lines += [f"  loose piece: district {p['district']}, {p['units']} units, {p['people']:,} people, first unit {p['first_unit']}" for p in r["loose_pieces"]]
    lines += ["", "district     people  deviation  units  pieces"]
    lines += [f"{j + r['first_number']:8d} {p:10,d} {v:+9.3f}% {u:6d} {c:7d}" for j, (p, v, u, c) in
              enumerate(zip(r["people"], r["deviation_pct"], r["units_per_district"], r["pieces"]))]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Recount a finished district map from the files in site/data/.")
    ap.add_argument("state", help="state code, or US")
    ap.add_argument("labels", nargs="?", help="JSON file with one district number per unit; - reads standard input")
    ap.add_argument("--stored", choices=["plan", "current"], help="count a map stored in the data file instead")
    ap.add_argument("--k", type=int, help="number of districts (default: the seats)")
    ap.add_argument("--first", type=int, default=0, help="lowest district number, 0 (default) or 1")
    ap.add_argument("--data", default=DATA, help="data folder (default: site/data)")
    ap.add_argument("--graphs", help="folder with the true borders (default: <data>/graphs, or RECOUNT_GRAPHS)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    a = ap.parse_args(argv)
    if bool(a.labels) == bool(a.stored):
        ap.error("give a labels file or --stored")
    d = read(a.state, a.data, a.graphs)
    if a.stored:
        labels = d["raw"][a.stored] if d["raw"] else _national_columns(_load(Path(a.data) / "national.json"))[a.stored].tolist()
    else:
        doc = json.load(sys.stdin) if a.labels == "-" else _load(a.labels)
        labels = doc if isinstance(doc, list) else doc.get("labels", doc.get("plan"))
    r = recount(a.state, labels, a.k, a.first, country=d)
    print(json.dumps(r) if a.json else report(r))
    good = r["all_in_one_piece"] and not r["missed_units"] and not r["pieces_unknown"]
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
