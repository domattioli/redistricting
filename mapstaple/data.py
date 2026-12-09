"""Load rater maps for one state: neutral ReCom schemes, social-ties maps (PR #3/#4 data), mesh-solver maps
(``data/staple/<ST>.solver.json``) and the enacted map (always held out).

``data_root`` is a checkout that has PR #4's ``site/data/`` (ensembles/maps, sci/districts, graphs). Every map is a
list of district numbers in the order of ``site/data/<ST>.json`` units (CenPop2020 block-group order).
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]

# scheme -> (stored-maps suffix, family). Families group schemes by the "factor" they encode.
NEUTRAL = {
    "plain ReCom": (".census", "plain ReCom"),
    "counties whole": (".county20.census", "communities & admin units"),
    "ZIP areas whole": (".zip20.census", "communities & admin units"),
    "towns whole": (".town20.census", "communities & admin units"),
    "school districts whole": (".school20.census", "communities & admin units"),
    "rivers & ridges": (".nature20.census", "physical geography"),
    "watersheds": (".huc20.census", "physical geography"),
}
SCI = {"social ties (counties)": "adjusted.compact.census", "social ties (ZIP)": "zcta.census"}
FAMILY_ORDER = ["plain ReCom", "communities & admin units", "physical geography", "social ties", "mesh solver"]


@dataclass
class Rater:
    name: str
    scheme: str
    family: str
    labels: np.ndarray


@dataclass
class State:
    abbr: str
    k: int
    pop: np.ndarray
    x: np.ndarray
    y: np.ndarray
    outline: list
    edges: np.ndarray          # Census shared-border graph (PR #3), water links included
    official: np.ndarray
    official_label: str
    raters: list
    pres2020: tuple


def load(st, data_root, solver_json=None):
    root = Path(data_root) / "site" / "data"
    d = json.loads((root / f"{st}.json").read_text(encoding="utf-8"))
    n = d["n"]
    raters = []
    for scheme, (suf, fam) in NEUTRAL.items():
        p = root / "ensembles" / "maps" / f"{st}{suf}.json"
        if not p.exists():
            continue
        m = json.loads(p.read_text(encoding="utf-8"))
        maps = [("typical", m["typical"])] + [(f"final {i}", f) for i, f in enumerate(m.get("final", []), 1)]
        for tag, lab in maps:
            raters.append(Rater(f"{scheme} {tag}", scheme, fam, np.asarray(lab, np.int64)))
    for scheme, v in SCI.items():
        p = root / "sci" / "districts" / f"{st}.{v}.json"
        if p.exists():
            m = json.loads(p.read_text(encoding="utf-8"))
            cap = m.get("cut_cap", m.get("params", {}).get("max_cut_edges"))
            if cap is not None and m.get("cut_edges", 0) > cap:
                continue   # optimiser never got under its own compactness cap: the file is its random start map
            raters.append(Rater(scheme, "social ties", "social ties", np.asarray(m["labels"], np.int64)))
    sp = Path(solver_json) if solver_json else REPO / "data" / "staple" / f"{st}.solver.json"
    if sp.exists():
        s = json.loads(sp.read_text(encoding="utf-8"))
        for name, lab in s["maps"].items():
            scheme = "mesh solver (" + name.split(" seed")[0] + ")"
            raters.append(Rater(name, scheme, "mesh solver", np.asarray(lab, np.int64)))
    raters = [r for r in raters if len(r.labels) == n]
    gp = root / "graphs" / f"{st}.json"
    edges = np.zeros((0, 2), np.int64)
    if gp.exists():
        g = json.loads(gp.read_text(encoding="utf-8"))
        edges = np.asarray(g["edges"] + g.get("water_links", []), np.int64).reshape(-1, 2)
    e = d.get("elections", {}).get("pres2020")
    return State(st, int(d["seats"]), np.asarray(d["pop"], float), np.asarray(d["x"], float),
                 np.asarray(d["y"], float), d["outline"], edges, np.asarray(d["current"], np.int64),
                 d.get("current_meta", {}).get("label", "enacted map"), raters,
                 (np.asarray(e["d"], float), np.asarray(e["r"], float)) if e else None)


def solver_maps_from_runs(st, fips, cenpop_rows, runs):
    """``runs``: {name: path to the solver's ``<ST>/assignment.csv``}. Returns {name: labels in site order}."""
    order = {r[0] + r[1] + r[2] + r[3]: i for i, r in enumerate(x for x in cenpop_rows if x[0] == fips)}
    out = {}
    for name, p in runs.items():
        lab = np.full(len(order), -1, np.int64)
        with open(p, newline="") as f:
            for row in csv.DictReader(f):
                if row["GEOID"] in order:
                    lab[order[row["GEOID"]]] = int(row["district"])
        if (lab < 0).any():
            raise ValueError(f"{st} {name}: {int((lab < 0).sum())} units missing")
        lab -= lab.min()
        out[name] = lab.tolist()
    return out
