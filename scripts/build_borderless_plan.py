#!/usr/bin/env python3
"""Draw 435 congressional districts as if there were no state lines, and store them one label per block group.

    python scripts/build_borderless_plan.py            # solve and write site/data/borderless_plan.json
    python scripts/build_borderless_plan.py --polish   # only the last step, on the stored plan
    python scripts/build_borderless_plan.py --check    # count the stored plan again, write nothing

The page site/regions/ groups these districts into new states, so every number on it goes back to this file.

What goes in: the people and the place of each 2020 block group (site/data/national.json), the counties
(site/data/<ST>.json), and the true borders between block groups, also across state lines, with the listed water
links (site/data/national_borders.json, redistricting/borders.py). Party, race and incumbents are not read.

What the plan promises, and --check counts:

* Lower 48 states: 432 districts, each within PROMISE (0.12%) of an equal share. The search aims at TOLERANCE (0.1%);
  block groups of 1,000 people and more keep a few districts from it.
* Alaska is one district and Hawaii two. Both lie an ocean or a foreign country away from every other state, so they
  keep their own districts, and these are a few percent smaller than the others.
* Every district is one piece on true borders plus the listed water links.

Method: cut the lower 48 in two connected halves across the long axis, again and again, until a part holds at most 12
districts. redistricting/solver.py draws the districts of each part, as it does for a state. Then small groups of
neighbouring districts, wherever they lie, are drawn again; the new drawing stays if it has fewer km of border and
fewer split counties, and equal people. Last, single block groups change sides until the people are equal. The random
numbers have a fixed start, so the same inputs give the same plan.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redistricting import borders, solver  # noqa: E402

DATA = ROOT / "site" / "data"
OUT = DATA / "borderless_plan.json"
OWN = {"AK": 1, "HI": 2}  # states that keep their own districts, and how many
K = 435
TOLERANCE = 0.001  # the search stops when no district of the lower 48 is further from an equal share
PROMISE = 0.0012  # and a plan further off than this is not stored
SPLIT_KM = 20  # cutting a county once more is as bad as this much extra border


# ---------------------------------------------------------------- reading


def read_units() -> dict:
    """People, place, state and county of every block group, in the order of national.json."""
    d = json.loads((DATA / "national.json").read_text())
    blob = base64.b64decode(d["bin"])
    layer = {l["name"]: np.frombuffer(blob, l["type"], l["length"], l["offset"]) for l in d["layout"]}
    # national.json orders its units by place on the map. This is the number of each unit in its own state file.
    b = json.loads((DATA / "national_borders.json").read_text())
    at = next(l for l in b["layout"] if l["name"] == "unit")
    own = np.frombuffer(base64.b64decode(b["bin"]), at["type"], at["length"], at["offset"]).astype(int)
    state, pop = layer["state"].astype(int), layer["pop"].astype(np.int64)
    county = np.empty(len(pop), dtype="<U5")
    for i, abbr in enumerate(d["states"]):
        s, here = json.loads((DATA / f"{abbr}.json").read_text()), np.flatnonzero(state == i)
        if not np.array_equal(np.array(s["pop"])[own[here]], pop[here]):
            raise SystemExit(f"{abbr}: the units of national.json and {abbr}.json do not match")
        county[here] = np.array([c["fips"] for c in s["counties"]])[np.array(s["cty"])[own[here]]]
    return {"states": d["states"], "state": state, "unit": own, "pop": pop, "county": county,
            "xy": np.column_stack([layer["x"], layer["y"]]).astype(float)}


# ---------------------------------------------------------------- solving


class Land:
    """A set of block groups with its neighbour graph; cut(ids) gives the same for a part of it."""

    def __init__(self, xy, pop, county, edges, km):
        self.xy, self.pop, self.county, self.edges, self.km = xy, pop, county, edges, km
        both = np.vstack([edges, edges[:, ::-1]])
        self.adj = sparse.csr_matrix((np.ones(len(both)), (both[:, 0], both[:, 1])), (len(xy), len(xy)))
        self.border = sparse.csr_matrix((np.r_[km, km], (both[:, 0], both[:, 1])), (len(xy), len(xy)))

    def cut(self, ids):
        back = np.full(len(self.xy), -1)
        back[ids] = np.arange(len(ids))
        e = back[self.edges]
        inside = (e >= 0).all(axis=1)
        return Land(self.xy[ids], self.pop[ids], self.county[ids], e[inside], self.km[inside])


def one_piece(labels, land, k):
    """Leave every district its most populous piece; the other pieces join the district they touch most."""
    labels, n = labels.copy(), len(labels)
    a, b = np.vstack([land.edges, land.edges[:, ::-1]]).T
    while True:
        same = labels[a] == labels[b]
        count, piece = connected_components(sparse.coo_matrix((np.ones(same.sum()), (a[same], b[same])), (n, n)), directed=False)
        people = np.bincount(piece, land.pop + 1e-6, count)
        home = np.zeros(count, int)
        home[piece] = labels
        order = np.lexsort((-people, home))
        stray = np.ones(count, bool)
        stray[order[np.r_[True, home[order][1:] != home[order][:-1]]]] = False
        if not stray.any():
            return labels
        # A stray piece joins a district through that district's main piece only, or two strays could swap forever.
        ok = stray[piece[a]] & ~stray[piece[b]]
        votes = sparse.coo_matrix((np.ones(ok.sum()), (piece[a][ok], labels[b][ok])), (count, k)).tocsr()
        ready = stray & (np.asarray(votes.sum(axis=1)).ravel() > 0)
        if not ready.any():
            raise RuntimeError("a piece of land touches nothing: the borders file lacks a water link")
        change = ready[piece]
        labels[change] = np.asarray(votes.argmax(axis=1)).ravel()[piece[change]]


def may_leave(u, side, ptr, to):
    """Does the side of block group u stay in one piece without it?"""
    goal = {v for v in to[ptr[u]:ptr[u + 1]].tolist() if side[v] == side[u]}
    if len(goal) < 2:
        return True
    seen, todo = {u}, [goal.pop()]
    seen.add(todo[0])
    for v in todo:  # grows while it is read: breadth first
        for w in to[ptr[v]:ptr[v + 1]].tolist():
            if w not in seen and side[w] == side[u]:
                seen.add(w)
                todo.append(w)
                goal.discard(w)
        if not goal:
            return True
    return False


def halve(land, k1, k):
    """Cut connected land across its long axis into two connected sides with k1 and k - k1 shares of the people."""
    mean = np.average(land.xy, axis=0, weights=land.pop + 1e-9)
    axis = np.linalg.eigh(np.cov((land.xy - mean).T, aweights=land.pop + 1e-9))[1][:, -1]
    along = (land.xy - mean) @ axis
    order = np.argsort(along, kind="stable")
    goal = land.pop.sum() * k1 / k
    stop = int(np.searchsorted(np.cumsum(land.pop[order]), goal)) + 1
    side = np.ones(len(along), int)
    side[order[:stop]] = 0
    side = one_piece(side, land, 2)
    # Giving stray pieces away shifts the balance; hand single block groups back, nearest to the cut first.
    ptr, to = land.adj.indptr, land.adj.indices
    line = along[order[stop - 1]]
    while True:
        extra = land.pop[side == 0].sum() - goal
        giver = 0 if extra > 0 else 1
        e = land.edges[side[land.edges[:, 0]] != side[land.edges[:, 1]]]
        rim = np.unique(np.where(side[e[:, 0]] == giver, e[:, 0], e[:, 1]))
        rim = rim[(land.pop[rim] > 0) & (land.pop[rim] < 2 * abs(extra))]
        moved = False
        for u in rim[np.argsort(np.abs(along[rim] - line), kind="stable")]:
            extra = abs(land.pop[side == 0].sum() - goal)
            if land.pop[u] < 2 * extra and (side[to[ptr[u]:ptr[u + 1]]] != giver).any() and may_leave(int(u), side, ptr, to):
                side[u] = 1 - giver
                moved = True
                if extra - land.pop[u] <= 0:
                    break
        if not moved:
            return side


def solve(land, k, chunk, log):
    """k districts: halve the land until a part has few enough districts for redistricting.solver.partition."""
    if k <= chunk:
        return solver.partition(land.xy, land.pop, k, land.adj, county=land.county, tol=TOLERANCE / 2,
                                border=land.border).labels
    k1 = k // 2
    side, labels = halve(land, k1, k), np.empty(len(land.pop), int)
    for s, first, count in ((0, 0, k1), (1, k1, k - k1)):
        ids = np.flatnonzero(side == s)
        labels[ids] = first + solve(land.cut(ids), count, chunk, log)
    if k > 100:
        log(f"  {k} districts, largest gap {100 * gap(labels, land, k):.2f}%")
    return labels


def gap(labels, land, k, share=None):
    share = land.pop.sum() / k if share is None else share
    return np.abs(np.bincount(labels, land.pop, k) / share - 1).max()


def cost(labels, land):
    """Km of true border between districts, plus SPLIT_KM for every extra part a county is cut into."""
    e = land.edges
    live = land.pop > 0
    _, c = np.unique(land.county[live], return_inverse=True)
    parts = len(np.unique(c * 1000 + labels[live])) - len(np.unique(c))
    return land.km[labels[e[:, 0]] != labels[e[:, 1]]].sum() + SPLIT_KM * parts


def draw_again(labels, land, k, share, start, size, rng):
    """Draw a small group of neighbouring districts again. Keeps the new drawing, in place, when it is better."""
    e = labels[land.edges]
    e = np.unique(e[e[:, 0] != e[:, 1]], axis=0)
    group = [int(start)]
    while len(group) < min(size, k):
        inside = np.isin(e, group)
        rim = np.unique(e[inside[:, 0] ^ inside[:, 1]])
        group.append(int(rng.choice(rim[~np.isin(rim, group)])))
    group = np.sort(group)
    ids = np.flatnonzero(np.isin(labels, group))
    part, old = land.cut(ids), np.searchsorted(group, labels[ids])
    new = solver.partition(part.xy, part.pop, len(group), part.adj, county=part.county, tol=TOLERANCE / 2,
                           seed=int(rng.integers(1 << 30)), init=("rcb", "random")[int(rng.integers(2))],
                           county_weight=(0.5, 2.0)[int(rng.integers(2))], border=part.border).labels
    if borders.pieces(new, part.edges, len(group)).max() > 1:
        return False
    now, before = gap(new, part, len(group), share), gap(old, part, len(group), share)
    if now < before if before > TOLERANCE else now <= TOLERANCE and cost(new, part) < cost(old, part):
        labels[ids] = group[new]
        return True
    return False


def improve(labels, land, k, share, sweeps, rng, log):
    """Draw small groups of neighbouring districts again, in rounds, all over the country."""
    labels = labels.copy()
    for sweep in range(sweeps):
        won = sum(draw_again(labels, land, k, share, start, int(rng.integers(2, 11)), rng) for start in rng.permutation(k))
        log(f"  sweep {sweep}: {won} of {k} groups better, largest gap {100 * gap(labels, land, k, share):.3f}%, "
            f"cost {cost(labels, land):,.0f}")
    return level(labels, land, k, share, rng, log)


def level(labels, land, k, share, rng, log, tries=300):
    """Draw the group around the district that is furthest off again, until all are within TOLERANCE."""
    for _ in range(tries):
        off = np.abs(np.bincount(labels, land.pop, k) / share - 1)
        if off.max() <= TOLERANCE:
            break
        # Not always the very worst one: it may sit where no group can help it.
        worst = np.flatnonzero(off > TOLERANCE)
        draw_again(labels, land, k, share, int(rng.choice(worst)), int(rng.integers(3, 13)), rng)
    log(f"  largest gap {100 * gap(labels, land, k, share):.3f}%, cost {cost(labels, land):,.0f}")
    return labels


def draw(units, graph, sweeps, log=print):
    """435 labels: the lower 48 first, then Alaska, then Hawaii."""
    state = np.array(units["states"])[units["state"]]
    # A water link has no border to save or to pay for, so it counts as 0 km.
    km = np.r_[graph.border_km, np.zeros(len(graph.water_links))]
    all_land = Land(units["xy"], units["pop"], units["county"], graph.links, km)
    plan, first, rng = np.full(len(state), -1), 0, np.random.default_rng(2020)
    lower = ~np.isin(state, list(OWN))
    for name, mask, k in [("lower 48", lower, K - sum(OWN.values()))] + [(s, state == s, n) for s, n in OWN.items()]:
        log(f"{name}: {k} districts")
        ids = np.flatnonzero(mask)
        land = all_land.cut(ids)
        labels = solve(land, k, 12, log)
        if k > 12:
            labels = improve(labels, land, k, land.pop.sum() / k, sweeps, rng, log)
        plan[ids] = first + labels
        first += k
    return renumber(plan, units)


def polish(plan, units, graph, log=print):
    """Move single block groups between the districts of the lower 48 until all are within TOLERANCE of an equal share.

    The solver's own last step does this: it counts border km and split counties, and never breaks a district. It works
    on the district that is furthest off and the districts around it, 40 at first and more each time that is not enough.
    """
    state = np.array(units["states"])[units["state"]]
    lower = ~np.isin(state, list(OWN))
    k = K - sum(OWN.values())
    share = units["pop"][lower].sum() / k
    lengths, touch = sparse.csr_matrix(graph.lengths()), graph.adjacency().tocsr()
    out, size = plan.copy(), 40
    pairs = graph.links[lower[graph.links].all(axis=1)]
    for _ in range(60):
        people = np.bincount(out[lower], units["pop"][lower], k)
        off = np.abs(people / share - 1)
        log(f"  largest gap {100 * off.max():.3f}%, {(off > TOLERANCE).sum()} districts over {100 * TOLERANCE:.1f}%")
        if off.max() <= TOLERANCE or size > k:
            break
        ends = out[pairs]
        ends = np.unique(ends[ends[:, 0] != ends[:, 1]], axis=0)
        group = np.zeros(k, bool)
        group[off.argmax()] = True
        while group.sum() < size:
            rim = np.unique(ends[group[ends[:, 0]] ^ group[ends[:, 1]]])
            rim = rim[~group[rim]]
            group[rim[:size - group.sum()]] = True
        members = np.flatnonzero(group)
        mean = people[members].mean() / share - 1
        ids = np.flatnonzero(lower & np.isin(out, members))
        # Aim closer than the tolerance by as much as the group as a whole is off.
        aim = max(0.9 * TOLERANCE - abs(mean), 0.0002)
        new, moves = solver.refine(np.searchsorted(members, out[ids]), units["xy"][ids], units["pop"][ids], len(members),
                                   touch[ids][:, ids], county=units["county"][ids], tol=aim, border=lengths[ids][:, ids])
        now = np.abs(np.bincount(new, units["pop"][ids], len(members)) / share - 1)
        log(f"    {len(members)} districts, together {100 * mean:.3f}% off, {moves} moves, gap then {100 * now.max():.3f}%")
        if now.max() < off[members].max():
            out[ids] = members[new]
        if now.max() > TOLERANCE:
            size = int(size * 1.6)
    return out


def last_few(plan, units, graph, log):
    """The districts that single block groups could not bring within TOLERANCE."""
    lower = np.flatnonzero(~np.isin(np.array(units["states"])[units["state"]], list(OWN)))
    km = np.r_[graph.border_km, np.zeros(len(graph.water_links))]
    land = Land(units["xy"], units["pop"], units["county"], graph.links, km).cut(lower)
    out, k = plan.copy(), K - sum(OWN.values())
    out[lower] = level(plan[lower].copy(), land, k, land.pop.sum() / k, np.random.default_rng(2021), log)
    return out


def renumber(plan, units):
    """Number the districts from the north-west to the south-east in bands, with Alaska and Hawaii last."""
    pop, xy = units["pop"], units["xy"]
    k = plan.max() + 1
    c = np.column_stack([np.bincount(plan, pop * xy[:, i], k) for i in (0, 1)]) / np.bincount(plan, pop, k)[:, None]
    lower = np.arange(k) < K - sum(OWN.values())
    order = np.lexsort((c[:, 0], -np.floor(c[:, 1] / 250), ~lower))
    new = np.empty(k, int)
    new[order] = np.arange(k)
    return new[plan]


# ---------------------------------------------------------------- storing and counting


def pack(plan):
    """Runs of equal labels as LEB128 numbers: length of the run, then its label."""
    cut = np.r_[0, np.flatnonzero(np.diff(plan)) + 1, len(plan)]
    out = bytearray()
    for start, stop in zip(cut[:-1], cut[1:]):
        for value in (int(stop - start), int(plan[start])):
            while value > 127:
                out.append(value & 127 | 128)
                value >>= 7
            out.append(value)
    return base64.b64encode(bytes(out)).decode()


def unpack(stored):
    """The labels of the stored file, one per block group in the order of national.json."""
    values, value, shift = [], 0, 0
    for byte in base64.b64decode(stored["runs"]):
        value |= (byte & 127) << shift
        shift += 7
        if byte < 128:
            values.append(value)
            value = shift = 0
    return np.repeat(values[1::2], values[0::2])


def facts(plan, units, links):
    state = np.array(units["states"])[units["state"]]
    people = np.bincount(plan, units["pop"], K)
    own = np.zeros(K, bool)
    own[np.unique(plan[np.isin(state, list(OWN))])] = True
    share = people[~own].mean()
    return {
        "people": int(people.sum()), "pieces_max": int(borders.pieces(plan, links, K).max()),
        "pieces_min": int(borders.pieces(plan, links, K).min()),
        "lower48_districts": int((~own).sum()), "lower48_equal_share": round(float(share), 1),
        "lower48_largest_gap_pct": round(float(100 * np.abs(people[~own] / share - 1).max()), 4),
        "own_people": {s: [int(p) for p in people[np.unique(plan[state == s])]] for s in OWN},
        "counties_split": int(sum(len(set(plan[i].tolist())) > 1 for i in split_groups(units, plan))),
    }


def split_groups(units, plan):
    peopled = np.flatnonzero(units["pop"] > 0)
    order = peopled[np.argsort(units["county"][peopled], kind="stable")]
    names = units["county"][order]
    return np.split(order, np.flatnonzero(names[1:] != names[:-1]) + 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="count the stored plan again, write nothing")
    ap.add_argument("--polish", action="store_true", help="only move single block groups of the stored plan")
    ap.add_argument("--out", type=Path, default=OUT, help="the file to write (default site/data/borderless_plan.json)")
    ap.add_argument("--sweeps", type=int, default=12, help="rounds of drawing small groups again (default 12)")
    args = ap.parse_args()
    units, graph = read_units(), borders.load_national()
    links = graph.links
    if args.check:
        stored = json.loads(OUT.read_text())
        found = facts(unpack(stored), units, links)
        same = found == stored["facts"]
        print(json.dumps(found, indent=1), "\nsame as stored:", same)
        return 0 if same else 1
    start = time.time()

    def log(text):
        print(f"{time.time() - start:5.0f} s  {text}", flush=True)

    plan = unpack(json.loads(OUT.read_text())) if args.polish else draw(units, graph, args.sweeps, log)
    plan = last_few(polish(plan, units, graph, log), units, graph, log)
    assert (unpack({"runs": pack(plan)}) == plan).all()
    record = {
        "v": 1, "n": len(plan), "k": K,
        "about": "435 districts drawn without state lines, one label per block group in the order of national.json. "
                 "Alaska is one district and Hawaii two.",
        "encoding": "runs = base64 of LEB128 numbers in pairs: length of a run of equal labels, then the label from 0",
        "sources": "2020 Census block groups; borders from site/data/national_borders.json. No election or race data.",
        "builder": "scripts/build_borderless_plan.py",
        "facts": facts(plan, units, links), "runs": pack(plan),
    }
    assert record["facts"]["pieces_max"] == record["facts"]["pieces_min"] == 1, "a district is not one piece"
    assert record["facts"]["lower48_largest_gap_pct"] <= 100 * PROMISE, "a district is too far from an equal share"
    args.out.write_text(json.dumps(record, separators=(",", ":")) + "\n")
    print(json.dumps(record["facts"], indent=1), f"\n{args.out.stat().st_size / 1e3:.0f} KB, {time.time() - start:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
