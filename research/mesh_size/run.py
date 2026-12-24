#!/usr/bin/env python3
"""Run the benchmark of the mesh size study.

    python research/mesh_size/run.py --set tuning --methods rcb,metis --seeds 0-7 --out tuning.csv
    python research/mesh_size/run.py --set heldout --plan-sha SHA256 --seeds 0-5 --out heldout.csv

One line per state, method, input set and seed goes to ``research/mesh_size/results/<out>``. A second run with the
same arguments skips the lines that are there, so a stopped run goes on where it was. The same seed gives the same
map. Each start is measured four times: as the method made it (``raw``), after ``common.finish`` (``fin``), after
``common.polish`` without steps that make the map worse (``des``), and after ``common.polish`` with the settings of the
state page (``pol``). The last two both begin from ``fin``.

The held-out states run only with ``--set heldout`` and the SHA-256 of ``plan.md``. The run stops if that file, or the
code of the study, is not committed as it is. The hash and the commit are on every line.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from research.mesh_size import baselines  # noqa: E402
from research.mesh_size.common import HERE, engine, finish, load, polish, score  # noqa: E402

RESULTS = HERE / "results"
PLAN = HERE / "plan.md"
TUNING = ["CO", "LA", "MA", "PA", "WI"]
STAGES = ("raw", "fin", "des", "pol")
MEASURES = ("pp_mean", "pp_min", "counties_split", "county_extra", "border_km", "gap_pct", "whole", "cost", "seconds")
KEY = ("state", "method", "inputs", "seed")
COLUMNS = list(KEY) + ["k", "units", "county_km"] + [f"{s}_{m}" for s in STAGES for m in MEASURES] + ["commit", "plan_sha"]

DESCENT = {"rounds": 10, "heat": 0.0}
PAGE = "page/none"
HELDOUT = [  # the methods of plan.md; the held-out run takes no other ones
    "rough/none", "rcb/none", "random/none", "metis/none", "metis-county/none", PAGE,
    "elements-30/people", "elements-30/people+county", "elements-30/even", "elements-30/even+county",
    "elements-30/people+county+gradation", "elements-100/people", "elements-100/people+county", "elements-100/even",
    "cells/none", "cells/people", "cells/people+direction",
]
HELDOUT_SEEDS, HELDOUT_OUT = "0-5", "heldout.csv"  # one run only, with these
LARGE = 12_000  # held-out states with more block groups than this run the first half of the seeds (CA, FL, NY, TX)


def heldout_states() -> list[str]:
    """All states with three or more districts that are not tuning states."""
    data = ROOT / "site" / "data"
    seats = {p.stem: json.loads(p.read_text(encoding="utf-8"))["seats"] for p in sorted(data.glob("[A-Z][A-Z].json"))}
    return [st for st, k in seats.items() if k >= 3 and st not in TUNING]


def methods() -> dict:
    """name -> function(state, seed) -> labels. The name has the input set after a slash: ``cells/pop+county``.

    ``methods.json`` lists the methods that use a size function: name -> {"module", "inputs", "field", "options"}. The
    size function is ``fields.size_field(state, inputs, **field)``; ``start(state, seed, h, **options)`` of the module
    makes the start.
    """
    out = {f"{name}/none": start for name, start in baselines.STARTS.items()}
    listed = HERE / "methods.json"
    if listed.exists():
        for name, what in json.loads(listed.read_text(encoding="utf-8")).items():
            out[name] = _sized(what["module"], what.get("inputs"), what.get("field", {}), what.get("options", {}))
    out[PAGE] = None  # the solver of the state page makes and finishes its own starts, see page_batch
    return out


def _sized(module: str, inputs, field: dict, options: dict):
    def start(state, seed):
        fields = importlib.import_module("research.mesh_size.fields")
        made = importlib.import_module(f"research.mesh_size.{module}")
        return made.start(state, seed, fields.size_field(state, inputs, **field), **options)
    return start


def measure(state, labels, seconds: float, county_km: float) -> dict:
    s = score(state, labels, seconds)
    return {
        "pp_mean": s["polsby_popper_mean"], "pp_min": s["polsby_popper_min"], "counties_split": s["counties_split"],
        "county_extra": s["county_extra_parts"], "border_km": s["border_km"], "gap_pct": s["worst_deviation_pct"],
        "whole": int(s["all_whole"]), "seconds": seconds,
        "cost": s["border_km"] + county_km * (s["counties_split"] + s["county_extra_parts"] / 2),
    }


def run_batch(state, start, seeds: list[int]) -> list[dict]:
    """The result lines of one state and one method, one per seed."""
    raw, fin = [], []
    for seed in seeds:
        t0 = time.process_time()
        labels = start(state, seed)
        t1 = time.process_time()
        raw.append((labels, t1 - t0))
        fin.append((finish(state, labels, seed), time.process_time() - t1))
    maps = [m for m, _ in fin]
    des, pol = polish(state, maps, seeds, **DESCENT), polish(state, maps, seeds)
    out = []
    for i, seed in enumerate(seeds):
        county_km = pol[i]["county_km"]
        line = {"seed": seed, "k": state.k, "units": state.n, "county_km": county_km}
        for stage, (labels, seconds) in zip(STAGES, (raw[i], fin[i], (des[i]["labels"], des[i]["seconds"]),
                                                    (pol[i]["labels"], pol[i]["seconds"]))):
            line.update({f"{stage}_{m}": v for m, v in measure(state, labels, seconds, county_km).items()})
        out.append(line)
    return out


def page_batch(state, seeds: list[int]) -> list[dict]:
    """The same lines for whole runs of the state page's solver: start number ``seed`` of ``solve_plans.js --seed 1``.
    Only the last stage is known; the cells of the other stages stay empty."""
    out = []
    for seed, r in zip(seeds, engine(state, [{"kind": "start", "seed": 1, "nth": s} for s in seeds]), strict=True):
        line = {c: "" for c in COLUMNS}
        line.update({"seed": seed, "k": state.k, "units": state.n, "county_km": r["county_km"]})
        line.update({f"pol_{m}": v for m, v in measure(state, r["labels"], r["seconds"], r["county_km"]).items()})
        out.append(line)
    return out


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def commit_now(strict: bool) -> str:
    """The present commit; ``+`` marks changes that are not committed. With ``strict`` such changes are an error."""
    changed = git("status", "--porcelain", "--", "research", "redistricting", "site/fair-lines", "site/data")
    changed = [line for line in changed.splitlines() if "research/mesh_size/results/" not in line]
    if changed and strict:
        raise SystemExit("commit these files before a held-out run:\n" + "\n".join(changed))
    return git("rev-parse", "--short=12", "HEAD") + ("+" if changed else "")


def read_done(path: Path) -> set:
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as f:
        return {tuple(row[c] for c in KEY) for row in csv.DictReader(f)}


def seeds_of(text: str) -> list[int]:
    out = []
    for part in text.split(","):
        first, _, last = part.partition("-")
        out += range(int(first), int(last or first) + 1)
    return out


def seeds_for(state: str, seeds: list[int], heldout: bool) -> list[int]:
    """The seeds that a state runs. Large held-out states take the first half, which saves a fifth of the time."""
    if not heldout:
        return seeds
    units = json.loads((ROOT / "site" / "data" / f"{state}.json").read_text(encoding="utf-8"))["n"]
    return seeds[: (len(seeds) + 1) // 2] if units > LARGE else seeds


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", choices=["tuning", "heldout"], required=True)
    ap.add_argument("--states", help="only these states of the set, with commas between them")
    ap.add_argument("--methods", help="names from methods(), with commas between them (default: all)")
    ap.add_argument("--seeds", default="0-7", help="for example 0-7 or 0,3,5 (default 0-7)")
    ap.add_argument("--batch", type=int, default=8, help="seeds that are written together (default 8)")
    ap.add_argument("--out", required=True, help="file name in research/mesh_size/results/")
    ap.add_argument("--plan-sha", help="SHA-256 of plan.md; needed for the held-out states")
    a = ap.parse_args(argv)

    allowed = TUNING if a.set == "tuning" else heldout_states()
    states = a.states.upper().split(",") if a.states else allowed
    if set(states) - set(allowed):
        raise SystemExit(f"not in the {a.set} set: {', '.join(sorted(set(states) - set(allowed)))}")
    plan = hashlib.sha256(PLAN.read_bytes()).hexdigest() if PLAN.exists() else ""
    if a.set == "heldout" and (not plan or a.plan_sha != plan):
        raise SystemExit("the held-out states need --plan-sha with the SHA-256 of the plan.md that was reviewed")
    commit = commit_now(strict=a.set == "heldout")
    known = methods()
    if a.set == "heldout":
        if (a.seeds, a.out) != (HELDOUT_SEEDS, HELDOUT_OUT):
            raise SystemExit(f"plan.md has one held-out run: --seeds {HELDOUT_SEEDS} --out {HELDOUT_OUT}")
        known = {n: known[n] for n in HELDOUT}
    names = a.methods.split(",") if a.methods else list(known)
    names = [n if "/" in n else f"{n}/none" for n in names]
    if set(names) - set(known):
        raise SystemExit(f"unknown methods: {', '.join(sorted(set(names) - set(known)))}")

    path = RESULTS / a.out
    path.parent.mkdir(parents=True, exist_ok=True)
    done, fresh, crashed = read_done(path), not path.exists(), []
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS)
        if fresh:
            writer.writeheader()
        for st in states:
            state, seeds = None, seeds_for(st, seeds_of(a.seeds), a.set == "heldout")
            for name in names:
                method, inputs = name.split("/", 1)
                left = [s for s in seeds if (st, method, inputs, str(s)) not in done]
                for i in range(0, len(left), a.batch):
                    state = state or load(st)
                    t0 = time.time()
                    batch = left[i:i + a.batch]
                    try:
                        lines = page_batch(state, batch) if name == PAGE else run_batch(state, known[name], batch)
                    except Exception as error:  # one method in one state must not stop the others
                        crashed.append(f"{st} {name}: {type(error).__name__}: {error}")
                        print("CRASHED", crashed[-1], flush=True)
                        continue
                    for line in lines:
                        line.update(state=st, method=method, inputs=inputs, commit=commit, plan_sha=plan[:12])
                        writer.writerow({c: round(v, 5) if isinstance(v := line[c], float) else v for c in COLUMNS})
                    f.flush()
                    os.fsync(f.fileno())
                    pol = np.mean([line["pol_pp_mean"] for line in lines])
                    print(f"{st} {name}: {len(lines)} seeds, {time.time() - t0:.0f} s"
                          + (f", Polsby-Popper {pol:.3f}" if a.set == "tuning" else ""), flush=True)
    return 1 if crashed else 0


if __name__ == "__main__":
    sys.exit(main())
