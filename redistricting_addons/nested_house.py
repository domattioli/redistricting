"""House maps for states whose law nests house districts inside senate districts (added 2026-12-09).

For people: in Alaska, Illinois, Iowa, Minnesota, Montana, Oregon (2 house districts per senate district), Ohio and
Wisconsin (3) the law says house districts are drawn inside senate districts. So their house map is the senate
consensus map with every senate district cut into 2 or 3 equal pieces, not a separately drawn map. The owner asked to
split only where the law requires it (Nevada and Wyoming nest by habit and are drawn freely).

For AI agents:
- ``python -m redistricting_addons.nested_house [--states ...] [--tries 40]``. Reads
  ``site/data/legislative/senate/consensus/<ST>.staple.census.json`` and writes
  ``site/data/legislative/house/consensus/<ST>.nested.census.json`` (labels, ``senate`` = the senate label of each
  house district, max deviation from the statewide house ideal, D seats per election). States without a senate
  consensus yet are listed and skipped; run again later.
- Each senate district is split with random spanning-tree cuts (``ensemble.tree_seed`` on the district's own graph),
  first within 1% of equal pieces, else 5%, 10%, 20% (``split_tol`` records the widest used); of ``--tries`` splits the one with the fewest county splits, then the
  fewest cut edges, is kept (past 5% the most equal split wins first, to the nearest point; added 2026-12-10). ``legislative.NESTED_SPLIT`` holds the states and pieces; ``--all`` house runs skip them.
"""
import argparse
import json
import sys

import numpy as np

from .ensemble import ROOT, Graph, load_state, tree_seed
from .legislative import NESTED_SPLIT, SEATS, dirs


def _sub(g, idx):
    pos = np.full(g.n, -1, np.int64)
    pos[idx] = np.arange(idx.size)
    e = pos[g.edges]
    e = e[(e >= 0).all(1)]
    return Graph(pop=g.pop[idx], edges=e, county=None if g.county is None else g.county[idx], graph="census")


def _score(sub, lab):
    cut = int((lab[sub.edges[:, 0]] != lab[sub.edges[:, 1]]).sum())
    if sub.county is None:
        return 0, cut
    splits = sum(np.unique(lab[sub.county == c]).size > 1 for c in np.unique(sub.county))
    return splits, cut


def split_state(st, tries=40):
    m = NESTED_SPLIT[st]
    _, _, scons = dirs("senate")
    sen = json.loads((scons / f"{st}.staple.census.json").read_text(encoding="utf-8"))
    g = load_state(ROOT / "site" / "data" / f"{st}.json", graph="census", sci=False)
    slab = np.asarray(sen["labels"], np.int64)
    k_sen = int(sen["districts"])
    house = np.full(g.n, -1, np.int64)
    tol_used = 0.0
    for d in range(k_sen):
        idx = np.flatnonzero(slab == d)
        sub = _sub(g, idx)
        best = None
        for tol in (0.01, 0.05, 0.10, 0.20):  # 10% and 20%: last resorts where block groups are too big (MT)
            for s in range(tries):
                try:
                    lab = tree_seed(sub, m, tol=tol, seed=1000 * d + s, tries=20)
                except (RuntimeError, ValueError):
                    continue
                dev = np.abs(np.bincount(lab, weights=sub.pop, minlength=m) / (sub.pop.sum() / m) - 1).max()
                sc = (round(float(dev), 2) if tol > 0.05 else 0.0, *_score(sub, lab))  # past 5%: closest to equal first (2026-12-10)
                if best is None or sc < best[0]:
                    best = (sc, lab)
            if best is not None:
                tol_used = max(tol_used, tol)
                break
        if best is None:
            raise RuntimeError(f"{st}: senate district {d} could not be split into {m}")
        house[idx] = d * m + best[1]
    k = k_sen * m
    hp = np.bincount(house, weights=g.pop, minlength=k)
    ideal = g.pop.sum() / k
    out = {"v": 1, "abbr": st, "districts": k, "per_senate": m, "labels": house.tolist(),
           "senate": [d // m for d in range(k)], "max_dev_pct": round(float(np.abs(hp / ideal - 1).max() * 100), 3),
           "split_tol": tol_used, "seats_house_table": SEATS["house"].get(st),
           "method": f"senate consensus map with each district cut into {m} equal pieces (state law nests them)"}
    for name, el in g.elections.items():
        D = np.bincount(house, weights=el["d"], minlength=k)
        R = np.bincount(house, weights=el["r"], minlength=k)
        out[f"seats_d_{name}"] = int((D > R).sum())
    _, _, hcons = dirs("house")
    hcons.mkdir(parents=True, exist_ok=True)
    (hcons / f"{st}.nested.census.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m redistricting_addons.nested_house", description=__doc__.split("\n\n")[0])
    ap.add_argument("--states", nargs="*", default=sorted(NESTED_SPLIT))
    ap.add_argument("--tries", type=int, default=40)
    a = ap.parse_args(argv)
    _, _, scons = dirs("senate")
    for st in a.states:
        if not (scons / f"{st}.staple.census.json").exists():
            print(st, "skipped: no senate consensus yet", flush=True)
            continue
        try:
            o = split_state(st, a.tries)
        except RuntimeError as e:
            print(st, "failed:", e, flush=True)
            continue
        print(st, {k: v for k, v in o.items() if k not in ("labels", "senate")}, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
