#!/usr/bin/env python3
"""The statistics of the mesh size study, fixed before the held-out run.

    python research/mesh_size/analyse.py heldout.csv --plan --price-files heldout_price_*.csv   # plan.md, both answers
    python research/mesh_size/analyse.py tuning.csv --set tuning --plan                         # without family C
    python research/mesh_size/analyse.py tuning_price.csv --set tuning --price                  # family C alone
    python research/mesh_size/analyse.py tuning.csv --against metis/none [--methods ...] [--best-of 3]

``--plan`` and ``--price`` check first that every method, state and seed of the set is there.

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
import sys
from math import ceil, comb
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from research.mesh_size import run  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
MATTERS = {"cost": 2.0, "pp_mean": 0.01, "counties_split": 1.0}  # percent, points, counties per state
HIGHER_IS_BETTER = {"cost": False, "pp_mean": True, "counties_split": False}
DRAWS = 10_000

CANDIDATES = ("elements-30/people+county", "cells/people")
SWITCHES = {  # family B: the choice that is tested, the method with it and the method without it
    "B1": ("size rule", "elements-30/people", "elements-30/even"),
    "B2": ("size rule", "elements-100/people", "elements-100/even"),
    "B3": ("size rule", "elements-30/people+county", "elements-30/even+county"),
    "B4": ("county lines", "elements-30/people+county", "elements-30/people"),
    "B5": ("county lines", "elements-100/people+county", "elements-100/people"),
    "B6": ("gradation limit", "elements-30/people+county+gradation", "elements-30/people+county"),
    "B7": ("pull of a cell", "cells/people", "cells/none"),
    "B8": ("direction of county lines", "cells/people+direction", "cells/people"),
}
CLAIMS = {"county lines": ("C1",), "size rule": ("C2 -", "C2 county")}  # the tests of family C that each choice needs
FAMILIES = {  # name -> list of (label, method, baseline, stage)
    "A": [("A", m, b, "pol") for m in CANDIDATES for b in ("metis/none", "page/none")],
    "B": [(label, on, off, stage) for stage in ("fin", "pol") for label, (_, on, off) in SWITCHES.items()],
    "D": [("D", "rough/none", "metis/none", "pol")],
    "quick maps": [("Q", m, b, "des") for m in CANDIDATES for b in ("metis/none", "metis-county/none")],
}
PRICE_MATTERS = 3.0  # percent, for every test of family C
PRICES = ("price_per_district", "price_strict")  # a verdict of family C needs the same answer from both
EQUAL_TIME = 1.25  # a method that needs more than this many times the seconds of a baseline meets the best of more starts
MAY_BE_DROPPED = ("rcb/none", "random/none", "elements-30/people+county+gradation", "cells/people+direction")  # in this order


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


def differences(a: dict, b: dict, measure: str, stage: str, starts: int | None = None,
                starts_b: int | None = None) -> tuple[list, np.ndarray]:
    """State by state: method ``a`` minus method ``b``. Only states that both have, with the same seeds.

    With ``starts`` both keep the best of that many starts; ``starts_b`` gives ``b`` another number.
    """
    states = sorted(set(a) & set(b))
    column = f"{stage}_{measure}"
    out = []
    for st in states:
        if {r["seed"] for r in a[st]} != {r["seed"] for r in b[st]}:
            raise ValueError(f"{st}: the two methods have different seeds")
        x, y = (seed_mean(rows, column) if n is None else best_of(rows, column, n, stage)
                for rows, n in ((a[st], starts), (b[st], starts_b or starts)))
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


def expected(which: str) -> dict:
    """state -> the seeds that every method must have in the file."""
    if which == "tuning":
        return {st: list(range(8)) for st in run.TUNING}
    seeds = run.seeds_of(run.HELDOUT_SEEDS)
    return {st: run.seeds_for(st, seeds, True) for st in run.heldout_states()}


def usable(data: dict, seeds: dict | None = None, names=None) -> tuple[dict, list[str]]:
    """The results that may be compared, and what was left out.

    A state counts as a failure of a method when a finished map is broken, or when a line is missing. One such state is
    left out for that method. With more than one the method is dropped. ``seeds`` is ``expected()`` for ``names``.
    """
    broken, out, notes = failures(data), {}, []
    for name in names or data:
        states = data.get(name, {})
        lost = [st for st in seeds or {} if sorted(int(r["seed"]) for r in states.get(st, [])) != seeds[st]]
        bad = sorted({*lost, *broken.get(name, [])})
        why = "; ".join(f"{what}: {'all states' if len(where) == len(seeds or {}) else ', '.join(where)}" for what, where in
                        (("broken maps", broken.get(name)), ("lines missing", lost)) if where)
        if len(bad) > 1:
            notes.append(f"{name}: DROPPED ({why})")
            continue
        if bad:
            notes.append(f"{name}: {bad[0]} left out ({why})")
        out[name] = {st: rows for st, rows in states.items() if st not in bad}
    return out, notes


def family(data: dict, tests: list, measure: str, starts: int | None = None) -> list[dict]:
    """One row per test (label, method, baseline, stage). Holm's correction runs over all of them."""
    rows = []
    for label, name, against, stage in tests:
        if name not in data or against not in data:
            continue  # dropped by the stop rule of plan.md
        states, d = differences(data[name], data[against], measure, stage, starts)
        low, high = interval(d)
        rows.append({"label": label, "method": name, "against": against, "stage": stage, "states": len(states),
                     "mean": float(d.mean()), "median": float(np.median(d)), "low": low, "high": high,
                     "p": sign_flip(d), "wins": int(np.sum(d > 0 if HIGHER_IS_BETTER[measure] else d < 0))})
    for row, p in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = p
        row["verdict"] = verdict(row["mean"], row["low"], row["high"], p, measure)
    return rows


def compare(data: dict, methods: list, against: str, measure: str, stage: str, starts: int | None = None) -> list[dict]:
    return family(data, [("", m, against, stage) for m in methods], measure, starts)


def seconds(rows: list, stage: str) -> float:
    """CPU seconds of one finished start. The state page's solver has all its seconds in ``pol``."""
    return sum(float(r[f"{part}_seconds"] or 0) for r in rows for part in ("raw", "fin", stage)) / len(rows)


def same_time(data: dict, name: str, against: str, stage: str) -> dict:
    """``name`` against a baseline that gets at least the same seconds, and without the state that helps ``name`` most.

    ``ratio`` is the ratio of the seconds per finished start, summed over the states. Up to ``EQUAL_TIME`` both have one
    start. Above it the baseline keeps the best of as many starts as the ratio, rounded up. ``worst`` is the mean
    difference in cost when the one state is left out that makes it largest; the gain is ``firm`` when even that is at
    least the size that matters.
    """
    a, b = data[name], data[against]
    states = sorted(set(a) & set(b))
    ratio = sum(seconds(a[st], stage) for st in states) / sum(seconds(b[st], stage) for st in states)
    n = 1 if ratio <= EQUAL_TIME else ceil(ratio)
    out = {"method": name, "against": against, "stage": stage, "ratio": ratio, "starts": n, "firm": False}
    if n > min(len(b[st]) for st in states):
        return out  # more starts than the run has: a gain cannot be shown
    d = differences(a, b, "cost", stage, 1, n)[1]
    worst = float((d.sum() - d.min()) / (len(d) - 1))
    return out | {"mean": float(d.mean()), "median": float(np.median(d)), "worst": worst, "firm": worst <= -MATTERS["cost"]}


def answer(data: dict, name: str) -> str:
    """Is a start from a mesh better in the family ``name``? By the rules of plan.md: yes, no, not shown or not tested."""
    tests = FAMILIES[name]
    cost, shape, split = (family(data, tests, m) for m in ("cost", "pp_mean", "counties_split"))
    won, lost, untested = [], [], []
    for m in CANDIDATES:
        at = [i for i, r in enumerate(cost) if r["method"] == m]
        if len(at) < sum(test[1] == m for test in tests):
            untested.append(m)
        elif all(cost[i]["verdict"] == "better" and shape[i]["verdict"] != "worse" and split[i]["verdict"] != "worse"
                 and same_time(data, m, cost[i]["against"], cost[i]["stage"])["firm"] for i in at):
            won.append(m)
        elif any(cost[i]["verdict"] in ("worse", "too small to matter") for i in at):
            lost.append(m)
    if won:
        return "yes: " + ", ".join(won)
    if len(untested) == len(CANDIDATES):
        return "not tested"
    if len(lost) == len(CANDIDATES):
        return "no"
    return "not shown" + (f" (not tested: {', '.join(untested)})" if untested else "")


def question_2(data: dict) -> str:
    """The answer to "are districts better when they start from a mesh?" by the rules of plan.md."""
    finished, quick = answer(data, "A"), answer(data, "quick maps")
    if not finished.startswith("yes") and quick.startswith("yes"):
        return quick.replace("yes", "only for quick maps", 1)
    return finished


def question_1(data: dict, price: list | None = None) -> dict:
    """choice -> verdict by the rules of plan.md. ``price`` holds the rows of ``price_tests``."""
    rows, out = family(data, FAMILIES["B"], "cost"), {}
    for name in dict.fromkeys(what for what, _, _ in SWITCHES.values()):
        mine = [r for r in rows if SWITCHES[r["label"]][0] == name]
        pol, fin = ([r["verdict"] for r in mine if r["stage"] == s] for s in ("pol", "fin"))
        claims = [r for r in price or [] if r["label"] in CLAIMS.get(name, ())]
        harm = {f"{r['label']} at {r['stage']}" for r in mine if r["verdict"] == "worse"}
        if name == "county lines":  # for the size rule there is no "wrong" direction, only a difference
            harm |= {r["label"] for r in claims if r["verdict"] == "matters" and r["mean"] > 0}
        if "better" in pol:
            out[name] = "sets the finished districts"
        elif any(r["verdict"] == "matters" and r["label"] not in harm for r in claims):
            out[name] = "sets the mesh only"
        elif "better" in fin:
            out[name] = "gives a better balanced start only"
        elif len(pol) < sum(what == name for what, _, _ in SWITCHES.values()):
            out[name] = "not tested"
        elif (all(v == "too small to matter" for v in pol) and len(claims) == len(CLAIMS.get(name, ()))
              and all(r["verdict"] == "no difference that matters" for r in claims)):
            out[name] = "does not matter"
        else:
            out[name] = "not shown"
        if harm:
            out[name] += ", and it does harm in " + " and ".join(sorted(harm))
    return out


def price_verdict(mean: float, low: float, high: float, p: float) -> str:
    """One size for every test of family C, for a difference and for no difference. ``p`` is corrected."""
    if p < 0.05 and (low > 0 or high < 0) and abs(mean) >= PRICE_MATTERS:
        return "matters"
    return "no difference that matters" if -PRICE_MATTERS < low and high < PRICE_MATTERS else "unclear"


def price_tests(paths, states) -> list[dict]:
    """Family C, from the output of ``theory_checks.py price``: 100 * log(price ratio), state by state.

    The rows with C are the tests of plan.md, the rows with S are side results that change no verdict. Holm's correction
    runs over the tests, and over the side results on their own. The verdict of a row is the one that both measures in
    ``PRICES`` give, in the same direction, and "unclear" when they differ.
    """
    table: dict = {}
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                table[r["state"], int(r["elements_per_district"]), r["size"], r["not_crossed"]] = r
    found = {key[0] for key in table}
    if found != set(states):
        raise SystemExit(f"the price files are without {', '.join(sorted(set(states) - found)) or 'no state'}, and have "
                         f"{', '.join(sorted(found - set(states))) or 'no state'} too many")

    def measured(measure, a, b):
        d = np.array([100 * np.log(float(table[(st, *a)][measure]) / float(table[(st, *b)][measure])) for st in sorted(states)])
        known = d[~np.isnan(d)]  # price_strict is empty for a state where no square could be measured
        out = {"states": len(known), "lost": len(d) - len(known), "p": 1.0} | dict.fromkeys(("mean", "median", "low", "high"), np.nan)
        if len(known) > 1:
            low, high = interval(known)
            out |= {"mean": float(known.mean()), "median": float(np.median(known)), "low": low, "high": high, "p": sign_flip(known)}
        return out

    def rows(pairs):
        out = [{"label": label, "of": {m: measured(m, a, b) for m in (*PRICES, "price")}} for label, a, b in pairs]
        for m in PRICES:
            for r, p in zip(out, holm([r["of"][m]["p"] for r in out])):
                x = r["of"][m]
                x.update(p_holm=p, verdict=price_verdict(x["mean"], x["low"], x["high"], p) if x["lost"] <= 1 else "unclear")
        for r in out:
            one, two = (r["of"][m] for m in PRICES)
            same = one["verdict"] == two["verdict"] and (one["verdict"] != "matters" or one["mean"] * two["mean"] > 0)
            r.update(mean=one["mean"], verdict=one["verdict"] if same else "unclear")
        return out

    def county(m, size):
        return (m, size, "county"), (m, size, "-")

    def against_people(m, size, line):
        return (m, size, line), (m, "people", line)

    cap, blind = "even+cap", "people, border lengths ignored"
    return rows([("C1", *county(30, "people")), ("C2 -", *against_people(100, cap, "-")),
                 ("C2 county", *against_people(100, cap, "county")), ("C3", *against_people(30, blind, "-"))]) + rows(
        [("S C1 at 100", *county(100, "people")), ("S C1 even+cap", *county(30, cap)),
         ("S C2 at 30 -", *against_people(30, cap, "-")), ("S C2 at 30 county", *against_people(30, cap, "county")),
         ("S C3 county", *against_people(30, blind, "county")), ("S C3 at 100", *against_people(100, blind, "-"))]
        + [(f"S no limit {m} {line}", *against_people(m, "even", line)) for m in (30, 100) for line in ("-", "county")])


def show_price(rows: list) -> None:
    print("\nfamily C, 100 * log(price ratio)")
    for r in rows:
        print(f"  {r['label']}: {r['verdict']}")
        for measure, x in r["of"].items():
            print(f"    {measure:19s} {x['mean']:+7.2f}  [{x['low']:+.2f}, {x['high']:+.2f}]  median {x['median']:+.2f}  "
                  f"{x['states']} states" + (f"  p {x['p_holm']:.3f}  {x['verdict']}" if measure in PRICES else "  (no verdict)"))


def show(r: dict) -> str:
    return (f"  {r['label']:3s} {r['method']:36s} {r['against']:36s} {r['stage']}  {r['mean']:+8.3f}  "
            f"median {r['median']:+8.3f}  [{r['low']:+.3f}, {r['high']:+.3f}]  p {r['p_holm']:.3f}  better in {r['wins']}/{r['states']}  {r['verdict']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="files in research/mesh_size/results/")
    ap.add_argument("--plan", action="store_true", help="the comparisons of plan.md")
    ap.add_argument("--set", choices=["heldout", "tuning"], default="heldout", help="the states and seeds that must be there")
    ap.add_argument("--price-files", nargs="+", default=[], help="with --plan: the files of family C, for question 1")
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
    paths, seeds = [RESULTS / f for f in a.files], expected(a.set)
    if a.price:
        show_price(price_tests(paths, seeds))
        return
    gone = a.drop.split(",") if a.drop else []
    if set(gone) - set(MAY_BE_DROPPED):
        ap.error(f"the stop rule can drop only {', '.join(MAY_BE_DROPPED)}")
    if a.plan:
        data, notes = usable(read(paths), seeds, [m for m in run.HELDOUT if m not in gone])
        print("\n".join([*(f"{m}: DROPPED (stop rule)" for m in gone), *notes]) or "no line is missing, no map is broken")
        for name, tests in FAMILIES.items():
            for measure in a.measures.split(","):
                print(f"\nfamily {name}, {measure}")
                for r in family(data, tests, measure, a.best_of):
                    print(show(r))
        print("\ncost when the baseline gets the same seconds")
        for _, m, against, stage in FAMILIES["A"] + FAMILIES["quick maps"]:
            if m in data and against in data:
                r = same_time(data, m, against, stage)
                print(f"      {m:36s} {against:36s} {stage}  {r['ratio']:.2f} times the seconds, against the best of {r['starts']}: "
                      + (f"{r['mean']:+.3f}, median {r['median']:+.3f}, without its best state {r['worst']:+.3f}" if "mean" in r
                         else "the run has too few seeds"))
        price = price_tests([RESULTS / f for f in a.price_files], seeds) if a.price_files else None
        if price:
            show_price(price)
        print("\nquestion 1" + (":" if price else " (without family C):"))
        for choice, says in question_1(data, price).items():
            print(f"  {choice}: {says}")
            if choice == "size rule" and price:  # plan.md has no claim for 30 elements, but the result must be named
                print("    with 30 elements per district:", "; ".join(
                    f"{r['label'][11:].replace('-', 'no lines')} {r['mean']:+.1f}%, {r['verdict']}"
                    for r in price if r["label"].startswith("S C2 at 30")))
        print("faster, for quick maps:", answer(data, "quick maps"))
        print("question 2:", question_2(data))
        return
    data, notes = usable({m: states for m, states in read(paths).items() if m not in gone})
    print("\n".join(notes))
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
