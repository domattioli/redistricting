#!/usr/bin/env python3
"""The statistics of the mesh size study, fixed before the held-out run.

    python research/mesh_size/analyse.py tuning.csv --against metis/none

The state is the unit of evidence: seeds are averaged inside a state first, then methods are compared state by state.
For every method: the mean difference to ``--against`` over the states, a 95% bootstrap interval over states, a
two-sided sign-flip test corrected for the number of methods (Holm), and a verdict:

* better, worse: the interval lies on one side of 0, the corrected p is below 0.05, and the mean difference is at
  least the size that matters
* too small to matter: the whole interval lies inside plus or minus the size that matters
* unclear: neither

``cost`` is compared as the ratio of costs, 100 * log(cost / cost of the baseline), about percent; lower is better.
``pp_mean`` is compared as a difference; higher is better.
"""
from __future__ import annotations

import argparse
import csv
from math import comb
from pathlib import Path

import numpy as np

RESULTS = Path(__file__).resolve().parent / "results"
MATTERS = {"cost": 2.0, "pp_mean": 0.01, "counties_split": 1.0}  # percent, points, counties per state
HIGHER_IS_BETTER = {"cost": False, "pp_mean": True, "counties_split": False}
DRAWS = 10_000


def read(paths) -> dict:
    """(method/inputs) -> state -> list of result lines, one per seed."""
    out: dict = {}
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                out.setdefault(f"{row['method']}/{row['inputs']}", {}).setdefault(row["state"], []).append(row)
    return out


def seed_mean(rows: list, column: str) -> float:
    return float(np.mean([float(r[column]) for r in rows]))


def best_of(rows: list, column: str, starts: int, stage: str = "pol") -> float:
    """What ``column`` is on average when ``starts`` of the seeds are drawn and the one with the lowest cost is kept."""
    ordered = sorted(rows, key=lambda r: (float(r[f"{stage}_cost"]), int(r["seed"])))
    n = len(ordered)
    if starts > n:
        raise ValueError(f"best of {starts} needs at least {starts} seeds, there are {n}")
    chance = [comb(n - 1 - i, starts - 1) / comb(n, starts) for i in range(n)]
    return float(np.dot(chance, [float(r[column]) for r in ordered]))


def differences(a: dict, b: dict, measure: str, stage: str, starts: int | None = None) -> tuple[list, np.ndarray]:
    """State by state: method ``a`` minus method ``b``. Only states that both have, with the same seeds."""
    states = sorted(set(a) & set(b))
    column = f"{stage}_{measure}"
    out = []
    for st in states:
        if {r["seed"] for r in a[st]} != {r["seed"] for r in b[st]}:
            raise ValueError(f"{st}: the two methods have different seeds")
        x, y = (seed_mean(rows, column) if starts is None else best_of(rows, column, starts, stage)
                for rows in (a[st], b[st]))
        out.append(100 * np.log(x / y) if measure == "cost" else x - y)
    return states, np.array(out)


def interval(d: np.ndarray, seed: int = 0) -> tuple[float, float]:
    """95% percentile bootstrap interval of the mean over states."""
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (DRAWS, len(d)))].mean(axis=1)
    return tuple(np.percentile(means, [2.5, 97.5]).tolist())


def sign_flip(d: np.ndarray, seed: int = 0) -> float:
    """Two-sided p of the mean: how often random signs give a mean at least as far from 0. Exact up to 13 states."""
    n = len(d)
    if n <= 13:
        signs = 1 - 2 * ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1)
        return float(np.mean(np.abs(signs @ d) >= abs(d.sum()) - 1e-12))
    signs = np.random.default_rng(seed).choice([-1, 1], (DRAWS, n))
    return float((np.sum(np.abs(signs @ d) >= abs(d.sum()) - 1e-12) + 1) / (DRAWS + 1))


def holm(p: list) -> list:
    """Corrected p values for the family ``p``."""
    order, out, top = np.argsort(p, kind="stable"), [0.0] * len(p), 0.0
    for rank, i in enumerate(order):
        top = max(top, min(1.0, (len(p) - rank) * p[i]))
        out[i] = top
    return out


def verdict(mean: float, low: float, high: float, p: float, measure: str) -> str:
    size = MATTERS[measure]
    if p < 0.05 and (low > 0 or high < 0) and abs(mean) >= size:
        return "better" if (mean > 0) == HIGHER_IS_BETTER[measure] else "worse"
    if -size < low and high < size:
        return "too small to matter"
    return "unclear"


def compare(data: dict, methods: list, against: str, measure: str, stage: str, starts: int | None = None) -> list[dict]:
    rows = []
    for name in methods:
        states, d = differences(data[name], data[against], measure, stage, starts)
        low, high = interval(d)
        rows.append({"method": name, "states": len(states), "mean": float(d.mean()), "low": low, "high": high,
                     "p": sign_flip(d), "wins": int(np.sum(d > 0 if HIGHER_IS_BETTER[measure] else d < 0))})
    for row, p in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = p
        row["verdict"] = verdict(row["mean"], row["low"], row["high"], p, measure)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="files in research/mesh_size/results/")
    ap.add_argument("--against", required=True, help="the baseline, for example metis/none")
    ap.add_argument("--methods", help="with commas between them (default: all others); this is the Holm family")
    ap.add_argument("--stages", default="fin,des,pol")
    ap.add_argument("--measures", default="cost,pp_mean,counties_split")
    ap.add_argument("--best-of", type=int, help="compare the best of this many starts instead of the mean of the seeds")
    a = ap.parse_args(argv)
    data = read([RESULTS / f for f in a.files])
    names = a.methods.split(",") if a.methods else [m for m in data if m != a.against]
    for stage in a.stages.split(","):
        for measure in a.measures.split(","):
            use = [m for m in names if next(iter(data[m].values()))[0][f"{stage}_{measure}"] != ""]
            if not use:
                continue
            print(f"\n{stage} {measure} against {a.against}" + (f", best of {a.best_of}" if a.best_of else ""))
            for r in compare(data, use, a.against, measure, stage, a.best_of):
                print(f"  {r['method']:28s} {r['mean']:+8.3f}  [{r['low']:+.3f}, {r['high']:+.3f}]  p {r['p_holm']:.3f}  "
                      f"better in {r['wins']}/{r['states']}  {r['verdict']}")


if __name__ == "__main__":
    main()
