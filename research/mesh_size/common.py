"""What every method of the mesh size study shares: how a state is read, finished and scored.

    from research.mesh_size.common import load, finish, score
    s = load("WI")
    labels = finish(s, start, seed=0)      # start: one district number 0..k-1 per block group
    score(s, labels)["polsby_popper_mean"]

A method only makes the start. The last steps are the same for all of them. ``finish`` makes the districts whole and
equal with the functions of ``redistricting.solver``, without change. ``polish`` then shortens borders and joins split
counties with the last stage of the solver of the state page. ``score`` measures on the Census outlines of the block groups and agrees
with ``tests/recount.py``, which shares no code with it.

The data files also hold votes, the present districts and the stored plan. ``load`` drops them: a method never
sees them.
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import numpy as np
from scipy import sparse

from redistricting.borders import DATA_DIR, BorderGraph, load_graph, load_shapes, pieces, polsby_popper
from redistricting.solver import _fill_empty, enforce_contiguity, refine

__all__ = ["State", "load", "finish", "polish", "engine", "score", "check_labels", "TOL", "COUNTY_WEIGHT", "BORDER_WEIGHT"]

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "inputs"

# The finisher: 0.1% from equal people, and the weights that redistricting.solver.partition uses.
TOL = 0.001
COUNTY_WEIGHT = 0.5
BORDER_WEIGHT = 10.0


@dataclass
class State:
    """One state. Units are the 2020 block groups in the order of ``site/data/<ST>.json``."""

    abbr: str
    n: int
    k: int
    pop: np.ndarray  # people per unit
    xy_km: np.ndarray  # (n, 2) population centre of the unit in km, equal-area projection
    county: np.ndarray  # county number 0..C-1 per unit
    county_fips: list  # county number -> 5-digit code
    edges: np.ndarray  # (m, 2) pairs i < j that share a border
    border_km: np.ndarray  # (m,) length of that border
    water_links: np.ndarray  # (w, 2) pairs joined across water
    water_km: np.ndarray  # (w,) distance between their centres
    area_km2: np.ndarray
    outer_km: np.ndarray  # length of the unit's outline that is on the edge of the state
    inputs: dict = field(default_factory=dict)  # arrays of inputs/<ST>.npz, empty without that file

    @cached_property
    def graph(self) -> BorderGraph:
        return BorderGraph(self.n, self.edges, self.border_km, self.water_links, self.water_km)

    @cached_property
    def links(self) -> np.ndarray:
        """Real borders, then water links: the pairs that count as neighbours."""
        return self.graph.links

    @cached_property
    def adj(self) -> sparse.csr_matrix:
        """Neighbours over real borders and water links, as a symmetric matrix of ones."""
        return self.graph.adjacency()

    @cached_property
    def border(self) -> sparse.csr_matrix:
        """Shared border in km, as a symmetric matrix. Water links are not in it."""
        return self.graph.lengths()

    @property
    def target(self) -> float:
        """People per district."""
        return float(self.pop.sum()) / self.k


def load(abbr: str) -> State:
    """Read a state from ``site/data``, and its input layers when ``inputs/<ST>.npz`` is there."""
    abbr = abbr.upper()
    d = json.loads((DATA_DIR / f"{abbr}.json").read_text(encoding="utf-8"))
    g = load_graph(abbr)
    if g.n != d["n"]:
        raise ValueError(f"{abbr}: the border file has {g.n} units, the data file {d['n']}")
    area, outer = load_shapes(abbr)
    layers = {}
    if (INPUTS / f"{abbr}.npz").exists():
        with np.load(INPUTS / f"{abbr}.npz", allow_pickle=False) as z:
            layers = {name: z[name] for name in z.files}
    return State(
        abbr=abbr, n=d["n"], k=d["seats"], pop=np.array(d["pop"], np.int64),
        xy_km=np.column_stack([d["x"], d["y"]]).astype(float), county=np.array(d["cty"], np.int64),
        county_fips=[c["fips"] for c in d["counties"]], edges=g.edges, border_km=g.border_km,
        water_links=g.water_links, water_km=g.water_link_km, area_km2=area, outer_km=outer, inputs=layers)


def check_labels(state: State, labels) -> np.ndarray:
    """The labels as whole numbers, or an error when a unit has no district 0..k-1."""
    labels = np.asarray(labels)
    if labels.shape != (state.n,):
        raise ValueError(f"{state.abbr}: labels have shape {labels.shape}, expected ({state.n},)")
    whole = labels.astype(np.int64)
    if not np.array_equal(whole, labels) or whole.min() < 0 or whole.max() >= state.k:
        raise ValueError(f"{state.abbr}: district numbers must be whole numbers from 0 to {state.k - 1}")
    return whole


def finish(state: State, labels, seed: int = 0) -> np.ndarray:
    """The same last steps for every method. Returns new labels.

    1. Every district becomes one piece over real borders and water links; an empty district gets half of the
       most populous one.
    2. Units on district borders move until every district is within ``TOL`` of equal people. The cheapest moves
       go first: short real borders, few split counties, small moment of inertia.

    Step 2 stops as soon as the people are equal, so a start that is already equal and in one piece comes back
    unchanged. Nothing here is random; ``seed`` is part of the interface only.
    """
    del seed
    labels, w = check_labels(state, labels).copy(), state.pop.astype(float)
    if state.k == 1:
        return labels
    labels = _fill_empty(enforce_contiguity(labels, state.adj, w, state.k), state.xy_km, w, state.k, state.adj)
    labels, _ = refine(labels, state.xy_km, w, state.k, state.adj, county=state.county, tol=TOL,
                       county_weight=COUNTY_WEIGHT, border=state.border, border_weight=BORDER_WEIGHT)
    return enforce_contiguity(labels, state.adj, w, state.k)


def engine(state: State, jobs: list[dict]) -> list[dict]:
    """Run jobs of ``engine.js``, the solver of the state page. Every answer has labels, cost and CPU seconds."""
    done = subprocess.run(["node", str(HERE / "engine.js")], input=json.dumps({"state": state.abbr, "jobs": jobs}),
                          capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"{state.abbr}: engine.js failed\n{done.stderr[-2000:]}")
    out = json.loads(done.stdout)
    for r in out:
        r["labels"] = check_labels(state, r["labels"])
    return out


def polish(state: State, starts: list, seeds: list, rounds: int = 30, heat: float = 0.1) -> list[dict]:
    """The second half of the same last steps: a local search for shorter borders and fewer split counties.

    Takes maps that come out of ``finish`` and one seed for each; returns ``labels``, ``cost`` and ``seconds`` for
    each. The cost is km of district border + ``county_km`` * (split counties + half of the extra county parts);
    ``county_km`` depends only on the state. The state page ranks its own maps by it, so it also picks the best of
    several starts here. The defaults are the settings of the page. ``heat=0`` never accepts a worse map, which
    makes the search end in the nearest good map instead of looking further away.
    """
    return engine(state, [{"kind": "polish", "labels": check_labels(state, s).tolist(), "seed": int(seed),
                           "rounds": rounds, "heat": heat}
                          for s, seed in zip(starts, seeds, strict=True)])


def score(state: State, labels, seconds: float | None = None) -> dict:
    """Measure a plan. The definitions are those of ``tests/recount.py``.

    ``pieces`` has one number per district; 1 is the only good answer and 0 means that the district is empty.
    ``seconds`` is copied from the caller, who has timed the method.
    """
    labels = check_labels(state, labels)
    people = np.bincount(labels, weights=state.pop, minlength=state.k)
    whole = pieces(labels, state.links, state.k)
    shape = polsby_popper(labels, state.graph, state.area_km2, state.outer_km, state.k)[0]
    shape = shape[np.bincount(labels, minlength=state.k) > 0]  # recount.py leaves empty districts out as well
    held = np.unique(np.column_stack([state.county, labels])[state.pop > 0], axis=0)
    parts = np.bincount(held[:, 0])
    ends = labels[state.edges]
    return {
        "pieces": whole.tolist(),
        "all_whole": bool((whole == 1).all()),
        "worst_deviation_pct": float(100 * np.abs(people / state.target - 1).max()),
        "polsby_popper_mean": float(shape.mean()),
        "polsby_popper_min": float(shape.min()),
        "counties_split": int((parts > 1).sum()),
        "county_extra_parts": int(np.maximum(parts - 1, 0).sum()),
        "border_km": float(state.border_km[ends[:, 0] != ends[:, 1]].sum()),
        "seconds": seconds,
    }
