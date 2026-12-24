#!/usr/bin/env python3
"""The statistics of the mesh size study, fixed before the held-out run.

    python research/mesh_size/analyse.py tuning.csv --plan            # the families A, B and D of plan.md, and the answers
    python research/mesh_size/analyse.py tuning_price.csv --price     # family C
    python research/mesh_size/analyse.py tuning.csv --against metis/none [--methods ...] [--best-of 3]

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

CANDIDATES = ("elements-30/people+county", "cells/people")
SWITCHES = {  # family B: the input that is switched on, the method with it and the method without it
    "B1": ("population density", "elements-30/people", "elements-30/even"),
    "B2": ("population density", "elements-100/people", "elements-100/even"),
    "B3": ("population density", "elements-30/people+county", "elements-30/even+county"),
    "B4": ("county lines", "elements-30/people+county", "elements-30/people"),
    "B5": ("county lines", "elements-100/people+county", "elements-100/people"),
    "B6": ("gradation limit", "elements-30/people+county+gradation", "elements-30/people+county"),
    "B7": ("population density", "cells/people", "cells/none"),
    "B8": ("direction of county lines", "cells/people+direction", "cells/people"),
}
FAMILIES = {  # name -> list of (label, method, baseline, stage)
    "A": [("A", m, b, "pol") for m in CANDIDATES for b in ("metis/none", "page/none")],
    "B": [(label, on, off, stage) for stage in ("fin", "pol") for label, (_, on, off) in SWITCHES.items()],
    "D": [("D", "rough/none", "metis/none", "pol")],
    "quick maps": [("Q", m, b, "des") for m in CANDIDATES for b in ("metis/none", "metis-county/none")],
}
PRICE_MARGIN = 5.0  # percent, family C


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


def failures(data: dict) -> dict:
    """method -> states where a finished map has a district in pieces or people more than 0.1% from equal."""
    out = {}
    for name, states in data.items():
        bad = [st for st, rows in states.items()
               if any(int(r["pol_whole"]) != 1 or float(r["pol_gap_pct"]) > 0.1 + 1e-5 for r in rows)]
        if bad:
            out[name] = sorted(bad)
    return out


def family(data: dict, tests: list, measure: str, starts: int | None = None) -> list[dict]:
    """One row per test (label, method, baseline, stage). Holm's correction runs over all of them."""
    rows = []
    for label, name, against, stage in tests:
        if name not in data or against not in data:
            continue  # dropped by the stop rule of plan.md
        states, d = differences(data[name], data[against], measure, stage, starts)
        low, high = interval(d)
        rows.append({"label": label, "method": name, "against": against, "stage": stage, "states": len(states),
                     "mean": float(d.mean()), "low": low, "high": high,
                     "p": sign_flip(d), "wins": int(np.sum(d > 0 if HIGHER_IS_BETTER[measure] else d < 0))})
    for row, p in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = p
        row["verdict"] = verdict(row["mean"], row["low"], row["high"], p, measure)
    return rows


def compare(data: dict, methods: list, against: str, measure: str, stage: str, starts: int | None = None) -> list[dict]:
    return family(data, [("", m, against, stage) for m in methods], measure, starts)


def question_2(data: dict) -> str:
    """The answer to "does a mesh help to draw districts?" by the rules of plan.md."""
    cost, shape, split = (family(data, FAMILIES["A"], m) for m in ("cost", "pp_mean", "counties_split"))
    of = {m: [i for i, r in enumerate(cost) if r["method"] == m] for m in CANDIDATES}
    for m, at in of.items():
        if all(cost[i]["verdict"] == "better" and shape[i]["verdict"] != "worse" and split[i]["verdict"] != "worse" for i in at):
            return f"yes: {m}"
    quick = family(data, FAMILIES["quick maps"], "cost")
    for m in CANDIDATES:
        if all(r["verdict"] == "better" for r in quick if r["method"] == m):
            return f"only for quick maps: {m}"
    if all(any(cost[i]["verdict"] in ("worse", "too small to matter") for i in at) for at in of.values()):
        return "no"
    return "not shown"


def question_1(data: dict, price: list | None = None) -> dict:
    """input -> verdict by the rules of plan.md. ``price`` holds the rows of ``price_tests``."""
    rows, out = family(data, FAMILIES["B"], "cost"), {}
    claim = {r["label"]: r for r in price or []}
    for name in dict.fromkeys(what for what, _, _ in SWITCHES.values()):
        mine = [r for r in rows if SWITCHES[r["label"]][0] == name]
        pol, fin = ([r["verdict"] for r in mine if r["stage"] == s] for s in ("pol", "fin"))
        equal = [r for label, r in claim.items() if label.startswith("C2")]
        if not mine:
            out[name] = "not tested"
        elif "better" in pol:
            out[name] = "sets the finished districts"
        elif ("better" in fin or name == "county lines" and claim.get("C1", {}).get("high", 0) < 0
              or name == "population density" and any(r["low"] > PRICE_MARGIN or r["high"] < -PRICE_MARGIN for r in equal)):
            out[name] = "sets the mesh only"
        elif all(v == "too small to matter" for v in pol) and (
                name != "population density" or equal and all(r["holds"] for r in equal)):
            out[name] = "does not matter"
        else:
            out[name] = "not shown"
        if "worse" in pol + fin:
            out[name] += ", and it does harm in " + " and ".join(
                sorted({f"{r['label']} at {r['stage']}" for r in mine if r["verdict"] == "worse"}))
    return out


def price_tests(paths) -> list[dict]:
    """Family C, from the output of ``theory_checks.py price``: 100 * log(price ratio), state by state."""
    table: dict = {}
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                table[r["state"], int(r["elements_per_district"]), r["size"], r["not_crossed"]] = r
    states = sorted({key[0] for key in table})

    def row(label, measure, a, b, holds):
        d = np.array([100 * np.log(float(table[(st, *a)][measure]) / float(table[(st, *b)][measure])) for st in states])
        low, high = interval(d)
        return {"label": label, "measure": measure, "a": a, "b": b, "states": len(states), "mean": float(d.mean()),
                "low": low, "high": high, "holds": bool(holds(low, high))}

    def below(low, high):
        return high < 0

    def inside(low, high):
        return -PRICE_MARGIN < low and high < PRICE_MARGIN

    out = [row("C1", "price_per_district", (30, "even+cap", "county"), (30, "even+cap", "-"), below)]
    out += [row(f"C2 {m} {line}", "price_per_district", (m, "even+cap", line), (m, "people", line), inside)
            for m in (30, 100) for line in ("-", "county")]
    out += [row("C3 county", "price", (30, "even+cap", "county"), (30, "even+cap", "-"), below),
            row("C3 size", "price", (100, "even+cap", "-"), (100, "people", "-"), below)]
    return out


def show(r: dict) -> str:
    return (f"  {r['label']:3s} {r['method']:36s} {r['against']:36s} {r['stage']}  {r['mean']:+8.3f}  "
            f"[{r['low']:+.3f}, {r['high']:+.3f}]  p {r['p_holm']:.3f}  better in {r['wins']}/{r['states']}  {r['verdict']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="files in research/mesh_size/results/")
    ap.add_argument("--plan", action="store_true", help="the comparisons of plan.md")
    ap.add_argument("--drop", default="", help="methods that the stop rule of plan.md has dropped, with commas between them")
    ap.add_argument("--price", action="store_true", help="family C; the files come from theory_checks.py price")
    ap.add_argument("--against", help="the baseline, for example metis/none")
    ap.add_argument("--methods", help="with commas between them (default: all others); this is the Holm family")
    ap.add_argument("--stages", default="fin,des,pol")
    ap.add_argument("--measures", default="cost,pp_mean,counties_split")
    ap.add_argument("--best-of", type=int, help="compare the best of this many starts instead of the mean of the seeds")
    a = ap.parse_args(argv)
    if a.plan + a.price + bool(a.against) != 1:
        ap.error("give one of --plan, --price and --against")
    paths = [RESULTS / f for f in a.files]
    if a.price:
        for r in price_tests(paths):
            print(f"  {r['label']:14s} {r['measure']:19s} {r['mean']:+7.2f}  [{r['low']:+.2f}, {r['high']:+.2f}]  "
                  f"{r['states']} states  {'holds' if r['holds'] else 'does not hold'}")
        return
    data = {m: states for m, states in read(paths).items() if m not in a.drop.split(",")}
    broken = failures(data)
    for name, states in broken.items():
        print(f"{name}: broken maps in {', '.join(states)}; " + ("DROPPED" if len(states) > 1 else "state left out"))
        for st in states:
            del data[name][st]
    if a.plan:
        for name, tests in FAMILIES.items():
            for measure in a.measures.split(","):
                print(f"\nfamily {name}, {measure}")
                for r in family(data, tests, measure, a.best_of):
                    print(show(r))
        print("\nquestion 1 (without family C):", question_1(data))
        print("question 2:", question_2(data))
        return
    names = a.methods.split(",") if a.methods else [m for m in data if m != a.against]
    for stage in a.stages.split(","):
        for measure in a.measures.split(","):
            known = [m for m in [a.against, *names] if next(iter(data[m].values()))[0][f"{stage}_{measure}"] != ""]
            if a.against not in known or len(known) < 2:
                continue  # the solver of the state page has the stage "pol" only
            print(f"\n{stage} {measure} against {a.against}" + (f", best of {a.best_of}" if a.best_of else ""))
            for r in compare(data, known[1:], a.against, measure, stage, a.best_of):
                print(show(r))


if __name__ == "__main__":
    main()
